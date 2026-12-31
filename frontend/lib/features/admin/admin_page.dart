import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../models/admin_models.dart';
import '../../providers/admin_provider.dart';
import '../../providers/auth_provider.dart';
import '../../widgets/empty_state.dart';
import 'admin_announcements_view.dart';
import 'admin_audit_logs_view.dart';
import 'admin_categories_view.dart';
import 'admin_items_view.dart';
import 'admin_reports_view.dart';
import 'admin_users_view.dart';

/// 管理员后台：顶部统计与六类管理入口（docs/05 §4 #18）。
class AdminPage extends StatefulWidget {
  const AdminPage({super.key});

  @override
  State<AdminPage> createState() => _AdminPageState();
}

class _AdminPageState extends State<AdminPage> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted &&
          context.read<AuthProvider>().currentUser?.isAdmin == true) {
        context.read<AdminProvider>().loadStatistics();
      }
    });
  }

  void _refreshStatistics() {
    context.read<AdminProvider>().loadStatistics();
  }

  @override
  Widget build(BuildContext context) {
    final AuthProvider auth = context.watch<AuthProvider>();
    if (!auth.isLoggedIn || auth.currentUser?.isAdmin != true) {
      return Scaffold(
        appBar: AppBar(title: const Text('管理员后台')),
        body: const EmptyState(
          icon: Icons.lock_outline,
          title: '没有管理员权限',
          subtitle: '请使用管理员账号登录后访问',
        ),
      );
    }

    return DefaultTabController(
      length: 6,
      child: Builder(
        builder: (BuildContext context) {
          final AdminStatistics statistics = context
              .watch<AdminProvider>()
              .statistics;
          return Scaffold(
            appBar: AppBar(
              title: const Text('管理员后台'),
              actions: <Widget>[
                IconButton(
                  onPressed: _refreshStatistics,
                  icon: const Icon(Icons.refresh),
                  tooltip: '刷新统计',
                ),
              ],
              bottom: TabBar(
                isScrollable: true,
                tabs: <Widget>[
                  const Tab(text: '用户管理'),
                  Tab(
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: <Widget>[
                        const Text('信息审核'),
                        if (statistics.items.pending > 0) ...<Widget>[
                          const SizedBox(width: AppSizes.spacing4),
                          _badge(statistics.items.pending),
                        ],
                      ],
                    ),
                  ),
                  const Tab(text: '举报处理'),
                  const Tab(text: '分类管理'),
                  const Tab(text: '公告管理'),
                  const Tab(text: '操作日志'),
                ],
              ),
            ),
            body: Column(
              children: <Widget>[
                const _StatisticsPanel(),
                Expanded(
                  child: TabBarView(
                    children: <Widget>[
                      AdminUsersView(onChanged: _refreshStatistics),
                      AdminItemsView(onChanged: _refreshStatistics),
                      AdminReportsView(onChanged: _refreshStatistics),
                      AdminCategoriesView(onChanged: _refreshStatistics),
                      AdminAnnouncementsView(onChanged: _refreshStatistics),
                      const AdminAuditLogsView(),
                    ],
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  Widget _badge(int count) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1),
      decoration: BoxDecoration(
        color: AppColors.danger,
        borderRadius: BorderRadius.circular(AppSizes.radiusPill),
      ),
      child: Text(
        count > 99 ? '99+' : '$count',
        style: const TextStyle(color: Colors.white, fontSize: 10),
      ),
    );
  }
}

class _StatisticsPanel extends StatelessWidget {
  const _StatisticsPanel();

  @override
  Widget build(BuildContext context) {
    final AdminProvider provider = context.watch<AdminProvider>();
    final AdminStatistics statistics = provider.statistics;
    return Container(
      height: 112,
      color: AppColors.surface,
      padding: const EdgeInsets.all(AppSizes.spacing12),
      child: Column(
        children: <Widget>[
          if (provider.error != null)
            Row(
              children: <Widget>[
                Expanded(
                  child: Text(
                    provider.error!,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      color: AppColors.danger,
                      fontSize: 12,
                    ),
                  ),
                ),
                InkWell(
                  onTap: provider.loadStatistics,
                  child: const Text(
                    '重试',
                    style: TextStyle(color: AppColors.primary),
                  ),
                ),
              ],
            ),
          Expanded(
            child: ListView(
              scrollDirection: Axis.horizontal,
              children: <Widget>[
                _statCard(
                  context,
                  '用户总数',
                  statistics.users.total,
                  Icons.people_outline,
                ),
                _statCard(
                  context,
                  '信息总数',
                  statistics.items.total,
                  Icons.inventory_2_outlined,
                ),
                _statCard(
                  context,
                  '待审核',
                  statistics.items.pending,
                  Icons.fact_check_outlined,
                ),
                _statCard(
                  context,
                  '待处理认领',
                  statistics.claims.pending,
                  Icons.assignment_outlined,
                ),
                _statCard(
                  context,
                  '待处理举报',
                  statistics.reports.pending,
                  Icons.flag_outlined,
                ),
              ],
            ),
          ),
          if (provider.isLoading)
            const LinearProgressIndicator(
              minHeight: 2,
              color: AppColors.primary,
            ),
        ],
      ),
    );
  }

  Widget _statCard(
    BuildContext context,
    String label,
    int value,
    IconData icon,
  ) {
    return Container(
      width: 128,
      margin: const EdgeInsets.only(right: AppSizes.spacing8),
      padding: const EdgeInsets.all(AppSizes.spacing12),
      decoration: BoxDecoration(
        color: AppColors.background,
        borderRadius: BorderRadius.circular(AppSizes.radiusCard),
      ),
      child: Row(
        children: <Widget>[
          Icon(icon, color: AppColors.primary),
          const SizedBox(width: AppSizes.spacing8),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisAlignment: MainAxisAlignment.center,
              children: <Widget>[
                Text('$value', style: Theme.of(context).textTheme.titleLarge),
                Text(label, maxLines: 1, overflow: TextOverflow.ellipsis),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
