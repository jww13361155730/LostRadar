import 'package:shared_preferences/shared_preferences.dart';

/// 登录态本地存储（docs/05 §8）。
///
/// 只存 `access_token` 与可选的 `user_json`，**不存密码**。
/// 使用前必须在启动流程调用一次 [init]（`AuthProvider.init()` 会调用）。
class LocalStorage {
  const LocalStorage._();

  static const String _tokenKey = 'access_token';
  static const String _userJsonKey = 'user_json';

  static SharedPreferences? _prefs;

  static Future<void> init() async {
    _prefs = await SharedPreferences.getInstance();
  }

  static SharedPreferences get _instance {
    final SharedPreferences? prefs = _prefs;
    if (prefs == null) {
      throw StateError('LocalStorage 未初始化：请先在启动流程调用 LocalStorage.init()');
    }
    return prefs;
  }

  static String? get token => _prefs?.getString(_tokenKey);

  static bool get hasToken => (token ?? '').isNotEmpty;

  static Future<void> saveToken(String value) async {
    await _instance.setString(_tokenKey, value);
  }

  static String? get userJson => _prefs?.getString(_userJsonKey);

  static Future<void> saveUserJson(String value) async {
    await _instance.setString(_userJsonKey, value);
  }

  static Future<void> clearAuth() async {
    final SharedPreferences prefs = _instance;
    await prefs.remove(_tokenKey);
    await prefs.remove(_userJsonKey);
  }
}
