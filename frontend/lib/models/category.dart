/// 分类（docs/04 §4）。
class Category {
  const Category({
    required this.id,
    required this.name,
    this.icon,
    this.itemCount = 0,
  });

  factory Category.fromJson(Map<String, dynamic> json) {
    return Category(
      id: json['id'] as int,
      name: json['name'] as String? ?? '',
      icon: json['icon'] as String?,
      itemCount: json['item_count'] as int? ?? 0,
    );
  }

  final int id;
  final String name;
  final String? icon;
  final int itemCount;
}
