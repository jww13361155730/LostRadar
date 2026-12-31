import 'package:dio/dio.dart';

import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../core/network/json_parser.dart';
import '../models/user.dart';

/// 登录成功的返回：令牌 + 用户信息 + 是否必须先改密。
class LoginResult {
  const LoginResult({
    required this.accessToken,
    required this.user,
    required this.mustChangePassword,
  });

  final String accessToken;
  final User user;
  final bool mustChangePassword;
}

/// 认证接口封装（docs/04 §2）。
class AuthService {
  AuthService({ApiClient? client}) : _client = client ?? ApiClient.instance;

  final ApiClient _client;

  Future<User> register({
    required String username,
    required String email,
    required String password,
    String? nickname,
  }) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.register,
      data: <String, dynamic>{
        'username': username,
        'email': email,
        'password': password,
        if (nickname != null && nickname.trim().isNotEmpty) 'nickname': nickname.trim(),
      },
      parser: asJsonMap,
    );
    return User.fromJson(data);
  }

  Future<LoginResult> login({
    required String account,
    required String password,
  }) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.login,
      data: <String, dynamic>{'account': account, 'password': password},
      parser: asJsonMap,
    );
    return LoginResult(
      accessToken: data['access_token'] as String? ?? '',
      user: User.fromJson(asJsonMap(data['user'])),
      mustChangePassword: data['must_change_password'] as bool? ?? false,
    );
  }

  Future<void> logout() async {
    await _client.post<Object?>(ApiEndpoints.logout);
  }

  Future<User> me() async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.me,
      parser: asJsonMap,
    );
    return User.fromJson(data);
  }

  Future<User> updateProfile({
    String? nickname,
    String? email,
    String? phone,
  }) async {
    final Map<String, dynamic> data = await _client.put<Map<String, dynamic>>(
      ApiEndpoints.me,
      data: <String, dynamic>{
        'nickname': ?nickname,
        'email': ?email,
        'phone': ?phone,
      },
      parser: asJsonMap,
    );
    return User.fromJson(data);
  }

  /// 修改密码：后端会返回新令牌，调用方需用它替换本地旧 token。
  Future<String> changePassword({
    required String oldPassword,
    required String newPassword,
  }) async {
    final Map<String, dynamic> data = await _client.put<Map<String, dynamic>>(
      ApiEndpoints.changePassword,
      data: <String, dynamic>{
        'old_password': oldPassword,
        'new_password': newPassword,
      },
      parser: asJsonMap,
    );
    return data['access_token'] as String? ?? '';
  }

  /// 上传头像，返回新的 `avatar_url`（相对路径）。
  Future<String> uploadAvatar(String filePath) async {
    final Map<String, dynamic> data = await _client.upload<Map<String, dynamic>>(
      ApiEndpoints.avatar,
      files: <MultipartFile>[
        await MultipartFile.fromFile(filePath, filename: filePath.split(RegExp(r'[\\/]')).last),
      ],
      field: 'file',
      parser: asJsonMap,
    );
    return data['avatar_url'] as String? ?? '';
  }
}
