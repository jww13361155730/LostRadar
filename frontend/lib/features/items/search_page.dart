import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/network/api_exception.dart';
import '../../core/routes/app_routes.dart';
import '../../models/category.dart';
import '../../models/item.dart';
import '../../providers/auth_provider.dart';
import '../../providers/item_provider.dart';
import '../../services/category_service.dart';
import '../../widgets/app_snackbar.dart';
import '../../widgets/empty_state.dart';
import '../../widgets/error_view.dart';
import '../../widgets/item_card.dart';
import '../../widgets/loading_view.dart';

/// 搜索结果页（docs/05 §4 #7）：关键词 + 分类 + 排序。
class SearchPage extends StatefulWidget {
  const SearchPage({super.key, this.initialKeyword});

  final String? initialKeyword;

  @override
  State<SearchPage> createState() => _SearchPageState();
}

class _SearchPageState extends State<SearchPage> {
  final ItemProvider _provider = ItemProvider();
  final CategoryService _categoryService = CategoryService();
  final TextEditingController _keywordController = TextEditingController();
  final ScrollController _scrollController = ScrollController();
  List<Category> _categories = const <Category>[];

  @override
  void initState() {
    super.initState();
    _keywordController.text = widget.initialKeyword ?? '';
    _provider.setKeyword(widget.initialKeyword, reload: false);
    _provider.loadList();
    _loadCategories();
    _scrollController.addListener(_onScroll);
  }

  @override
  void dispose() {
    _keywordController.dispose();
    _scrollController.dispose();
    _provider.dispose();
    super.dispose();
  }

  Future<void> _loadCategories() async {
    try {
      final List<Category> categories = await _categoryService.listCategories();
      if (mounted) {
        setState(() => _categories = categories);
      }
    } on ApiException {
      // 分类加载失败时仍可用关键词搜索
    }
  }

  void _onScroll() {
    if (_scrollController.position.pixels >= _scrollController.position.maxScrollExtent - 200) {
      _provider.loadMore();
    }
  }

  Future<void> _toggleFavorite(int itemId) async {
    if (!context.read<AuthProvider>().isLoggedIn) {
      AppSnackbar.show(context, '请先登录后再收藏');
      return;
    }
    final bool ok = await _provider.toggleFavorite(itemId);
    if (!ok && mounted && _provider.error != null) {
      AppSnackbar.error(context, _provider.error!);
    }
  }

