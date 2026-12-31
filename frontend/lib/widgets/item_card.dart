import 'package:material_ui/material_ui.dart';

import '../core/constants/api_endpoints.dart';
import '../core/constants/app_colors.dart';
import '../core/constants/app_sizes.dart';
import '../core/utils/date_utils.dart';
import '../models/item.dart';
import 'item_cover.dart';
import 'status_chip.dart';

/// 物品卡片（列表 / 搜索 / 首页最新）。
class ItemCard extends StatelessWidget {
  const ItemCard({
    super.key,
    required this.item,
    this.onTap,
    this.onFavoriteTap,
    this.showStatus = true,
  });

  final ItemSummary item;
  final VoidCallback? onTap;
  final VoidCallback? onFavoriteTap;
  final bool showStatus;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: AppColors.surface,
      borderRadius: BorderRadius.circular(AppSizes.radiusCard),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(AppSizes.radiusCard),
        child: Padding(
          padding: const EdgeInsets.all(AppSizes.cardPadding),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              _cover(),
              const SizedBox(width: AppSizes.spacing12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Row(
                      children: <Widget>[
                        Expanded(
                          child: Text(
                            item.title,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: Theme.of(context).textTheme.titleMedium,
                          ),
                        ),
                        if (showStatus) ...<Widget>[
                          const SizedBox(width: AppSizes.spacing8),
                          StatusChip.itemStatus(item.status),
                        ],
                      ],
                    ),
                    const SizedBox(height: AppSizes.spacing8),
                    Row(
                      children: <Widget>[
                        StatusChip.itemType(item.itemType),
                        const SizedBox(width: AppSizes.spacing8),
                        Text(
                          item.category.name,
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      ],
                    ),
                    const SizedBox(height: AppSizes.spacing8),
                    _line(context, Icons.place_outlined, item.location),
                    const SizedBox(height: AppSizes.spacing4),
                    _line(context, Icons.schedule_outlined, AppDateUtils.formatShort(item.eventTime)),
                    const SizedBox(height: AppSizes.spacing8),
                    Row(
                      children: <Widget>[
                        Expanded(
                          child: Text(
                            item.publisher.nickname,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: Theme.of(context).textTheme.bodySmall,
                          ),
                        ),
                        Icon(Icons.visibility_outlined, size: 14, color: AppColors.textSecondary),
                        const SizedBox(width: 2),
                        Text('${item.viewCount}', style: Theme.of(context).textTheme.bodySmall),
                        if (onFavoriteTap != null) ...<Widget>[
                          const SizedBox(width: AppSizes.spacing8),
                          InkWell(
                            onTap: onFavoriteTap,
                            borderRadius: BorderRadius.circular(AppSizes.radiusPill),
                            child: Padding(
                              padding: const EdgeInsets.all(4),
                              child: Icon(
                                item.isFavorited ? Icons.favorite : Icons.favorite_border,
                                size: 18,
                                color: item.isFavorited ? AppColors.danger : AppColors.textSecondary,
                              ),
                            ),
                          ),
                        ],
                      ],
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _cover() {
    return ItemCover(
      imageUrl: ApiEndpoints.resolveMediaUrl(item.coverImage),
      categoryIcon: item.category.icon,
      itemType: item.itemType,
      size: 88,
      borderRadius: BorderRadius.circular(AppSizes.radiusButton),
    );
  }

  Widget _line(BuildContext context, IconData icon, String text) {
    return Row(
      children: <Widget>[
        Icon(icon, size: 14, color: AppColors.textSecondary),
        const SizedBox(width: 4),
        Expanded(
          child: Text(
            text,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: Theme.of(context).textTheme.bodySmall,
          ),
        ),
      ],
    );
  }
}
