import 'package:material_ui/material_ui.dart';

import '../core/constants/app_colors.dart';
import '../core/constants/app_sizes.dart';

/// 状态 / 类型 / 匹配徽标（配色见 docs/05 §5.3）。
class StatusChip extends StatelessWidget {
  const StatusChip({
    super.key,
    required this.label,
    required this.foreground,
    required this.background,
  });

  /// 物品状态：PENDING/PUBLISHED/PROCESSING/RETURNED/CLOSED/REJECTED。
  factory StatusChip.itemStatus(String status) {
    switch (status) {
      case 'PENDING':
        return const StatusChip(
          label: '待审核',
          foreground: AppColors.warning,
          background: AppColors.warningLight,
        );
      case 'PUBLISHED':
        return const StatusChip(
          label: '已发布',
          foreground: AppColors.primary,
          background: AppColors.primaryLight,
        );
      case 'PROCESSING':
        return const StatusChip(
          label: '处理中',
          foreground: AppColors.secondary,
          background: AppColors.secondaryLight,
        );
      case 'RETURNED':
        return const StatusChip(
          label: '已归还',
          foreground: AppColors.success,
          background: AppColors.successLight,
        );
      case 'CLOSED':
        return const StatusChip(
          label: '已关闭',
          foreground: AppColors.neutralText,
          background: AppColors.neutralLight,
        );
      case 'REJECTED':
        return const StatusChip(
          label: '已驳回',
          foreground: AppColors.danger,
          background: AppColors.dangerLight,
        );
      default:
        return StatusChip(
          label: status,
          foreground: AppColors.neutralText,
          background: AppColors.neutralLight,
        );
    }
  }

  /// 认领状态：PENDING/APPROVED/REJECTED/WITHDRAWN/CANCELLED。
  factory StatusChip.claimStatus(String status) {
    switch (status) {
      case 'PENDING':
        return const StatusChip(
          label: '待处理',
          foreground: AppColors.warning,
          background: AppColors.warningLight,
        );
      case 'APPROVED':
        return const StatusChip(
          label: '已通过',
          foreground: AppColors.success,
          background: AppColors.successLight,
        );
      case 'REJECTED':
        return const StatusChip(
          label: '已拒绝',
          foreground: AppColors.danger,
          background: AppColors.dangerLight,
        );
      case 'WITHDRAWN':
        return const StatusChip(
          label: '已撤回',
          foreground: AppColors.neutralText,
          background: AppColors.neutralLight,
        );
      case 'CANCELLED':
        return const StatusChip(
          label: '已终止',
          foreground: AppColors.cancelledText,
          background: AppColors.neutralLight,
        );
      default:
        return StatusChip(
          label: status,
          foreground: AppColors.neutralText,
          background: AppColors.neutralLight,
        );
    }
  }

  /// 信息类型：LOST 寻物（蓝）/ FOUND 招领（琥珀）。
  factory StatusChip.itemType(String itemType) {
    if (itemType == 'FOUND') {
      return const StatusChip(
        label: '招领',
        foreground: AppColors.secondary,
        background: AppColors.secondaryLight,
      );
    }
    return const StatusChip(
      label: '寻物',
      foreground: AppColors.primary,
      background: AppColors.primaryLight,
    );
  }

  /// 派生徽标"可能匹配"（不是物品状态）。
  factory StatusChip.matchHint() {
    return const StatusChip(
      label: '可能匹配',
      foreground: AppColors.match,
      background: AppColors.matchLight,
    );
  }

  final String label;
  final Color foreground;
  final Color background;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: AppSizes.spacing8, vertical: 2),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(AppSizes.radiusPill),
      ),
      child: Text(
        label,
        style: TextStyle(
          fontSize: AppSizes.captionFontSize,
          color: foreground,
          fontWeight: FontWeight.w500,
        ),
      ),
    );
  }
}
