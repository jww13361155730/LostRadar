import 'package:intl/intl.dart';

/// 时间展示工具（docs/05 §4 页面文案）。
///
/// 命名避开 Material 自带的 `DateUtils`，防止与 `material_ui` 导入冲突。
class AppDateUtils {
  const AppDateUtils._();

  static final DateFormat _dateTimeFormat = DateFormat('yyyy-MM-dd HH:mm');
  static final DateFormat _monthDayFormat = DateFormat('MM-dd HH:mm');

  /// 完整时间：`2026-12-27 14:30`。
  static String formatDateTime(DateTime? value) {
    if (value == null) {
      return '';
    }
    return _dateTimeFormat.format(value);
  }

  /// 列表里的短时间：当天显示"HH:mm"，否则"MM-dd HH:mm"。
  static String formatShort(DateTime? value) {
    if (value == null) {
      return '';
    }
    final DateTime now = DateTime.now();
    if (value.year == now.year && value.month == now.month && value.day == now.day) {
      return DateFormat('HH:mm').format(value);
    }
    return _monthDayFormat.format(value);
  }

  /// 相对时间：刚刚 / N 分钟前 / N 小时前 / N 天前，超过 7 天用短日期。
  static String relative(DateTime? value) {
    if (value == null) {
      return '';
    }
    final Duration diff = DateTime.now().difference(value);
    if (diff.inMinutes < 1) {
      return '刚刚';
    }
    if (diff.inHours < 1) {
      return '${diff.inMinutes} 分钟前';
    }
    if (diff.inDays < 1) {
      return '${diff.inHours} 小时前';
    }
    if (diff.inDays < 7) {
      return '${diff.inDays} 天前';
    }
    return formatShort(value);
  }
}
