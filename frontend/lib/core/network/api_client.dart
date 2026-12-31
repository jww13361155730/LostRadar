import 'dart:async';

import 'package:dio/dio.dart';

import '../constants/api_endpoints.dart';
import '../storage/local_storage.dart';
import 'api_exception.dart';
import 'api_response.dart';

/// 全局 HTTP 客户端（docs/05 §7）。
///
/// - 单例 Dio，`baseUrl` 来自 [ApiEndpoints.baseUrl]；
/// - 请求拦截器自动注入 `Authorization: Bearer <token>`；
/// - 响应统一按 `{code, message, data}` 解析，`code != 0` 抛 [ApiException]；
/// - HTTP 401 时清除本地 token，并回调 [onUnauthorized]（由 AuthProvider 注册，避免网络层反向依赖状态层）。
class ApiClient {
  ApiClient._();

  static final ApiClient instance = ApiClient._();

  static const Duration connectTimeout = Duration(seconds: 10);
  static const Duration receiveTimeout = Duration(seconds: 20);

  /// 上传接口单独放宽到 60s（图片/头像）。
  static const Duration uploadTimeout = Duration(seconds: 60);

  Dio? _dio;

  /// 登录态失效回调：由 `AuthProvider` 注册，用于跳回登录页。
  void Function()? onUnauthorized;

  Dio get dio => _dio ??= _buildDio();

  Dio _buildDio() {
    final Dio dio = Dio(
      BaseOptions(
        baseUrl: ApiEndpoints.baseUrl,
        connectTimeout: connectTimeout,
        sendTimeout: receiveTimeout,
        receiveTimeout: receiveTimeout,
        responseType: ResponseType.json,
        headers: const {'Accept': 'application/json'},
      ),
    );

    dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (RequestOptions options, RequestInterceptorHandler handler) {
          final String? token = LocalStorage.token;
          if (token != null && token.isNotEmpty) {
            options.headers['Authorization'] = 'Bearer $token';
          }
          handler.next(options);
        },
        onError: (DioException error, ErrorInterceptorHandler handler) {
          if (error.response?.statusCode == 401) {
            unawaited(LocalStorage.clearAuth());
            onUnauthorized?.call();
          }
          handler.next(error);
        },
      ),
    );

    return dio;
  }

  Future<T> get<T>(
    String path, {
    Map<String, dynamic>? query,
    T Function(Object? data)? parser,
  }) {
    return _request('GET', path, query: query, parser: parser);
  }

  Future<T> post<T>(
    String path, {
    Object? data,
    Map<String, dynamic>? query,
    T Function(Object? data)? parser,
  }) {
    return _request('POST', path, data: data, query: query, parser: parser);
  }

  Future<T> put<T>(
    String path, {
    Object? data,
    Map<String, dynamic>? query,
    T Function(Object? data)? parser,
  }) {
    return _request('PUT', path, data: data, query: query, parser: parser);
  }

  Future<T> delete<T>(
    String path, {
    Object? data,
    Map<String, dynamic>? query,
    T Function(Object? data)? parser,
  }) {
    return _request('DELETE', path, data: data, query: query, parser: parser);
  }

  /// 文件上传（multipart）。默认字段名 `files`，与后端图片上传接口一致。
  Future<T> upload<T>(
    String path, {
    required List<MultipartFile> files,
    String field = 'files',
    Map<String, dynamic>? fields,
    T Function(Object? data)? parser,
  }) {
    final FormData form = FormData();
    for (final MultipartFile file in files) {
      form.files.add(MapEntry(field, file));
    }
    fields?.forEach((String key, dynamic value) {
      form.fields.add(MapEntry(key, value.toString()));
    });
    return _request(
      'POST',
      path,
      data: form,
      parser: parser,
      sendTimeout: uploadTimeout,
      receiveTimeout: uploadTimeout,
    );
  }

  Future<T> _request<T>(
    String method,
    String path, {
    Object? data,
    Map<String, dynamic>? query,
    T Function(Object? data)? parser,
    Duration? sendTimeout,
    Duration? receiveTimeout,
  }) async {
    try {
      final Response<Object?> response = await dio.request<Object?>(
        path,
        data: data,
        queryParameters: query,
        options: Options(
          method: method,
          sendTimeout: sendTimeout,
          receiveTimeout: receiveTimeout,
        ),
      );

      final Object? raw = response.data;
      final Map<String, dynamic> body;
      if (raw is Map<String, dynamic>) {
        body = raw;
      } else if (raw is Map) {
        body = Map<String, dynamic>.from(raw);
      } else {
        throw const ApiException(
          ApiException.networkErrorCode,
          '响应格式异常，请稍后重试',
        );
      }

      final ApiResponse<Object?> envelope = ApiResponse<Object?>.fromJson(body);
      if (!envelope.isSuccess) {
        throw ApiException(
          envelope.code,
          envelope.message,
          statusCode: response.statusCode,
        );
      }

      final Object? payload = envelope.data;
      return parser != null ? parser(payload) : payload as T;
    } on DioException catch (error) {
      throw _toApiException(error);
    }
  }

  ApiException _toApiException(DioException error) {
    final Response<Object?>? response = error.response;
    final Object? body = response?.data;
    if (body is Map) {
      final Map<String, dynamic> map =
          body is Map<String, dynamic> ? body : Map<String, dynamic>.from(body);
      final Object? code = map['code'];
      if (code is int) {
        return ApiException(
          code,
          map['message']?.toString() ?? '',
          statusCode: response?.statusCode,
        );
      }
    }

    switch (error.type) {
      // 连不上服务器：最常见原因是后端服务没启动（模拟器固定访问 10.0.2.2:8000），
      // 单独给一句可定位的提示，避免和"服务器处理慢"混为一谈。
      case DioExceptionType.connectionTimeout:
        return ApiException(
          ApiException.networkErrorCode,
          '无法连接服务器（${ApiEndpoints.baseUrl}），请确认后端已启动后重试',
        );
      case DioExceptionType.sendTimeout:
        return const ApiException(
          ApiException.networkErrorCode,
          '上传超时：网络较慢或文件较大，请稍后重试',
        );
      case DioExceptionType.receiveTimeout:
      case DioExceptionType.transformTimeout:
        return const ApiException(
          ApiException.networkErrorCode,
          '服务器响应超时，请稍后重试',
        );
      case DioExceptionType.connectionError:
        return ApiException(
          ApiException.networkErrorCode,
          '网络连接失败：请检查手机网络，或确认后端已启动（${ApiEndpoints.baseUrl}）',
        );
      case DioExceptionType.badCertificate:
        return const ApiException(
          ApiException.networkErrorCode,
          '服务器证书校验失败',
        );
      case DioExceptionType.cancel:
        return const ApiException(
          ApiException.networkErrorCode,
          '请求已取消',
        );
      case DioExceptionType.badResponse:
        return ApiException(
          ApiException.networkErrorCode,
          '请求失败（HTTP ${response?.statusCode ?? '未知'}）',
          statusCode: response?.statusCode,
        );
      case DioExceptionType.unknown:
        return const ApiException(
          ApiException.networkErrorCode,
          '网络异常，请稍后重试',
        );
    }
  }
}
