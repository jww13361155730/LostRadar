import 'package:material_ui/material_ui.dart';

import '../core/constants/app_colors.dart';
import '../core/constants/app_sizes.dart';
import '../models/item.dart';

/// 匹配推荐卡片（首页"可能匹配"与详情页共用）。
class MatchCard extends StatelessWidget {
  const MatchCard({
    super.key,
    required this.candidate,
    required this.score,
    this.reasons = const <String>[],
    this.leadingText,
    this.onTap,
  });

  final ItemSummary candidate;
  final int score;
  final List<String> reasons;

  /// 形如"寻物「黑色钱包」"的来源说明（首页使用）。
  final String? leadingText;
  final VoidCallback? onTap;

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
            children: <Widget>[
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    if (leadingText != null) ...<Widget>[
                      Text(leadingText!, style: Theme.of(context).textTheme.bodySmall),
                      const SizedBox(height: 2),
                    ],
                    Text(
                      candidate.title,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    if (reasons.isNotEmpty) ...<Widget>[
                      const SizedBox(height: AppSizes.spacing4),
                      Text(
                        reasons.join(' · '),
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(width: AppSizes.spacing12),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: <Widget>[
                  Text(
                    '$score 分',
                    style: const TextStyle(
                      fontSize: AppSizes.subtitleFontSize,
                      fontWeight: FontWeight.w600,
                      color: AppColors.primary,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text('查看', style: Theme.of(context).textTheme.bodySmall),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
