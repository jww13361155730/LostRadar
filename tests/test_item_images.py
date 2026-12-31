"""阶段3 物品图片测试（docs/06 阶段3 验收标准 6~8）。

覆盖：正常上传（jpg/png）、伪装图片被拒、超大文件 413、超过 5 张被拒、
仅本人可操作、删除图片同步删磁盘文件、删除物品清理图片文件、静态目录访问与目录穿越 404。
"""
from __future__ import annotations

from app.core.config import settings

ITEMS_URL = "/api/v1/items"
REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"

PASSWORD = "abc12345"
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"0" * 256
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 256


# --------------------------------------------------------------------------- 工具
def _register_and_login(client, username="owner", email="owner@stu.edu.cn") -> dict[str, str]:
    client.post(REGISTER_URL, json={"username": username, "email": email, "password": PASSWORD})
    token = client.post(
        LOGIN_URL, json={"account": username, "password": PASSWORD}
    ).json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_item(client, headers, title="黑色小米充电宝") -> dict:
    response = client.post(
        ITEMS_URL,
        json={
            "item_type": "LOST",
            "title": title,
            "description": "10000mAh，背面有一道划痕，贴了一张蓝色贴纸",
            "category_id": 1,
            "location": "图书馆三楼自习区",
            "event_time": "2026-12-25T14:30:00",
            "contact": "微信 xiaoming_2026",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def _upload(client, headers, item_id, files) -> object:
    return client.post(f"{ITEMS_URL}/{item_id}/images", files=files, headers=headers)


def _one_jpeg(name="a.jpg"):
    return [("files[]", (name, JPEG_BYTES, "image/jpeg"))]


# --------------------------------------------------------------------------- 正常上传 / 访问
def test_upload_jpg_and_png_then_fetch_static_file(client):
    headers = _register_and_login(client)
    item = _create_item(client, headers)

    response = _upload(
        client,
        headers,
        item["id"],
        [
            ("files[]", ("a.jpg", JPEG_BYTES, "image/jpeg")),
            ("files[]", ("b.png", PNG_BYTES, "image/png")),
        ],
    )
    assert response.status_code == 200, response.text
    images = response.json()["data"]["images"]
    assert [image["sort_order"] for image in images] == [0, 1]
    assert all(image["file_size"] > 0 for image in images)

    # 静态目录可直接访问；详情里封面图 = sort_order 最小的那张
    assert client.get(images[0]["file_path"]).status_code == 200
    detail = client.get(f"{ITEMS_URL}/{item['id']}", headers=headers).json()["data"]
    assert detail["image_count"] == 2
    assert detail["cover_image"] == images[0]["file_path"]
    assert [image["id"] for image in detail["images"]] == [image["id"] for image in images]


def test_upload_requires_owner(client):
    owner_headers = _register_and_login(client, "owner", "owner@stu.edu.cn")
    item = _create_item(client, owner_headers)

    intruder_headers = _register_and_login(client, "intruder", "intruder@stu.edu.cn")
    response = _upload(client, intruder_headers, item["id"], _one_jpeg())
    assert response.status_code == 403


def test_upload_to_missing_item_returns_404(client):
    headers = _register_and_login(client)
    assert _upload(client, headers, 9999, _one_jpeg()).status_code == 404


# --------------------------------------------------------------------------- 安全校验
def test_fake_image_content_is_rejected(client):
    headers = _register_and_login(client)
    item = _create_item(client, headers)
    response = _upload(
        client, headers, item["id"], [("files[]", ("fake.jpg", b"not an image", "image/jpeg"))]
    )
    assert response.status_code == 400
    assert response.json()["code"] == 1000


def test_exe_renamed_to_jpg_is_rejected(client):
    headers = _register_and_login(client)
    item = _create_item(client, headers)
    response = _upload(
        client, headers, item["id"], [("files[]", ("evil.jpg", b"MZ\x90\x00" + b"0" * 128, "image/jpeg"))]
    )
    assert response.status_code == 400


def test_exe_extension_is_rejected_before_content_check(client):
    headers = _register_and_login(client)
    item = _create_item(client, headers)
    response = _upload(
        client, headers, item["id"], [("files[]", ("evil.exe", JPEG_BYTES, "application/octet-stream"))]
    )
    assert response.status_code == 400


def test_oversized_image_returns_413(client):
    headers = _register_and_login(client)
    item = _create_item(client, headers)
    too_large = b"\xff\xd8\xff" + b"0" * (settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024)
    response = _upload(client, headers, item["id"], [("files[]", ("big.jpg", too_large, "image/jpeg"))])
    assert response.status_code == 413
    assert response.json()["code"] == 1007


def test_sixth_image_is_rejected(client):
    headers = _register_and_login(client)
    item = _create_item(client, headers)

    five = [("files[]", (f"{index}.jpg", JPEG_BYTES, "image/jpeg")) for index in range(5)]
    assert _upload(client, headers, item["id"], five).status_code == 200

    sixth = _upload(client, headers, item["id"], _one_jpeg("sixth.jpg"))
    assert sixth.status_code == 400
    assert sixth.json()["code"] == 1000


# --------------------------------------------------------------------------- 删除图片 / 删除物品
def test_delete_image_removes_database_row_and_file(client):
    headers = _register_and_login(client)
    item = _create_item(client, headers)
    uploaded = _upload(client, headers, item["id"], _one_jpeg()).json()["data"]["images"][0]
    path = uploaded["file_path"]
    assert client.get(path).status_code == 200

    response = client.delete(
        f"{ITEMS_URL}/{item['id']}/images/{uploaded['id']}", headers=headers
    )
    assert response.status_code == 200
    assert response.json()["data"]["images"] == []
    assert client.get(path).status_code == 404


def test_delete_image_of_other_item_or_user_is_rejected(client):
    owner_headers = _register_and_login(client, "owner", "owner@stu.edu.cn")
    first = _create_item(client, owner_headers, title="物品一")
    second = _create_item(client, owner_headers, title="物品二")
    uploaded = _upload(client, owner_headers, first["id"], _one_jpeg()).json()["data"]["images"][0]

    # 图片不属于路径里的物品 → 404
    assert (
        client.delete(
            f"{ITEMS_URL}/{second['id']}/images/{uploaded['id']}", headers=owner_headers
        ).status_code
        == 404
    )
    # 非本人 → 403
    intruder_headers = _register_and_login(client, "intruder", "intruder@stu.edu.cn")
    assert (
        client.delete(
            f"{ITEMS_URL}/{first['id']}/images/{uploaded['id']}", headers=intruder_headers
        ).status_code
        == 403
    )
    # 不存在的图片 → 404
    assert (
        client.delete(f"{ITEMS_URL}/{first['id']}/images/9999", headers=owner_headers).status_code
        == 404
    )


def test_delete_item_removes_disk_files(client):
    headers = _register_and_login(client)
    item = _create_item(client, headers)
    uploaded = _upload(client, headers, item["id"], _one_jpeg()).json()["data"]["images"][0]
    path = uploaded["file_path"]
    assert client.get(path).status_code == 200

    assert client.delete(f"{ITEMS_URL}/{item['id']}", headers=headers).status_code == 200
    assert client.get(path).status_code == 404


# --------------------------------------------------------------------------- 静态目录安全
def test_upload_directory_traversal_returns_404(client):
    headers = _register_and_login(client)
    item = _create_item(client, headers)
    path = _upload(client, headers, item["id"], _one_jpeg()).json()["data"]["images"][0]["file_path"]
    assert client.get(path).status_code == 200

    assert client.get("/uploads/../app/main.py").status_code == 404
    assert client.get("/uploads/%2e%2e/%2e%2e/app/main.py").status_code == 404
