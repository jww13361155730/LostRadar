import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/routes/app_routes.dart';
import '../../core/utils/date_utils.dart';
import '../../models/notification.dart';
import '../../providers/notification_provider.dart';
import '../../widgets/app_snackbar.dart';
import '../../widgets/empty_state.dart';
import '../../widgets/error_view.dart';
import '../../widgets/loading_view.dart';

/// 消息通知（docs/05 §4 #22）：未读筛选、单条已读、全部已读、跳转详情。
class NotificationsPage extends StatefulWidget {
  const NotificationsPage({super.key});

  @override
  State<NotificationsPage> createState() => NotificationsPageState();
}

class NotificationsPageState extends State<NotificationsPage> {
  final ScrollController _scrollController = ScrollController();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final NotificationProvider provider = context.read<NotificationProvider>();
      await provider.loadList();
      if (mounted) {
        await provider.refreshUnreadCount();
      }
    });
    _scrollController.addListener(_onScroll);
  }

  /// 切回消息 Tab 时刷新列表与未读数。
  Future<void> refresh() async {
    final NotificationProvider provider = context.read<NotificationProvider>();
    await provider.loadList();
    await provider.refreshUnreadCount();
  }

  @override
  void dispose() {
    _scrollController.dispose();
    super.dispose();
  }

  void _onScroll() {
    if (_scrollController.position.pixels >= _scrollController.position.maxScrollExtent - 200) {
      context.read<NotificationProvider>().loadMore();
    }
  }

  Future<void> _open(AppNotification notification) async {
    final NotificationProvider provider = context.read<NotificationProvider>();
    await provider.markRead(notification);
    final int? itemId = notification.relatedItemId;
    if (itemId == null || !mounted) {
      return;
    }
    await Navigator.of(context).pushNamed(
      AppRoutes.itemDetail,
      arguments: <String, dynamic>{'itemId': itemId},
    );
  }

  Future<void> _markAllRead() async {
    final NotificationProvider provider = context.read<NotificationProvider>();
    await provider.markAllRead();
    if (!mounted) {
      return;
    }
    if (provider.error != null) {
      AppSnackbar.error(context, provider.error!);
      return;
    }
    AppSnackbar.success(context, '已全部标记为已读');
  }

  @override
  Widget build(BuildContext context) {
    final NotificationProvider provider = context.watch<NotificationProvider>();

    return Scaffold(
      appBar: AppBar(
        title: const Text('消息'),
        actions: <Widget>[
          TextButton(
            onPressed: provider.unreadCount > 0 ? _markAllRead : null,
            child: const Text('全部已读'),
          ),
        ],
      ),
      body: Column(
        children: <Widget>[
          Container(
            color: AppColors.surface,
            padding: const EdgeInsets.symmetric(
              horizontal: AppSizes.pagePadding,
              vertical: AppSizes.spacing8,
            ),
            child: Row(
              children: <Widget>[
                ChoiceChip(
                  label: const Text('全部'),
                  selected: !provider.unreadOnly,
                  onSelected: (_) => provider.setUnreadOnly(false),
                ),
                const SizedBox(width: AppSizes.spacing8),
                ChoiceChip(
                  label: Text('未读 ${provider.unreadCount}'),
                  selected: provider.unreadOnly,
                  onSelected: (_) => provider.setUnreadOnly(true),
                ),
              ],
            ),
          ),
          Expanded(child: _list(provider)),
        ],
      ),
    );
  }

  Widget _list(NotificationProvider provider) {
    if (provider.items.isEmpty) {
      if (provider.isLoading) {
        return const LoadingView();
      }
      if (provider.error != null) {
        return ErrorView(message: provider.error!, onRetry: provider.loadList);
      }
      return const EmptyState(
        icon: Icons.notifications_none,
        title: '暂无通知',
        subtitle: '认领进度、审核结果等消息会出现在这里',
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
          return _tile(provider.items[index]);
        },
      ),
    );
  }

  Widget _tile(AppNotification notification) {
    final (IconData, Color) visual = _visual(notification.type);

    return Material(
      color: AppColors.surface,
      borderRadius: BorderRadius.circular(AppSizes.radiusCard),
      child: InkWell(
        onTap: () => _open(notification),
        borderRadius: BorderRadius.circular(AppSizes.radiusCard),
        child: Padding(
          padding: const EdgeInsets.all(AppSizes.cardPadding),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  color: visual.$2.withValues(alpha: 0.12),
                  shape: BoxShape.circle,
                ),
                child: Icon(visual.$1, size: 20, color: visual.$2),
              ),
              const SizedBox(width: AppSizes.spacing12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Row(
                      children: <Widget>[
                        Expanded(
                          child: Text(
                            notification.title,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(
                              fontSize: AppSizes.bodyFontSize,
                              fontWeight: notification.isRead ? FontWeight.w400 : FontWeight.w600,
                              color: AppColors.textPrimary,
                            ),
                          ),
                        ),
                        if (!notification.isRead)
                          Container(
                            width: 8,
                            height: 8,
                            decoration: const BoxDecoration(
                              color: AppColors.danger,
                              shape: BoxShape.circle,
                            ),
                          ),
                      ],
                    ),
                    const SizedBox(height: AppSizes.spacing4),
                    Text(
                      notification.content,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                    const SizedBox(height: AppSizes.spacing4),
                    Text(
                      AppDateUtils.relative(notification.createdAt),
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  (IconData, Color) _visual(String type) {
    switch (type) {
      case 'CLAIM_RECEIVED':
        return (Icons.mark_email_unread_outlined, AppColors.primary);
      case 'CLAIM_APPROVED':
        return (Icons.check_circle_outline, AppColors.success);
      case 'CLAIM_REJECTED':
        return (Icons.cancel_outlined, AppColors.danger);
      case 'CLAIM_WITHDRAWN':
        return (Icons.undo, AppColors.neutralText);
      case 'CLAIM_CANCELLED':
        return (Icons.block, AppColors.cancelledText);
      case 'ITEM_STATUS_CHANGED':
        return (Icons.sync_outlined, AppColors.secondary);
      default:
        return (Icons.campaign_outlined, AppColors.match);
    }
  }
}
