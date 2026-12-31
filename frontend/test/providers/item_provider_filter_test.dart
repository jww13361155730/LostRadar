import 'package:flutter_test/flutter_test.dart';
import 'package:lostradar/models/item.dart';
import 'package:lostradar/models/page_result.dart';
import 'package:lostradar/providers/item_provider.dart';
import 'package:lostradar/services/item_service.dart';

/// 记录最近一次请求参数的假服务，用于验证筛选参数是否真的发给了后端。
class _FakeItemService extends ItemService {
  String? lastKeyword;
  String? lastLocation;
  DateTime? lastStartTime;
  DateTime? lastEndTime;
  String? lastSort;
  int calls = 0;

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
    calls++;
    lastKeyword = keyword;
    lastLocation = location;
    lastStartTime = startTime;
    lastEndTime = endTime;
    lastSort = sort;
    return const PageResult<ItemSummary>(
      items: <ItemSummary>[],
      total: 0,
      page: 1,
      pageSize: 10,
      totalPages: 0,
    );
  }
}

/// 搜索/列表筛选参数（docs/01 §3.4 FR-04）：地点与事件时间范围必须透传到接口。
void main() {
  test('setFilters 把地点与时间范围透传给接口，并置位高级筛选标志', () async {
    final _FakeItemService service = _FakeItemService();
    final ItemProvider provider = ItemProvider(service: service);
    final DateTime start = DateTime(2026, 12, 1);
    final DateTime end = DateTime(2026, 12, 31);

    expect(provider.hasAdvancedFilter, isFalse);

    provider.setFilters(location: '  图书馆  ', startTime: start, endTime: end);
    await Future<void>.delayed(Duration.zero);

    expect(service.lastLocation, '图书馆', reason: '地点应去掉首尾空格后传参');
    expect(service.lastStartTime, start);
    expect(service.lastEndTime, end);
    expect(provider.hasAdvancedFilter, isTrue);
  });

  test('地点为空白字符串时归一化为 null，不向后端传空条件', () async {
    final _FakeItemService service = _FakeItemService();
    final ItemProvider provider = ItemProvider(service: service);

    provider.setFilters(location: '   ');
    await Future<void>.delayed(Duration.zero);

    expect(service.lastLocation, isNull);
    expect(provider.hasAdvancedFilter, isFalse);
  });

  test('重复设置相同筛选条件不会重复请求', () async {
    final _FakeItemService service = _FakeItemService();
    final ItemProvider provider = ItemProvider(service: service);
    final DateTime start = DateTime(2026, 12, 1);

    provider.setFilters(location: '图书馆', startTime: start);
    await Future<void>.delayed(Duration.zero);
    final int callsAfterFirst = service.calls;

    provider.setFilters(location: '图书馆', startTime: start);
    await Future<void>.delayed(Duration.zero);

    expect(service.calls, callsAfterFirst);
  });
}
