import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/api_endpoints.dart';
import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/network/api_exception.dart';
import '../../core/routes/app_routes.dart';
import '../../core/utils/date_utils.dart';
import '../../models/item.dart';
import '../../models/match_result.dart';
import '../../providers/auth_provider.dart';
import '../../services/item_service.dart';
import '../../services/report_service.dart';
import '../../widgets/app_snackbar.dart';
import '../../widgets/error_view.dart';
import '../../widgets/item_cover.dart';
import '../../widgets/loading_view.dart';
import '../../widgets/match_card.dart';
import '../../widgets/status_chip.dart';

/// 详情页（docs/05 §4 #8）：图片、信息、描述、联系方式、收藏、可能匹配。
class ItemDetailPage extends StatefulWidget {
  const ItemDetailPage({super.key, required this.itemId});

  final int itemId;

  @override
  State<ItemDetailPage> createState() => _ItemDetailPageState();
}

class _ItemDetailPageState extends State<ItemDetailPage> {
  final ItemService _service = ItemService();
  final ReportService _reportService = ReportService();
  /// 举报说明输入框：由页面持有并统一释放，避免弹层退场动画期间被销毁导致断言失败。
  final TextEditingController _reportNoteController = TextEditingController();

  ItemDetail? _detail;
  ItemMatchesResult? _matches;
  bool _isLoading = true;
  bool _favoriteBusy = false;
  String? _error;
  int _imageIndex = 0;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _reportNoteController.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final ItemDetail detail = await _service.fetchDetail(widget.itemId);
      if (!mounted) {
        return;
      }
      setState(() {
        _detail = detail;
        _isLoading = false;
      });
      _loadMatches(detail);
    } on ApiException catch (exception) {
      if (!mounted) {
        return;
      }
      setState(() {
        _error = exception.friendlyMessage;
        _isLoading = false;
      });
    }
  }

  Future<void> _loadMatches(ItemDetail detail) async {
    if (detail.matchHint?.hasMatch != true) {
      return;
    }
    try {
      final ItemMatchesResult result = await _service.fetchMatches(widget.itemId);
      if (mounted) {
        setState(() => _matches = result);
      }
    } on ApiException {
      // 匹配是只读推荐，失败不影响详情展示
    }
  }

  /// 收藏连点节流（300ms）：`_favoriteBusy` 只挡请求进行中的点击，请求返回后的连续点击仍需拦一层。
  DateTime? _lastFavoriteTapAt;

  Future<void> _toggleFavorite() async {
    final DateTime now = DateTime.now();
    final DateTime? lastTap = _lastFavoriteTapAt;
    if (lastTap != null && now.difference(lastTap) < const Duration(milliseconds: 300)) {
      return;
    }
    _lastFavoriteTapAt = now;
    final ItemDetail? detail = _detail;
    if (detail == null || _favoriteBusy) {
      return;
    }
    if (!context.read<AuthProvider>().isLoggedIn) {
      AppSnackbar.show(context, '请先登录后再收藏');
      return;
    }
    setState(() => _favoriteBusy = true);
    try {
      if (detail.isFavorited) {
        await _service.removeFavorite(detail.id);
      } else {
        await _service.addFavorite(detail.id);
      }
      if (!mounted) {
        return;
      }
      setState(() {
        _detail = detail.copyWith(isFavorited: !detail.isFavorited);
      });
      AppSnackbar.success(context, detail.isFavorited ? '已取消收藏' : '已加入收藏');
    } on ApiException catch (exception) {
      if (mounted) {
        AppSnackbar.error(context, exception.friendlyMessage);
      }
    } finally {
      if (mounted) {
        setState(() => _favoriteBusy = false);
      }
    }
  }

  void _openDetail(int itemId) {
    Navigator.of(context).pushReplacementNamed(
      AppRoutes.itemDetail,
      arguments: <String, dynamic>{'itemId': itemId},
    );
  }

  void _requireLogin() {
    AppSnackbar.show(context, '请先登录');
    Navigator.of(context).pushNamed(AppRoutes.login);
  }

  /// 举报弹层：选理由（必选）+ 补充说明（选填）→ 调 `POST /items/{id}/reports`。
  Future<void> _report(ItemDetail detail) async {
    String reason = 'FAKE';
    bool submitting = false;
    String? errorText;
    _reportNoteController.clear();

    final bool? submitted = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (BuildContext sheetContext) {
        return StatefulBuilder(
          builder: (BuildContext context, void Function(void Function()) setSheetState) {
            return Padding(
              padding: EdgeInsets.only(
                left: AppSizes.pagePadding,
                right: AppSizes.pagePadding,
                top: AppSizes.pagePadding,
                bottom: MediaQuery.of(context).viewInsets.bottom + AppSizes.pagePadding,
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text('举报该信息', style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: AppSizes.spacing8),
                  Text(
                    '举报理由（必选）',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                  ...ReportService.reasons.entries.map((MapEntry<String, String> entry) {
                    final bool selected = reason == entry.key;
                    return InkWell(
                      onTap: submitting
                          ? null
                          : () => setSheetState(() => reason = entry.key),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(vertical: 10),
                        child: Row(
                          children: <Widget>[
                            Icon(
                              selected
                                  ? Icons.radio_button_checked
                                  : Icons.radio_button_unchecked,
                              size: 20,
                              color: selected ? AppColors.primary : AppColors.textSecondary,
                            ),
                            const SizedBox(width: AppSizes.spacing8),
                            Text(entry.value),
                          ],
                        ),
                      ),
                    );
                  }),
                  TextField(
                    controller: _reportNoteController,
                    maxLength: 500,
                    maxLines: 2,
                    decoration: const InputDecoration(
                      labelText: '补充说明（选填）',
                      hintText: '例如：该信息与实际情况不符',
                    ),
                  ),
                  const SizedBox(height: AppSizes.spacing8),
                  if (errorText != null) ...<Widget>[
                    // 错误直接显示在弹层内（Snackbar 会被弹层盖住，用户看不到）
                    Text(
                      errorText!,
                      style: const TextStyle(fontSize: 13, color: AppColors.danger),
                    ),
                    const SizedBox(height: AppSizes.spacing8),
                  ],
                  Row(
                    children: <Widget>[
                      Expanded(
                        child: OutlinedButton(
                          onPressed: submitting
                              ? null
                              : () => Navigator.of(sheetContext).pop(false),
                          child: const Text('取消'),
                        ),
                      ),
                      const SizedBox(width: AppSizes.spacing12),
                      Expanded(
                        child: ElevatedButton(
                          onPressed: submitting
                              ? null
                              : () async {
                                  setSheetState(() {
                                    submitting = true;
                                    errorText = null;
                                  });
                                  try {
                                    await _reportService.submitReport(
                                      detail.id,
                                      reason,
                                      description: _reportNoteController.text,
                                    );
                                    if (sheetContext.mounted) {
                                      Navigator.of(sheetContext).pop(true);
                                    }
                                  } on ApiException catch (exception) {
                                    if (!sheetContext.mounted) {
                                      return;
                                    }
                                    setSheetState(() {
                                      submitting = false;
                                      errorText = exception.friendlyMessage;
                                    });
                                  }
                                },
                          child: Text(submitting ? '提交中…' : '提交举报'),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            );
          },
        );
      },
    );

    if (submitted == true && mounted) {
      AppSnackbar.success(context, '举报已提交，管理员会尽快处理');
    }
  }

  @override
  Widget build(BuildContext context) {
    final ItemDetail? detail = _detail;
    final AuthProvider auth = context.watch<AuthProvider>();
    // 举报入口（docs/01 权限矩阵：普通用户可举报）：
    // 仅已登录、不是自己的信息、且信息处于公开可见（PUBLISHED）时提供。
    final bool canReport = detail != null &&
        auth.isLoggedIn &&
        detail.publisher.id != auth.currentUser?.id &&
        detail.status == 'PUBLISHED';
    return Scaffold(
      appBar: AppBar(
        title: const Text('详情'),
        actions: <Widget>[
          if (canReport)
            IconButton(
              tooltip: '举报该信息',
              icon: const Icon(Icons.flag_outlined),
              onPressed: () => _report(detail),
            ),
        ],
      ),
      body: _buildBody(),
      bottomNavigationBar: _buildBottomBar(),
    );
  }

  Widget _buildBody() {
    if (_isLoading) {
      return const LoadingView();
    }
    final ItemDetail? detail = _detail;
    if (detail == null) {
      return ErrorView(message: _error ?? '加载失败，请稍后重试', onRetry: _load);
    }

    return ListView(
      children: <Widget>[
        _imageArea(detail),
        Padding(
          padding: const EdgeInsets.all(AppSizes.pagePadding),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Wrap(
                spacing: AppSizes.spacing8,
                runSpacing: AppSizes.spacing4,
                children: <Widget>[
                  StatusChip.itemType(detail.itemType),
                  StatusChip.itemStatus(detail.status),
                  if (detail.matchHint?.hasMatch == true) StatusChip.matchHint(),
                ],
              ),
              const SizedBox(height: AppSizes.spacing12),
              Text(detail.title, style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: AppSizes.spacing8),
              Text(
                '${AppDateUtils.relative(detail.createdAt)} · ${detail.viewCount} 次浏览',
                style: Theme.of(context).textTheme.bodySmall,
              ),
              const SizedBox(height: AppSizes.spacing16),
              _infoCard(detail),
              if (detail.myClaimStatus != null) ...<Widget>[
                const SizedBox(height: AppSizes.spacing16),
                Row(
                  children: <Widget>[
                    Text('我的认领：', style: Theme.of(context).textTheme.bodyMedium),
                    StatusChip.claimStatus(detail.myClaimStatus!),
                  ],
                ),
              ],
              if (detail.rejectReason != null && detail.rejectReason!.isNotEmpty) ...<Widget>[
                const SizedBox(height: AppSizes.spacing16),
                _notice(
                  Icons.info_outline,
                  '驳回原因：${detail.rejectReason}',
                  AppColors.dangerLight,
                  AppColors.danger,
                ),
              ],
              if (detail.description.isNotEmpty) ...<Widget>[
                const SizedBox(height: AppSizes.spacing24),
                _sectionTitle('物品描述'),
                const SizedBox(height: AppSizes.spacing8),
                Text(detail.description, style: Theme.of(context).textTheme.bodyMedium),
              ],
              const SizedBox(height: AppSizes.spacing24),
              _sectionTitle('联系方式'),
              const SizedBox(height: AppSizes.spacing8),
              Text(detail.contact, style: Theme.of(context).textTheme.bodyMedium),
              if (_matches != null && _matches!.candidates.isNotEmpty) ...<Widget>[
                const SizedBox(height: AppSizes.spacing24),
                _sectionTitle('可能匹配'),
                const SizedBox(height: AppSizes.spacing4),
                Text(_matches!.disclaimer, style: Theme.of(context).textTheme.bodySmall),
                const SizedBox(height: AppSizes.spacing8),
                ..._matches!.candidates.map(
                  (MatchCandidate candidate) => Padding(
                    padding: const EdgeInsets.only(bottom: AppSizes.spacing8),
                    child: MatchCard(
                      candidate: candidate.item,
                      score: candidate.score,
                      reasons: candidate.reasons,
                      onTap: () => _openDetail(candidate.item.id),
                    ),
                  ),
                ),
              ],
              const SizedBox(height: AppSizes.spacing24),
            ],
          ),
        ),
      ],
    );
  }

  Widget _imageArea(ItemDetail detail) {
    if (detail.images.isEmpty) {
      // 没有图库图片时退回封面：有图显真图、无图显分类插画、加载失败可点击重试。
      return ItemCover(
        imageUrl: ApiEndpoints.resolveMediaUrl(detail.coverImage),
        categoryIcon: detail.category.icon,
        itemType: detail.itemType,
        width: double.infinity,
        height: 220,
      );
    }

    return SizedBox(
      height: 240,
      child: Stack(
        children: <Widget>[
          PageView.builder(
            itemCount: detail.images.length,
            onPageChanged: (int index) => setState(() => _imageIndex = index),
            itemBuilder: (BuildContext context, int index) {
              return ItemCover(
                imageUrl: ApiEndpoints.resolveMediaUrl(detail.images[index].filePath),
                categoryIcon: detail.category.icon,
                itemType: detail.itemType,
                width: double.infinity,
                height: 240,
              );
            },
          ),
          Positioned(
            right: AppSizes.spacing12,
            bottom: AppSizes.spacing12,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: AppSizes.spacing8, vertical: 2),
              decoration: BoxDecoration(
                color: AppColors.textPrimary.withValues(alpha: 0.6),
                borderRadius: BorderRadius.circular(AppSizes.radiusPill),
              ),
              child: Text(
                '${_imageIndex + 1}/${detail.images.length}',
                style: const TextStyle(fontSize: AppSizes.captionFontSize, color: Colors.white),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _infoCard(ItemDetail detail) {
    return Container(
      padding: const EdgeInsets.all(AppSizes.cardPadding),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppSizes.radiusCard),
      ),
      child: Column(
        children: <Widget>[
          _infoRow(Icons.category_outlined, '分类', detail.category.name),
          _infoRow(Icons.place_outlined, '地点', detail.location),
          _infoRow(Icons.schedule_outlined, '事件时间', AppDateUtils.formatDateTime(detail.eventTime)),
          _infoRow(Icons.person_outline, '发布者', detail.publisher.nickname),
          if (detail.returnedAt != null)
            _infoRow(Icons.check_circle_outline, '归还时间', AppDateUtils.formatDateTime(detail.returnedAt)),
        ],
      ),
    );
  }

  Widget _infoRow(IconData icon, String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Icon(icon, size: 16, color: AppColors.textSecondary),
          const SizedBox(width: AppSizes.spacing8),
          SizedBox(
            width: 64,
            child: Text(label, style: Theme.of(context).textTheme.bodySmall),
          ),
          Expanded(
            child: Text(value, style: Theme.of(context).textTheme.bodyMedium),
          ),
        ],
      ),
    );
  }

  Widget _notice(IconData icon, String text, Color background, Color foreground) {
    return Container(
      padding: const EdgeInsets.all(AppSizes.spacing12),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(AppSizes.radiusCard),
      ),
      child: Row(
        children: <Widget>[
          Icon(icon, size: 18, color: foreground),
          const SizedBox(width: AppSizes.spacing8),
          Expanded(
            child: Text(text, style: TextStyle(fontSize: AppSizes.bodyFontSize, color: foreground)),
          ),
        ],
      ),
    );
  }

  Widget _sectionTitle(String title) {
    return Text(title, style: Theme.of(context).textTheme.titleMedium);
  }

  Widget? _buildBottomBar() {
    final ItemDetail? detail = _detail;
    if (detail == null) {
      return null;
    }
    final AuthProvider auth = context.watch<AuthProvider>();
    final bool isOwner = auth.currentUser?.id == detail.publisher.id;
    final bool hasActiveClaim =
        detail.myClaimStatus == 'PENDING' || detail.myClaimStatus == 'APPROVED';
    final bool canClaim =
        !isOwner && detail.status == 'PUBLISHED' && !hasActiveClaim;

    return SafeArea(
      child: Container(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSizes.pagePadding,
          vertical: AppSizes.spacing8,
        ),
        decoration: const BoxDecoration(
          color: AppColors.surface,
          border: Border(top: BorderSide(color: AppColors.border, width: 0.5)),
        ),
        child: Row(
          children: <Widget>[
            InkWell(
              onTap: _toggleFavorite,
              borderRadius: BorderRadius.circular(AppSizes.radiusButton),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: AppSizes.spacing8, vertical: 4),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: <Widget>[
                    Icon(
                      detail.isFavorited ? Icons.favorite : Icons.favorite_border,
                      color: detail.isFavorited ? AppColors.danger : AppColors.textSecondary,
                    ),
                    Text(
                      detail.isFavorited ? '已收藏' : '收藏',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(width: AppSizes.spacing12),
            Expanded(
              child: isOwner
                  ? OutlinedButton(
                      onPressed: () async {
                        final Object? result = await Navigator.of(context).pushNamed(
                          AppRoutes.itemEdit,
                          arguments: <String, dynamic>{'itemId': detail.id},
                        );
                        if (result == true && mounted) {
                          _load();
                        }
                      },
                      child: const Text('编辑信息'),
                    )
                  : ElevatedButton(
                      onPressed: canClaim
                          ? () async {
                              if (!auth.isLoggedIn) {
                                _requireLogin();
                                return;
                              }
                              final Object? result = await Navigator.of(context).pushNamed(
                                AppRoutes.claimCreate,
                                arguments: <String, dynamic>{
                                  'itemId': detail.id,
                                  'itemTitle': detail.title,
                                },
                              );
                              if (result == true && mounted) {
                                _load();
                              }
                            }
                          : null,
                      child: Text(
                        hasActiveClaim
                            ? '已提交申请'
                            : (detail.status == 'PUBLISHED' ? '申请认领' : '当前不可认领'),
                      ),
                    ),
            ),
          ],
        ),
      ),
    );
  }
}
