import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import 'core/routes/app_navigator.dart';
import 'core/routes/app_routes.dart';
import 'core/theme/app_theme.dart';
import 'features/admin/admin_page.dart';
import 'features/auth/change_password_page.dart';
import 'features/auth/login_page.dart';
import 'features/auth/register_page.dart';
import 'features/claims/claim_form_page.dart';
import 'features/items/item_detail_page.dart';
import 'features/items/item_form_page.dart';
import 'features/items/item_list_page.dart';
import 'features/items/search_page.dart';
import 'features/main/main_shell.dart';
import 'features/profile/favorites_page.dart';
import 'features/profile/my_claims_page.dart';
import 'features/profile/my_items_page.dart';
import 'features/profile/profile_edit_page.dart';
import 'features/profile/received_claims_page.dart';
import 'features/splash/splash_page.dart';
import 'providers/admin_provider.dart';
import 'providers/auth_provider.dart';
import 'providers/home_provider.dart';
import 'providers/notification_provider.dart';
import 'providers/profile_provider.dart';

/// 应用根组件：Provider + 主题 + 路由表（docs/05 §3.2）。
class LostRadarApp extends StatelessWidget {
  const LostRadarApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: <ChangeNotifierProvider<ChangeNotifier>>[
        ChangeNotifierProvider<AuthProvider>(create: (_) => AuthProvider()),
        ChangeNotifierProvider<AdminProvider>(create: (_) => AdminProvider()),
        ChangeNotifierProvider<HomeProvider>(create: (_) => HomeProvider()),
        ChangeNotifierProvider<ProfileProvider>(
          create: (_) => ProfileProvider(),
        ),
        ChangeNotifierProvider<NotificationProvider>(
          create: (_) => NotificationProvider(),
        ),
      ],
      child: MaterialApp(
        title: 'LostRadar',
        navigatorKey: AppNavigator.key,
        debugShowCheckedModeBanner: false,
        theme: AppTheme.light,
        // 中文本地化：让日期选择器、返回按钮提示等系统组件显示中文（原先为英文）
        locale: const Locale('zh', 'CN'),
        supportedLocales: const <Locale>[Locale('zh', 'CN'), Locale('en')],
        localizationsDelegates: GlobalMaterialLocalizations.delegates,
        initialRoute: AppRoutes.splash,
        routes: <String, WidgetBuilder>{
          AppRoutes.splash: (_) => const SplashPage(),
          AppRoutes.login: (_) => const LoginPage(),
          AppRoutes.register: (_) => const RegisterPage(),
          AppRoutes.main: (_) => const MainShell(),
        },
        onGenerateRoute: (RouteSettings settings) {
          final Object? args = settings.arguments;
          switch (settings.name) {
            case AppRoutes.admin:
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => const AdminPage(),
              );
            case AppRoutes.changePassword:
              final bool forced = args is Map && args['forced'] == true;
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => ChangePasswordPage(forced: forced),
              );
            case AppRoutes.itemList:
              final Map<String, dynamic> params = args is Map
                  ? Map<String, dynamic>.from(args)
                  : <String, dynamic>{};
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => ItemListPage(
                  itemType: params['itemType'] as String?,
                  categoryId: params['categoryId'] as int?,
                  initialKeyword: params['keyword'] as String?,
                ),
              );
            case AppRoutes.itemSearch:
              final Map<String, dynamic> params = args is Map
                  ? Map<String, dynamic>.from(args)
                  : <String, dynamic>{};
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) =>
                    SearchPage(initialKeyword: params['keyword'] as String?),
              );
            case AppRoutes.itemDetail:
              final Map<String, dynamic> params = args is Map
                  ? Map<String, dynamic>.from(args)
                  : <String, dynamic>{};
              final int? itemId = params['itemId'] as int?;
              if (itemId == null) {
                return null;
              }
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => ItemDetailPage(itemId: itemId),
              );
            case AppRoutes.itemPublish:
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => const ItemFormPage(),
              );
            case AppRoutes.itemEdit:
              final Map<String, dynamic> params = args is Map
                  ? Map<String, dynamic>.from(args)
                  : <String, dynamic>{};
              final int? itemId = params['itemId'] as int?;
              if (itemId == null) {
                return null;
              }
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => ItemFormPage(itemId: itemId),
              );
            case AppRoutes.claimCreate:
              final Map<String, dynamic> params = args is Map
                  ? Map<String, dynamic>.from(args)
                  : <String, dynamic>{};
              final int? itemId = params['itemId'] as int?;
              if (itemId == null) {
                return null;
              }
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => ClaimFormPage(
                  itemId: itemId,
                  itemTitle: params['itemTitle'] as String? ?? '',
                ),
              );
            case AppRoutes.myItems:
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => const MyItemsPage(),
              );
            case AppRoutes.myClaims:
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => const MyClaimsPage(),
              );
            case AppRoutes.receivedClaims:
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => const ReceivedClaimsPage(),
              );
            case AppRoutes.myFavorites:
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => const FavoritesPage(),
              );
            case AppRoutes.profileEdit:
              return MaterialPageRoute<void>(
                settings: settings,
                builder: (_) => const ProfileEditPage(),
              );
            default:
              return null;
          }
        },
        onUnknownRoute: (RouteSettings settings) {
          return MaterialPageRoute<void>(builder: (_) => const SplashPage());
        },
      ),
    );
  }
}
