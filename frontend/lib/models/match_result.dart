import 'item.dart';

/// 一条匹配候选：对方信息摘要 + 分数 + 可读原因。
class MatchCandidate {
  const MatchCandidate({
    required this.item,
    required this.score,
    this.reasons = const <String>[],
  });

  factory MatchCandidate.fromJson(Map<String, dynamic> json) {
    final List<dynamic> rawReasons = json['reasons'] as List<dynamic>? ?? <dynamic>[];
    return MatchCandidate(
      item: ItemSummary.fromJson(Map<String, dynamic>.from(json['item'] as Map)),
      score: json['score'] as int? ?? 0,
      reasons: rawReasons.map((dynamic reason) => reason.toString()).toList(),
    );
  }

  final ItemSummary item;
  final int score;
  final List<String> reasons;
}

/// `GET /items/{id}/matches` 的响应（只读推荐，最多 10 条）。
class ItemMatchesResult {
  const ItemMatchesResult({
    required this.itemId,
    required this.thresholdMet,
    required this.disclaimer,
    this.candidates = const <MatchCandidate>[],
  });

  factory ItemMatchesResult.fromJson(Map<String, dynamic> json) {
    final List<dynamic> rawCandidates = json['candidates'] as List<dynamic>? ?? <dynamic>[];
    return ItemMatchesResult(
      itemId: json['item_id'] as int? ?? 0,
      thresholdMet: json['threshold_met'] as bool? ?? false,
      disclaimer: json['disclaimer'] as String? ?? '',
      candidates: rawCandidates
          .map(
            (dynamic candidate) =>
                MatchCandidate.fromJson(Map<String, dynamic>.from(candidate as Map)),
          )
          .toList(),
    );
  }

  final int itemId;
  final bool thresholdMet;
  final String disclaimer;
  final List<MatchCandidate> candidates;
}
