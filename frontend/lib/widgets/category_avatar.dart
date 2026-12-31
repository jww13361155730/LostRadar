import 'package:material_ui/material_ui.dart';

import '../core/constants/app_colors.dart';
import '../core/constants/app_sizes.dart';
import '../models/category.dart';

/// 分类圆形图标（首页横向分类列表）。
class CategoryAvatar extends StatelessWidget {
  const CategoryAvatar({
    super.key,
    required this.category,
    this.size = 48,
    this.onTap,
  });

  final Category category;
  final double size;
  final VoidCallback? onTap;

  static IconData iconOf(String? icon) {
    switch (icon) {
      case 'devices':
        return Icons.devices_outlined;
      case 'badge':
        return Icons.badge_outlined;
      case 'wallet':
        return Icons.account_balance_wallet_outlined;
      case 'menu_book':
        return Icons.menu_book_outlined;
      case 'checkroom':
        return Icons.checkroom_outlined;
      case 'category':
        return Icons.category_outlined;
      default:
        return Icons.category_outlined;
    }
  }

  @override
  Widget build(BuildContext context) {
    final Widget content = Column(
      mainAxisSize: MainAxisSize.min,
      children: <Widget>[
        Container(
          width: size,
          height: size,
          decoration: const BoxDecoration(
            color: AppColors.primaryLight,
            shape: BoxShape.circle,
          ),
          child: Icon(iconOf(category.icon), color: AppColors.primary, size: size * 0.5),
        ),
        const SizedBox(height: AppSizes.spacing4),
        Text(
          category.name,
          style: Theme.of(context).textTheme.bodySmall,
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
        ),
        if (category.itemCount > 0)
          Text(
            '${category.itemCount}',
            style: const TextStyle(
              fontSize: AppSizes.captionFontSize,
              color: AppColors.primary,
            ),
          ),
      ],
    );

    if (onTap == null) {
      return content;
    }
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(AppSizes.radiusCard),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
        child: content,
      ),
    );
  }
}
