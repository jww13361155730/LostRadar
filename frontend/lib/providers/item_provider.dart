import 'package:flutter/foundation.dart';

import '../core/network/api_exception.dart';
import '../models/item.dart';
import '../models/page_result.dart';
import '../services/item_service.dart';

/// 列表 / 搜索的筛选与分页状态（docs/05 §6）。
class ItemProvider extends ChangeNotifier {
  ItemProvider({ItemService? service}) : _service = service ?? ItemService();

  static const int pageSize = 10;

  final ItemService _service;
  final List<ItemSummary> _items = <ItemSummary>[];

  int _total = 0;
  int _page = 0;
  bool _hasMore = false;
  bool _isLoading = false;
  bool _isLoadingMore = false;
  String? _error;
  String? _keyword;
  String? _itemType;
  int? _categoryId;
  String? _location;
  DateTime? _startTime;
  DateTime? _endTime;
  String _sort = 'latest';

  List<ItemSummary> get items => List<ItemSummary>.unmodifiable(_items);

  int get total => _total;

  bool get hasMore => _hasMore;

  bool get isLoading => _isLoading;

  bool get isLoadingMore => _isLoadingMore;

  String? get error => _error;

  String? get keyword => _keyword;

  String? get itemType => _itemType;

  int? get categoryId => _categoryId;

  String? get location => _location;

  DateTime? get startTime => _startTime;

  DateTime? get endTime => _endTime;

  String get sort => _sort;

  /// 是否启用了"地点 / 时间范围"这类高级筛选（用于在搜索页显示筛选徽标）。
  bool get hasAdvancedFilter => _location != null || _startTime != null || _endTime != null;

  /// 首次加载/刷新：总是从第 1 页开始并替换列表。
  Future<void> loadList() async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      final PageResult<ItemSummary> result = await _service.fetchList(
        keyword: _keyword,
        itemType: _itemType,
        categoryId: _categoryId,
        location: _location,
        startTime: _startTime,
        endTime: _endTime,
        sort: _sort,
        page: 1,
        pageSize: pageSize,
      );
      _items
        ..clear()
        ..addAll(result.items);
      _page = 1;
      _total = result.total;
      _hasMore = _items.length < result.total;
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  /// 上拉加载下一页。
  Future<void> loadMore() async {
    if (_isLoading || _isLoadingMore || !_hasMore) {
      return;
    }
    _isLoadingMore = true;
    notifyListeners();
    try {
      final PageResult<ItemSummary> result = await _service.fetchList(
        keyword: _keyword,
        itemType: _itemType,
        categoryId: _categoryId,
        location: _location,
        startTime: _startTime,
        endTime: _endTime,
        sort: _sort,
        page: _page + 1,
        pageSize: pageSize,
      );
      _items.addAll(result.items);
      _page = result.page;
      _total = result.total;
      _hasMore = _items.length < result.total;
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
    } finally {
      _isLoadingMore = false;
      notifyListeners();
    }
  }

  void setItemType(String? value, {bool reload = true}) {
    if (_itemType == value) {
      return;
    }
    _itemType = value;
    if (reload) {
      loadList();
    }
  }

  void setCategoryId(int? value, {bool reload = true}) {
    if (_categoryId == value) {
      return;
    }
    _categoryId = value;
    if (reload) {
      loadList();
    }
  }

  void setKeyword(String? value, {bool reload = true}) {
    final String? keyword = (value == null || value.trim().isEmpty) ? null : value.trim();
    if (_keyword == keyword) {
      return;
    }
    _keyword = keyword;
    if (reload) {
      loadList();
    }
  }

  /// 一次性设置"地点 + 事件时间范围"（可传 null 表示清除），随后重新加载第一页。
  void setFilters({
    String? location,
    DateTime? startTime,
    DateTime? endTime,
    bool reload = true,
  }) {
    final String? normalized =
        (location == null || location.trim().isEmpty) ? null : location.trim();
    if (_location == normalized && _startTime == startTime && _endTime == endTime) {
      return;
    }
    _location = normalized;
    _startTime = startTime;
    _endTime = endTime;
    if (reload) {
      loadList();
    }
  }

  void setSort(String value, {bool reload = true}) {
    if (_sort == value) {
      return;
    }
    _sort = value;
    if (reload) {
      loadList();
    }
  }

  /// 收藏连点节流（300ms）：请求很快返回时，连续点击会让收藏状态来回翻转，这里直接忽略重复点击。
  DateTime? _lastFavoriteToggleAt;

  /// 收藏/取消收藏（详情页也复用本方法处理列表里的同一条数据）。
  Future<bool> toggleFavorite(int itemId) async {
    final DateTime now = DateTime.now();
    final DateTime? last = _lastFavoriteToggleAt;
    if (last != null && now.difference(last) < const Duration(milliseconds: 300)) {
      return false;
    }
    _lastFavoriteToggleAt = now;
    final int index = _items.indexWhere((ItemSummary item) => item.id == itemId);
    if (index < 0) {
      return false;
    }
    final bool target = !_items[index].isFavorited;
    try {
      if (target) {
        await _service.addFavorite(itemId);
      } else {
        await _service.removeFavorite(itemId);
      }
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
      notifyListeners();
      return false;
    }
    _items[index] = _items[index].copyWith(isFavorited: target);
    notifyListeners();
    return true;
  }
}
