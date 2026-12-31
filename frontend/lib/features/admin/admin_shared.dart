import 'package:material_ui/material_ui.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/network/api_exception.dart';
import '../../models/page_result.dart';
import '../../widgets/app_snackbar.dart';
import '../../widgets/empty_state.dart';
import '../../widgets/error_view.dart';
import '../../widgets/loading_view.dart';

/// 管理列表共用卡片。
class AdminCard extends StatelessWidget {
  const AdminCard({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(AppSizes.cardPadding),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppSizes.radiusCard),
      ),
      child: child,
    );
  }
}

/// 横向筛选 Chip，null 表示“全部”。
class AdminFilterChips extends StatelessWidget {
  const AdminFilterChips({
    super.key,
    required this.options,
    required this.value,
    required this.onSelected,
  });

  final List<(String?, String)> options;
  final String? value;
  final ValueChanged<String?> onSelected;

  @override
  Widget build(BuildContext context) {
    return Container(
      color: AppColors.surface,
      padding: const EdgeInsets.symmetric(
        horizontal: AppSizes.pagePadding,
        vertical: AppSizes.spacing8,
      ),
      child: SizedBox(
        height: 36,
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          itemCount: options.length,
          separatorBuilder: (_, _) => const SizedBox(width: AppSizes.spacing8),
          itemBuilder: (BuildContext context, int index) {
            final (String?, String) option = options[index];
            return ChoiceChip(
              label: Text(option.$2),
              selected: value == option.$1,
              onSelected: (_) => onSelected(option.$1),
            );
          },
        ),
      ),
    );
  }
}

/// 管理端通用分页列表：首屏加载、错误重试、下拉刷新、滚动加载下一页。
class AdminPagedList<T> extends StatefulWidget {
  const AdminPagedList({
    super.key,
    required this.loader,
    required this.itemBuilder,
    required this.emptyIcon,
    required this.emptyTitle,
    this.emptySubtitle,
    this.reloadToken = 0,
    this.pageSize = 10,
  });

  final Future<PageResult<T>> Function(int page, int pageSize) loader;
  final Widget Function(BuildContext context, T item) itemBuilder;
  final IconData emptyIcon;
  final String emptyTitle;
  final String? emptySubtitle;
  final int reloadToken;
  final int pageSize;

  @override
  State<AdminPagedList<T>> createState() => _AdminPagedListState<T>();
}

class _AdminPagedListState<T> extends State<AdminPagedList<T>> {
  final ScrollController _scrollController = ScrollController();
  final List<T> _items = <T>[];

  int _page = 0;
  int _total = 0;
  int _requestGeneration = 0;
  bool _isLoading = false;
  bool _isLoadingMore = false;
  String? _error;
  String? _loadMoreError;

  @override
  void initState() {
    super.initState();
    _scrollController.addListener(_onScroll);
    _refresh();
  }

