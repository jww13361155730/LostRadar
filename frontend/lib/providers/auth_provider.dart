import 'dart:convert';

import 'package:flutter/foundation.dart';

import '../core/network/api_client.dart';
import '../core/network/api_exception.dart';
import '../core/routes/app_navigator.dart';
import '../core/storage/local_storage.dart';
import '../models/user.dart';
import '../services/auth_service.dart';

/// 登录态与用户信息（docs/05 §6、§8）。
///
/// - [init] 在 Splash 中调用：初始化本地存储 → 有 token 则校验 `/auth/me`；
/// - 登录/注册/改密成功后统一写 [LocalStorage]；
/// - 网络层 401 通过 [ApiClient.onUnauthorized] 回调本类，清空登录态并回到登录页。
class AuthProvider extends ChangeNotifier {
  AuthProvider({AuthService? service, ApiClient? client})
      : _service = service ?? AuthService(),
        _client = client ?? ApiClient.instance {
    _client.onUnauthorized = _handleUnauthorized;
  }

  final AuthService _service;
  final ApiClient _client;

  User? _currentUser;
  bool _isLoading = false;
  bool _initialized = false;
  String? _error;

  User? get currentUser => _currentUser;

  bool get isLoggedIn => _currentUser != null;

  bool get isLoading => _isLoading;

  bool get initialized => _initialized;

  bool get isAdmin => _currentUser?.isAdmin ?? false;

  bool get mustChangePassword => _currentUser?.mustChangePassword ?? false;

  String? get error => _error;

  /// 启动恢复登录态：无 token 直接完成；有 token 则请求 `/auth/me` 校验。
  Future<void> init() async {
    await LocalStorage.init();
    if (!LocalStorage.hasToken) {
      _initialized = true;
      notifyListeners();
      return;
    }

    _isLoading = true;
    notifyListeners();
    try {
      _currentUser = await _service.me();
      _error = null;
    } on ApiException catch (exception) {
      _currentUser = null;
      _error = exception.friendlyMessage;
      if (exception.isUnauthorized) {
        await LocalStorage.clearAuth();
      }
    } finally {
      _isLoading = false;
      _initialized = true;
      notifyListeners();
    }
  }

  Future<bool> login({required String account, required String password}) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      final LoginResult result = await _service.login(account: account, password: password);
      await LocalStorage.saveToken(result.accessToken);
      await LocalStorage.saveUserJson(jsonEncode(result.user.toJson()));
      _currentUser = result.user;
      return true;
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
      return false;
    } catch (_) {
      _error = '登录失败，请稍后重试';
      return false;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  /// 注册成功后自动用同一账号密码登录（后端注册接口不直接发 token）。
  Future<bool> register({
    required String username,
    required String email,
    required String password,
    String? nickname,
  }) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      await _service.register(
        username: username,
        email: email,
        password: password,
        nickname: nickname,
      );
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
      return false;
    } catch (_) {
      _error = '注册失败，请稍后重试';
      return false;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
    return login(account: username, password: password);
  }

  Future<void> logout() async {
    try {
      await _service.logout();
    } on ApiException {
      // JWT 无状态：服务端调用失败也要保证本地退出
    }
    await LocalStorage.clearAuth();
    _currentUser = null;
    _error = null;
    notifyListeners();
  }

  /// 修改密码：成功返回 true，并用后端签发的新 token 替换本地旧 token。
  Future<bool> changePassword({
    required String oldPassword,
    required String newPassword,
  }) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      final String token = await _service.changePassword(
        oldPassword: oldPassword,
        newPassword: newPassword,
      );
      if (token.isNotEmpty) {
        await LocalStorage.saveToken(token);
      }
      _currentUser = await _service.me();
      return true;
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
      return false;
    } catch (_) {
      _error = '修改密码失败，请稍后重试';
      return false;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<bool> updateProfile({
    String? nickname,
    String? email,
    String? phone,
  }) async {
    _error = null;
    try {
      final User updated = await _service.updateProfile(
        nickname: nickname,
        email: email,
        phone: phone,
      );
      _currentUser = updated;
      await LocalStorage.saveUserJson(jsonEncode(updated.toJson()));
      notifyListeners();
      return true;
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
      notifyListeners();
      return false;
    }
  }

  Future<bool> uploadAvatar(String filePath) async {
    _error = null;
    try {
      final String avatarUrl = await _service.uploadAvatar(filePath);
      final User? user = _currentUser;
      if (user == null) {
        return false;
      }
      _currentUser = User(
        id: user.id,
        username: user.username,
        nickname: user.nickname,
        email: user.email,
        avatarUrl: avatarUrl,
        phone: user.phone,
        role: user.role,
        status: user.status,
        mustChangePassword: user.mustChangePassword,
        createdAt: user.createdAt,
      );
      await LocalStorage.saveUserJson(jsonEncode(_currentUser!.toJson()));
      notifyListeners();
      return true;
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
      notifyListeners();
      return false;
    }
  }

  void _handleUnauthorized() {
    _currentUser = null;
    _error = '登录已失效，请重新登录';
    notifyListeners();
    AppNavigator.toLogin();
  }
}
