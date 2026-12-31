import 'package:material_ui/material_ui.dart';

import '../core/constants/app_colors.dart';
import '../core/constants/app_sizes.dart';
import '../core/utils/date_utils.dart';
import '../models/claim.dart';
import 'status_chip.dart';

/// 认领申请卡片（我的认领 / 收到的认领共用）。
class ClaimCard extends StatelessWidget {
  const ClaimCard({
    super.key,
    required this.claim,
    this.showApplicant = false,
    this.onTapItem,
    this.actions,
  });

  final Claim claim;

  /// 收到的认领需要展示申请人昵称。
  final bool showApplicant;
  final VoidCallback? onTapItem;
  final Widget? actions;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(AppSizes.cardPadding),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppSizes.radiusCard),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: InkWell(
                  onTap: onTapItem,
                  child: Text(
                    claim.item.title,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
              ),
              const SizedBox(width: AppSizes.spacing8),
              StatusChip.claimStatus(claim.status),
            ],
          ),
          const SizedBox(height: AppSizes.spacing4),
          Text(
            showApplicant
                ? '申请人：${claim.applicant.nickname} · ${AppDateUtils.relative(claim.createdAt)}'
                : '提交于 ${AppDateUtils.formatDateTime(claim.createdAt)}',
            style: Theme.of(context).textTheme.bodySmall,
          ),
          const SizedBox(height: AppSizes.spacing8),
          Text(claim.message, maxLines: 3, overflow: TextOverflow.ellipsis),
          if (claim.verificationInfo != null && claim.verificationInfo!.isNotEmpty) ...<Widget>[
            const SizedBox(height: AppSizes.spacing8),
            Container(
              padding: const EdgeInsets.all(AppSizes.spacing8),
              decoration: BoxDecoration(
                color: AppColors.neutralLight,
                borderRadius: BorderRadius.circular(AppSizes.radiusButton),
              ),
              child: Text(
                '特征验证：${claim.verificationInfo}',
                maxLines: 3,
                overflow: TextOverflow.ellipsis,
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ),
          ],
          if (claim.rejectReason != null && claim.rejectReason!.isNotEmpty) ...<Widget>[
            const SizedBox(height: AppSizes.spacing8),
            Text(
              '拒绝原因：${claim.rejectReason}',
              style: const TextStyle(fontSize: AppSizes.bodyFontSize, color: AppColors.danger),
            ),
          ],
          if (actions != null) ...<Widget>[
            const SizedBox(height: AppSizes.spacing8),
            Align(alignment: Alignment.centerRight, child: actions),
          ],
        ],
      ),
    );
  }
}
