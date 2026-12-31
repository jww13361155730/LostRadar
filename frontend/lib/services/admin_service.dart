import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../core/network/json_parser.dart';
import '../models/admin_models.dart';
import '../models/item.dart';
import '../models/page_result.dart';

/// 管理端接口（docs/04 §11，共 21 个）。
class AdminService {
  AdminService({ApiClient? client}) : _client = client ?? ApiClient.instance;

  final ApiClient _client;

  Future<PageResult<AdminUser>> fetchUsers({
    String? keyword,
    String? role,
    String? status,
    int page = 1,
    int pageSize = 10,
  }) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.adminUsers,
      query: <String, dynamic>{
        'keyword': ?keyword,
        'role': ?role,
        'status': ?status,
        'page': page,
        'page_size': pageSize,
      },
      parser: asJsonMap,
    );
    return PageResult<AdminUser>.fromJson(data, itemParser: AdminUser.fromJson);
  }

  Future<AdminUser> fetchUserDetail(int userId) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.adminUser(userId),
      parser: asJsonMap,
    );
    return AdminUser.fromJson(data);
  }

  Future<AdminUser> setUserStatus(int userId, {required String status}) async {
    final Map<String, dynamic> data = await _client.put<Map<String, dynamic>>(
      ApiEndpoints.adminUserStatus(userId),
      data: <String, dynamic>{'status': status},
      parser: asJsonMap,
    );
    return AdminUser.fromJson(data);
  }

  Future<AdminUser> setUserRole(int userId, {required String role}) async {
    final Map<String, dynamic> data = await _client.put<Map<String, dynamic>>(
      ApiEndpoints.adminUserRole(userId),
      data: <String, dynamic>{'role': role},
      parser: asJsonMap,
    );
    return AdminUser.fromJson(data);
  }

  Future<PageResult<ItemSummary>> fetchItems({
    String? status,
    String? itemType,
    String? keyword,
    int? categoryId,
    int page = 1,
    int pageSize = 10,
  }) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.adminItems,
      query: <String, dynamic>{
        'status': ?status,
        'item_type': ?itemType,
        'keyword': ?keyword,
        'category_id': ?categoryId,
        'page': page,
        'page_size': pageSize,
      },
      parser: asJsonMap,
    );
    return PageResult<ItemSummary>.fromJson(
      data,
      itemParser: ItemSummary.fromJson,
    );
  }

  Future<ItemSummary> approveItem(int itemId) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.adminItemApprove(itemId),
      parser: asJsonMap,
    );
    return ItemSummary.fromJson(data);
  }

  Future<ItemSummary> rejectItem(int itemId, {required String reason}) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.adminItemReject(itemId),
      data: <String, dynamic>{'reason': reason},
      parser: asJsonMap,
    );
    return ItemSummary.fromJson(data);
  }

  Future<void> takedownItem(int itemId, {required String reason}) async {
    await _client.post<Object?>(
      ApiEndpoints.adminItemTakedown(itemId),
      data: <String, dynamic>{'reason': reason},
    );
  }

  Future<PageResult<AdminReport>> fetchReports({
    String? status,
    int page = 1,
    int pageSize = 10,
  }) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.adminReports,
      query: <String, dynamic>{
        'status': ?status,
        'page': page,
        'page_size': pageSize,
      },
      parser: asJsonMap,
    );
    return PageResult<AdminReport>.fromJson(
      data,
      itemParser: AdminReport.fromJson,
    );
  }

  Future<AdminReport> resolveReport(
    int reportId, {
    required String action,
    String? note,
  }) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.adminReportResolve(reportId),
      data: <String, dynamic>{'action': action, 'note': ?note},
      parser: asJsonMap,
    );
    return AdminReport.fromJson(data);
  }

  Future<AdminReport> dismissReport(int reportId, {String? note}) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.adminReportDismiss(reportId),
      data: <String, dynamic>{'note': ?note},
      parser: asJsonMap,
    );
    return AdminReport.fromJson(data);
  }

  Future<List<AdminCategory>> fetchCategories() async {
    final List<Map<String, dynamic>> data = await _client
        .get<List<Map<String, dynamic>>>(
          ApiEndpoints.adminCategories,
          parser: asJsonMapList,
        );
    return data.map(AdminCategory.fromJson).toList();
  }

  Future<AdminCategory> createCategory({
    required String name,
    String? icon,
    String? description,
    int sortOrder = 0,
  }) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.adminCategories,
      data: <String, dynamic>{
        'name': name,
        'icon': ?icon,
        'description': ?description,
        'sort_order': sortOrder,
      },
      parser: asJsonMap,
    );
    return AdminCategory.fromJson(data);
  }

  Future<AdminCategory> updateCategory(
    int categoryId, {
    String? name,
    String? icon,
    String? description,
    int? sortOrder,
    bool? isActive,
  }) async {
    final Map<String, dynamic> data = await _client.put<Map<String, dynamic>>(
      ApiEndpoints.adminCategory(categoryId),
      data: <String, dynamic>{
        'name': ?name,
        'icon': ?icon,
        'description': ?description,
        'sort_order': ?sortOrder,
        'is_active': ?isActive,
      },
      parser: asJsonMap,
    );
    return AdminCategory.fromJson(data);
  }

  Future<void> deleteCategory(int categoryId) async {
    await _client.delete<Object?>(ApiEndpoints.adminCategory(categoryId));
  }

  Future<PageResult<AdminAnnouncement>> fetchAnnouncements({
    int page = 1,
    int pageSize = 10,
  }) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.adminAnnouncements,
      query: <String, dynamic>{'page': page, 'page_size': pageSize},
      parser: asJsonMap,
    );
    return PageResult<AdminAnnouncement>.fromJson(
      data,
      itemParser: AdminAnnouncement.fromJson,
    );
  }

  Future<AdminAnnouncement> createAnnouncement({
    required String title,
    required String content,
    bool isPinned = false,
    bool isPublished = true,
  }) async {
    final Map<String, dynamic> data = await _client.post<Map<String, dynamic>>(
      ApiEndpoints.adminAnnouncements,
      data: <String, dynamic>{
        'title': title,
        'content': content,
        'is_pinned': isPinned,
        'is_published': isPublished,
      },
      parser: asJsonMap,
    );
    return AdminAnnouncement.fromJson(data);
  }

  Future<AdminAnnouncement> updateAnnouncement(
    int announcementId, {
    String? title,
    String? content,
    bool? isPinned,
    bool? isPublished,
  }) async {
    final Map<String, dynamic> data = await _client.put<Map<String, dynamic>>(
      ApiEndpoints.adminAnnouncement(announcementId),
      data: <String, dynamic>{
        'title': ?title,
        'content': ?content,
        'is_pinned': ?isPinned,
        'is_published': ?isPublished,
      },
      parser: asJsonMap,
    );
    return AdminAnnouncement.fromJson(data);
  }

  Future<void> deleteAnnouncement(int announcementId) async {
    await _client.delete<Object?>(
      ApiEndpoints.adminAnnouncement(announcementId),
    );
  }

  Future<AdminStatistics> fetchStatistics() async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.adminStatistics,
      parser: asJsonMap,
    );
    return AdminStatistics.fromJson(data);
  }

  Future<PageResult<AdminAuditLog>> fetchAuditLogs({
    String? action,
    String? targetType,
    int? operatorId,
    int page = 1,
    int pageSize = 10,
  }) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.adminAuditLogs,
      query: <String, dynamic>{
        'action': ?action,
        'target_type': ?targetType,
        'operator_id': ?operatorId,
        'page': page,
        'page_size': pageSize,
      },
      parser: asJsonMap,
    );
    return PageResult<AdminAuditLog>.fromJson(
      data,
      itemParser: AdminAuditLog.fromJson,
    );
  }
}
