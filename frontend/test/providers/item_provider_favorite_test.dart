import 'package:flutter_test/flutter_test.dart';
import 'package:lostradar/models/category.dart';
import 'package:lostradar/models/item.dart';
import 'package:lostradar/models/page_result.dart';
import 'package:lostradar/providers/item_provider.dart';
import 'package:lostradar/services/item_service.dart';

/// 记录收藏请求次数的假服务。
class _FakeItemService extends ItemService {
  int addCalls = 0;
  int removeCalls = 0;
  bool favorited = false;

  @override
  Future<PageResult<ItemSummary>> fetchList({
    String? keyword,
    String? itemType,
    int? categoryId,
    String? location,
    DateTime? startTime,
    DateTime? endTime,
    String sort = 'latest',
    bool includeFinished = false,
    int page = 1,
    int pageSize = 10,
  }) async {
    return PageResult<ItemSummary>(
      items: <ItemSummary>[
        ItemSummary(
          id: 1,
          itemType: 'LOST',
          title: '测试钱包',
          category: const Category(id: 3, name: '钱包钥匙'),
          location: '图书馆',
          eventTime: DateTime(2026, 12, 1),
          status: 'PUBLISHED',
          publisher: const PublisherBrief(id: 2, nickname: 'tester'),
          isFavorited: favorited,
          createdAt: DateTime(2026, 12, 2),
        ),
      ],
      total: 1,
      page: 1,
      pageSize: pageSize,
      totalPages: 1,
    );
  }

  @override
  Future<void> addFavorite(int itemId) async {
    addCalls++;
    favorited = true;
  }

  @override
  Future<void> removeFavorite(int itemId) async {
    removeCalls++;
    favorited = false;
  }
}

/// 收藏连点节流（300ms）：防止快速连点导致收藏状态来回翻转、发出多次请求。
void main() {
  test('300ms 内连点三次只发出一次收藏请求', () async {
    final _FakeItemService service = _FakeItemService();
    final ItemProvider provider = ItemProvider(service: service);
    await provider.loadList();

    await provider.toggleFavorite(1);
    await provider.toggleFavorite(1);
    await provider.toggleFavorite(1);

    expect(service.addCalls, 1, reason: '只有第一次点击应真正请求后端');
    expect(service.removeCalls, 0, reason: '被节流的点击不能反向取消收藏');
  });

  test('间隔超过 300ms 的点击正常生效', () async {
    final _FakeItemService service = _FakeItemService();
    final ItemProvider provider = ItemProvider(service: service);
    await provider.loadList();

    await provider.toggleFavorite(1);
    await Future<void>.delayed(const Duration(milliseconds: 350));
    await provider.toggleFavorite(1);

    expect(service.addCalls, 1);
    expect(service.removeCalls, 1);
  });
}
