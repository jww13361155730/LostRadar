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

  String get sort => _sort;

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

  void setSort(String value, {bool reload = true}) {
    if (_sort == value) {
      return;
    }
    _sort = value;
    if (reload) {
      loadList();
    }
  }

  /// 收藏/取消收藏（详情页也复用本方法处理列表里的同一条数据）。
  Future<bool> toggleFavorite(int itemId) async {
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
