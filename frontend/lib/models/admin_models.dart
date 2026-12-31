Map<String, dynamic> _mapValue(Object? value) {
  if (value is Map<String, dynamic>) {
    return value;
  }
  if (value is Map) {
    return Map<String, dynamic>.from(value);
  }
  return <String, dynamic>{};
}

List<Map<String, dynamic>> _mapListValue(Object? value) {
  if (value is! List) {
    return <Map<String, dynamic>>[];
  }
  final List<Map<String, dynamic>> result = <Map<String, dynamic>>[];
  for (final dynamic item in value) {
    if (item is Map) {
      result.add(Map<String, dynamic>.from(item));
    }
  }
  return result;
}

int _intValue(Object? value) {
  if (value is int) {
    return value;
  }
  if (value is num) {
    return value.toInt();
  }
  return int.tryParse(value?.toString() ?? '') ?? 0;
}

double _doubleValue(Object? value) {
  if (value is num) {
    return value.toDouble();
  }
  return double.tryParse(value?.toString() ?? '') ?? 0;
}

String _stringValue(Object? value, [String fallback = '']) {
  if (value is String) {
    return value;
  }
  return value?.toString() ?? fallback;
}

String? _nullableStringValue(Object? value) {
  if (value == null) {
    return null;
  }
  return value is String ? value : value.toString();
}

bool _boolValue(Object? value, [bool fallback = false]) {
  if (value is bool) {
    return value;
  }
  if (value is num) {
    return value != 0;
  }
  if (value is String) {
    switch (value.toLowerCase()) {
      case 'true':
      case '1':
        return true;
      case 'false':
      case '0':
        return false;
    }
  }
  return fallback;
}

DateTime? _nullableDateTimeValue(Object? value) {
  if (value is DateTime) {
    return value;
  }
  if (value is String) {
    return DateTime.tryParse(value);
  }
  return null;
}

DateTime _dateTimeValue(Object? value) {
  return _nullableDateTimeValue(value) ??
      DateTime.fromMillisecondsSinceEpoch(0);
}

/// 管理端用户列表及详情；列表响应不含计数时默认为 0。
class AdminUser {
  const AdminUser({
    required this.id,
    required this.username,
    required this.email,
    required this.nickname,
    this.avatarUrl,
    this.phone,
    required this.role,
    required this.status,
    this.mustChangePassword = false,
    required this.createdAt,
    this.lastLoginAt,
    this.itemCount = 0,
    this.claimCount = 0,
  });

  factory AdminUser.fromJson(Map<String, dynamic> json) {
    return AdminUser(
      id: _intValue(json['id']),
      username: _stringValue(json['username']),
      email: _stringValue(json['email']),
      nickname: _stringValue(json['nickname']),
      avatarUrl: _nullableStringValue(json['avatar_url']),
      phone: _nullableStringValue(json['phone']),
      role: _stringValue(json['role'], 'USER'),
      status: _stringValue(json['status'], 'ACTIVE'),
      mustChangePassword: _boolValue(json['must_change_password']),
      createdAt: _dateTimeValue(json['created_at']),
      lastLoginAt: _nullableDateTimeValue(json['last_login_at']),
      itemCount: _intValue(json['item_count']),
      claimCount: _intValue(json['claim_count']),
    );
  }

  final int id;
  final String username;
  final String email;
  final String nickname;
  final String? avatarUrl;
  final String? phone;
  final String role;
  final String status;
  final bool mustChangePassword;
  final DateTime createdAt;
  final DateTime? lastLoginAt;
  final int itemCount;
  final int claimCount;
}

/// 管理端分类（含停用状态及全部信息数量）。
class AdminCategory {
  const AdminCategory({
    required this.id,
    required this.name,
    this.icon,
    this.description,
    this.sortOrder = 0,
    this.isActive = true,
    this.itemCount = 0,
  });

  factory AdminCategory.fromJson(Map<String, dynamic> json) {
    return AdminCategory(
      id: _intValue(json['id']),
      name: _stringValue(json['name']),
      icon: _nullableStringValue(json['icon']),
      description: _nullableStringValue(json['description']),
      sortOrder: _intValue(json['sort_order']),
      isActive: _boolValue(json['is_active'], true),
      itemCount: _intValue(json['item_count']),
    );
  }

  final int id;
  final String name;
  final String? icon;
  final String? description;
  final int sortOrder;
  final bool isActive;
  final int itemCount;
}

