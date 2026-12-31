import 'package:dio/dio.dart';

import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../core/network/json_parser.dart';
import '../models/item.dart';
import '../models/match_result.dart';
import '../models/page_result.dart';

/// 物品接口（docs/04 §5）：列表 / 详情 / 匹配 / 收藏切换。
class ItemService {
  ItemService({ApiClient? client}) : _client = client ?? ApiClient.instance;

  final ApiClient _client;

  Future<PageResult<ItemSummary>> fetchList({
    String? keyword,
    String? itemType,
    int? categoryId,
    String? location,
    DateTime? startTime,
    DateTime? endTime,
    String sort = 'latest',
    bool includeFinished = false,
    int page = 1,
    int pageSize = 10,
  }) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.items,
      query: <String, dynamic>{
        'page': page,
        'page_size': pageSize,
        'sort': sort,
        'include_finished': includeFinished,
        'keyword': ?keyword,
        'item_type': ?itemType,
        'category_id': ?categoryId,
        // 地点模糊匹配与事件时间范围（docs/01 §3.4 FR-04）
        'location': ?location,
        'start_time': ?startTime?.toIso8601String(),
        'end_time': ?endTime?.toIso8601String(),
      },
      parser: asJsonMap,
    );
    return PageResult<ItemSummary>.fromJson(data, itemParser: ItemSummary.fromJson);
  }

  Future<ItemDetail> fetchDetail(int itemId) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.item(itemId),
      parser: asJsonMap,
    );
    return ItemDetail.fromJson(data);
  }

  /// 我的发布（`GET /me/items`）。
  Future<PageResult<ItemSummary>> fetchMyItems({
    String? status,
    String? itemType,
    int page = 1,
    int pageSize = 10,
  }) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.myItems,
      query: <String, dynamic>{
        'page': page,
        'page_size': pageSize,
        'status': ?status,
        'item_type': ?itemType,
      },
      parser: asJsonMap,
    );
    return PageResult<ItemSummary>.fromJson(data, itemParser: ItemSummary.fromJson);
  }

  Future<ItemMatchesResult> fetchMatches(int itemId) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.itemMatches(itemId),
      parser: asJsonMap,
    );
    return ItemMatchesResult.fromJson(data);
  }

  Future<void> addFavorite(int itemId) async {
    await _client.post<Object?>(ApiEndpoints.itemFavorite(itemId));
  }

  Future<void> removeFavorite(int itemId) async {
    await _client.delete<Object?>(ApiEndpoints.itemFavorite(itemId));
  }

  /// 发布信息（后端固定为 `PENDING` 待审核）。
  Future<ItemSummary> createItem({
    required String itemType,
    required String title,
    required String description,
    required int categoryId,
    required String location,
    required DateTime eventTime,
    required String contact,
  }) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.items,
      data: <String, dynamic>{
        'item_type': itemType,
        'title': title,
        'description': description,
        'category_id': categoryId,
        'location': location,
        'event_time': eventTime.toIso8601String(),
        'contact': contact,
      },
      parser: asJsonMap,
    );
    return ItemSummary.fromJson(data);
  }

  /// 编辑信息：保存后状态回到 `PENDING`。
  Future<ItemSummary> updateItem({
    required int itemId,
    required String itemType,
    required String title,
    required String description,
    required int categoryId,
    required String location,
    required DateTime eventTime,
    required String contact,
  }) async {
    final Map<String, dynamic> data = await _client.put<Map<String, dynamic>>(
      ApiEndpoints.item(itemId),
      data: <String, dynamic>{
        'item_type': itemType,
        'title': title,
        'description': description,
        'category_id': categoryId,
        'location': location,
        'event_time': eventTime.toIso8601String(),
        'contact': contact,
      },
      parser: asJsonMap,
    );
    return ItemSummary.fromJson(data);
  }

  Future<void> deleteItem(int itemId) async {
    await _client.delete<Object?>(ApiEndpoints.item(itemId));
  }

  /// 关闭信息（PUBLISHED/PROCESSING → CLOSED，后端同事务联动认领）。
  Future<void> closeItem(int itemId, {String? reason}) async {
    await _client.post<Object?>(
      ApiEndpoints.itemClose(itemId),
      data: <String, dynamic>{'reason': ?reason},
    );
  }

  /// 上传图片：字段名必须是 `files[]`（后端 `File(alias="files[]")`）。
  Future<List<ItemImage>> uploadImages(int itemId, List<String> filePaths) async {
    final List<MultipartFile> files = <MultipartFile>[];
    for (final String path in filePaths) {
      files.add(
        await MultipartFile.fromFile(path, filename: path.split(RegExp(r'[\\/]')).last),
      );
    }
    final Map<String, dynamic> data = await _client.upload<Map<String, dynamic>>(
      ApiEndpoints.itemImages(itemId),
      files: files,
      field: 'files[]',
      parser: asJsonMap,
    );
    return _parseImages(data);
  }

  Future<List<ItemImage>> deleteImage(int itemId, int imageId) async {
    final Map<String, dynamic> data = await _client.delete<Map<String, dynamic>>(
      ApiEndpoints.itemImage(itemId, imageId),
      parser: asJsonMap,
    );
    return _parseImages(data);
  }

  static List<ItemImage> _parseImages(Map<String, dynamic> data) {
    final List<dynamic> raw = data['images'] as List<dynamic>? ?? <dynamic>[];
    return raw
        .map((dynamic image) => ItemImage.fromJson(Map<String, dynamic>.from(image as Map)))
        .toList();
  }
}
