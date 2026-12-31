import 'package:flutter/foundation.dart';

import '../core/network/api_exception.dart';
import '../models/item.dart';
import '../models/page_result.dart';
import '../services/item_service.dart';

/// 我的发布（docs/05 §4 #17）：按状态筛选 + 分页。
class MyItemsProvider extends ChangeNotifier {
  MyItemsProvider({ItemService? service}) : _service = service ?? ItemService();

  static const int pageSize = 10;

  final ItemService _service;
  final List<ItemSummary> _items = <ItemSummary>[];

  int _total = 0;
  int _page = 0;
  bool _hasMore = false;
  bool _isLoading = false;
  bool _isLoadingMore = false;
  String? _status;
  String? _error;

  List<ItemSummary> get items => List<ItemSummary>.unmodifiable(_items);

  int get total => _total;

  bool get hasMore => _hasMore;

  bool get isLoading => _isLoading;

  bool get isLoadingMore => _isLoadingMore;

  String? get status => _status;

  String? get error => _error;

  Future<void> loadList() async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      final PageResult<ItemSummary> result = await _service.fetchMyItems(
        status: _status,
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

  Future<void> loadMore() async {
    if (_isLoading || _isLoadingMore || !_hasMore) {
      return;
    }
    _isLoadingMore = true;
    notifyListeners();
    try {
      final PageResult<ItemSummary> result = await _service.fetchMyItems(
        status: _status,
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

  void setStatus(String? value) {
    if (_status == value) {
      return;
    }
    _status = value;
    loadList();
  }
}
