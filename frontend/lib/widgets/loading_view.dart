import 'package:material_ui/material_ui.dart';

import '../core/constants/app_sizes.dart';

/// 首次加载（docs/05 §10）。
class LoadingView extends StatelessWidget {
  const LoadingView({super.key, this.message = '加载中…'});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: <Widget>[
          const CircularProgressIndicator(strokeWidth: 2.5),
          const SizedBox(height: AppSizes.spacing12),
          Text(message, style: Theme.of(context).textTheme.bodySmall),
        ],
      ),
    );
  }
}
