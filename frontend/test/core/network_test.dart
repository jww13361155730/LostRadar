import 'package:flutter_test/flutter_test.dart';
import 'package:lostradar/core/constants/api_endpoints.dart';
import 'package:lostradar/core/network/api_exception.dart';
import 'package:lostradar/core/network/api_response.dart';

void main() {
  group('ApiResponse', () {
    test('成功响应交给 parser 解析 data', () {
      final ApiResponse<int> response = ApiResponse<int>.fromJson(
        const {'code': 0, 'message': 'ok', 'data': 42},
        parser: (Object? data) => data as int,
      );

      expect(response.isSuccess, isTrue);
      expect(response.data, 42);
    });

    test('业务错误码不应视为成功', () {
      final ApiResponse<Object?> response = ApiResponse<Object?>.fromJson(
        const {'code': 1005, 'message': '状态已变化', 'data': null},
      );

      expect(response.isSuccess, isFalse);
      expect(response.code, 1005);
      expect(response.message, '状态已变化');
    });
  });

  group('ApiException', () {
    test('优先展示后端 message', () {
      const ApiException error = ApiException(1005, '状态已变化，请刷新后重试');
      expect(error.friendlyMessage, '状态已变化，请刷新后重试');
      expect(error.isConflict, isTrue);
    });

    test('message 为空时按错误码兜底', () {
      const ApiException error = ApiException(1002, '');
      expect(error.friendlyMessage, '无权执行该操作');
      expect(error.isForbidden, isTrue);
    });

    test('HTTP 401 视为登录失效', () {
      const ApiException error = ApiException(0, '', statusCode: 401);
      expect(error.isUnauthorized, isTrue);
    });
  });

  group('ApiEndpoints.resolveMediaUrl', () {
    test('相对路径拼成完整地址', () {
      expect(
        ApiEndpoints.resolveMediaUrl('/uploads/items/2026/12/a.jpg'),
        'http://10.0.2.2:8000/uploads/items/2026/12/a.jpg',
      );
      expect(
        ApiEndpoints.resolveMediaUrl('uploads/a.jpg'),
        'http://10.0.2.2:8000/uploads/a.jpg',
      );
    });

    test('完整地址与空值原样处理', () {
      const String url = 'https://cdn.example.com/a.jpg';
      expect(ApiEndpoints.resolveMediaUrl(url), url);
      expect(ApiEndpoints.resolveMediaUrl(null), '');
      expect(ApiEndpoints.resolveMediaUrl(''), '');
    });
  });
}
