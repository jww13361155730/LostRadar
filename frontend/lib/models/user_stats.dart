/// `GET /users/me/stats`（docs/04 §3）。
class UserStats {
  const UserStats({
    this.publishedCount = 0,
    this.returnedCount = 0,
    this.receivedClaimCount = 0,
    this.unreadNotificationCount = 0,
  });

  factory UserStats.fromJson(Map<String, dynamic> json) {
    return UserStats(
      publishedCount: json['published_count'] as int? ?? 0,
      returnedCount: json['returned_count'] as int? ?? 0,
      receivedClaimCount: json['received_claim_count'] as int? ?? 0,
      unreadNotificationCount: json['unread_notification_count'] as int? ?? 0,
    );
  }

  final int publishedCount;
  final int returnedCount;
  final int receivedClaimCount;
  final int unreadNotificationCount;
}
