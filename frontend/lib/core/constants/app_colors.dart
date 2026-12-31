import 'package:material_ui/material_ui.dart';

/// 全局颜色（docs/05 §5.1）。
///
/// 浅底色用于标签/徽标的背景，与对应主色成对使用。
class AppColors {
  const AppColors._();

  // 主色与强调色
  static const Color primary = Color(0xFF2563EB);
  static const Color primaryLight = Color(0xFFDBEAFE);
  static const Color secondary = Color(0xFFF59E0B);
  static const Color secondaryLight = Color(0xFFFEF3C7);

  // 语义色
  static const Color success = Color(0xFF10B981);
  static const Color successLight = Color(0xFFD1FAE5);
  static const Color danger = Color(0xFFEF4444);
  static const Color dangerLight = Color(0xFFFEE2E2);
  static const Color warning = Color(0xFFF97316);
  static const Color warningLight = Color(0xFFFFEDD5);

  // 文字与背景
  static const Color textPrimary = Color(0xFF111827);
  static const Color textSecondary = Color(0xFF6B7280);
  static const Color background = Color(0xFFF5F7FA);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color border = Color(0xFFE5E7EB);

  /// `CLOSED` / `WITHDRAWN` 等中性状态的浅底与文字色。
  static const Color neutralLight = Color(0xFFF3F4F6);
  static const Color neutralText = Color(0xFF6B7280);
  static const Color cancelledText = Color(0xFF374151);

  /// 「可能匹配」派生徽标（不是物品状态，docs/05 §5.3）。
  static const Color match = Color(0xFF7C3AED);
  static const Color matchLight = Color(0xFFEDE9FE);
}
