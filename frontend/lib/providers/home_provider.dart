import 'package:flutter/foundation.dart';

import '../core/network/api_exception.dart';
import '../models/home_overview.dart';
import '../services/home_service.dart';

/// 首页聚合状态（docs/05 §6）。
class HomeProvider extends ChangeNotifier {
  HomeProvider({HomeService? service}) : _service = service ?? HomeService();

  final HomeService _service;

  HomeOverview? _overview;
  List<HomeMatch> _matches = const <HomeMatch>[];
  String _disclaimer = '';
  bool _isLoading = false;
  String? _error;

  HomeOverview? get overview => _overview;

  List<HomeMatch> get matches => _matches;

  String get disclaimer => _disclaimer;

  bool get isLoading => _isLoading;

  String? get error => _error;

  /// 加载首页；已登录时额外加载"可能匹配"（未登录接口会 401）。
  Future<void> loadHome({required bool withMatches}) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      _overview = await _service.fetchOverview();
      if (withMatches) {
        final HomeMatchesResult result = await _service.fetchMatches();
        _matches = result.matches;
        _disclaimer = result.disclaimer;
      } else {
        _matches = const <HomeMatch>[];
        _disclaimer = '';
      }
    } on ApiException catch (exception) {
      _error = exception.friendlyMessage;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }
}
