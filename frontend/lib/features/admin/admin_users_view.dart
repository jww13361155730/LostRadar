import 'package:material_ui/material_ui.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/network/api_exception.dart';
import '../../core/utils/date_utils.dart';
import '../../models/admin_models.dart';
import '../../models/page_result.dart';
import '../../services/admin_service.dart';
import '../../widgets/status_chip.dart';
import 'admin_shared.dart';

/// 用户管理：搜索、筛选、详情、启停账号与设置角色。
class AdminUsersView extends StatefulWidget {
  const AdminUsersView({super.key, this.onChanged});

  final VoidCallback? onChanged;

  @override
  State<AdminUsersView> createState() => _AdminUsersViewState();
}

class _AdminUsersViewState extends State<AdminUsersView>
    with AutomaticKeepAliveClientMixin<AdminUsersView> {
  // 切换管理端 Tab 时不销毁本视图：筛选条件、滚动位置与已加载分页都保留
  @override
  bool get wantKeepAlive => true;

  final AdminService _service = AdminService();
  final TextEditingController _keywordController = TextEditingController();

  String? _keyword;
  String? _role;
  String? _status;
  int _reloadToken = 0;

  @override
  void dispose() {
    _keywordController.dispose();
    super.dispose();
  }

  void _applyKeyword() {
    final String value = _keywordController.text.trim();
    setState(() {
      _keyword = value.isEmpty ? null : value;
      _reloadToken++;
    });
  }

  void _reload() {
    setState(() => _reloadToken++);
    widget.onChanged?.call();
  }

  Future<PageResult<AdminUser>> _load(int page, int pageSize) {
    return _service.fetchUsers(
      keyword: _keyword,
      role: _role,
      status: _status,
      page: page,
      pageSize: pageSize,
    );
  }

  Future<void> _showDetail(AdminUser user) async {
    await showDialog<void>(
      context: context,
      builder: (BuildContext context) {
        return FutureBuilder<AdminUser>(
          future: _service.fetchUserDetail(user.id),
          builder: (BuildContext context, AsyncSnapshot<AdminUser> snapshot) {
            if (snapshot.hasError) {
              final Object error = snapshot.error!;
              return AlertDialog(
                title: const Text('用户详情'),
                content: Text(
                  error is ApiException ? error.friendlyMessage : '用户详情加载失败',
                ),
                actions: <Widget>[
                  TextButton(
                    onPressed: () => Navigator.of(context).pop(),
                    child: const Text('关闭'),
                  ),
                ],
              );
            }
            if (!snapshot.hasData) {
              return const AlertDialog(
                content: SizedBox(
                  height: 80,
                  child: Center(child: CircularProgressIndicator()),
                ),
              );
            }
            final AdminUser detail = snapshot.data!;
            return AlertDialog(
              title: Text(detail.nickname),
              content: SingleChildScrollView(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisSize: MainAxisSize.min,
                  children: <Widget>[
                    _detailLine('用户名', detail.username),
                    _detailLine('邮箱', detail.email),
                    _detailLine('手机号', detail.phone ?? '未填写'),
                    _detailLine('角色', detail.role == 'ADMIN' ? '管理员' : '普通用户'),
                    _detailLine('状态', detail.status == 'ACTIVE' ? '正常' : '已禁用'),
                    _detailLine('发布信息', '${detail.itemCount} 条'),
                    _detailLine('认领申请', '${detail.claimCount} 条'),
                    _detailLine(
                      '注册时间',
                      AppDateUtils.formatDateTime(detail.createdAt),
                    ),
                    _detailLine(
                      '最近登录',
                      AppDateUtils.formatDateTime(detail.lastLoginAt),
                    ),
                  ],
                ),
              ),
              actions: <Widget>[
                TextButton(
                  onPressed: () => Navigator.of(context).pop(),
                  child: const Text('关闭'),
                ),
              ],
            );
          },
        );
      },
    );
  }

  Widget _detailLine(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSizes.spacing8),
      child: Text('$label：${value.isEmpty ? '暂无' : value}'),
    );
  }

  Future<void> _setStatus(AdminUser user) async {
    final bool enable = user.status == 'DISABLED';
    final bool confirmed = await showAdminConfirm(
      context,
      title: enable ? '启用账号' : '禁用账号',
      content: enable
          ? '确定恢复 ${user.nickname} 的登录与操作权限吗？'
          : '禁用后 ${user.nickname} 将无法登录，其待处理认领会被撤回。确定继续吗？',
      confirmLabel: enable ? '启用' : '禁用',
    );
    if (!confirmed || !mounted) {
      return;
    }
    final bool success = await runAdminAction(context, () async {
      await _service.setUserStatus(
        user.id,
        status: enable ? 'ACTIVE' : 'DISABLED',
      );
    }, successMessage: enable ? '账号已启用' : '账号已禁用');
    if (success && mounted) {
      _reload();
    }
  }

  Future<void> _setRole(AdminUser user) async {
    final String? role = await showDialog<String>(
      context: context,
      builder: (BuildContext context) {
        return SimpleDialog(
          title: Text('设置 ${user.nickname} 的角色'),
          children: <Widget>[
            SimpleDialogOption(
              onPressed: () => Navigator.of(context).pop('USER'),
              child: const Text('普通用户'),
            ),
            SimpleDialogOption(
              onPressed: () => Navigator.of(context).pop('ADMIN'),
              child: const Text('管理员'),
            ),
          ],
        );
      },
    );
    if (role == null || role == user.role || !mounted) {
      return;
    }
    final bool confirmed = await showAdminConfirm(
      context,
      title: '确认设置角色',
      content: '确定将 ${user.nickname} 设置为${role == 'ADMIN' ? '管理员' : '普通用户'}吗？',
    );
    if (!confirmed || !mounted) {
      return;
    }
    final bool success = await runAdminAction(context, () async {
      await _service.setUserRole(user.id, role: role);
    }, successMessage: '角色已更新');
    if (success && mounted) {
      _reload();
    }
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return Column(
      children: <Widget>[
        _searchBar(),
        AdminFilterChips(
          options: const <(String?, String)>[
            (null, '全部角色'),
            ('USER', '普通用户'),
            ('ADMIN', '管理员'),
          ],
          value: _role,
          onSelected: (String? value) {
            setState(() {
              _role = value;
              _reloadToken++;
            });
          },
        ),
        AdminFilterChips(
          options: const <(String?, String)>[
            (null, '全部状态'),
            ('ACTIVE', '正常'),
            ('DISABLED', '已禁用'),
          ],
          value: _status,
          onSelected: (String? value) {
            setState(() {
              _status = value;
              _reloadToken++;
            });
          },
        ),
        Expanded(
          child: AdminPagedList<AdminUser>(
            loader: _load,
            reloadToken: _reloadToken,
            emptyIcon: Icons.people_outline,
            emptyTitle: '没有符合条件的用户',
            emptySubtitle: _keyword == null ? null : '可修改关键词或清空筛选后重试',
            itemBuilder: (BuildContext context, AdminUser user) =>
                _userCard(user),
          ),
        ),
      ],
    );
  }

  Widget _searchBar() {
    return Container(
      color: AppColors.surface,
      padding: const EdgeInsets.fromLTRB(
        AppSizes.pagePadding,
        AppSizes.spacing12,
        AppSizes.pagePadding,
        0,
      ),
      child: TextField(
        controller: _keywordController,
        textInputAction: TextInputAction.search,
        onSubmitted: (_) => _applyKeyword(),
        decoration: InputDecoration(
          hintText: '搜索用户名、昵称或邮箱',
          prefixIcon: const Icon(Icons.search),
          suffixIcon: IconButton(
            onPressed: _applyKeyword,
            icon: const Icon(Icons.arrow_forward),
            tooltip: '搜索',
          ),
        ),
      ),
    );
  }

  Widget _userCard(AdminUser user) {
    final bool active = user.status == 'ACTIVE';
    return AdminCard(
      child: InkWell(
        onTap: () => _showDetail(user),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Row(
              children: <Widget>[
                const CircleAvatar(child: Icon(Icons.person_outline)),
                const SizedBox(width: AppSizes.spacing12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: <Widget>[
                      Text(
                        user.nickname,
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      Text(
                        '@${user.username}',
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ],
                  ),
                ),
                StatusChip(
                  label: active ? '正常' : '已禁用',
                  foreground: active ? AppColors.success : AppColors.danger,
                  background: active
                      ? AppColors.successLight
                      : AppColors.dangerLight,
                ),
              ],
            ),
            const SizedBox(height: AppSizes.spacing8),
            Text(user.email, style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: AppSizes.spacing4),
            Text(
              '${user.role == 'ADMIN' ? '管理员' : '普通用户'} · 注册于 ${AppDateUtils.formatDateTime(user.createdAt)}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: AppSizes.spacing8),
            Wrap(
              spacing: AppSizes.spacing8,
              children: <Widget>[
                TextButton(
                  onPressed: () => _showDetail(user),
                  child: const Text('查看详情'),
                ),
                TextButton(
                  onPressed: () => _setStatus(user),
                  child: Text(active ? '禁用账号' : '启用账号'),
                ),
                TextButton(
                  onPressed: () => _setRole(user),
                  child: const Text('设置角色'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
