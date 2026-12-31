import 'package:flutter_test/flutter_test.dart';
import 'package:lostradar/models/user.dart';

void main() {
  test('User.fromJson 解析后端 snake_case 字段', () {
    final User user = User.fromJson(<String, dynamic>{
      'id': 1,
      'username': 'alice',
      'nickname': '小A',
      'email': 'alice@stu.edu.cn',
      'avatar_url': null,
      'phone': null,
      'role': 'ADMIN',
      'status': 'ACTIVE',
      'must_change_password': true,
      'created_at': '2026-12-27T12:00:00',
    });

    expect(user.id, 1);
    expect(user.nickname, '小A');
    expect(user.avatarUrl, isNull);
    expect(user.isAdmin, isTrue);
    expect(user.isActive, isTrue);
    expect(user.mustChangePassword, isTrue);
    expect(user.toJson()['must_change_password'], isTrue);
  });

  test('缺省字段使用安全默认值', () {
    final User user = User.fromJson(<String, dynamic>{'id': 2});

    expect(user.username, '');
    expect(user.role, 'USER');
    expect(user.status, 'ACTIVE');
    expect(user.mustChangePassword, isFalse);
    expect(user.isAdmin, isFalse);
  });
}
