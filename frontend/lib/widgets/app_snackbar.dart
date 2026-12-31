import 'package:material_ui/material_ui.dart';

/// 统一提示条（docs/05 §10）。
class AppSnackbar {
  const AppSnackbar._();

  static void show(BuildContext context, String message) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  static void success(BuildContext context, String message) {
    show(context, message);
  }

  static void error(BuildContext context, String message) {
    show(context, message);
  }
}
