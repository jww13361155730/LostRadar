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

/// 列表页（docs/05 §4 #5）：寻物/招领切换、分类筛选、排序、上拉加载。
class ItemListPage extends StatefulWidget {
  const ItemListPage({
    super.key,
    this.itemType,
    this.categoryId,
    this.initialKeyword,
  });

  final String? itemType;
  final int? categoryId;
  final String? initialKeyword;

  @override
  State<ItemListPage> createState() => ItemListPageState();
}

class ItemListPageState extends State<ItemListPage> {
  final ItemProvider _provider = ItemProvider();
  final CategoryService _categoryService = CategoryService();
  final ScrollController _scrollController = ScrollController();
  List<Category> _categories = const <Category>[];

  @override
  void initState() {
    super.initState();
    _provider
      ..setItemType(widget.itemType, reload: false)
      ..setCategoryId(widget.categoryId, reload: false)
      ..setKeyword(widget.initialKeyword, reload: false);
    _provider.loadList();
    _scrollController.addListener(_onScroll);
    _loadCategories();
  }

  /// 切回列表 Tab 时重新拉取（IndexedStack 保留状态，需手动刷新）。
  Future<void> refresh() => _provider.loadList();

  @override
  void dispose() {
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
      // 分类加载失败不阻塞列表，分类下拉退化为"全部分类"
    }
  }

  void _onScroll() {
    if (_scrollController.position.pixels >= _scrollController.position.maxScrollExtent - 200) {
      _provider.loadMore();
    }
  }

  void _openDetail(int itemId) {
    Navigator.of(context).pushNamed(
      AppRoutes.itemDetail,
      arguments: <String, dynamic>{'itemId': itemId},
    );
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

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(_title()),
        actions: <Widget>[
          IconButton(
            onPressed: () => Navigator.of(context).pushNamed(AppRoutes.itemSearch),
            icon: const Icon(Icons.search),
            tooltip: '搜索',
          ),
        ],
      ),
      body: ChangeNotifierProvider<ItemProvider>.value(
        value: _provider,
        child: Column(
          children: <Widget>[
            _filterBar(),
            Expanded(child: _list()),
          ],
        ),
      ),
    );
  }

  String _title() {
    switch (_provider.itemType) {
      case 'LOST':
        return '寻物启事';
      case 'FOUND':
        return '招领信息';
      default:
        return '全部信息';
    }
  }

  Widget _filterBar() {
    return Container(
      color: AppColors.surface,
      padding: const EdgeInsets.symmetric(
        horizontal: AppSizes.pagePadding,
        vertical: AppSizes.spacing8,
      ),
      child: Column(
        children: <Widget>[
          Row(
            children: <Widget>[
              _typeChip('全部', null),
              const SizedBox(width: AppSizes.spacing8),
              _typeChip('寻物', 'LOST'),
              const SizedBox(width: AppSizes.spacing8),
              _typeChip('招领', 'FOUND'),
            ],
          ),
          const SizedBox(height: AppSizes.spacing8),
          Row(
            children: <Widget>[
              Expanded(child: _categoryDropdown()),
              const SizedBox(width: AppSizes.spacing8),
              Expanded(child: _sortDropdown()),
            ],
          ),
        ],
      ),
    );
  }

  Widget _typeChip(String label, String? value) {
    final bool selected = _provider.itemType == value;
    return ChoiceChip(
      label: Text(label),
      selected: selected,
      onSelected: (_) {
        setState(() => _provider.setItemType(value));
      },
    );
  }

  Widget _categoryDropdown() {
    return DropdownButtonFormField<int>(
      initialValue: _provider.categoryId ?? 0,
      isExpanded: true,
      decoration: const InputDecoration(
        contentPadding: EdgeInsets.symmetric(horizontal: 10, vertical: 8),
        isDense: true,
      ),
      items: <DropdownMenuItem<int>>[
        const DropdownMenuItem<int>(value: 0, child: Text('全部分类')),
        ..._categories.map(
          (Category category) => DropdownMenuItem<int>(
            value: category.id,
            child: Text(category.name, overflow: TextOverflow.ellipsis),
          ),
        ),
      ],
      onChanged: (int? value) {
        setState(() => _provider.setCategoryId(value == 0 ? null : value));
      },
    );
  }

  Widget _sortDropdown() {
    return DropdownButtonFormField<String>(
      initialValue: _provider.sort,
      isExpanded: true,
      decoration: const InputDecoration(
        contentPadding: EdgeInsets.symmetric(horizontal: 10, vertical: 8),
        isDense: true,
      ),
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
    );
  }

  Widget _list() {
    return Consumer<ItemProvider>(
      builder: (BuildContext context, ItemProvider provider, Widget? child) {
        if (provider.items.isEmpty) {
          if (provider.isLoading) {
            return const LoadingView();
          }
          if (provider.error != null) {
            return ErrorView(message: provider.error!, onRetry: provider.loadList);
          }
          final String? keyword = provider.keyword;
          final bool hasKeyword = keyword != null && keyword.trim().isNotEmpty;
          return EmptyState(
            icon: Icons.inbox_outlined,
            title: '还没有相关信息',
            subtitle: hasKeyword ? '没有匹配「$keyword」的信息，换个关键词试试' : '换个筛选条件试试，或稍后再来',
            action: hasKeyword
                ? OutlinedButton(
                    onPressed: () => provider.setKeyword(null),
                    child: const Text('清空关键词'),
                  )
                : null,
          );
        }

        return RefreshIndicator(
          onRefresh: provider.loadList,
          child: ListView.separated(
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
                if (!provider.hasMore && provider.items.isNotEmpty) {
                  return Padding(
                    padding: const EdgeInsets.symmetric(vertical: AppSizes.spacing12),
                    child: Center(
                      child: Text(
                        '共 ${provider.total} 条，已全部加载',
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ),
                  );
                }
                return const SizedBox.shrink();
              }

              final ItemSummary item = provider.items[index];
              return ItemCard(
                item: item,
                onTap: () => _openDetail(item.id),
                onFavoriteTap: () => _toggleFavorite(item.id),
              );
            },
          ),
        );
      },
    );
  }
}