  @override
  void didUpdateWidget(covariant AdminPagedList<T> oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.reloadToken != widget.reloadToken) {
      _refresh();
    }
  }

  @override
  void dispose() {
    _requestGeneration++;
    _scrollController.dispose();
    super.dispose();
  }

  void _onScroll() {
    if (_scrollController.position.pixels >=
        _scrollController.position.maxScrollExtent - 200) {
      _loadMore();
    }
  }

  Future<void> _refresh() async {
    final int generation = ++_requestGeneration;
    if (mounted) {
      setState(() {
        _isLoading = true;
        _error = null;
        _loadMoreError = null;
      });
    }
    try {
      final PageResult<T> result = await widget.loader(1, widget.pageSize);
      if (!mounted || generation != _requestGeneration) {
        return;
      }
      setState(() {
        _items
          ..clear()
          ..addAll(result.items);
        _page = result.page;
        _total = result.total;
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

  Future<void> _loadMore() async {
    if (_isLoading || _isLoadingMore || _items.length >= _total) {
      return;
    }
    final int generation = _requestGeneration;
    setState(() {
      _isLoadingMore = true;
      _loadMoreError = null;
    });
    try {
      final PageResult<T> result = await widget.loader(
        _page + 1,
        widget.pageSize,
      );
      if (!mounted || generation != _requestGeneration) {
        return;
      }
      setState(() {
        _items.addAll(result.items);
        _page = result.page;
        _total = result.total;
        _isLoadingMore = false;
      });
    } on ApiException catch (exception) {
      if (!mounted || generation != _requestGeneration) {
        return;
      }
      setState(() {
        _loadMoreError = exception.friendlyMessage;
        _isLoadingMore = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_items.isEmpty) {
      if (_isLoading) {
        return const LoadingView();
      }
      if (_error != null) {
        return ErrorView(message: _error!, onRetry: _refresh);
      }
      return EmptyState(
        icon: widget.emptyIcon,
        title: widget.emptyTitle,
        subtitle: widget.emptySubtitle,
      );
    }

    return RefreshIndicator(
      onRefresh: _refresh,
      child: ListView.separated(
        controller: _scrollController,
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(AppSizes.pagePadding),
        itemCount: _items.length + 1,
        separatorBuilder: (_, _) => const SizedBox(height: AppSizes.spacing8),
        itemBuilder: (BuildContext context, int index) {
          if (index == _items.length) {
            return _footer();
          }
          return widget.itemBuilder(context, _items[index]);
        },
      ),
    );
  }

  Widget _footer() {
    if (_isLoadingMore) {
      return const Padding(
        padding: EdgeInsets.all(AppSizes.spacing12),
        child: Center(
          child: SizedBox(
            width: 20,
            height: 20,
            child: CircularProgressIndicator(strokeWidth: 2),
          ),
        ),
      );
    }
    if (_loadMoreError != null) {
      return Center(
        child: TextButton(onPressed: _loadMore, child: Text('加载失败，点击重试')),
      );
    }
    return Padding(
      padding: const EdgeInsets.all(AppSizes.spacing12),
      child: Center(
        child: Text(
          '共 $_total 条',
          style: Theme.of(context).textTheme.bodySmall,
        ),
      ),
    );
  }
}

/// 二次确认。
Future<bool> showAdminConfirm(
  BuildContext context, {
  required String title,
  required String content,
  String confirmLabel = '确定',
}) async {
  final bool? confirmed = await showDialog<bool>(
    context: context,
    builder: (BuildContext context) => AlertDialog(
      title: Text(title),
      content: Text(content),
      actions: <Widget>[
        TextButton(
          onPressed: () => Navigator.of(context).pop(false),
          child: const Text('取消'),
        ),
        TextButton(
          onPressed: () => Navigator.of(context).pop(true),
          child: Text(confirmLabel),
        ),
      ],
    ),
  );
  return confirmed == true;
}

/// 驳回、下架、处理备注等单字段输入。
///
/// 返回 null 表示取消；可选字段确认留空时返回空字符串，便于区分两种操作。
Future<String?> showAdminTextPrompt(
  BuildContext context, {
  required String title,
  required String label,
  bool required = false,
  int maxLength = 255,
}) {
  return showDialog<String>(
    context: context,
    builder: (_) => _AdminTextPromptDialog(
      title: title,
      label: label,
      required: required,
      maxLength: maxLength,
    ),
  );
}

class _AdminTextPromptDialog extends StatefulWidget {
  const _AdminTextPromptDialog({
    required this.title,
    required this.label,
    required this.required,
    required this.maxLength,
  });

  final String title;
  final String label;
  final bool required;
  final int maxLength;

  @override
  State<_AdminTextPromptDialog> createState() => _AdminTextPromptDialogState();
}

class _AdminTextPromptDialogState extends State<_AdminTextPromptDialog> {
  final TextEditingController _controller = TextEditingController();
  final GlobalKey<FormState> _formKey = GlobalKey<FormState>();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _submit() {
    if (_formKey.currentState?.validate() != true) {
      return;
    }
    final String value = _controller.text.trim();
    Navigator.of(context).pop(value);
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(widget.title),
      content: Form(
        key: _formKey,
        child: TextFormField(
          controller: _controller,
          autofocus: true,
          maxLength: widget.maxLength,
          maxLines: 3,
          decoration: InputDecoration(labelText: widget.label),
          validator: (String? value) {
            if (widget.required && (value == null || value.trim().isEmpty)) {
              return '${widget.label}不能为空';
            }
            return null;
          },
        ),
      ),
      actions: <Widget>[
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('取消'),
        ),
        TextButton(onPressed: _submit, child: const Text('确定')),
      ],
    );
  }
}

/// 操作成功后的统一反馈；失败时返回 false 并显示后端文案。
Future<bool> runAdminAction(
  BuildContext context,
  Future<void> Function() action, {
  required String successMessage,
}) async {
  try {
    await action();
  } on ApiException catch (exception) {
    if (context.mounted) {
      AppSnackbar.error(context, exception.friendlyMessage);
    }
    return false;
  }
  if (context.mounted) {
    AppSnackbar.success(context, successMessage);
  }
  return true;
}
