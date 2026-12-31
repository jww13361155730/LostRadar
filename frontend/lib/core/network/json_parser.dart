import 'api_exception.dart';

/// 把响应 `data` 转成 Map（类型不符时抛统一的格式异常）。
Map<String, dynamic> asJsonMap(Object? data) {
  if (data is Map<String, dynamic>) {
    return data;
  }
  if (data is Map) {
    return Map<String, dynamic>.from(data);
  }
  throw const ApiException(ApiException.networkErrorCode, '响应格式异常，请稍后重试');
}

/// 把响应 `data` 转成 List<Map>。
List<Map<String, dynamic>> asJsonMapList(Object? data) {
  if (data is! List) {
    throw const ApiException(ApiException.networkErrorCode, '响应格式异常，请稍后重试');
  }
  return data
      .map((dynamic item) => Map<String, dynamic>.from(item as Map))
      .toList();
}
