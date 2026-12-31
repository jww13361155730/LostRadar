import 'package:material_ui/material_ui.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/network/api_exception.dart';
import '../../models/admin_models.dart';
import '../../services/admin_service.dart';
import '../../widgets/empty_state.dart';
import '../../widgets/error_view.dart';
import '../../widgets/loading_view.dart';
import '../../widgets/status_chip.dart';
import 'admin_shared.dart';

/// 分类管理：新增、编辑、启停与删除。
class AdminCategoriesView extends StatefulWidget {
  const AdminCategoriesView({super.key, this.onChanged});

  final VoidCallback? onChanged;

  @override
  State<AdminCategoriesView> createState() => _AdminCategoriesViewState();
}

class _AdminCategoriesViewState extends State<AdminCategoriesView>
    with AutomaticKeepAliveClientMixin<AdminCategoriesView> {
  // 切换管理端 Tab 时不销毁本视图：筛选条件、滚动位置与已加载分页都保留
  @override
  bool get wantKeepAlive => true;

  final AdminService _service = AdminService();
  final List<AdminCategory> _categories = <AdminCategory>[];

  int _requestGeneration = 0;
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final int generation = ++_requestGeneration;
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final List<AdminCategory> categories = await _service.fetchCategories();
      if (!mounted || generation != _requestGeneration) {
        return;
      }
      setState(() {
        _categories
          ..clear()
          ..addAll(categories);
        _isLoading = false;
      });
    } on ApiException catch (exception) {
      if (!mounted || generation != _requestGeneration) {
        return;
      }
      setState(() {
        _error = exception.friendlyMessage;
        _isLoading = false;
      });
    }
  }

  void _didChange() {
    widget.onChanged?.call();
    _load();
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

  Future<void> _openForm([AdminCategory? category]) async {
    final _CategoryFormData? data = await showDialog<_CategoryFormData>(
      context: context,
      builder: (_) => _CategoryFormDialog(category: category),
    );
    if (data == null || !mounted) {
      return;
    }

    await _runMutation(() async {
      if (category == null) {
        await _service.createCategory(
          name: data.name,
          icon: data.icon,
          description: data.description,
          sortOrder: data.sortOrder,
        );
      } else {
        await _service.updateCategory(
          category.id,
          name: data.name,
          icon: data.icon,
          description: data.description,
          sortOrder: data.sortOrder,
        );
      }
    }, successMessage: category == null ? '分类已新增' : '分类已更新');
  }

  Future<void> _toggleActive(AdminCategory category) async {
    final bool enabling = !category.isActive;
    final bool confirmed = await showAdminConfirm(
      context,
      title: enabling ? '启用分类' : '停用分类',
      content: enabling
          ? '确定启用“${category.name}”吗？启用后用户可以选择该分类。'
          : '确定停用“${category.name}”吗？停用后用户新增信息时不能选择该分类。',
      confirmLabel: enabling ? '启用' : '停用',
    );
    if (!confirmed || !mounted) {
      return;
    }

    await _runMutation(() async {
      await _service.updateCategory(category.id, isActive: enabling);
    }, successMessage: enabling ? '分类已启用' : '分类已停用');
  }

  Future<void> _delete(AdminCategory category) async {
    final bool confirmed = await showAdminConfirm(
      context,
      title: '删除分类',
      content: '确定删除“${category.name}”吗？删除后不可恢复；有关联信息时需改用停用。',
      confirmLabel: '删除',
    );
    if (!confirmed || !mounted) {
      return;
    }

    await _runMutation(
      () => _service.deleteCategory(category.id),
      successMessage: '分类已删除',
    );
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return Column(
      children: <Widget>[
        Container(
          width: double.infinity,
          color: AppColors.surface,
          alignment: Alignment.centerRight,
          padding: const EdgeInsets.symmetric(
            horizontal: AppSizes.pagePadding,
            vertical: AppSizes.spacing4,
          ),
          child: TextButton.icon(
            onPressed: () => _openForm(),
            icon: const Icon(Icons.add),
            label: const Text('新增分类'),
          ),
        ),
        Expanded(child: _buildBody()),
      ],
    );
  }

  Widget _buildBody() {
    if (_categories.isEmpty) {
      if (_isLoading) {
        return const LoadingView();
      }
      if (_error != null) {
        return ErrorView(message: _error!, onRetry: _load);
      }
      return RefreshIndicator(
        onRefresh: _load,
        child: LayoutBuilder(
          builder: (BuildContext context, BoxConstraints constraints) {
            return SingleChildScrollView(
              physics: const AlwaysScrollableScrollPhysics(),
              child: SizedBox(
                height: constraints.maxHeight,
                child: const EmptyState(
                  icon: Icons.category_outlined,
                  title: '暂无分类',
                  subtitle: '点击上方新增分类，或下拉刷新',
                ),
              ),
            );
          },
        ),
      );
    }

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(AppSizes.pagePadding),
        itemCount: _categories.length,
        separatorBuilder: (_, _) => const SizedBox(height: AppSizes.spacing8),
        itemBuilder: (BuildContext context, int index) {
          return _categoryCard(_categories[index]);
        },
      ),
    );
  }

  Widget _categoryCard(AdminCategory category) {
    final String description = category.description?.trim() ?? '';
    return AdminCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  category.name,
                  style: Theme.of(context).textTheme.titleMedium,
                ),
              ),
              StatusChip(
                label: category.isActive ? '已启用' : '已停用',
                foreground: category.isActive
                    ? AppColors.success
                    : AppColors.neutralText,
                background: category.isActive
                    ? AppColors.successLight
                    : AppColors.neutralLight,
              ),
            ],
          ),
          const SizedBox(height: AppSizes.spacing8),
          Text(
            description.isEmpty ? '暂无描述' : description,
            style: Theme.of(context).textTheme.bodyMedium,
          ),
          const SizedBox(height: AppSizes.spacing8),
          Text(
            '排序 ${category.sortOrder} · 信息 ${category.itemCount} 条',
            style: Theme.of(context).textTheme.bodySmall,
          ),
          const SizedBox(height: AppSizes.spacing4),
          Wrap(
            alignment: WrapAlignment.end,
            spacing: AppSizes.spacing4,
            children: <Widget>[
              TextButton.icon(
                onPressed: () => _openForm(category),
                icon: const Icon(Icons.edit_outlined, size: 18),
                label: const Text('编辑'),
              ),
              TextButton(
                onPressed: () => _toggleActive(category),
                child: Text(category.isActive ? '停用' : '启用'),
              ),
              TextButton(
                style: TextButton.styleFrom(foregroundColor: AppColors.danger),
                onPressed: () => _delete(category),
                child: const Text('删除'),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _CategoryFormData {
  const _CategoryFormData({
    required this.name,
    required this.icon,
    required this.description,
    required this.sortOrder,
  });

  final String name;
  final String? icon;
  final String? description;
  final int sortOrder;
}

class _CategoryFormDialog extends StatefulWidget {
  const _CategoryFormDialog({this.category});

  final AdminCategory? category;

  @override
  State<_CategoryFormDialog> createState() => _CategoryFormDialogState();
}

class _CategoryFormDialogState extends State<_CategoryFormDialog> {
  final GlobalKey<FormState> _formKey = GlobalKey<FormState>();
  late final TextEditingController _nameController;
  late final TextEditingController _iconController;
  late final TextEditingController _descriptionController;
  late final TextEditingController _sortOrderController;

  @override
  void initState() {
    super.initState();
    final AdminCategory? category = widget.category;
    _nameController = TextEditingController(text: category?.name ?? '');
    _iconController = TextEditingController(text: category?.icon ?? '');
    _descriptionController = TextEditingController(
      text: category?.description ?? '',
    );
    _sortOrderController = TextEditingController(
      text: '${category?.sortOrder ?? 0}',
    );
  }

  @override
  void dispose() {
    _nameController.dispose();
    _iconController.dispose();
    _descriptionController.dispose();
    _sortOrderController.dispose();
    super.dispose();
  }

  String? _optionalText(TextEditingController controller) {
    final String value = controller.text.trim();
    return value.isEmpty ? null : value;
  }

  void _submit() {
    if (_formKey.currentState?.validate() != true) {
      return;
    }
    Navigator.of(context).pop(
      _CategoryFormData(
        name: _nameController.text.trim(),
        icon: _optionalText(_iconController),
        description: _optionalText(_descriptionController),
        sortOrder: int.parse(_sortOrderController.text.trim()),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(widget.category == null ? '新增分类' : '编辑分类'),
      content: SizedBox(
        width: double.maxFinite,
        child: SingleChildScrollView(
          child: Form(
            key: _formKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: <Widget>[
                TextFormField(
                  controller: _nameController,
                  autofocus: true,
                  maxLength: 50,
                  decoration: const InputDecoration(labelText: '名称（必填）'),
                  validator: (String? value) {
                    if (value == null || value.trim().isEmpty) {
                      return '名称不能为空';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: AppSizes.spacing8),
                TextFormField(
                  controller: _iconController,
                  maxLength: 50,
                  decoration: const InputDecoration(
                    labelText: '图标',
                    hintText: '例如 devices、badge、wallet',
                  ),
                ),
                const SizedBox(height: AppSizes.spacing8),
                TextFormField(
                  controller: _descriptionController,
                  maxLength: 200,
                  maxLines: 3,
                  decoration: const InputDecoration(
                    labelText: '描述',
                    alignLabelWithHint: true,
                  ),
                ),
                const SizedBox(height: AppSizes.spacing8),
                TextFormField(
                  controller: _sortOrderController,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(labelText: '排序（整数）'),
                  validator: (String? value) {
                    if (value == null || int.tryParse(value.trim()) == null) {
                      return '请输入有效整数';
                    }
                    return null;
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
