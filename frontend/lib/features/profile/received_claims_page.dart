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

/// 收到的认领（docs/05 §4 #19）：同意 / 拒绝 / 确认归还。
class ReceivedClaimsPage extends StatefulWidget {
  const ReceivedClaimsPage({super.key});

  @override
  State<ReceivedClaimsPage> createState() => _ReceivedClaimsPageState();
}

class _ReceivedClaimsPageState extends State<ReceivedClaimsPage> {
  final ReceivedClaimsProvider _provider = ReceivedClaimsProvider();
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

  Future<void> _approve(Claim claim) async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        title: const Text('同意认领'),
        content: const Text('同意后物品进入处理中，其他待处理的申请将被自动拒绝。确定同意吗？'),
        actions: <Widget>[
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('取消')),
          TextButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('同意')),
        ],
      ),
    );
    if (confirmed != true || !mounted) {
      return;
    }
    try {
      await _service.approve(claim.id);
      if (!mounted) {
        return;
      }
      AppSnackbar.success(context, '已同意该认领，请尽快完成交接');
      _provider.loadList();
    } on ApiException catch (exception) {
      if (mounted) {
        AppSnackbar.error(context, exception.friendlyMessage);
      }
    }
  }

  Future<void> _reject(Claim claim) async {
    final String? reason = await showDialog<String>(
      context: context,
      builder: (BuildContext context) => const _RejectDialog(),
    );
    if (reason == null || reason.isEmpty || !mounted) {
      return;
    }
    try {
      await _service.reject(claim.id, reason: reason);
      if (!mounted) {
        return;
      }
      AppSnackbar.success(context, '已拒绝该申请');
      _provider.loadList();
    } on ApiException catch (exception) {
      if (mounted) {
        AppSnackbar.error(context, exception.friendlyMessage);
      }
    }
  }

  Future<void> _complete(Claim claim) async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        title: const Text('确认归还'),
        content: const Text('确认物品已经归还给申请人？确认后信息将标记为已归还。'),
        actions: <Widget>[
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('取消')),
          TextButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('确认归还')),
        ],
      ),
    );
    if (confirmed != true || !mounted) {
      return;
    }
    try {
      await _service.complete(claim.id);
      if (!mounted) {
        return;
      }
      AppSnackbar.success(context, '已确认归还');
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
      appBar: AppBar(title: const Text('收到的认领')),
      body: ChangeNotifierProvider<ReceivedClaimsProvider>.value(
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
    return Consumer<ReceivedClaimsProvider>(
      builder: (BuildContext context, ReceivedClaimsProvider provider, Widget? child) {
        if (provider.items.isEmpty) {
          if (provider.isLoading) {
            return const LoadingView();
          }
          if (provider.error != null) {
            return ErrorView(message: provider.error!, onRetry: provider.loadList);
          }
          return const EmptyState(
            icon: Icons.mark_email_read_outlined,
            title: '还没有收到认领申请',
            subtitle: '有人申请认领你的信息时会出现在这里',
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
                showApplicant: true,
                onTapItem: () => _openItem(claim.itemId),
                actions: _actions(claim),
              );
            },
          ),
        );
      },
    );
  }

  Widget? _actions(Claim claim) {
    if (claim.status == 'PENDING') {
      return Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          TextButton(onPressed: () => _reject(claim), child: const Text('拒绝')),
          const SizedBox(width: AppSizes.spacing4),
          ElevatedButton(
            style: ElevatedButton.styleFrom(
              minimumSize: const Size(88, 40),
              padding: const EdgeInsets.symmetric(horizontal: AppSizes.spacing16),
            ),
            onPressed: () => _approve(claim),
            child: const Text('同意'),
          ),
        ],
      );
    }
    if (claim.status == 'APPROVED') {
      return OutlinedButton(
        style: OutlinedButton.styleFrom(
          minimumSize: const Size(88, 40),
          padding: const EdgeInsets.symmetric(horizontal: AppSizes.spacing16),
        ),
        onPressed: () => _complete(claim),
        child: const Text('确认归还'),
      );
    }
    return null;
  }

  Widget _footer(ReceivedClaimsProvider provider) {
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

/// 拒绝原因输入弹窗（独立持有控制器，避免在弹窗关闭动画期间被释放）。
class _RejectDialog extends StatefulWidget {
  const _RejectDialog();

  @override
  State<_RejectDialog> createState() => _RejectDialogState();
}

class _RejectDialogState extends State<_RejectDialog> {
  final TextEditingController _controller = TextEditingController();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('拒绝认领'),
      content: TextField(
        controller: _controller,
        maxLength: 255,
        maxLines: 3,
        decoration: const InputDecoration(
          hintText: '请填写拒绝原因（必填）',
          counterText: '',
        ),
      ),
      actions: <Widget>[
        TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('取消')),
        TextButton(
          onPressed: () {
            final String text = _controller.text.trim();
            if (text.isEmpty) {
              return;
            }
            Navigator.of(context).pop(text);
          },
          child: const Text('确定拒绝'),
        ),
      ],
    );
  }
}
