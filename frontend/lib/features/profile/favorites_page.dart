import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/app_sizes.dart';
import '../../core/network/api_exception.dart';
import '../../core/routes/app_routes.dart';
import '../../models/item.dart';
import '../../providers/favorites_provider.dart';
import '../../services/item_service.dart';
import '../../widgets/app_snackbar.dart';
import '../../widgets/empty_state.dart';
import '../../widgets/error_view.dart';
import '../../widgets/item_card.dart';
import '../../widgets/loading_view.dart';

/// 我的收藏（docs/05 §4 #20）。
class FavoritesPage extends StatefulWidget {
  const FavoritesPage({super.key});

  @override
  State<FavoritesPage> createState() => _FavoritesPageState();
}

class _FavoritesPageState extends State<FavoritesPage> {
  final FavoritesProvider _provider = FavoritesProvider();
  final ItemService _service = ItemService();
  final ScrollController _scrollController = ScrollController();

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

  Future<void> _unfavorite(ItemSummary item) async {
    try {
      await _service.removeFavorite(item.id);
      if (!mounted) {
        return;
      }
      _provider.removeLocally(item.id);
      AppSnackbar.success(context, '已取消收藏');
    } on ApiException catch (exception) {
      if (mounted) {
        AppSnackbar.error(context, exception.friendlyMessage);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('我的收藏')),
      body: ChangeNotifierProvider<FavoritesProvider>.value(
        value: _provider,
        child: Consumer<FavoritesProvider>(
          builder: (BuildContext context, FavoritesProvider provider, Widget? child) {
            if (provider.items.isEmpty) {
              if (provider.isLoading) {
                return const LoadingView();
              }
              if (provider.error != null) {
                return ErrorView(message: provider.error!, onRetry: provider.loadList);
              }
              return const EmptyState(
                icon: Icons.favorite_border,
                title: '还没有收藏',
                subtitle: '在详情页点击收藏，方便之后快速找到',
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
                    return Padding(
                      padding: const EdgeInsets.symmetric(vertical: AppSizes.spacing12),
                      child: Center(
                        child: provider.isLoadingMore
                            ? const SizedBox(
                                width: 20,
                                height: 20,
                                child: CircularProgressIndicator(strokeWidth: 2),
                              )
                            : Text(
                                '共 ${provider.total} 条',
                                style: Theme.of(context).textTheme.bodySmall,
                              ),
                      ),
                    );
                  }

                  final ItemSummary item = provider.items[index];
                  return ItemCard(
                    item: item,
                    onTap: () => _openDetail(item.id),
                    onFavoriteTap: () => _unfavorite(item),
                  );
                },
              ),
            );
          },
        ),
      ),
    );
  }
}
