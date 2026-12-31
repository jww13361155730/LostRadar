/// 认领申请（docs/04 §6）。
class ClaimItemBrief {
  const ClaimItemBrief({
    required this.id,
    required this.title,
    required this.itemType,
    required this.status,
  });

  factory ClaimItemBrief.fromJson(Map<String, dynamic> json) {
    return ClaimItemBrief(
      id: json['id'] as int? ?? 0,
      title: json['title'] as String? ?? '',
      itemType: json['item_type'] as String? ?? 'LOST',
      status: json['status'] as String? ?? 'PENDING',
    );
  }

  final int id;
  final String title;
  final String itemType;
  final String status;
}

class ClaimApplicantBrief {
  const ClaimApplicantBrief({
    required this.id,
    required this.nickname,
    this.avatarUrl,
  });

  factory ClaimApplicantBrief.fromJson(Map<String, dynamic> json) {
    return ClaimApplicantBrief(
      id: json['id'] as int? ?? 0,
      nickname: json['nickname'] as String? ?? '',
      avatarUrl: json['avatar_url'] as String?,
    );
  }

  final int id;
  final String nickname;
  final String? avatarUrl;
}

/// 单条认领申请；`verificationInfo` 只对申请人本人与发布者返回。
class Claim {
  const Claim({
    required this.id,
    required this.itemId,
    required this.status,
    required this.item,
    required this.applicant,
    required this.message,
    this.verificationInfo,
    this.rejectReason,
    required this.createdAt,
    this.handledAt,
    this.terminalAt,
  });

  factory Claim.fromJson(Map<String, dynamic> json) {
    return Claim(
      id: json['id'] as int,
      itemId: json['item_id'] as int? ?? 0,
      status: json['status'] as String? ?? 'PENDING',
      item: ClaimItemBrief.fromJson(Map<String, dynamic>.from(json['item'] as Map? ?? <String, dynamic>{})),
      applicant: ClaimApplicantBrief.fromJson(
        Map<String, dynamic>.from(json['applicant'] as Map? ?? <String, dynamic>{}),
      ),
      message: json['message'] as String? ?? '',
      verificationInfo: json['verification_info'] as String?,
      rejectReason: json['reject_reason'] as String?,
      createdAt: DateTime.tryParse(json['created_at'] as String? ?? '') ?? DateTime.now(),
      handledAt: DateTime.tryParse(json['handled_at'] as String? ?? ''),
      terminalAt: DateTime.tryParse(json['terminal_at'] as String? ?? ''),
    );
  }

  final int id;
  final int itemId;
  final String status;
  final ClaimItemBrief item;
  final ClaimApplicantBrief applicant;
  final String message;
  final String? verificationInfo;
  final String? rejectReason;
  final DateTime createdAt;
  final DateTime? handledAt;
  final DateTime? terminalAt;
}
