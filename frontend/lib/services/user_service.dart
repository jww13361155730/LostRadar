import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../core/network/json_parser.dart';
import '../models/user_stats.dart';

/// 用户接口（docs/04 §3）。
class UserService {
  UserService({ApiClient? client}) : _client = client ?? ApiClient.instance;

  final ApiClient _client;

  Future<UserStats> fetchMyStats() async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.myStats,
      parser: asJsonMap,
    );
    return UserStats.fromJson(data);
  }
}
