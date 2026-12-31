import 'package:material_ui/material_ui.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/utils/date_utils.dart';
import '../../models/admin_models.dart';
import '../../services/admin_service.dart';
import '../../widgets/status_chip.dart';
import 'admin_shared.dart';

/// 公告管理：新增、编辑、置顶、发布与删除。
class AdminAnnouncementsView extends StatefulWidget {
  const AdminAnnouncementsView({super.key, this.onChanged});

  final VoidCallback? onChanged;

  @override
  State<AdminAnnouncementsView> createState() => _AdminAnnouncementsViewState();
}

class _AdminAnnouncementsViewState extends State<AdminAnnouncementsView>
    with AutomaticKeepAliveClientMixin<AdminAnnouncementsView> {
  // 切换管理端 Tab 时不销毁本视图：筛选条件、滚动位置与已加载分页都保留
  @override
  bool get wantKeepAlive => true;

  final AdminService _service = AdminService();
  int _reloadToken = 0;

  void _didChange() {
    setState(() => _reloadToken++);
    widget.onChanged?.call();
  }

  Future<void> _runMutation(
    Future<void> Function() action, {
    required String successMessage,
  }) async {
    final bool succeeded = await runAdminAction(
      context,
      action,
      successMessage: successMessage,
    );
    if (succeeded && mounted) {
      _didChange();
    }
  }

  Future<void> _openForm([AdminAnnouncement? announcement]) async {
    final _AnnouncementFormData? data = await showDialog<_AnnouncementFormData>(
      context: context,
      builder: (_) => _AnnouncementFormDialog(announcement: announcement),
    );
    if (data == null || !mounted) {
      return;
    }

    await _runMutation(() async {
      if (announcement == null) {
        await _service.createAnnouncement(
          title: data.title,
          content: data.content,
          isPinned: data.isPinned,
          isPublished: data.isPublished,
        );
      } else {
        await _service.updateAnnouncement(
          announcement.id,
          title: data.title,
          content: data.content,
          isPinned: data.isPinned,
          isPublished: data.isPublished,
        );
      }
    }, successMessage: announcement == null ? '公告已新增' : '公告已更新');
  }

  Future<void> _togglePinned(AdminAnnouncement announcement) async {
    final bool pinning = !announcement.isPinned;
    final bool confirmed = await showAdminConfirm(
      context,
      title: pinning ? '置顶公告' : '取消置顶',
      content: pinning
          ? '确定置顶“${announcement.title}”吗？'
          : '确定取消置顶“${announcement.title}”吗？',
      confirmLabel: pinning ? '置顶' : '取消置顶',
    );
    if (!confirmed || !mounted) {
      return;
    }

    await _runMutation(() async {
      await _service.updateAnnouncement(announcement.id, isPinned: pinning);
    }, successMessage: pinning ? '公告已置顶' : '已取消置顶');
  }

  Future<void> _togglePublished(AdminAnnouncement announcement) async {
    final bool publishing = !announcement.isPublished;
    final bool confirmed = await showAdminConfirm(
      context,
      title: publishing ? '发布公告' : '转为草稿',
      content: publishing
          ? '确定发布“${announcement.title}”吗？发布后用户可以看到该公告。'
          : '确定将“${announcement.title}”转为草稿吗？转为草稿后用户不可见。',
      confirmLabel: publishing ? '发布' : '转为草稿',
    );
    if (!confirmed || !mounted) {
      return;
    }

    await _runMutation(() async {
      await _service.updateAnnouncement(
        announcement.id,
        isPublished: publishing,
      );
    }, successMessage: publishing ? '公告已发布' : '公告已转为草稿');
  }

  Future<void> _delete(AdminAnnouncement announcement) async {
    final bool confirmed = await showAdminConfirm(
      context,
      title: '删除公告',
      content: '确定删除“${announcement.title}”吗？删除后不可恢复。',
      confirmLabel: '删除',
    );
    if (!confirmed || !mounted) {
      return;
    }

    await _runMutation(
      () => _service.deleteAnnouncement(announcement.id),
      successMessage: '公告已删除',
    );
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return Scaffold(
      body: AdminPagedList<AdminAnnouncement>(
        reloadToken: _reloadToken,
        loader: (int page, int pageSize) =>
            _service.fetchAnnouncements(page: page, pageSize: pageSize),
        emptyIcon: Icons.campaign_outlined,
        emptyTitle: '暂无公告',
        emptySubtitle: '点击右下角新增公告',
        itemBuilder: (BuildContext context, AdminAnnouncement announcement) {
          return _announcementCard(announcement);
        },
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => _openForm(),
        icon: const Icon(Icons.add),
        label: const Text('新增公告'),
      ),
    );
  }

  Widget _announcementCard(AdminAnnouncement announcement) {
    return AdminCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Text(
            announcement.title,
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: AppSizes.spacing8),
          Wrap(
            spacing: AppSizes.spacing8,
            runSpacing: AppSizes.spacing4,
            children: <Widget>[
              if (announcement.isPinned)
                const StatusChip(
                  label: '置顶',
                  foreground: AppColors.secondary,
                  background: AppColors.secondaryLight,
                ),
              StatusChip(
                label: announcement.isPublished ? '已发布' : '草稿',
                foreground: announcement.isPublished
                    ? AppColors.success
                    : AppColors.neutralText,
                background: announcement.isPublished
                    ? AppColors.successLight
                    : AppColors.neutralLight,
              ),
            ],
          ),
          const SizedBox(height: AppSizes.spacing8),
          Text(
            announcement.content,
            maxLines: 3,
            overflow: TextOverflow.ellipsis,
            style: Theme.of(context).textTheme.bodyMedium,
          ),
          const SizedBox(height: AppSizes.spacing8),
          Text(
            '更新于 ${AppDateUtils.formatDateTime(announcement.updatedAt)}',
            style: Theme.of(context).textTheme.bodySmall,
          ),
          if (announcement.publishedAt != null) ...<Widget>[
            const SizedBox(height: AppSizes.spacing4),
            Text(
              '发布于 ${AppDateUtils.formatDateTime(announcement.publishedAt)}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
          const SizedBox(height: AppSizes.spacing4),
          Wrap(
            alignment: WrapAlignment.end,
            spacing: AppSizes.spacing4,
            children: <Widget>[
              TextButton.icon(
                onPressed: () => _openForm(announcement),
                icon: const Icon(Icons.edit_outlined, size: 18),
                label: const Text('编辑'),
              ),
              TextButton(
                onPressed: () => _togglePinned(announcement),
                child: Text(announcement.isPinned ? '取消置顶' : '置顶'),
              ),
              TextButton(
                onPressed: () => _togglePublished(announcement),
                child: Text(announcement.isPublished ? '转为草稿' : '发布'),
              ),
              TextButton(
                style: TextButton.styleFrom(foregroundColor: AppColors.danger),
                onPressed: () => _delete(announcement),
                child: const Text('删除'),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _AnnouncementFormData {
  const _AnnouncementFormData({
    required this.title,
    required this.content,
    required this.isPinned,
    required this.isPublished,
  });

  final String title;
  final String content;
  final bool isPinned;
  final bool isPublished;
}

class _AnnouncementFormDialog extends StatefulWidget {
  const _AnnouncementFormDialog({this.announcement});

  final AdminAnnouncement? announcement;

  @override
  State<_AnnouncementFormDialog> createState() =>
      _AnnouncementFormDialogState();
}

class _AnnouncementFormDialogState extends State<_AnnouncementFormDialog> {
  final GlobalKey<FormState> _formKey = GlobalKey<FormState>();
  late final TextEditingController _titleController;
  late final TextEditingController _contentController;
  late bool _isPinned;
  late bool _isPublished;

  @override
  void initState() {
    super.initState();
    final AdminAnnouncement? announcement = widget.announcement;
    _titleController = TextEditingController(text: announcement?.title ?? '');
    _contentController = TextEditingController(
      text: announcement?.content ?? '',
    );
    _isPinned = announcement?.isPinned ?? false;
    _isPublished = announcement?.isPublished ?? true;
  }

  @override
  void dispose() {
    _titleController.dispose();
    _contentController.dispose();
    super.dispose();
  }

  void _submit() {
    if (_formKey.currentState?.validate() != true) {
      return;
    }
    Navigator.of(context).pop(
      _AnnouncementFormData(
        title: _titleController.text.trim(),
        content: _contentController.text.trim(),
        isPinned: _isPinned,
        isPublished: _isPublished,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(widget.announcement == null ? '新增公告' : '编辑公告'),
      content: SizedBox(
        width: double.maxFinite,
        child: SingleChildScrollView(
          child: Form(
            key: _formKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: <Widget>[
                TextFormField(
                  controller: _titleController,
                  autofocus: true,
                  maxLength: 100,
                  decoration: const InputDecoration(labelText: '标题（必填）'),
                  validator: (String? value) {
                    if (value == null || value.trim().isEmpty) {
                      return '标题不能为空';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: AppSizes.spacing8),
                TextFormField(
                  controller: _contentController,
                  maxLines: 6,
                  decoration: const InputDecoration(
                    labelText: '内容（必填）',
                    alignLabelWithHint: true,
                  ),
                  validator: (String? value) {
                    if (value == null || value.trim().isEmpty) {
                      return '内容不能为空';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: AppSizes.spacing8),
                SwitchListTile(
                  title: const Text('置顶'),
                  subtitle: const Text('在公开公告中优先展示'),
                  contentPadding: EdgeInsets.zero,
                  value: _isPinned,
                  onChanged: (bool value) {
                    setState(() => _isPinned = value);
                  },
                ),
                SwitchListTile(
                  title: const Text('发布'),
                  subtitle: const Text('关闭时保存为草稿'),
                  contentPadding: EdgeInsets.zero,
                  value: _isPublished,
                  onChanged: (bool value) {
                    setState(() => _isPublished = value);
                  },
                ),
              ],
            ),
          ),
        ),
      ),
      actions: <Widget>[
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('取消'),
        ),
        TextButton(onPressed: _submit, child: const Text('保存')),
      ],
    );
  }
}
