import 'package:flutter/foundation.dart';

import '../core/network/api_exception.dart';
import '../models/admin_models.dart';
import '../services/admin_service.dart';

/// 管理端顶部统计；各管理列表由页面按需加载，操作完成后刷新本统计。
class AdminProvider extends ChangeNotifier {
  AdminProvider({AdminService? service}) : _service = service ?? AdminService();

  final AdminService _service;

  AdminStatistics _statistics = const AdminStatistics();
  bool _isLoading = false;
  String? _error;

  AdminStatistics get statistics => _statistics;
  bool get isLoading => _isLoading;
  String? get error => _error;

  Future<void> loadStatistics() async {
    if (_isLoading) {
      return;
    }
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      _statistics = await _service.fetchStatistics();
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }
}
