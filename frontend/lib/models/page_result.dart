/// 分页响应（docs/04 统一分页结构）。
class PageResult<T> {
  const PageResult({
    required this.items,
    required this.total,
    required this.page,
    required this.pageSize,
    required this.totalPages,
  });

  factory PageResult.fromJson(
    Map<String, dynamic> json, {
    required T Function(Map<String, dynamic> json) itemParser,
  }) {
    final List<dynamic> rawItems = json['items'] as List<dynamic>? ?? <dynamic>[];
    return PageResult<T>(
      items: rawItems
          .map((dynamic item) => itemParser(Map<String, dynamic>.from(item as Map)))
          .toList(),
      total: json['total'] as int? ?? 0,
      page: json['page'] as int? ?? 1,
      pageSize: json['page_size'] as int? ?? 10,
      totalPages: json['total_pages'] as int? ?? 0,
    );
  }

  final List<T> items;
  final int total;
  final int page;
  final int pageSize;
  final int totalPages;
}
