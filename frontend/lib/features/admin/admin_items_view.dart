import 'package:material_ui/material_ui.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/routes/app_routes.dart';
import '../../models/item.dart';
import '../../models/page_result.dart';
import '../../services/admin_service.dart';
import '../../widgets/item_card.dart';
import 'admin_shared.dart';

/// 信息审核：筛选、查看详情、通过、驳回与违规下架。
class AdminItemsView extends StatefulWidget {
  const AdminItemsView({super.key, this.onChanged});

  final VoidCallback? onChanged;

  @override
  State<AdminItemsView> createState() => _AdminItemsViewState();
}

class _AdminItemsViewState extends State<AdminItemsView>
    with AutomaticKeepAliveClientMixin<AdminItemsView> {
  // 切换管理端 Tab 时不销毁本视图：筛选条件、滚动位置与已加载分页都保留
  @override
  bool get wantKeepAlive => true;

  final AdminService _service = AdminService();
  final TextEditingController _keywordController = TextEditingController();

  String? _status;
  String? _itemType;
  String? _keyword;
  int _reloadToken = 0;

  @override
  void dispose() {
    _keywordController.dispose();
    super.dispose();
  }

  Future<PageResult<ItemSummary>> _load(int page, int pageSize) {
    return _service.fetchItems(
      status: _status,
      itemType: _itemType,
      keyword: _keyword,
      page: page,
      pageSize: pageSize,
    );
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

  Future<void> _openDetail(int itemId) async {
    await Navigator.of(context).pushNamed(
      AppRoutes.itemDetail,
      arguments: <String, dynamic>{'itemId': itemId},
    );
    if (mounted) {
      setState(() => _reloadToken++);
    }
  }

  Future<void> _approve(ItemSummary item) async {
    final bool confirmed = await showAdminConfirm(
      context,
      title: '通过审核',
      content: '确定通过「${item.title}」并公开展示吗？',
      confirmLabel: '通过',
    );
    if (!confirmed || !mounted) {
      return;
    }
    final bool success = await runAdminAction(context, () async {
      await _service.approveItem(item.id);
    }, successMessage: '信息已通过审核');
    if (success && mounted) {
      _reload();
    }
  }

  Future<void> _reject(ItemSummary item) async {
    final String? reason = await showAdminTextPrompt(
      context,
      title: '驳回「${item.title}」',
      label: '驳回原因',
      required: true,
    );
    if (reason == null || !mounted) {
      return;
    }
    final bool success = await runAdminAction(context, () async {
      await _service.rejectItem(item.id, reason: reason);
    }, successMessage: '信息已驳回');
    if (success && mounted) {
      _reload();
    }
  }

  Future<void> _takedown(ItemSummary item) async {
    final bool confirmed = await showAdminConfirm(
      context,
      title: '违规下架',
      content: '下架后信息将关闭，进行中的认领也会终止。确定下架「${item.title}」吗？',
      confirmLabel: '下架',
    );
    if (!confirmed || !mounted) {
      return;
    }
    final String? reason = await showAdminTextPrompt(
      context,
      title: '填写下架原因',
      label: '下架原因',
      required: true,
    );
    if (reason == null || !mounted) {
      return;
    }
    final bool success = await runAdminAction(
      context,
      () => _service.takedownItem(item.id, reason: reason),
      successMessage: '信息已下架',
    );
    if (success && mounted) {
      _reload();
    }
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return Column(
      children: <Widget>[
        Container(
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
              hintText: '搜索信息标题',
              prefixIcon: const Icon(Icons.search),
              suffixIcon: IconButton(
                onPressed: _applyKeyword,
                icon: const Icon(Icons.arrow_forward),
                tooltip: '搜索',
              ),
            ),
          ),
        ),
        AdminFilterChips(
          options: const <(String?, String)>[
            (null, '全部状态'),
            ('PENDING', '待审核'),
            ('PUBLISHED', '已发布'),
            ('PROCESSING', '处理中'),
            ('RETURNED', '已归还'),
            ('CLOSED', '已关闭'),
            ('REJECTED', '已驳回'),
          ],
          value: _status,
          onSelected: (String? value) {
            setState(() {
              _status = value;
              _reloadToken++;
            });
          },
        ),
        AdminFilterChips(
          options: const <(String?, String)>[
            (null, '全部类型'),
            ('LOST', '寻物'),
            ('FOUND', '招领'),
          ],
          value: _itemType,
          onSelected: (String? value) {
            setState(() {
              _itemType = value;
              _reloadToken++;
            });
          },
        ),
        Expanded(
          child: AdminPagedList<ItemSummary>(
            loader: _load,
            reloadToken: _reloadToken,
            emptyIcon: Icons.fact_check_outlined,
            emptyTitle: '没有符合条件的信息',
            emptySubtitle: _keyword == null ? null : '可修改关键词或清空筛选后重试',
            itemBuilder: (BuildContext context, ItemSummary item) {
              return Column(
                children: <Widget>[
                  ItemCard(item: item, onTap: () => _openDetail(item.id)),
                  if (_hasActions(item.status)) ...<Widget>[
                    const SizedBox(height: AppSizes.spacing4),
                    AdminCard(
                      child: Wrap(
                        spacing: AppSizes.spacing8,
                        children: <Widget>[
                          if (item.status == 'PENDING') ...<Widget>[
                            ElevatedButton(
                              onPressed: () => _approve(item),
                              child: const Text('通过'),
                            ),
                            OutlinedButton(
                              onPressed: () => _reject(item),
                              child: const Text('驳回'),
                            ),
                          ],
                          if (item.status == 'PUBLISHED' ||
                              item.status == 'PROCESSING')
                            TextButton(
                              onPressed: () => _takedown(item),
                              style: TextButton.styleFrom(
                                foregroundColor: AppColors.danger,
                              ),
                              child: const Text('违规下架'),
                            ),
                        ],
                      ),
                    ),
                  ],
                ],
              );
            },
          ),
        ),
      ],
    );
  }

  bool _hasActions(String status) {
    return status == 'PENDING' ||
        status == 'PUBLISHED' ||
        status == 'PROCESSING';
  }
}