/// 举报中的被举报信息摘要。
class AdminReportItem {
  const AdminReportItem({
    required this.id,
    required this.title,
    required this.itemType,
    required this.status,
  });

  factory AdminReportItem.fromJson(Map<String, dynamic> json) {
    return AdminReportItem(
      id: _intValue(json['id']),
      title: _stringValue(json['title']),
      itemType: _stringValue(json['item_type'], 'LOST'),
      status: _stringValue(json['status'], 'PENDING'),
    );
  }

  final int id;
  final String title;
  final String itemType;
  final String status;
}

/// 举报人摘要。
class AdminReporter {
  const AdminReporter({
    required this.id,
    required this.username,
    required this.nickname,
  });

  factory AdminReporter.fromJson(Map<String, dynamic> json) {
    return AdminReporter(
      id: _intValue(json['id']),
      username: _stringValue(json['username']),
      nickname: _stringValue(json['nickname']),
    );
  }

  final int id;
  final String username;
  final String nickname;
}

/// 管理端举报记录。
class AdminReport {
  const AdminReport({
    required this.id,
    required this.item,
    required this.reporter,
    required this.reason,
    this.description,
    required this.status,
    this.handledBy,
    this.handleNote,
    this.handledAt,
    required this.createdAt,
  });

  factory AdminReport.fromJson(Map<String, dynamic> json) {
    return AdminReport(
      id: _intValue(json['id']),
      item: AdminReportItem.fromJson(_mapValue(json['item'])),
      reporter: AdminReporter.fromJson(_mapValue(json['reporter'])),
      reason: _stringValue(json['reason']),
      description: _nullableStringValue(json['description']),
      status: _stringValue(json['status'], 'PENDING'),
      handledBy: json['handled_by'] == null
          ? null
          : _intValue(json['handled_by']),
      handleNote: _nullableStringValue(json['handle_note']),
      handledAt: _nullableDateTimeValue(json['handled_at']),
      createdAt: _dateTimeValue(json['created_at']),
    );
  }

  final int id;
  final AdminReportItem item;
  final AdminReporter reporter;
  final String reason;
  final String? description;
  final String status;
  final int? handledBy;
  final String? handleNote;
  final DateTime? handledAt;
  final DateTime createdAt;
}

/// 管理端公告（包含草稿）。
class AdminAnnouncement {
  const AdminAnnouncement({
    required this.id,
    required this.title,
    required this.content,
    this.publisherId,
    this.isPinned = false,
    this.isPublished = false,
    this.publishedAt,
    required this.createdAt,
    required this.updatedAt,
  });

  factory AdminAnnouncement.fromJson(Map<String, dynamic> json) {
    return AdminAnnouncement(
      id: _intValue(json['id']),
      title: _stringValue(json['title']),
      content: _stringValue(json['content']),
      publisherId: json['publisher_id'] == null
          ? null
          : _intValue(json['publisher_id']),
      isPinned: _boolValue(json['is_pinned']),
      isPublished: _boolValue(json['is_published']),
      publishedAt: _nullableDateTimeValue(json['published_at']),
      createdAt: _dateTimeValue(json['created_at']),
      updatedAt:
          _nullableDateTimeValue(json['updated_at']) ??
          _dateTimeValue(json['created_at']),
    );
  }

  final int id;
  final String title;
  final String content;
  final int? publisherId;
  final bool isPinned;
  final bool isPublished;
  final DateTime? publishedAt;
  final DateTime createdAt;
  final DateTime updatedAt;
}

/// 管理端操作日志。
class AdminAuditLog {
  const AdminAuditLog({
    required this.id,
    this.operatorId,
    this.operatorUsername,
    required this.action,
    this.targetType,
    this.targetId,
    this.detail,
    required this.createdAt,
  });

  factory AdminAuditLog.fromJson(Map<String, dynamic> json) {
    return AdminAuditLog(
      id: _intValue(json['id']),
      operatorId: json['operator_id'] == null
          ? null
          : _intValue(json['operator_id']),
      operatorUsername: _nullableStringValue(json['operator_username']),
      action: _stringValue(json['action']),
      targetType: _nullableStringValue(json['target_type']),
      targetId: json['target_id'] == null ? null : _intValue(json['target_id']),
      detail: _nullableStringValue(json['detail']),
      createdAt: _dateTimeValue(json['created_at']),
    );
  }

