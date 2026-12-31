import 'package:flutter_test/flutter_test.dart';
import 'package:lostradar/models/admin_models.dart';

void main() {
  test('AdminUser.fromJson 解析管理端字段与详情计数', () {
    final AdminUser user = AdminUser.fromJson(<String, dynamic>{
      'id': 3,
      'username': 'admin',
      'nickname': '管理员',
      'email': 'admin@example.com',
      'role': 'ADMIN',
      'status': 'ACTIVE',
      'must_change_password': false,
      'created_at': '2026-12-28T10:00:00',
      'last_login_at': '2026-12-28T11:00:00',
      'item_count': 8,
      'claim_count': 5,
    });

    expect(user.id, 3);
    expect(user.role, 'ADMIN');
    expect(user.itemCount, 8);
    expect(user.claimCount, 5);
    expect(user.lastLoginAt, isNotNull);
  });

  test('AdminStatistics.fromJson 解析统计与近七日趋势', () {
    final AdminStatistics statistics = AdminStatistics.fromJson(
      <String, dynamic>{
        'users': <String, dynamic>{
          'total': 10,
          'active': 8,
          'disabled': 2,
          'admins': 1,
        },
        'items': <String, dynamic>{'total': 20, 'pending': 3, 'published': 12},
        'claims': <String, dynamic>{
          'total': 6,
          'pending': 2,
          'approval_rate': 0.75,
        },
        'reports': <String, dynamic>{
          'total': 4,
          'pending': 1,
          'resolved': 2,
          'dismissed': 1,
        },
        'trend_last_7_days': <Map<String, dynamic>>[
          <String, dynamic>{'date': '2026-12-28', 'items_published': 5},
        ],
      },
    );

    expect(statistics.users.total, 10);
    expect(statistics.items.pending, 3);
    expect(statistics.claims.approvalRate, 0.75);
    expect(statistics.reports.pending, 1);
    expect(statistics.trendLast7Days.single.itemsPublished, 5);
  });

  test('管理模型缺省字段使用安全默认值', () {
    final AdminReport report = AdminReport.fromJson(<String, dynamic>{'id': 1});
    final AdminAnnouncement announcement = AdminAnnouncement.fromJson(
      <String, dynamic>{'id': 2},
    );

    expect(report.item.id, 0);
    expect(report.status, 'PENDING');
    expect(report.reporter.username, isEmpty);
    expect(announcement.isPublished, isFalse);
    expect(announcement.isPinned, isFalse);
    expect(announcement.content, isEmpty);
  });
}
