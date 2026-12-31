/// 路由名称与参数约定（docs/05 §3.2）。
///
/// 第一版不引入 `go_router`，统一用 `Navigator` + `onGenerateRoute`；
/// 各页面在后续小步实现时按本文件的名字注册。
class AppRoutes {
  const AppRoutes._();

  static const String splash = '/';
  static const String login = '/login';
  static const String register = '/register';
  static const String changePassword = '/auth/change-password';
  static const String main = '/main';

  static const String itemList = '/items/list';
  static const String itemSearch = '/items/search';
  static const String itemDetail = '/items/detail';
  static const String itemPublish = '/items/publish';
  static const String itemEdit = '/items/edit';
  static const String claimCreate = '/claims/create';

  static const String myItems = '/me/items';
  static const String myClaims = '/me/claims';
  static const String receivedClaims = '/me/claims/received';
  static const String myFavorites = '/me/favorites';
  static const String profileEdit = '/me/profile-edit';

  static const String notifications = '/notifications';
  static const String announcementDetail = '/announcements/detail';
  static const String admin = '/admin';
}
