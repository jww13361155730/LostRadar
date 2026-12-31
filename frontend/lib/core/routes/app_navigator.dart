import 'package:material_ui/material_ui.dart';

import 'app_routes.dart';

/// 全局导航入口（供网络层 401 等"非页面上下文"跳转使用）。
class AppNavigator {
  const AppNavigator._();

  static final GlobalKey<NavigatorState> key = GlobalKey<NavigatorState>();

  /// 清空路由栈并回到登录页（登录失效时调用）。
  static void toLogin() {
    key.currentState?.pushNamedAndRemoveUntil(AppRoutes.login, (Route<dynamic> route) => false);
  }
}
