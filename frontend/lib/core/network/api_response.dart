/// 后端统一响应体：`{code, message, data}`（docs/02 §5、docs/05 §7）。
///
/// `code == 0` 表示成功；其余均为业务错误码。
class ApiResponse<T> {
  const ApiResponse({
    required this.code,
    required this.message,
    this.data,
  });

  factory ApiResponse.fromJson(
    Map<String, dynamic> json, {
    T Function(Object? data)? parser,
  }) {
    final Object? rawCode = json['code'];
    final Object? rawData = json['data'];
    return ApiResponse<T>(
      code: rawCode is int ? rawCode : -1,
      message: json['message']?.toString() ?? '',
      data: parser != null ? parser(rawData) : rawData as T?,
    );
  }

  final int code;
  final String message;
  final T? data;

  bool get isSuccess => code == 0;
}
