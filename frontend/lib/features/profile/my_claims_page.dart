import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/network/api_exception.dart';
import '../../core/routes/app_routes.dart';
import '../../models/claim.dart';
import '../../providers/claims_provider.dart';
import '../../services/claim_service.dart';
import '../../widgets/app_snackbar.dart';
import '../../widgets/claim_card.dart';
import '../../widgets/empty_state.dart';
import '../../widgets/error_view.dart';
import '../../widgets/loading_view.dart';

/// 我的认领（docs/05 §4 #18）：查看状态、撤回待处理申请。
class MyClaimsPage extends StatefulWidget {
  const MyClaimsPage({super.key});

  @override
  State<MyClaimsPage> createState() => _MyClaimsPageState();
}

class _MyClaimsPageState extends State<MyClaimsPage> {
  final MyClaimsProvider _provider = MyClaimsProvider();
  final ClaimService _service = ClaimService();
  final ScrollController _scrollController = ScrollController();

  static const List<(String?, String)> _statusFilters = <(String?, String)>[
    (null, '全部'),
    ('PENDING', '待处理'),
    ('APPROVED', '已通过'),
    ('REJECTED', '已拒绝'),
    ('WITHDRAWN', '已撤回'),
    ('CANCELLED', '已终止'),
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

  Future<void> _openItem(int itemId) async {
    await Navigator.of(context).pushNamed(
      AppRoutes.itemDetail,
      arguments: <String, dynamic>{'itemId': itemId},
    );
    if (mounted) {
      _provider.loadList();
    }
  }

  Future<void> _withdraw(Claim claim) async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        title: const Text('撤回申请'),
        content: const Text('撤回后该申请不可恢复，确定撤回吗？'),
        actions: <Widget>[
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('取消')),
          TextButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('撤回')),
        ],
      ),
    );
    if (confirmed != true || !mounted) {
      return;
    }
    try {
      await _service.withdraw(claim.id);
      if (!mounted) {
        return;
      }
      AppSnackbar.success(context, '申请已撤回');
      _provider.loadList();
    } on ApiException catch (exception) {
      if (mounted) {
        AppSnackbar.error(context, exception.friendlyMessage);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('我的认领')),
      body: ChangeNotifierProvider<MyClaimsProvider>.value(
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
    return Consumer<MyClaimsProvider>(
      builder: (BuildContext context, MyClaimsProvider provider, Widget? child) {
        if (provider.items.isEmpty) {
          if (provider.isLoading) {
            return const LoadingView();
          }
          if (provider.error != null) {
            return ErrorView(message: provider.error!, onRetry: provider.loadList);
          }
          return const EmptyState(
            icon: Icons.assignment_outlined,
            title: '还没有认领申请',
            subtitle: '在信息详情页可以申请认领',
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
                return _footer(provider);
              }
              final Claim claim = provider.items[index];
              return ClaimCard(
                claim: claim,
                onTapItem: () => _openItem(claim.itemId),
                actions: claim.status == 'PENDING'
                    ? TextButton(
                        onPressed: () => _withdraw(claim),
                        child: const Text('撤回申请'),
                      )
                    : null,
              );
            },
          ),
        );
      },
    );
  }

  Widget _footer(MyClaimsProvider provider) {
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
        child: Text('共 ${provider.total} 条', style: Theme.of(context).textTheme.bodySmall),
      ),
    );
  }
}
