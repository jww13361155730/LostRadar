import 'package:material_ui/material_ui.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/utils/date_utils.dart';
import '../../models/admin_models.dart';
import '../../services/admin_service.dart';
import 'admin_shared.dart';

/// 操作日志：按动作、对象类型和操作人分页筛选。
class AdminAuditLogsView extends StatefulWidget {
  const AdminAuditLogsView({super.key, this.onChanged});

  final VoidCallback? onChanged;

  @override
  State<AdminAuditLogsView> createState() => _AdminAuditLogsViewState();
}

class _AdminAuditLogsViewState extends State<AdminAuditLogsView>
    with AutomaticKeepAliveClientMixin<AdminAuditLogsView> {
  // 切换管理端 Tab 时不销毁本视图：筛选条件、滚动位置与已加载分页都保留
  @override
  bool get wantKeepAlive => true;

  static const List<(String?, String)> _actionFilters = <(String?, String)>[
    (null, '全部操作'),
    ('ITEM_PUBLISH', '发布信息'),
    ('ITEM_UPDATE', '编辑信息'),
    ('ITEM_DELETE', '删除信息'),
    ('ITEM_APPROVE', '审核通过'),
    ('ITEM_REJECT', '审核驳回'),
    ('ITEM_TAKEDOWN', '下架信息'),
    ('ITEM_CLOSE', '关闭信息'),
    ('CLAIM_CREATE', '提交认领'),
    ('CLAIM_APPROVE', '同意认领'),
    ('CLAIM_REJECT', '拒绝认领'),
    ('CLAIM_WITHDRAW', '撤回认领'),
    ('CLAIM_COMPLETE', '确认归还'),
    ('CLAIM_CANCEL', '终止认领'),
    ('USER_DISABLE', '禁用用户'),
    ('USER_ENABLE', '启用用户'),
    ('USER_SET_ROLE', '设置角色'),
    ('REPORT_RESOLVE', '处理举报'),
    ('REPORT_DISMISS', '忽略举报'),
    ('CATEGORY_CREATE', '新增分类'),
    ('CATEGORY_UPDATE', '更新分类'),
    ('CATEGORY_DISABLE', '停用分类'),
    ('ANNOUNCEMENT_CREATE', '新增公告'),
    ('ANNOUNCEMENT_UPDATE', '更新公告'),
    ('ANNOUNCEMENT_DELETE', '删除公告'),
  ];

  static const List<(String?, String)> _targetTypeFilters = <(String?, String)>[
    (null, '全部对象'),
    ('USER', '用户'),
    ('ITEM', '信息'),
    ('CLAIM', '认领'),
    ('REPORT', '举报'),
    ('CATEGORY', '分类'),
    ('ANNOUNCEMENT', '公告'),
  ];

  final AdminService _service = AdminService();
  final TextEditingController _operatorController = TextEditingController();

  String? _action;
  String? _targetType;
  int? _operatorId;
  String? _operatorError;
  int _reloadToken = 0;

  @override
  void dispose() {
    _operatorController.dispose();
    super.dispose();
  }

  void _setAction(String? value) {
    if (_action == value) {
      return;
    }
    setState(() {
      _action = value;
      _reloadToken++;
    });
  }

  void _setTargetType(String? value) {
    if (_targetType == value) {
      return;
    }
    setState(() {
      _targetType = value;
      _reloadToken++;
    });
  }

  void _applyOperator() {
    final String value = _operatorController.text.trim();
    final int? operatorId = int.tryParse(value);
    if (operatorId == null || operatorId <= 0) {
      setState(() => _operatorError = '请输入有效的操作人 ID');
      return;
    }
    if (_operatorId == operatorId && _operatorError == null) {
      return;
    }
    setState(() {
      _operatorId = operatorId;
      _operatorError = null;
      _reloadToken++;
    });
  }

  void _clearOperator() {
    if (_operatorId == null &&
        _operatorController.text.isEmpty &&
        _operatorError == null) {
      return;
    }
    _operatorController.clear();
    setState(() {
      _operatorId = null;
      _operatorError = null;
      _reloadToken++;
    });
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return Column(
      children: <Widget>[
        _filterLabel('操作类型'),
        AdminFilterChips(
          options: _actionFilters,
          value: _action,
          onSelected: _setAction,
        ),
        _filterLabel('对象类型'),
        AdminFilterChips(
          options: _targetTypeFilters,
          value: _targetType,
          onSelected: _setTargetType,
        ),
        _operatorFilter(),
        Expanded(
          child: AdminPagedList<AdminAuditLog>(
            reloadToken: _reloadToken,
            loader: (int page, int pageSize) => _service.fetchAuditLogs(
              action: _action,
              targetType: _targetType,
              operatorId: _operatorId,
              page: page,
              pageSize: pageSize,
            ),
            emptyIcon: Icons.history,
            emptyTitle: '暂无操作日志',
            emptySubtitle: '当前筛选条件下没有记录',
            itemBuilder: (BuildContext context, AdminAuditLog log) {
              return _logCard(log);
            },
          ),
        ),
      ],
    );
  }

  Widget _filterLabel(String label) {
    return Container(
      width: double.infinity,
      color: AppColors.surface,
      padding: const EdgeInsets.only(
        left: AppSizes.pagePadding,
        right: AppSizes.pagePadding,
        top: AppSizes.spacing8,
      ),
      child: Text(label, style: Theme.of(context).textTheme.bodySmall),
    );
  }

  Widget _operatorFilter() {
    return Container(
      color: AppColors.surface,
      padding: const EdgeInsets.all(AppSizes.pagePadding),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Expanded(
            child: TextField(
              controller: _operatorController,
              keyboardType: TextInputType.number,
              textInputAction: TextInputAction.search,
              decoration: InputDecoration(
                labelText: '操作人 ID',
                hintText: '输入数字',
                errorText: _operatorError,
                isDense: true,
              ),
              onChanged: (_) {
                if (_operatorError != null) {
                  setState(() => _operatorError = null);
                }
              },
              onSubmitted: (_) => _applyOperator(),
            ),
          ),
          const SizedBox(width: AppSizes.spacing8),
          TextButton(onPressed: _applyOperator, child: const Text('应用')),
          TextButton(onPressed: _clearOperator, child: const Text('清空')),
        ],
      ),
    );
  }

  Widget _logCard(AdminAuditLog log) {
    final String operatorName = log.operatorUsername?.trim() ?? '';
    final String operatorLabel = operatorName.isEmpty ? '系统' : operatorName;
    final String operatorId = log.operatorId == null
        ? ''
        : '（ID ${log.operatorId}）';
    final String targetType = log.targetType ?? '-';
    final String detail = log.detail?.trim() ?? '';

    return AdminCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Expanded(
                child: Text(
                  '操作人：$operatorLabel$operatorId',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
              ),
              const SizedBox(width: AppSizes.spacing8),
              Text(
                AppDateUtils.formatDateTime(log.createdAt),
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ],
          ),
          const SizedBox(height: AppSizes.spacing8),
          Text(
            _actionLabel(log.action),
            style: Theme.of(context).textTheme.bodyMedium
                ?.copyWith(fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: AppSizes.spacing4),
          Text(log.action, style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: AppSizes.spacing8),
          Text(
            '对象：${_targetTypeLabel(log.targetType)}（$targetType） / ID：${log.targetId ?? '-'}',
            style: Theme.of(context).textTheme.bodyMedium,
          ),
          if (detail.isNotEmpty) ...<Widget>[
            const SizedBox(height: AppSizes.spacing8),
            Text(detail, style: Theme.of(context).textTheme.bodyMedium),
          ],
        ],
      ),
    );
  }

  String _actionLabel(String action) {
    switch (action) {
      case 'ITEM_PUBLISH':
        return '发布信息';
      case 'ITEM_UPDATE':
        return '编辑信息';
      case 'ITEM_DELETE':
        return '删除信息';
      case 'ITEM_APPROVE':
        return '审核通过';
      case 'ITEM_REJECT':
        return '审核驳回';
      case 'ITEM_TAKEDOWN':
        return '下架信息';
      case 'ITEM_CLOSE':
        return '关闭信息';
      case 'CLAIM_CREATE':
        return '提交认领';
      case 'CLAIM_APPROVE':
        return '同意认领';
      case 'CLAIM_REJECT':
        return '拒绝认领';
      case 'CLAIM_WITHDRAW':
        return '撤回认领';
      case 'CLAIM_COMPLETE':
        return '确认归还';
      case 'CLAIM_CANCEL':
        return '终止认领';
      case 'USER_DISABLE':
        return '禁用用户';
      case 'USER_ENABLE':
        return '启用用户';
      case 'USER_SET_ROLE':
        return '设置用户角色';
      case 'REPORT_RESOLVE':
        return '处理举报';
      case 'REPORT_DISMISS':
        return '忽略举报';
      case 'CATEGORY_CREATE':
        return '新增分类';
      case 'CATEGORY_UPDATE':
        return '更新分类';
      case 'CATEGORY_DISABLE':
        return '停用分类';
      case 'ANNOUNCEMENT_CREATE':
        return '新增公告';
      case 'ANNOUNCEMENT_UPDATE':
        return '更新公告';
      case 'ANNOUNCEMENT_DELETE':
        return '删除公告';
      default:
        return action;
    }
  }

  String _targetTypeLabel(String? targetType) {
    switch (targetType) {
      case 'USER':
        return '用户';
      case 'ITEM':
        return '信息';
      case 'CLAIM':
        return '认领';
      case 'REPORT':
        return '举报';
      case 'CATEGORY':
        return '分类';
      case 'ANNOUNCEMENT':
        return '公告';
      default:
        return '未指定';
    }
  }
}
