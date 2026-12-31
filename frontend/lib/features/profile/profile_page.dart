import 'package:cached_network_image/cached_network_image.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/api_endpoints.dart';
import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/routes/app_routes.dart';
import '../../models/user.dart';
import '../../models/user_stats.dart';
import '../../providers/auth_provider.dart';
import '../../providers/profile_provider.dart';
import '../../widgets/empty_state.dart';

/// 个人中心（docs/05 §4 #16）。
class ProfilePage extends StatefulWidget {
  const ProfilePage({super.key});

  @override
  State<ProfilePage> createState() => ProfilePageState();
}

class ProfilePageState extends State<ProfilePage> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _refresh());
  }

  Future<void> _refresh() async {
    if (!context.read<AuthProvider>().isLoggedIn) {
      return;
    }
    await context.read<ProfileProvider>().load();
  }

  /// 切回"我的"Tab 时刷新统计。
  Future<void> refresh() => _refresh();

  Future<void> _open(String route, {Map<String, dynamic>? arguments}) async {
    await Navigator.of(context).pushNamed(route, arguments: arguments);
    if (mounted) {
      await _refresh();
    }
  }

  Future<void> _logout() async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        title: const Text('退出登录'),
        content: const Text('确定要退出当前账号吗？'),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('取消'),
          ),
          TextButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('退出'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) {
      return;
    }
    await context.read<AuthProvider>().logout();
    if (!mounted) {
      return;
    }
    Navigator.of(
      context,
    ).pushNamedAndRemoveUntil(AppRoutes.login, (Route<dynamic> route) => false);
  }

  @override
  Widget build(BuildContext context) {
    final AuthProvider auth = context.watch<AuthProvider>();

    return Scaffold(
      appBar: AppBar(title: const Text('我的')),
      body: auth.isLoggedIn ? _loggedInBody(auth) : _guestBody(),
    );
  }

  Widget _guestBody() {
    return EmptyState(
      icon: Icons.person_outline,
      title: '还没有登录',
      subtitle: '登录后可管理发布、认领、收藏与消息',
      action: ElevatedButton(
        onPressed: () => Navigator.of(context).pushNamed(AppRoutes.login),
        child: const Text('去登录'),
      ),
    );
  }

  Widget _loggedInBody(AuthProvider auth) {
    final User user = auth.currentUser!;
    final UserStats stats =
        context.watch<ProfileProvider>().stats ?? const UserStats();

    return RefreshIndicator(
      onRefresh: _refresh,
      child: ListView(
        padding: const EdgeInsets.all(AppSizes.pagePadding),
        children: <Widget>[
          InkWell(
            onTap: () => _open(AppRoutes.profileEdit),
            borderRadius: BorderRadius.circular(AppSizes.radiusCard),
            child: Container(
              padding: const EdgeInsets.all(AppSizes.pagePadding),
              decoration: BoxDecoration(
                color: AppColors.surface,
                borderRadius: BorderRadius.circular(AppSizes.radiusCard),
              ),
              child: Row(
                children: <Widget>[
                  _avatar(user),
                  const SizedBox(width: AppSizes.spacing12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        Row(
                          children: <Widget>[
                            Flexible(
                              child: Text(
                                user.nickname,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: Theme.of(context).textTheme.titleMedium,
                              ),
                            ),
                            if (user.isAdmin) ...<Widget>[
                              const SizedBox(width: AppSizes.spacing4),
                              Container(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 6,
                                  vertical: 1,
                                ),
                                decoration: BoxDecoration(
                                  color: AppColors.matchLight,
                                  borderRadius: BorderRadius.circular(
                                    AppSizes.radiusPill,
                                  ),
                                ),
                                child: const Text(
                                  '管理员',
                                  style: TextStyle(
                                    fontSize: 10,
                                    color: AppColors.match,
                                  ),
                                ),
                              ),
                            ],
                          ],
                        ),
                        const SizedBox(height: 2),
                        Text(
                          user.email,
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      ],
                    ),
                  ),
                  const Icon(
                    Icons.chevron_right,
                    color: AppColors.textSecondary,
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: AppSizes.spacing16),
          Container(
            padding: const EdgeInsets.symmetric(vertical: AppSizes.spacing12),
            decoration: BoxDecoration(
              color: AppColors.surface,
              borderRadius: BorderRadius.circular(AppSizes.radiusCard),
            ),
            child: Row(
              children: <Widget>[
                _stat('发布', stats.publishedCount),
                _stat('已归还', stats.returnedCount),
                _stat('收到认领', stats.receivedClaimCount),
                _stat('未读消息', stats.unreadNotificationCount),
              ],
            ),
          ),
          const SizedBox(height: AppSizes.spacing16),
          Material(
            color: AppColors.surface,
            borderRadius: BorderRadius.circular(AppSizes.radiusCard),
            child: Column(
              children: <Widget>[
                _menuTile(
                  Icons.inventory_2_outlined,
                  '我的发布',
                  AppRoutes.myItems,
                ),
                _menuTile(
                  Icons.assignment_outlined,
                  '我的认领',
                  AppRoutes.myClaims,
                ),
                _menuTile(
                  Icons.mark_email_unread_outlined,
                  '收到的认领',
                  AppRoutes.receivedClaims,
                ),
                _menuTile(Icons.favorite_border, '我的收藏', AppRoutes.myFavorites),
                _menuTile(Icons.edit_outlined, '编辑资料', AppRoutes.profileEdit),
                if (user.isAdmin)
                  _menuTile(
                    Icons.admin_panel_settings_outlined,
                    '管理员后台',
                    AppRoutes.admin,
                  ),
                _menuTile(Icons.lock_outline, '修改密码', AppRoutes.changePassword),
                _menuTile(
                  Icons.logout,
                  '退出登录',
                  null,
                  onTap: _logout,
                  danger: true,
                ),
              ],
            ),
          ),
          const SizedBox(height: AppSizes.spacing24),
        ],
      ),
    );
  }

  Widget _avatar(User user) {
    final String url = ApiEndpoints.resolveMediaUrl(user.avatarUrl);
    if (url.isEmpty) {
      return const CircleAvatar(
        radius: 28,
        backgroundColor: AppColors.primaryLight,
        child: Icon(Icons.person, color: AppColors.primary),
      );
    }
    return ClipOval(
      child: CachedNetworkImage(
        imageUrl: url,
        width: 56,
        height: 56,
        fit: BoxFit.cover,
        errorWidget: (BuildContext context, String _, Object _) =>
            const CircleAvatar(
              radius: 28,
              backgroundColor: AppColors.primaryLight,
              child: Icon(Icons.person, color: AppColors.primary),
            ),
      ),
    );
  }

  Widget _stat(String label, int count) {
    return Expanded(
      child: Column(
        children: <Widget>[
          Text(
            '$count',
            style: const TextStyle(
              fontSize: AppSizes.subtitleFontSize,
              fontWeight: FontWeight.w600,
              color: AppColors.primary,
            ),
          ),
          const SizedBox(height: 2),
          Text(label, style: Theme.of(context).textTheme.bodySmall),
        ],
      ),
    );
  }

  Widget _menuTile(
    IconData icon,
    String title,
    String? route, {
    VoidCallback? onTap,
    bool danger = false,
  }) {
    return ListTile(
      leading: Icon(
        icon,
        color: danger ? AppColors.danger : AppColors.textSecondary,
      ),
      title: Text(
        title,
        style: TextStyle(
          color: danger ? AppColors.danger : AppColors.textPrimary,
        ),
      ),
      trailing: const Icon(Icons.chevron_right, color: AppColors.textSecondary),
      onTap: onTap ?? (route == null ? null : () => _open(route)),
    );
  }
}
