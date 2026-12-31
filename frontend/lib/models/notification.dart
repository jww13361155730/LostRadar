/// 站内通知（docs/04 §7）。
///
/// 命名避开 Flutter 自带的 `Notification`。
class AppNotification {
  const AppNotification({
    required this.id,
    required this.type,
    required this.title,
    required this.content,
    this.relatedItemId,
    this.relatedClaimId,
    this.isRead = false,
    this.readAt,
    required this.createdAt,
  });

  factory AppNotification.fromJson(Map<String, dynamic> json) {
    return AppNotification(
      id: json['id'] as int,
      type: json['type'] as String? ?? 'SYSTEM',
      title: json['title'] as String? ?? '',
      content: json['content'] as String? ?? '',
      relatedItemId: json['related_item_id'] as int?,
      relatedClaimId: json['related_claim_id'] as int?,
      isRead: json['is_read'] as bool? ?? false,
      readAt: DateTime.tryParse(json['read_at'] as String? ?? ''),
      createdAt: DateTime.tryParse(json['created_at'] as String? ?? '') ?? DateTime.now(),
    );
  }

  final int id;
  final String type;
  final String title;
  final String content;
  final int? relatedItemId;
  final int? relatedClaimId;
  final bool isRead;
  final DateTime? readAt;
  final DateTime createdAt;
}
