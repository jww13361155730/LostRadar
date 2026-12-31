import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/app_sizes.dart';
import '../../core/routes/app_routes.dart';
import '../../providers/auth_provider.dart';

/// 5.3 的临时落点：验证登录/改密闭环，5.4 起替换为真正的首页与底部导航。
class HomePlaceholderPage extends StatelessWidget {
  const HomePlaceholderPage({super.key});

  @override
  Widget build(BuildContext context) {
    final AuthProvider auth = context.watch<AuthProvider>();

    return Scaffold(
      appBar: AppBar(title: const Text('LostRadar')),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(AppSizes.pagePadding),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: <Widget>[
              const SizedBox(height: AppSizes.spacing24),
              Text(
                auth.isLoggedIn ? '你好，${auth.currentUser?.nickname ?? ''}' : '你正在以游客身份浏览',
                style: Theme.of(context).textTheme.titleLarge,
              ),
              const SizedBox(height: AppSizes.spacing8),
              Text(
                '认证模块已完成；首页、列表与详情将在 5.4 实现。',
                style: Theme.of(context).textTheme.bodySmall,
              ),
              const SizedBox(height: AppSizes.spacing24),
              if (auth.isLoggedIn) ...<Widget>[
                Text('用户名：${auth.currentUser?.username ?? ''}'),
                const SizedBox(height: AppSizes.spacing8),
                Text('角色：${auth.currentUser?.role ?? ''}'),
                const SizedBox(height: AppSizes.spacing24),
                OutlinedButton(
                  onPressed: () async {
                    await auth.logout();
                    if (!context.mounted) {
                      return;
                    }
                    Navigator.of(context).pushNamedAndRemoveUntil(
                      AppRoutes.login,
                      (Route<dynamic> route) => false,
                    );
                  },
                  child: const Text('退出登录'),
                ),
              ] else
                ElevatedButton(
                  onPressed: () {
                    Navigator.of(context).pushNamedAndRemoveUntil(
                      AppRoutes.login,
                      (Route<dynamic> route) => false,
                    );
                  },
                  child: const Text('去登录'),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
