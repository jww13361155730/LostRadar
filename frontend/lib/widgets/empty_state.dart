import 'package:material_ui/material_ui.dart';

import '../core/constants/app_colors.dart';
import '../core/constants/app_sizes.dart';

/// 空数据（docs/05 §10）。
class EmptyState extends StatelessWidget {
  const EmptyState({
    super.key,
    this.icon = Icons.inbox_outlined,
    required this.title,
    this.subtitle,
    this.action,
  });

  final IconData icon;
  final String title;
  final String? subtitle;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSizes.pagePadding),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: <Widget>[
            Icon(icon, size: 56, color: AppColors.textSecondary),
            const SizedBox(height: AppSizes.spacing12),
            Text(title, style: Theme.of(context).textTheme.titleMedium),
            if (subtitle != null) ...<Widget>[
              const SizedBox(height: AppSizes.spacing8),
              Text(
                subtitle!,
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ],
            if (action != null) ...<Widget>[
              const SizedBox(height: AppSizes.spacing16),
              action!,
            ],
          ],
        ),
      ),
    );
  }
}
