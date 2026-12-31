import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../core/network/json_parser.dart';
import '../models/notification.dart';
import '../models/page_result.dart';

/// 通知接口（docs/04 §7）。
class NotificationService {
  NotificationService({ApiClient? client}) : _client = client ?? ApiClient.instance;

  final ApiClient _client;

  Future<PageResult<AppNotification>> fetchList({
    bool unreadOnly = false,
    String? type,
    int page = 1,
    int pageSize = 10,
  }) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.notifications,
      query: <String, dynamic>{
        'unread_only': unreadOnly,
        'page': page,
        'page_size': pageSize,
        'type': ?type,
      },
      parser: asJsonMap,
    );
    return PageResult<AppNotification>.fromJson(data, itemParser: AppNotification.fromJson);
  }

  Future<int> fetchUnreadCount() async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.notificationsUnreadCount,
      parser: asJsonMap,
    );
    return data['unread_count'] as int? ?? 0;
  }

  /// 标记单条已读，返回最新通知对象。
  Future<AppNotification> markRead(int notificationId) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.notificationRead(notificationId),
      parser: asJsonMap,
    );
    return AppNotification.fromJson(data);
  }

  Future<int> markAllRead() async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.notificationsReadAll,
      parser: asJsonMap,
    );
    return data['updated'] as int? ?? 0;
  }
}
