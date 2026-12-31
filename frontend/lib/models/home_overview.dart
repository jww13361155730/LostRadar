import 'category.dart';
import 'item.dart';

/// 首页统计三卡片。
class HomeStats {
  const HomeStats({
    this.lostCount = 0,
    this.foundCount = 0,
    this.returnedCount = 0,
  });

  factory HomeStats.fromJson(Map<String, dynamic> json) {
    return HomeStats(
      lostCount: json['lost_count'] as int? ?? 0,
      foundCount: json['found_count'] as int? ?? 0,
      returnedCount: json['returned_count'] as int? ?? 0,
    );
  }

  final int lostCount;
  final int foundCount;
  final int returnedCount;
}

/// 首页"最新发布"的轻量条目（只有 5 个字段）。
class LatestItem {
  const LatestItem({
    required this.id,
    required this.itemType,
    required this.title,
    required this.location,
    this.coverImage,
  });

  factory LatestItem.fromJson(Map<String, dynamic> json) {
    return LatestItem(
      id: json['id'] as int? ?? 0,
      itemType: json['item_type'] as String? ?? 'LOST',
      title: json['title'] as String? ?? '',
      location: json['location'] as String? ?? '',
      coverImage: json['cover_image'] as String?,
    );
  }

  final int id;
  final String itemType;
  final String title;
  final String location;
  final String? coverImage;
}

/// 公告（阶段6 才有数据，现在返回空列表）。
class Announcement {
  const Announcement({
    required this.id,
    required this.title,
    this.isPinned = false,
    this.publishedAt,
  });

  factory Announcement.fromJson(Map<String, dynamic> json) {
    return Announcement(
      id: json['id'] as int? ?? 0,
      title: json['title'] as String? ?? '',
      isPinned: json['is_pinned'] as bool? ?? false,
      publishedAt: DateTime.tryParse(json['published_at'] as String? ?? ''),
    );
  }

  final int id;
  final String title;
  final bool isPinned;
  final DateTime? publishedAt;
}

/// `GET /home/overview` 聚合数据。
class HomeOverview {
  const HomeOverview({
    required this.stats,
    this.categories = const <Category>[],
    this.latestItems = const <LatestItem>[],
    this.announcements = const <Announcement>[],
  });

  factory HomeOverview.fromJson(Map<String, dynamic> json) {
    final List<dynamic> rawCategories = json['categories'] as List<dynamic>? ?? <dynamic>[];
    final List<dynamic> rawLatest = json['latest_items'] as List<dynamic>? ?? <dynamic>[];
    final List<dynamic> rawAnnouncements = json['announcements'] as List<dynamic>? ?? <dynamic>[];
    return HomeOverview(
      stats: HomeStats.fromJson(Map<String, dynamic>.from(json['stats'] as Map? ?? <String, dynamic>{})),
      categories: rawCategories
          .map((dynamic category) => Category.fromJson(Map<String, dynamic>.from(category as Map)))
          .toList(),
      latestItems: rawLatest
          .map((dynamic item) => LatestItem.fromJson(Map<String, dynamic>.from(item as Map)))
          .toList(),
      announcements: rawAnnouncements
          .map(
            (dynamic announcement) =>
                Announcement.fromJson(Map<String, dynamic>.from(announcement as Map)),
          )
          .toList(),
    );
  }

  final HomeStats stats;
  final List<Category> categories;
  final List<LatestItem> latestItems;
  final List<Announcement> announcements;
}

/// 首页"可能匹配"条目：以我发布的信息为来源。
class HomeMatch {
  const HomeMatch({
    required this.sourceItemId,
    required this.sourceItemTitle,
    required this.sourceItemType,
    required this.candidate,
    required this.score,
    this.reasons = const <String>[],
  });

  factory HomeMatch.fromJson(Map<String, dynamic> json) {
    final Map<String, dynamic> source =
        Map<String, dynamic>.from(json['source_item'] as Map? ?? <String, dynamic>{});
    final List<dynamic> rawReasons = json['reasons'] as List<dynamic>? ?? <dynamic>[];
    return HomeMatch(
      sourceItemId: source['id'] as int? ?? 0,
      sourceItemTitle: source['title'] as String? ?? '',
      sourceItemType: source['item_type'] as String? ?? 'LOST',
      candidate: ItemSummary.fromJson(Map<String, dynamic>.from(json['candidate'] as Map)),
      score: json['score'] as int? ?? 0,
      reasons: rawReasons.map((dynamic reason) => reason.toString()).toList(),
    );
  }

  final int sourceItemId;
  final String sourceItemTitle;
  final String sourceItemType;
  final ItemSummary candidate;
  final int score;
  final List<String> reasons;
}

/// `GET /home/matches` 响应。
class HomeMatchesResult {
  const HomeMatchesResult({
    required this.disclaimer,
    this.matches = const <HomeMatch>[],
  });

  factory HomeMatchesResult.fromJson(Map<String, dynamic> json) {
    final List<dynamic> rawMatches = json['matches'] as List<dynamic>? ?? <dynamic>[];
    return HomeMatchesResult(
      disclaimer: json['disclaimer'] as String? ?? '',
      matches: rawMatches
          .map((dynamic match) => HomeMatch.fromJson(Map<String, dynamic>.from(match as Map)))
          .toList(),
    );
  }

  final String disclaimer;
  final List<HomeMatch> matches;
}
