/// 统一的接口异常（docs/02 §5 错误码、docs/05 §7）。
///
/// `code` 取自后端响应体；网络层自身产生的异常（超时/断网/格式错误）统一用
/// [networkErrorCode]（-1），`statusCode` 为 HTTP 状态码（可能为空）。
class ApiException implements Exception {
  const ApiException(this.code, this.message, {this.statusCode});

  /// 网络层异常（非后端返回）：超时、断网、取消、响应格式异常等。
  static const int networkErrorCode = -1;

  static const Map<int, String> _fallbackMessages = {
    1000: '操作失败，请稍后重试',
    1001: '登录已失效，请重新登录',
    1002: '无权执行该操作',
    1004: '请求的内容不存在',
    1005: '状态已变化，请刷新后重试',
    1006: '参数校验失败，请检查填写内容',
    1007: '文件过大，请重新选择',
    2000: '服务器开小差了，请稍后重试',
    2001: '服务繁忙，请稍后重试',
  };

  final int code;
  final String message;
  final int? statusCode;

  bool get isUnauthorized => code == 1001 || statusCode == 401;

  bool get isForbidden => code == 1002 || statusCode == 403;

  bool get isNotFound => code == 1004 || statusCode == 404;

  bool get isConflict => code == 1005 || statusCode == 409;

  /// 展示给用户的文案：优先使用后端 message（后端已返回中文），为空时按错误码兜底。
  String get friendlyMessage {
    if (message.trim().isNotEmpty) {
      return message;
    }
    return _fallbackMessages[code] ?? '操作失败，请稍后重试';
  }

  @override
  String toString() =>
      'ApiException(code: $code, message: $message, statusCode: $statusCode)';
}
