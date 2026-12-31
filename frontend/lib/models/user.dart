/// 用户模型（对应后端 `UserMe`，docs/04 §2）。
///
/// 字段全部来自后端 snake_case JSON；本文件负责统一转换。
class User {
  const User({
    required this.id,
    required this.username,
    required this.nickname,
    required this.email,
    this.avatarUrl,
    this.phone,
    required this.role,
    required this.status,
    required this.mustChangePassword,
    required this.createdAt,
  });

  factory User.fromJson(Map<String, dynamic> json) {
    return User(
      id: json['id'] as int,
      username: json['username'] as String? ?? '',
      nickname: json['nickname'] as String? ?? '',
      email: json['email'] as String? ?? '',
      avatarUrl: json['avatar_url'] as String?,
      phone: json['phone'] as String?,
      role: json['role'] as String? ?? 'USER',
      status: json['status'] as String? ?? 'ACTIVE',
      mustChangePassword: json['must_change_password'] as bool? ?? false,
      createdAt: json['created_at'] as String? ?? '',
    );
  }

  final int id;
  final String username;
  final String nickname;
  final String email;
  final String? avatarUrl;
  final String? phone;
  final String role;
  final String status;
  final bool mustChangePassword;
  final String createdAt;

  bool get isAdmin => role == 'ADMIN';

  bool get isActive => status == 'ACTIVE';

  Map<String, dynamic> toJson() {
    return <String, dynamic>{
      'id': id,
      'username': username,
      'nickname': nickname,
      'email': email,
      'avatar_url': avatarUrl,
      'phone': phone,
      'role': role,
      'status': status,
      'must_change_password': mustChangePassword,
      'created_at': createdAt,
    };
  }
}
