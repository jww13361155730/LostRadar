import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../core/network/json_parser.dart';
import '../models/item.dart';
import '../models/page_result.dart';

/// 收藏接口（docs/04 §5）。
class FavoriteService {
  FavoriteService({ApiClient? client}) : _client = client ?? ApiClient.instance;

  final ApiClient _client;

  Future<PageResult<ItemSummary>> listMyFavorites({int page = 1, int pageSize = 10}) async {
    final Map<String, dynamic> data = await _client.get<Map<String, dynamic>>(
      ApiEndpoints.myFavorites,
      query: <String, dynamic>{'page': page, 'page_size': pageSize},
      parser: asJsonMap,
    );
    return PageResult<ItemSummary>.fromJson(data, itemParser: ItemSummary.fromJson);
  }
}
