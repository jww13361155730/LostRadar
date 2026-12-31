import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../core/network/json_parser.dart';
import '../models/category.dart';

/// 分类接口（docs/04 §4）。
class CategoryService {
  CategoryService({ApiClient? client}) : _client = client ?? ApiClient.instance;

  final ApiClient _client;

  Future<List<Category>> listCategories() async {
    final List<Map<String, dynamic>> data = await _client.get<List<Map<String, dynamic>>>(
      ApiEndpoints.categories,
      parser: asJsonMapList,
    );
    return data.map(Category.fromJson).toList();
  }
}
