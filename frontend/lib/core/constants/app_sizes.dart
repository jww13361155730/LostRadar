/// 字号、间距、圆角与固定高度（docs/05 §5.2）。
class AppSizes {
  const AppSizes._();

  // 字号
  static const double titleFontSize = 20;
  static const double subtitleFontSize = 16;
  static const double bodyFontSize = 14;
  static const double captionFontSize = 12;

  // 间距（统一 8 的倍数，另含 4）
  static const double spacing4 = 4;
  static const double spacing8 = 8;
  static const double spacing12 = 12;
  static const double spacing16 = 16;
  static const double spacing24 = 24;

  // 圆角
  static const double radiusCard = 12;
  static const double radiusButton = 10;
  static const double radiusInput = 10;
  static const double radiusPill = 999;

  // 固定尺寸
  static const double buttonHeight = 48;
  static const double pagePadding = 16;
  static const double cardPadding = 12;
}
