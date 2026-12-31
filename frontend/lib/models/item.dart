import 'category.dart';

/// 发布者公开信息（不含邮箱/手机号）。
class PublisherBrief {
  const PublisherBrief({
    required this.id,
    required this.nickname,
    this.avatarUrl,
  });

  factory PublisherBrief.fromJson(Map<String, dynamic> json) {
    return PublisherBrief(
      id: json['id'] as int? ?? 0,
      nickname: json['nickname'] as String? ?? '',
      avatarUrl: json['avatar_url'] as String?,
    );
  }

  final int id;
  final String nickname;
  final String? avatarUrl;
}

/// 单张物品图片。
class ItemImage {
  const ItemImage({
    required this.id,
    required this.filePath,
    this.originalName,
    this.fileSize = 0,
    this.sortOrder = 0,
  });

  factory ItemImage.fromJson(Map<String, dynamic> json) {
    return ItemImage(
      id: json['id'] as int? ?? 0,
      filePath: json['file_path'] as String? ?? '',
      originalName: json['original_name'] as String?,
      fileSize: json['file_size'] as int? ?? 0,
      sortOrder: json['sort_order'] as int? ?? 0,
    );
  }

  final int id;
  final String filePath;
  final String? originalName;
  final int fileSize;
  final int sortOrder;
}

/// 详情页"可能匹配"派生徽标（不是物品状态）。
class MatchHint {
  const MatchHint({
    required this.hasMatch,
    this.candidateCount = 0,
    this.topScore,
  });

  factory MatchHint.fromJson(Map<String, dynamic> json) {
    return MatchHint(
      hasMatch: json['has_match'] as bool? ?? false,
      candidateCount: json['candidate_count'] as int? ?? 0,
      topScore: json['top_score'] as int?,
    );
  }

  final bool hasMatch;
  final int candidateCount;
  final int? topScore;
}

/// 列表里的单条信息（不含描述与联系方式）。
class ItemSummary {
  const ItemSummary({
    required this.id,
    required this.itemType,
    required this.title,
    required this.category,
    required this.location,
    required this.eventTime,
    required this.status,
    this.coverImage,
    this.imageCount = 0,
    required this.publisher,
    this.viewCount = 0,
    this.isFavorited = false,
    required this.createdAt,
  });

  factory ItemSummary.fromJson(Map<String, dynamic> json) {
    return ItemSummary(
      id: json['id'] as int,
      itemType: json['item_type'] as String? ?? 'LOST',
      title: json['title'] as String? ?? '',
      category: Category.fromJson(Map<String, dynamic>.from(json['category'] as Map)),
      location: json['location'] as String? ?? '',
      eventTime: DateTime.tryParse(json['event_time'] as String? ?? '') ?? DateTime.now(),
      status: json['status'] as String? ?? 'PENDING',
      coverImage: json['cover_image'] as String?,
      imageCount: json['image_count'] as int? ?? 0,
      publisher: PublisherBrief.fromJson(
        Map<String, dynamic>.from(json['publisher'] as Map),
      ),
      viewCount: json['view_count'] as int? ?? 0,
      isFavorited: json['is_favorited'] as bool? ?? false,
      createdAt: DateTime.tryParse(json['created_at'] as String? ?? '') ?? DateTime.now(),
    );
  }

  final int id;
  final String itemType;
  final String title;
  final Category category;
  final String location;
  final DateTime eventTime;
  final String status;
  final String? coverImage;
  final int imageCount;
  final PublisherBrief publisher;
  final int viewCount;
  final bool isFavorited;
  final DateTime createdAt;

  ItemSummary copyWith({bool? isFavorited}) {
    return ItemSummary(
      id: id,
      itemType: itemType,
      title: title,
      category: category,
      location: location,
      eventTime: eventTime,
      status: status,
      coverImage: coverImage,
      imageCount: imageCount,
      publisher: publisher,
      viewCount: viewCount,
      isFavorited: isFavorited ?? this.isFavorited,
      createdAt: createdAt,
    );
  }
}

/// 详情：列表字段 + 描述、联系方式、图片与派生字段。
class ItemDetail extends ItemSummary {
  const ItemDetail({
    required super.id,
    required super.itemType,
    required super.title,
    required super.category,
    required super.location,
    required super.eventTime,
    required super.status,
    super.coverImage,
    super.imageCount,
    required super.publisher,
    super.viewCount,
    super.isFavorited,
    required super.createdAt,
    required this.description,
    required this.contact,
    this.rejectReason,
    this.returnedAt,
    required this.updatedAt,
    this.images = const <ItemImage>[],
    this.myClaimStatus,
    this.matchHint,
  });

  factory ItemDetail.fromJson(Map<String, dynamic> json) {
    final ItemSummary summary = ItemSummary.fromJson(json);
    final List<dynamic> rawImages = json['images'] as List<dynamic>? ?? <dynamic>[];
    final Object? rawHint = json['match_hint'];
    return ItemDetail(
      id: summary.id,
      itemType: summary.itemType,
      title: summary.title,
      category: summary.category,
      location: summary.location,
      eventTime: summary.eventTime,
      status: summary.status,
      coverImage: summary.coverImage,
      imageCount: summary.imageCount,
      publisher: summary.publisher,
      viewCount: summary.viewCount,
      isFavorited: summary.isFavorited,
      createdAt: summary.createdAt,
      description: json['description'] as String? ?? '',
      contact: json['contact'] as String? ?? '',
      rejectReason: json['reject_reason'] as String?,
      returnedAt: DateTime.tryParse(json['returned_at'] as String? ?? ''),
      updatedAt: DateTime.tryParse(json['updated_at'] as String? ?? '') ?? summary.createdAt,
      images: rawImages
          .map((dynamic image) => ItemImage.fromJson(Map<String, dynamic>.from(image as Map)))
          .toList(),
      myClaimStatus: json['my_claim_status'] as String?,
      matchHint: rawHint is Map ? MatchHint.fromJson(Map<String, dynamic>.from(rawHint)) : null,
    );
  }

  final String description;
  final String contact;
  final String? rejectReason;
  final DateTime? returnedAt;
  final DateTime updatedAt;
  final List<ItemImage> images;
  final String? myClaimStatus;
  final MatchHint? matchHint;

  @override
  ItemDetail copyWith({bool? isFavorited}) {
    return ItemDetail(
      id: id,
      itemType: itemType,
      title: title,
      category: category,
      location: location,
      eventTime: eventTime,
      status: status,
      coverImage: coverImage,
      imageCount: imageCount,
      publisher: publisher,
      viewCount: viewCount,
      isFavorited: isFavorited ?? this.isFavorited,
      createdAt: createdAt,
      description: description,
      contact: contact,
      rejectReason: rejectReason,
      returnedAt: returnedAt,
      updatedAt: updatedAt,
      images: images,
      myClaimStatus: myClaimStatus,
      matchHint: matchHint,
    );
  }
}
