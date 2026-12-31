import 'package:cached_network_image/cached_network_image.dart';
import 'package:material_ui/material_ui.dart';

import '../core/constants/app_colors.dart';
import 'category_avatar.dart';

/// 物品封面（docs/05 §5.3 图片展示规则）。
///
/// 三种状态严格区分，互不冒充：
/// 1. **有真实图片**：显示真实图片；
/// 2. **没有图片**：显示按分类绘制的本地插画（渐变底 + 分类图标），
///    而不是灰色问号块；
/// 3. **图片加载失败**：显示"加载失败"样式并支持点击重试，
///    **绝不**退化成第 2 种样子，避免把真实的网络/文件问题掩盖成"没有图片"。
class ItemCover extends StatefulWidget {
  const ItemCover({
    super.key,
    required this.imageUrl,
    this.categoryIcon,
    this.itemType,
    this.size,
    this.width,
    this.height,
    this.borderRadius,
  });

  /// 已解析成绝对地址的图片 URL；空串表示该物品确实没有图片。
  final String imageUrl;

  /// 分类图标标识（`categories.icon`，如 `devices` / `wallet`），用于选插画配色。
  final String? categoryIcon;

  /// 物品类型（`LOST` / `FOUND`），没有分类信息时用于兜底选择插画。
  final String? itemType;

  /// 正方形尺寸（宽高相同）。与 [width] / [height] 二选一。
  final double? size;
  final double? width;
  final double? height;
  final BorderRadius? borderRadius;

  @override
  State<ItemCover> createState() => _ItemCoverState();
}

class _ItemCoverState extends State<ItemCover> {
  /// 点击重试时递增，作为 Widget key 强制 CachedNetworkImage 重新发起请求。
  int _retryToken = 0;

  Future<void> _retry() async {
    // 先清掉这张图的失败缓存，否则重试仍会立刻复用旧结果。
    await CachedNetworkImage.evictFromCache(widget.imageUrl);
    if (!mounted) {
      return;
    }
    setState(() => _retryToken++);
  }

  @override
  Widget build(BuildContext context) {
    final double? width = widget.size ?? widget.width;
    final double? height = widget.size ?? widget.height;
    final bool compact = (width ?? height ?? 0) < 100;

    final Widget content = widget.imageUrl.isEmpty
        ? _illustration(compact: compact)
        : CachedNetworkImage(
            key: ValueKey<String>('${widget.imageUrl}#$_retryToken'),
            imageUrl: widget.imageUrl,
            fit: BoxFit.cover,
            width: width,
            height: height,
            fadeInDuration: const Duration(milliseconds: 150),
            placeholder: (BuildContext context, String _) => _loading(),
            errorWidget: (BuildContext context, String _, Object _) =>
                _error(compact: compact),
          );

    return ClipRRect(
      borderRadius: widget.borderRadius ?? BorderRadius.zero,
      child: SizedBox(width: width, height: height, child: content),
    );
  }

  /// 分类插画：柔和渐变 + 半透明装饰圆 + 分类图标。
  Widget _illustration({required bool compact}) {
    final _IllustrationStyle style =
        _IllustrationStyle.of(widget.categoryIcon);
    return DecoratedBox(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: style.gradient,
        ),
      ),
      child: Stack(
        fit: StackFit.expand,
        children: <Widget>[
          Positioned(
            right: -14,
            top: -14,
            child: _dot(size: 56, alpha: 0.45),
          ),
          Positioned(
            left: -10,
            bottom: -18,
            child: _dot(size: 44, alpha: 0.28),
          ),
          Center(
            child: Icon(
              _icon,
              size: compact ? 24 : 52,
              color: style.iconColor,
            ),
          ),
        ],
      ),
    );
  }

  Widget _dot({required double size, required double alpha}) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: alpha),
        shape: BoxShape.circle,
      ),
    );
  }

  /// 加载中：插画打底 + 细进度圈，避免闪出一块纯灰。
  Widget _loading() {
    return Stack(
      fit: StackFit.expand,
      children: <Widget>[
        _illustration(compact: false),
        Center(
          child: SizedBox(
            width: 20,
            height: 20,
            child: CircularProgressIndicator(
              strokeWidth: 2,
              color: AppColors.primary.withValues(alpha: 0.7),
            ),
          ),
        ),
      ],
    );
  }

  /// 加载失败：独立样式 + 点击重试，与"没有图片"视觉上明确不同。
  Widget _error({required bool compact}) {
    return Material(
      color: AppColors.neutralLight,
      child: InkWell(
        onTap: _retry,
        child: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: <Widget>[
              Icon(
                Icons.broken_image_outlined,
                size: compact ? 18 : 40,
                color: AppColors.textSecondary,
              ),
              SizedBox(height: compact ? 2 : 6),
              Icon(
                Icons.refresh,
                size: compact ? 12 : 16,
                color: AppColors.primary,
              ),
              if (!compact) ...<Widget>[
                const SizedBox(height: 4),
                const Text(
                  '图片加载失败，点击重试',
                  style: TextStyle(
                    fontSize: 12,
                    color: AppColors.textSecondary,
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  IconData get _icon {
    final String icon = widget.categoryIcon ?? '';
    if (icon.isNotEmpty) {
      return CategoryAvatar.iconOf(icon);
    }
    // 分类信息缺失（首页"最新发布"只返回 5 个字段）时，用物品类型兜底。
    return widget.itemType == 'FOUND'
        ? Icons.volunteer_activism_outlined
        : Icons.search_outlined;
  }
}

/// 分类插画配色：浅色渐变底 + 对应深色图标。
class _IllustrationStyle {
  const _IllustrationStyle(this.gradient, this.iconColor);

  final List<Color> gradient;
  final Color iconColor;

  static _IllustrationStyle of(String? categoryIcon) {
    switch (categoryIcon) {
      case 'devices':
        return const _IllustrationStyle(
          <Color>[Color(0xFFE0EDFF), Color(0xFFBBD6FE)],
          Color(0xFF1D4ED8),
        );
      case 'badge':
        return const _IllustrationStyle(
          <Color>[Color(0xFFEDE9FE), Color(0xFFD8CFFE)],
          Color(0xFF6D28D9),
        );
      case 'wallet':
        return const _IllustrationStyle(
          <Color>[Color(0xFFFEF3C7), Color(0xFFFCE0A2)],
          Color(0xFFB45309),
        );
      case 'menu_book':
        return const _IllustrationStyle(
          <Color>[Color(0xFFD1FAE5), Color(0xFFA9F0D4)],
          Color(0xFF047857),
        );
      case 'checkroom':
        return const _IllustrationStyle(
          <Color>[Color(0xFFFCE7F3), Color(0xFFF9CFE6)],
          Color(0xFFBE185D),
        );
      default:
        return const _IllustrationStyle(
          <Color>[Color(0xFFEAF0F8), Color(0xFFD8E2F0)],
          Color(0xFF475569),
        );
    }
  }
}
