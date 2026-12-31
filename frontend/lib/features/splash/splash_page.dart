import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/routes/app_routes.dart';
import '../../providers/auth_provider.dart';

/// 启动页（docs/05 §4 #1、§8）：恢复登录态后分流。
class SplashPage extends StatefulWidget {
  const SplashPage({super.key});

  @override
  State<SplashPage> createState() => _SplashPageState();
}

class _SplashPageState extends State<SplashPage> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _bootstrap());
  }

  Future<void> _bootstrap() async {
    final AuthProvider auth = context.read<AuthProvider>();
    await auth.init();
    if (!mounted || !auth.isLoggedIn) {
      return;
    }
    if (auth.mustChangePassword) {
      Navigator.of(context).pushNamedAndRemoveUntil(
        AppRoutes.changePassword,
        (Route<dynamic> route) => false,
        arguments: const <String, dynamic>{'forced': true},
      );
    } else {
      Navigator.of(context).pushNamedAndRemoveUntil(AppRoutes.main, (Route<dynamic> route) => false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final AuthProvider auth = context.watch<AuthProvider>();

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: <Widget>[
              Container(
                width: 96,
                height: 96,
                decoration: const BoxDecoration(
                  color: AppColors.primaryLight,
                  shape: BoxShape.circle,
                ),
                child: const Icon(
                  Icons.travel_explore,
                  size: 52,
                  color: AppColors.primary,
                ),
              ),
              const SizedBox(height: AppSizes.spacing16),
              Text('LostRadar', style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: AppSizes.spacing8),
              Text('校园失物招领', style: Theme.of(context).textTheme.bodySmall),
              const SizedBox(height: AppSizes.spacing24),
              if (!auth.initialized || auth.isLoading)
                const SizedBox(
                  width: 24,
                  height: 24,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              else if (!auth.isLoggedIn)
                Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: <Widget>[
                    OutlinedButton(
                      onPressed: () {
                        Navigator.of(context).pushNamedAndRemoveUntil(
                          AppRoutes.main,
                          (Route<dynamic> route) => false,
                        );
                      },
                      child: const Text('游客浏览'),
                    ),
                    const SizedBox(width: AppSizes.spacing12),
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
            ],
          ),
        ),
      ),
    );
  }
}