  void _openDetail(int itemId) {
    Navigator.of(context).pushNamed(
      AppRoutes.itemDetail,
      arguments: <String, dynamic>{'itemId': itemId},
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        titleSpacing: 0,
        title: TextField(
          controller: _keywordController,
          autofocus: widget.initialKeyword == null,
          textInputAction: TextInputAction.search,
          decoration: const InputDecoration(
            hintText: '搜索物品名称、地点…',
            border: InputBorder.none,
            enabledBorder: InputBorder.none,
            focusedBorder: InputBorder.none,
            filled: false,
          ),
          onSubmitted: (String value) => _provider.setKeyword(value),
        ),
        actions: <Widget>[
          TextButton(
            onPressed: () => _provider.setKeyword(_keywordController.text),
            child: const Text('搜索'),
          ),
        ],
      ),
      body: ChangeNotifierProvider<ItemProvider>.value(
        value: _provider,
        child: Column(
          children: <Widget>[
            _filterBar(),
            Expanded(child: _results()),
          ],
        ),
      ),
    );
  }

  /// 类型分段（全部 / 寻物 / 招领）。
  Widget _typeChip(String label, String? value) {
    return ChoiceChip(
      label: Text(label),
      selected: _provider.itemType == value,
      onSelected: (_) => setState(() => _provider.setItemType(value)),
    );
  }

  /// 高级筛选弹层：地点模糊匹配 + 事件时间范围（docs/01 §3.4 FR-04）。
  Future<void> _openFilterSheet() async {
    String location = _provider.location ?? '';
    DateTime? startTime = _provider.startTime;
    DateTime? endTime = _provider.endTime;

    final bool? applied = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (BuildContext sheetContext) {
        return StatefulBuilder(
          builder: (BuildContext context, StateSetter setSheetState) {
            Future<void> pickDate(bool isStart) async {
              final DateTime now = DateTime.now();
              final DateTime initial = (isStart ? startTime : endTime) ?? now;
              final DateTime? picked = await showDatePicker(
                context: context,
                initialDate: initial,
                firstDate: DateTime(now.year - 5),
                lastDate: DateTime(now.year + 1),
              );
              if (picked == null) {
                return;
              }
              setSheetState(() {
                if (isStart) {
                  startTime = picked;
                } else {
                  endTime = picked;
                }
              });
            }

            String formatDate(DateTime? value) {
              if (value == null) {
                return '不限';
              }
              final String month = value.month.toString().padLeft(2, '0');
              final String day = value.day.toString().padLeft(2, '0');
              return '${value.year}-$month-$day';
            }

            return Padding(
              padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
              child: SafeArea(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Padding(
                      padding: const EdgeInsets.fromLTRB(
                        AppSizes.pagePadding,
                        AppSizes.spacing16,
                        AppSizes.pagePadding,
                        AppSizes.spacing8,
                      ),
                      child: Text('筛选', style: Theme.of(context).textTheme.titleMedium),
                    ),
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: AppSizes.pagePadding),
                      child: TextFormField(
                        initialValue: location,
                        maxLength: 150,
                        decoration: const InputDecoration(
                          labelText: '地点（模糊匹配）',
                          hintText: '例如：图书馆',
                          counterText: '',
                        ),
                        onChanged: (String value) => location = value,
                      ),
                    ),
                    const SizedBox(height: AppSizes.spacing12),
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: AppSizes.pagePadding),
                      child: Row(
                        children: <Widget>[
                          Expanded(
                            child: OutlinedButton(
                              onPressed: () => pickDate(true),
                              child: Text('开始：${formatDate(startTime)}'),
                            ),
                          ),
                          const SizedBox(width: AppSizes.spacing8),
                          Expanded(
                            child: OutlinedButton(
                              onPressed: () => pickDate(false),
                              child: Text('结束：${formatDate(endTime)}'),
                            ),
                          ),
                        ],
                      ),
                    ),
                    Padding(
                      padding: const EdgeInsets.all(AppSizes.pagePadding),
                      child: Row(
                        children: <Widget>[
                          Expanded(
                            child: OutlinedButton(
                              onPressed: () => setSheetState(() {
                                location = '';
                                startTime = null;
                                endTime = null;
                              }),
                              child: const Text('重置'),
                            ),
                          ),
                          const SizedBox(width: AppSizes.spacing12),
                          Expanded(
                            flex: 2,
                            child: FilledButton(
                              onPressed: () => Navigator.of(sheetContext).pop(true),
                              child: const Text('应用筛选'),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            );
          },
        );
      },
    );

    if (!mounted || applied != true) {
      return;
    }
    if (startTime != null && endTime != null && startTime!.isAfter(endTime!)) {
      AppSnackbar.error(context, '开始时间不能晚于结束时间');
      return;
    }
    setState(() {
      _provider.setFilters(location: location, startTime: startTime, endTime: endTime);
    });
  }

  Widget _filterBar() {
    return Container(
      color: AppColors.surface,
      padding: const EdgeInsets.symmetric(
        horizontal: AppSizes.pagePadding,
        vertical: AppSizes.spacing8,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: <Widget>[
                      _typeChip('全部', null),
                      const SizedBox(width: AppSizes.spacing8),
                      _typeChip('寻物', 'LOST'),
                      const SizedBox(width: AppSizes.spacing8),
                      _typeChip('招领', 'FOUND'),
                    ],
                  ),
                ),
              ),
              TextButton.icon(
                onPressed: _openFilterSheet,
                icon: const Icon(Icons.tune, size: 18),
                label: Text(_provider.hasAdvancedFilter ? '已筛' : '筛选'),
              ),
            ],
          ),
          if (_categories.isNotEmpty)
            SizedBox(
              height: 36,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: _categories.length + 1,
                separatorBuilder: (BuildContext context, int index) =>
                    const SizedBox(width: AppSizes.spacing8),
                itemBuilder: (BuildContext context, int index) {
                  final bool isAll = index == 0;
                  final Category? category = isAll ? null : _categories[index - 1];
                  final bool selected =
                      isAll ? _provider.categoryId == null : _provider.categoryId == category!.id;
                  return ChoiceChip(
                    label: Text(isAll ? '全部' : category!.name),
                    selected: selected,
                    onSelected: (_) {
                      setState(() => _provider.setCategoryId(category?.id));
                    },
                  );
                },
              ),
            ),
          const SizedBox(height: AppSizes.spacing8),
          Row(
            children: <Widget>[
              Text(
                '排序',
                style: Theme.of(context).textTheme.bodySmall,
              ),
              const SizedBox(width: AppSizes.spacing8),
              DropdownButton<String>(
                value: _provider.sort,
                underline: const SizedBox.shrink(),
                items: const <DropdownMenuItem<String>>[
                  DropdownMenuItem<String>(value: 'latest', child: Text('最新发布')),
                  DropdownMenuItem<String>(value: 'oldest', child: Text('最早发布')),
                  DropdownMenuItem<String>(value: 'event_time', child: Text('按事件时间')),
                ],
                onChanged: (String? value) {
                  if (value == null) {
                    return;
                  }
                  setState(() => _provider.setSort(value));
                },
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _results() {
    return Consumer<ItemProvider>(
      builder: (BuildContext context, ItemProvider provider, Widget? child) {
        if (provider.items.isEmpty) {
          if (provider.isLoading) {
            return const LoadingView();
          }
          if (provider.error != null) {
            return ErrorView(message: provider.error!, onRetry: provider.loadList);
          }
          return const EmptyState(
            icon: Icons.search_off,
            title: '没有找到相关信息',
            subtitle: '试试更换关键词或分类',
          );
        }

        return ListView.separated(
          controller: _scrollController,
          padding: const EdgeInsets.all(AppSizes.pagePadding),
          itemCount: provider.items.length + 1,
          separatorBuilder: (BuildContext context, int index) =>
              const SizedBox(height: AppSizes.spacing8),
          itemBuilder: (BuildContext context, int index) {
            if (index == provider.items.length) {
              if (provider.isLoadingMore) {
                return const Padding(
                  padding: EdgeInsets.symmetric(vertical: AppSizes.spacing12),
                  child: Center(
                    child: SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    ),
                  ),
                );
              }
              return Padding(
                padding: const EdgeInsets.symmetric(vertical: AppSizes.spacing12),
                child: Center(
                  child: Text(
                    '共 ${provider.total} 条结果',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ),
              );
            }

            final ItemSummary item = provider.items[index];
            return ItemCard(
              item: item,
              onTap: () => _openDetail(item.id),
              onFavoriteTap: () => _toggleFavorite(item.id),
            );
          },
        );
      },
    );
  }
}
