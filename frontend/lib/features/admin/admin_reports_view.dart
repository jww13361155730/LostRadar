import 'package:material_ui/material_ui.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/routes/app_routes.dart';
import '../../core/utils/date_utils.dart';
import '../../models/admin_models.dart';
import '../../models/page_result.dart';
import '../../services/admin_service.dart';
import '../../widgets/status_chip.dart';
import 'admin_shared.dart';

/// 举报处理：查看举报内容，下架信息、标记已处理或驳回举报。
class AdminReportsView extends StatefulWidget {
  const AdminReportsView({super.key, this.onChanged});

  final VoidCallback? onChanged;

  @override
  State<AdminReportsView> createState() => _AdminReportsViewState();
}

class _AdminReportsViewState extends State<AdminReportsView>
    with AutomaticKeepAliveClientMixin<AdminReportsView> {
  // 切换管理端 Tab 时不销毁本视图：筛选条件、滚动位置与已加载分页都保留
  @override
  bool get wantKeepAlive => true;

  final AdminService _service = AdminService();

  String? _status;
  int _reloadToken = 0;

  Future<PageResult<AdminReport>> _load(int page, int pageSize) {
    return _service.fetchReports(
      status: _status,
      page: page,
      pageSize: pageSize,
    );
  }

  void _reload() {
    setState(() => _reloadToken++);
    widget.onChanged?.call();
  }

  String _reasonLabel(String reason) {
    switch (reason) {
      case 'FAKE':
        return '虚假信息';
      case 'PROHIBITED':
        return '违禁物品';
      case 'AD':
        return '广告骚扰';
      case 'OTHER':
        return '其他';
      default:
        return reason;
    }
  }

  Future<void> _openItem(int itemId) async {
    await Navigator.of(context).pushNamed(
      AppRoutes.itemDetail,
      arguments: <String, dynamic>{'itemId': itemId},
    );
    if (mounted) {
      setState(() => _reloadToken++);
    }
  }

  Future<void> _handle(AdminReport report, String action) async {
    final bool takedown = action == 'takedown';
    final bool dismiss = action == 'dismiss';
    final String title = takedown
        ? '核实并下架'
        : dismiss
        ? '驳回举报'
        : '标记已处理';
    final String content = takedown
        ? '将下架「${report.item.title}」，并终止其进行中的认领。确定继续吗？'
        : dismiss
        ? '驳回后该举报结束处理，不会影响被举报信息。确定继续吗？'
        : '仅将举报标记为已处理，不下架被举报信息。确定继续吗？';
    final bool confirmed = await showAdminConfirm(
      context,
      title: title,
      content: content,
      confirmLabel: takedown ? '下架' : '确定',
    );
    if (!confirmed || !mounted) {
      return;
    }
    final String? note = await showAdminTextPrompt(
      context,
      title: '处理备注',
      label: '处理备注（选填）',
    );
    if (note == null || !mounted) {
      return;
    }
    final String? normalizedNote = note.isEmpty ? null : note;
    final bool success = await runAdminAction(context, () async {
      if (dismiss) {
        await _service.dismissReport(report.id, note: normalizedNote);
      } else {
        await _service.resolveReport(
          report.id,
          action: action,
          note: normalizedNote,
        );
      }
    }, successMessage: dismiss ? '举报已驳回' : '举报已处理');
    if (success && mounted) {
      _reload();
    }
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return Column(
      children: <Widget>[
        AdminFilterChips(
          options: const <(String?, String)>[
            (null, '全部'),
            ('PENDING', '待处理'),
            ('RESOLVED', '已处理'),
            ('DISMISSED', '已驳回'),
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
          child: AdminPagedList<AdminReport>(
            loader: _load,
            reloadToken: _reloadToken,
            emptyIcon: Icons.flag_outlined,
            emptyTitle: '没有符合条件的举报',
            itemBuilder: (BuildContext context, AdminReport report) =>
                _reportCard(report),
          ),
        ),
      ],
    );
  }

  Widget _reportCard(AdminReport report) {
    final bool pending = report.status == 'PENDING';
    return AdminCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  '举报 #${report.id} · ${_reasonLabel(report.reason)}',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
              ),
              _reportStatus(report.status),
            ],
          ),
          const SizedBox(height: AppSizes.spacing12),
          InkWell(
            onTap: () => _openItem(report.item.id),
            child: Padding(
              padding: const EdgeInsets.only(bottom: AppSizes.spacing8),
              child: Row(
                children: <Widget>[
                  Expanded(
                    child: Text(
                      report.item.title,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        color: AppColors.primary,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  ),
                  StatusChip.itemType(report.item.itemType),
                  const SizedBox(width: AppSizes.spacing4),
                  StatusChip.itemStatus(report.item.status),
                ],
              ),
            ),
          ),
          Text('举报人：${report.reporter.nickname}（@${report.reporter.username}）'),
          if (report.description?.isNotEmpty == true) ...<Widget>[
            const SizedBox(height: AppSizes.spacing8),
            Text(report.description!),
          ],
          const SizedBox(height: AppSizes.spacing8),
          Text(
            '提交于 ${AppDateUtils.formatDateTime(report.createdAt)}',
            style: Theme.of(context).textTheme.bodySmall,
          ),
          if (!pending) ...<Widget>[
            const SizedBox(height: AppSizes.spacing8),
            Text(
              '处理时间：${AppDateUtils.formatDateTime(report.handledAt)}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            if (report.handleNote?.isNotEmpty == true)
              Text(
                '处理备注：${report.handleNote}',
                style: Theme.of(context).textTheme.bodySmall,
              ),
          ],
          if (pending) ...<Widget>[
            const SizedBox(height: AppSizes.spacing8),
            Wrap(
              spacing: AppSizes.spacing8,
              children: <Widget>[
                TextButton(
                  onPressed: () => _handle(report, 'takedown'),
                  style: TextButton.styleFrom(
                    foregroundColor: AppColors.danger,
                  ),
                  child: const Text('核实并下架'),
                ),
                TextButton(
                  onPressed: () => _handle(report, 'ignore'),
                  child: const Text('标记已处理'),
                ),
                TextButton(
                  onPressed: () => _handle(report, 'dismiss'),
                  child: const Text('驳回举报'),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }

  Widget _reportStatus(String status) {
    switch (status) {
      case 'PENDING':
        return const StatusChip(
          label: '待处理',
          foreground: AppColors.warning,
          background: AppColors.warningLight,
        );
      case 'RESOLVED':
        return const StatusChip(
          label: '已处理',
          foreground: AppColors.success,
          background: AppColors.successLight,
        );
      case 'DISMISSED':
        return const StatusChip(
          label: '已驳回',
          foreground: AppColors.neutralText,
          background: AppColors.neutralLight,
        );
      default:
        return StatusChip(
          label: status,
          foreground: AppColors.neutralText,
          background: AppColors.neutralLight,
        );
    }
  }
}