  final int id;
  final int? operatorId;
  final String? operatorUsername;
  final String action;
  final String? targetType;
  final int? targetId;
  final String? detail;
  final DateTime createdAt;
}

class AdminUserStats {
  const AdminUserStats({
    this.total = 0,
    this.active = 0,
    this.disabled = 0,
    this.admins = 0,
  });

  factory AdminUserStats.fromJson(Map<String, dynamic> json) {
    return AdminUserStats(
      total: _intValue(json['total']),
      active: _intValue(json['active']),
      disabled: _intValue(json['disabled']),
      admins: _intValue(json['admins']),
    );
  }

  final int total;
  final int active;
  final int disabled;
  final int admins;
}

class AdminItemStats {
  const AdminItemStats({
    this.total = 0,
    this.pending = 0,
    this.published = 0,
    this.processing = 0,
    this.returned = 0,
    this.closed = 0,
    this.rejected = 0,
    this.lost = 0,
    this.found = 0,
  });

  factory AdminItemStats.fromJson(Map<String, dynamic> json) {
    return AdminItemStats(
      total: _intValue(json['total']),
      pending: _intValue(json['pending']),
      published: _intValue(json['published']),
      processing: _intValue(json['processing']),
      returned: _intValue(json['returned']),
      closed: _intValue(json['closed']),
      rejected: _intValue(json['rejected']),
      lost: _intValue(json['lost']),
      found: _intValue(json['found']),
    );
  }

  final int total;
  final int pending;
  final int published;
  final int processing;
  final int returned;
  final int closed;
  final int rejected;
  final int lost;
  final int found;
}

class AdminClaimStats {
  const AdminClaimStats({
    this.total = 0,
    this.pending = 0,
    this.approved = 0,
    this.rejected = 0,
    this.withdrawn = 0,
    this.cancelled = 0,
    this.approvalRate = 0,
  });

  factory AdminClaimStats.fromJson(Map<String, dynamic> json) {
    return AdminClaimStats(
      total: _intValue(json['total']),
      pending: _intValue(json['pending']),
      approved: _intValue(json['approved']),
      rejected: _intValue(json['rejected']),
      withdrawn: _intValue(json['withdrawn']),
      cancelled: _intValue(json['cancelled']),
      approvalRate: _doubleValue(json['approval_rate']),
    );
  }

  final int total;
  final int pending;
  final int approved;
  final int rejected;
  final int withdrawn;
  final int cancelled;
  final double approvalRate;
}

class AdminReportStats {
  const AdminReportStats({
    this.total = 0,
    this.pending = 0,
    this.resolved = 0,
    this.dismissed = 0,
  });

  factory AdminReportStats.fromJson(Map<String, dynamic> json) {
    return AdminReportStats(
      total: _intValue(json['total']),
      pending: _intValue(json['pending']),
      resolved: _intValue(json['resolved']),
      dismissed: _intValue(json['dismissed']),
    );
  }

  final int total;
  final int pending;
  final int resolved;
  final int dismissed;
}

/// 最近 7 日发布趋势中的一天。
class AdminTrendPoint {
  const AdminTrendPoint({required this.date, required this.itemsPublished});

  factory AdminTrendPoint.fromJson(Map<String, dynamic> json) {
    return AdminTrendPoint(
      date: _stringValue(json['date']),
      itemsPublished: _intValue(json['items_published']),
    );
  }

  final String date;
  final int itemsPublished;
}

/// 管理端统计汇总。
class AdminStatistics {
  const AdminStatistics({
    this.users = const AdminUserStats(),
    this.items = const AdminItemStats(),
    this.claims = const AdminClaimStats(),
    this.reports = const AdminReportStats(),
    this.trendLast7Days = const <AdminTrendPoint>[],
  });

  factory AdminStatistics.fromJson(Map<String, dynamic> json) {
    return AdminStatistics(
      users: AdminUserStats.fromJson(_mapValue(json['users'])),
      items: AdminItemStats.fromJson(_mapValue(json['items'])),
      claims: AdminClaimStats.fromJson(_mapValue(json['claims'])),
      reports: AdminReportStats.fromJson(_mapValue(json['reports'])),
      trendLast7Days: _mapListValue(json['trend_last_7_days'])
          .map(AdminTrendPoint.fromJson)
          .toList(),
    );
  }

  final AdminUserStats users;
  final AdminItemStats items;
  final AdminClaimStats claims;
  final AdminReportStats reports;
  final List<AdminTrendPoint> trendLast7Days;
}
