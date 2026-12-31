import 'package:flutter/foundation.dart';

import '../core/network/api_exception.dart';
import '../models/notification.dart';
import '../models/page_result.dart';
import '../services/notification_service.dart';

/// 消息通知状态：列表 + 未读数（docs/05 §6）。
class NotificationProvider extends ChangeNotifier {
  NotificationProvider({NotificationService? service})
      : _service = service ?? NotificationService();

  static const int pageSize = 10;

  final NotificationService _service;
  final List<AppNotification> _items = <AppNotification>[];

  int _total = 0;
  int _page = 0;
  bool _hasMore = false;
  bool _isLoading = false;
  bool _isLoadingMore = false;
  bool _unreadOnly = false;
  int _unreadCount = 0;
  String? _error;

  List<AppNotification> get items => List<AppNotification>.unmodifiable(_items);

  int get total => _total;

  bool get hasMore => _hasMore;

  bool get isLoading => _isLoading;

  bool get isLoadingMore => _isLoadingMore;

  bool get unreadOnly => _unreadOnly;

  int get unreadCount => _unreadCount;

  String? get error => _error;

  Future<void> loadList() async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      final PageResult<AppNotification> result = await _service.fetchList(
        unreadOnly: _unreadOnly,
        page: 1,
        pageSize: pageSize,
      );
      _items
        ..clear()
        ..addAll(result.items);
      _page = 1;
      _total = result.total;
      _hasMore = _items.length < result.total;
      _unreadCount = await _service.fetchUnreadCount();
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
      final PageResult<AppNotification> result = await _service.fetchList(
        unreadOnly: _unreadOnly,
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

  void setUnreadOnly(bool value) {
    if (_unreadOnly == value) {
      return;
    }
    _unreadOnly = value;
    loadList();
  }

  /// 只刷新未读数（底部导航角标）。
  Future<void> refreshUnreadCount() async {
    try {
      _unreadCount = await _service.fetchUnreadCount();
      notifyListeners();
    } on ApiException {
      // 未读数失败不打扰用户
    }
  }

  Future<void> markRead(AppNotification notification) async {
    if (notification.isRead) {
      return;
    }
    try {
      await _service.markRead(notification.id);
      final int index = _items.indexWhere((AppNotification item) => item.id == notification.id);
      if (index >= 0) {
        _items[index] = AppNotification(
          id: notification.id,
          type: notification.type,
          title: notification.title,
          content: notification.content,
          relatedItemId: notification.relatedItemId,
          relatedClaimId: notification.relatedClaimId,
          isRead: true,
          readAt: DateTime.now(),
          createdAt: notification.createdAt,
        );
      }
      if (_unreadCount > 0) {
        _unreadCount -= 1;
      }
      notifyListeners();
    } on ApiException {
      // 标记已读失败不影响查看详情
    }
  }

  Future<void> markAllRead() async {
    try {
      await _service.markAllRead();
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
      notifyListeners();
      return;
    }
    _unreadCount = 0;
    await loadList();
  }
}
