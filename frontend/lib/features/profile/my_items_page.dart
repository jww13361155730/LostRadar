import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/network/api_exception.dart';
import '../../core/routes/app_routes.dart';
import '../../models/item.dart';
import '../../providers/my_items_provider.dart';
import '../../services/item_service.dart';
import '../../widgets/app_snackbar.dart';
import '../../widgets/empty_state.dart';
import '../../widgets/error_view.dart';
import '../../widgets/item_card.dart';
import '../../widgets/loading_view.dart';

/// 我的发布（docs/05 §4 #17）：状态筛选 + 编辑 / 关闭 / 删除。
class MyItemsPage extends StatefulWidget {
  const MyItemsPage({super.key});

  @override
  State<MyItemsPage> createState() => _MyItemsPageState();
}

class _MyItemsPageState extends State<MyItemsPage> {
  final MyItemsProvider _provider = MyItemsProvider();
  final ItemService _service = ItemService();
  final ScrollController _scrollController = ScrollController();

  static const List<(String?, String)> _statusFilters = <(String?, String)>[
    (null, '全部'),
    ('PENDING', '待审核'),
    ('PUBLISHED', '已发布'),
    ('PROCESSING', '处理中'),
    ('RETURNED', '已归还'),
    ('CLOSED', '已关闭'),
    ('REJECTED', '已驳回'),
  ];

  @override
  void initState() {
    super.initState();
    _provider.loadList();
    _scrollController.addListener(_onScroll);
  }

  @override
  void dispose() {
    _scrollController.dispose();
    _provider.dispose();
    super.dispose();
  }

  void _onScroll() {
    if (_scrollController.position.pixels >= _scrollController.position.maxScrollExtent - 200) {
      _provider.loadMore();
    }
  }

  Future<void> _openDetail(int itemId) async {
    await Navigator.of(context).pushNamed(
      AppRoutes.itemDetail,
      arguments: <String, dynamic>{'itemId': itemId},
    );
    if (mounted) {
      _provider.loadList();
    }
  }

  Future<void> _edit(ItemSummary item) async {
    final Object? result = await Navigator.of(context).pushNamed(
      AppRoutes.itemEdit,
      arguments: <String, dynamic>{'itemId': item.id},
    );
    if (result == true && mounted) {
      _provider.loadList();
    }
  }

  Future<void> _close(ItemSummary item) async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        title: const Text('关闭信息'),
        content: const Text('关闭后信息将从公开列表移除，进行中的认领也会被终止。确定关闭吗？'),
        actions: <Widget>[
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('取消')),
          TextButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('确定关闭')),
        ],
      ),
    );
    if (confirmed != true || !mounted) {
      return;
    }
    try {
      await _service.closeItem(item.id);
      if (!mounted) {
        return;
      }
      AppSnackbar.success(context, '信息已关闭');
      _provider.loadList();
    } on ApiException catch (exception) {
      if (mounted) {
        AppSnackbar.error(context, exception.friendlyMessage);
      }
    }
  }

  Future<void> _delete(ItemSummary item) async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        title: const Text('删除信息'),
        content: const Text('删除后不可恢复，确定删除吗？'),
        actions: <Widget>[
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('取消')),
          TextButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('删除')),
        ],
      ),
    );
    if (confirmed != true || !mounted) {
      return;
    }
    try {
      await _service.deleteItem(item.id);
      if (!mounted) {
        return;
      }
      AppSnackbar.success(context, '信息已删除');
      _provider.loadList();
    } on ApiException catch (exception) {
      if (mounted) {
        AppSnackbar.error(context, exception.friendlyMessage);
      }
    }
  }

  bool _canEdit(String status) => status == 'PENDING' || status == 'PUBLISHED' || status == 'REJECTED';

  bool _canClose(String status) => status == 'PUBLISHED' || status == 'PROCESSING';

  bool _canDelete(String status) => status == 'PENDING' || status == 'REJECTED';

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('我的发布')),
      body: ChangeNotifierProvider<MyItemsProvider>.value(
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

  Widget _filterBar() {
    return Container(
      color: AppColors.surface,
      padding: const EdgeInsets.symmetric(
        horizontal: AppSizes.pagePadding,
        vertical: AppSizes.spacing8,
      ),
      child: SizedBox(
        height: 36,
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          itemCount: _statusFilters.length,
          separatorBuilder: (BuildContext context, int index) =>
              const SizedBox(width: AppSizes.spacing8),
          itemBuilder: (BuildContext context, int index) {
            final (String?, String) filter = _statusFilters[index];
            return ChoiceChip(
              label: Text(filter.$2),
              selected: _provider.status == filter.$1,
              onSelected: (_) => setState(() => _provider.setStatus(filter.$1)),
            );
          },
        ),
      ),
    );
  }

  Widget _list() {
    return Consumer<MyItemsProvider>(
      builder: (BuildContext context, MyItemsProvider provider, Widget? child) {
        if (provider.items.isEmpty) {
          if (provider.isLoading) {
            return const LoadingView();
          }
          if (provider.error != null) {
            return ErrorView(message: provider.error!, onRetry: provider.loadList);
          }
          return const EmptyState(
            icon: Icons.inventory_2_outlined,
            title: '还没有发布记录',
            subtitle: '从底部"发布"按钮开始吧',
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
                return Padding(
                  padding: const EdgeInsets.symmetric(vertical: AppSizes.spacing12),
                  child: Center(
                    child: Text(
                      '共 ${provider.total} 条',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ),
                );
              }

              final ItemSummary item = provider.items[index];
              return Row(
                children: <Widget>[
                  Expanded(
                    child: ItemCard(
                      item: item,
                      onTap: () => _openDetail(item.id),
                    ),
                  ),
                  PopupMenuButton<String>(
                    onSelected: (String action) {
                      switch (action) {
                        case 'edit':
                          _edit(item);
                        case 'close':
                          _close(item);
                        case 'delete':
                          _delete(item);
                      }
                    },
                    itemBuilder: (BuildContext context) => <PopupMenuEntry<String>>[
                      if (_canEdit(item.status))
                        const PopupMenuItem<String>(value: 'edit', child: Text('编辑')),
                      if (_canClose(item.status))
                        const PopupMenuItem<String>(value: 'close', child: Text('关闭')),
                      if (_canDelete(item.status))
                        const PopupMenuItem<String>(value: 'delete', child: Text('删除')),
                    ],
                  ),
                ],
              );
            },
          ),
        );
      },
    );
  }
}
