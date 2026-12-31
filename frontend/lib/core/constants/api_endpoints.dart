/// 后端接口路径（docs/04 §5~§10）。
///
/// 模拟器访问宿主机固定用 `10.0.2.2`；真机调试时只需改这两个常量。
class ApiEndpoints {
  const ApiEndpoints._();

  static const String baseUrl = 'http://10.0.2.2:8000/api/v1';
  static const String mediaBaseUrl = 'http://10.0.2.2:8000';

  // ------------------------------------------------------------------ 认证
  static const String register = '/auth/register';
  static const String login = '/auth/login';
  static const String logout = '/auth/logout';
  static const String me = '/auth/me';
  static const String changePassword = '/auth/me/password';
  static const String avatar = '/auth/me/avatar';

  // ------------------------------------------------------------------ 用户
  static String user(int userId) => '/users/$userId';
  static const String myStats = '/users/me/stats';

  // ------------------------------------------------------------------ 分类
  static const String categories = '/categories';

  // ------------------------------------------------------------------ 物品
  static const String items = '/items';

  static String item(int itemId) => '$items/$itemId';

  static String itemImages(int itemId) => '$items/$itemId/images';

  static String itemImage(int itemId, int imageId) =>
      '$items/$itemId/images/$imageId';

  static String itemMatches(int itemId) => '$items/$itemId/matches';

  static String itemClose(int itemId) => '$items/$itemId/close';

  static String itemFavorite(int itemId) => '$items/$itemId/favorite';

  static String itemReports(int itemId) => '$items/$itemId/reports';

  static String itemClaims(int itemId) => '$items/$itemId/claims';

  // ------------------------------------------------------------------ 认领
  static const String claims = '/claims';

  static String claim(int claimId) => '$claims/$claimId';

  static String claimApprove(int claimId) => '$claims/$claimId/approve';

  static String claimReject(int claimId) => '$claims/$claimId/reject';

  static String claimWithdraw(int claimId) => '$claims/$claimId/withdraw';

  static String claimComplete(int claimId) => '$claims/$claimId/complete';

  static const String myClaims = '/me/claims';
  static const String myReceivedClaims = '/me/claims/received';
  static const String myFavorites = '/me/favorites';
  static const String myItems = '/me/items';
  static const String myReports = '/me/reports';

  // ------------------------------------------------------------------ 通知
  static const String notifications = '/notifications';
  static const String notificationsUnreadCount = '/notifications/unread-count';
  static const String notificationsReadAll = '/notifications/read-all';

  static String notificationRead(int notificationId) =>
      '$notifications/$notificationId/read';

  // ------------------------------------------------------------------ 首页
  static const String homeOverview = '/home/overview';
  static const String homeMatches = '/home/matches';

  // ------------------------------------------------------------- 管理端（21 个接口）
  static const String admin = '/admin';
  static const String adminUsers = '$admin/users';

  static String adminUser(int userId) => '$adminUsers/$userId';

  static String adminUserStatus(int userId) => '${adminUser(userId)}/status';

  static String adminUserRole(int userId) => '${adminUser(userId)}/role';

  static const String adminItems = '$admin/items';

  static String adminItemApprove(int itemId) => '$adminItems/$itemId/approve';

  static String adminItemReject(int itemId) => '$adminItems/$itemId/reject';

  static String adminItemTakedown(int itemId) => '$adminItems/$itemId/takedown';

  static const String adminReports = '$admin/reports';

  static String adminReportResolve(int reportId) =>
      '$adminReports/$reportId/resolve';

  static String adminReportDismiss(int reportId) =>
      '$adminReports/$reportId/dismiss';

  static const String adminCategories = '$admin/categories';

  static String adminCategory(int categoryId) => '$adminCategories/$categoryId';

  static const String adminAnnouncements = '$admin/announcements';

  static String adminAnnouncement(int announcementId) =>
      '$adminAnnouncements/$announcementId';

  static const String adminStatistics = '$admin/statistics';
  static const String adminAuditLogs = '$admin/audit-logs';

  /// 把后端返回的相对图片路径拼成可访问的完整 URL（已是完整 URL 时原样返回）。
  static String resolveMediaUrl(String? path) {
    if (path == null || path.isEmpty) {
      return '';
    }
    if (path.startsWith('http://') || path.startsWith('https://')) {
      return path;
    }
    return path.startsWith('/') ? '$mediaBaseUrl$path' : '$mediaBaseUrl/$path';
  }
}
