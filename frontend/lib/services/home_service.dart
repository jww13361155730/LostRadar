import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../core/network/json_parser.dart';
import '../models/home_overview.dart';

/// 首页接口（docs/04 §10）。
class HomeService {
  HomeService({ApiClient? client}) : _client = client ?? ApiClient.instance;

  final ApiClient _client;

  Future<HomeOverview> fetchOverview() async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.homeOverview,
      parser: asJsonMap,
    );
    return HomeOverview.fromJson(data);
  }

  Future<HomeMatchesResult> fetchMatches() async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.homeMatches,
      parser: asJsonMap,
    );
    return HomeMatchesResult.fromJson(data);
  }
}
