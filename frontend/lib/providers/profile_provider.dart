import 'package:flutter/foundation.dart';

import '../core/network/api_exception.dart';
import '../models/user_stats.dart';
import '../services/user_service.dart';

/// 个人中心统计（docs/05 §6）。
class ProfileProvider extends ChangeNotifier {
  ProfileProvider({UserService? service}) : _service = service ?? UserService();

  final UserService _service;

  UserStats? _stats;
  bool _isLoading = false;
  String? _error;

  UserStats? get stats => _stats;

  bool get isLoading => _isLoading;

  String? get error => _error;

  Future<void> load() async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      _stats = await _service.fetchMyStats();
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }
}
