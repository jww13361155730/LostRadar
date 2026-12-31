import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/api_endpoints.dart';
import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/routes/app_routes.dart';
import '../../models/home_overview.dart';
import '../../providers/auth_provider.dart';
import '../../providers/home_provider.dart';
import '../../widgets/category_avatar.dart';
import '../../widgets/empty_state.dart';
import '../../widgets/error_view.dart';
import '../../widgets/item_cover.dart';
import '../../widgets/loading_view.dart';
import '../../widgets/match_card.dart';
import '../../widgets/status_chip.dart';

/// 首页（docs/05 §4 #4、docs/01 FR-02）。
class HomePage extends StatefulWidget {
  const HomePage({super.key});

  @override
  State<HomePage> createState() => HomePageState();
}

class HomePageState extends State<HomePage> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _load());
  }

  /// 切回首页时刷新（IndexedStack 会保留页面状态，避免展示旧数据）。
  Future<void> refresh() => _load();

  Future<void> _load() {
    final bool logged = context.read<AuthProvider>().isLoggedIn;
    return context.read<HomeProvider>().loadHome(withMatches: logged);
  }

  void _openList({String? itemType, int? categoryId}) {
    Navigator.of(context).pushNamed(
      AppRoutes.itemList,
      arguments: <String, dynamic>{'itemType': itemType, 'categoryId': categoryId},
    );
  }

  void _openDetail(int itemId) {
    Navigator.of(context).pushNamed(
      AppRoutes.itemDetail,
      arguments: <String, dynamic>{'itemId': itemId},
    );
  }

  @override
  Widget build(BuildContext context) {
    final HomeProvider home = context.watch<HomeProvider>();
    final AuthProvider auth = context.watch<AuthProvider>();

    return Scaffold(
      appBar: AppBar(
        title: const Text('LostRadar'),
        actions: <Widget>[
          IconButton(
            onPressed: () => Navigator.of(context).pushNamed(AppRoutes.itemSearch),
            icon: const Icon(Icons.search),
            tooltip: '搜索',
          ),
        ],
      ),
      body: _buildBody(home, auth),
    );
  }

  Widget _buildBody(HomeProvider home, AuthProvider auth) {
    if (home.overview == null && home.isLoading) {
      return const LoadingView();
    }
    final HomeOverview? overview = home.overview;
    if (overview == null) {
      return ErrorView(message: home.error ?? '加载失败，请稍后重试', onRetry: _load);
    }

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(AppSizes.pagePadding),
        children: <Widget>[
          Text(
            auth.isLoggedIn ? '你好，${auth.currentUser?.nickname ?? ''}' : '你好，游客',
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const SizedBox(height: AppSizes.spacing4),
          Text('看看今天有没有你丢失或捡到的东西', style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: AppSizes.spacing16),
          _searchEntry(),
          const SizedBox(height: AppSizes.spacing16),
          Row(
            children: <Widget>[
              _statCard('寻物中', overview.stats.lostCount, AppColors.primary),
              const SizedBox(width: AppSizes.spacing8),
              _statCard('招领中', overview.stats.foundCount, AppColors.secondary),
              const SizedBox(width: AppSizes.spacing8),
              _statCard('已归还', overview.stats.returnedCount, AppColors.success),
            ],
          ),
          const SizedBox(height: AppSizes.spacing16),
          Row(
            children: <Widget>[
              Expanded(
                child: _shortcutCard('我要寻物', '看看谁捡到了', Icons.search, AppColors.primary, () {
                  _openList(itemType: 'LOST');
                }),
              ),
              const SizedBox(width: AppSizes.spacing8),
              Expanded(
                child: _shortcutCard('我要招领', '看看谁在找', Icons.volunteer_activism_outlined,
                    AppColors.secondary, () {
                  _openList(itemType: 'FOUND');
                }),
              ),
            ],
          ),
          if (overview.categories.isNotEmpty) ...<Widget>[
            const SizedBox(height: AppSizes.spacing24),
            _sectionTitle('分类浏览'),
            const SizedBox(height: AppSizes.spacing8),
            SizedBox(
              height: 96,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: overview.categories.length,
                separatorBuilder: (BuildContext context, int index) =>
                    const SizedBox(width: AppSizes.spacing12),
                itemBuilder: (BuildContext context, int index) {
                  final category = overview.categories[index];
                  return CategoryAvatar(
                    category: category,
                    onTap: () => _openList(categoryId: category.id),
                  );
                },
              ),
            ),
          ],
          if (overview.announcements.isNotEmpty) ...<Widget>[
            const SizedBox(height: AppSizes.spacing16),
            ...overview.announcements.map(
              (Announcement announcement) => Container(
                margin: const EdgeInsets.only(bottom: AppSizes.spacing8),
                padding: const EdgeInsets.all(AppSizes.spacing12),
                decoration: BoxDecoration(
                  color: AppColors.secondaryLight,
                  borderRadius: BorderRadius.circular(AppSizes.radiusCard),
                ),
                child: Row(
                  children: <Widget>[
                    const Icon(Icons.campaign_outlined, color: AppColors.secondary, size: 18),
                    const SizedBox(width: AppSizes.spacing8),
                    Expanded(
                      child: Text(
                        announcement.title,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: Theme.of(context).textTheme.bodyMedium,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
          const SizedBox(height: AppSizes.spacing24),
          _sectionTitle('最新发布'),
          const SizedBox(height: AppSizes.spacing8),
          if (overview.latestItems.isEmpty)
            const EmptyState(
              icon: Icons.inbox_outlined,
              title: '还没有公开的信息',
              subtitle: '发布后经管理员审核即可展示在这里',
            )
          else
            ...overview.latestItems.map(_latestTile),
          if (auth.isLoggedIn && home.matches.isNotEmpty) ...<Widget>[
            const SizedBox(height: AppSizes.spacing24),
            _sectionTitle('可能匹配'),
            const SizedBox(height: AppSizes.spacing4),
            Text(
              home.disclaimer,
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: AppSizes.spacing8),
            ...home.matches.map(
              (HomeMatch match) => Padding(
                padding: const EdgeInsets.only(bottom: AppSizes.spacing8),
                child: MatchCard(
                  leadingText: '「${match.sourceItemTitle}」',
                  candidate: match.candidate,
                  score: match.score,
                  reasons: match.reasons,
                  onTap: () => _openDetail(match.candidate.id),
                ),
              ),
            ),
          ],
          const SizedBox(height: AppSizes.spacing24),
        ],
      ),
    );
  }

  Widget _searchEntry() {
    return InkWell(
      onTap: () => Navigator.of(context).pushNamed(AppRoutes.itemSearch),
      borderRadius: BorderRadius.circular(AppSizes.radiusButton),
      child: Container(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSizes.spacing12,
          vertical: AppSizes.spacing12,
        ),
        decoration: BoxDecoration(
          color: AppColors.neutralLight,
          borderRadius: BorderRadius.circular(AppSizes.radiusButton),
        ),
        child: Row(
          children: <Widget>[
            const Icon(Icons.search, color: AppColors.textSecondary, size: 20),
            const SizedBox(width: AppSizes.spacing8),
            Text('搜索物品名称、地点…', style: Theme.of(context).textTheme.bodySmall),
          ],
        ),
      ),
    );
  }

  Widget _statCard(String label, int count, Color color) {
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: AppSizes.spacing12),
        decoration: BoxDecoration(
          color: AppColors.surface,
          borderRadius: BorderRadius.circular(AppSizes.radiusCard),
        ),
        child: Column(
          children: <Widget>[
            Text(
              '$count',
              style: TextStyle(
                fontSize: AppSizes.titleFontSize,
                fontWeight: FontWeight.w600,
                color: color,
              ),
            ),
            const SizedBox(height: 2),
            Text(label, style: Theme.of(context).textTheme.bodySmall),
          ],
        ),
      ),
    );
  }

  Widget _shortcutCard(
    String title,
    String subtitle,
    IconData icon,
    Color color,
    VoidCallback onTap,
  ) {
    return Material(
      color: AppColors.surface,
      borderRadius: BorderRadius.circular(AppSizes.radiusCard),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(AppSizes.radiusCard),
        child: Padding(
          padding: const EdgeInsets.all(AppSizes.cardPadding),
          child: Row(
            children: <Widget>[
              Icon(icon, color: color),
              const SizedBox(width: AppSizes.spacing8),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(title, style: Theme.of(context).textTheme.titleMedium),
                    Text(subtitle, style: Theme.of(context).textTheme.bodySmall),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _latestTile(LatestItem item) {
    final String url = ApiEndpoints.resolveMediaUrl(item.coverImage);
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSizes.spacing8),
      child: Material(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppSizes.radiusCard),
        child: InkWell(
          onTap: () => _openDetail(item.id),
          borderRadius: BorderRadius.circular(AppSizes.radiusCard),
          child: Padding(
            padding: const EdgeInsets.all(AppSizes.cardPadding),
            child: Row(
              children: <Widget>[
                ItemCover(
                  imageUrl: url,
                  itemType: item.itemType,
                  size: 56,
                  borderRadius: BorderRadius.circular(AppSizes.radiusButton),
                ),
                const SizedBox(width: AppSizes.spacing12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: <Widget>[
                      Text(
                        item.title,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      const SizedBox(height: AppSizes.spacing4),
                      Row(
                        children: <Widget>[
                          StatusChip.itemType(item.itemType),
                          const SizedBox(width: AppSizes.spacing8),
                          Expanded(
                            child: Text(
                              item.location,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: Theme.of(context).textTheme.bodySmall,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
                const Icon(Icons.chevron_right, color: AppColors.textSecondary),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _sectionTitle(String title) {
    return Text(title, style: Theme.of(context).textTheme.titleMedium);
  }
}
