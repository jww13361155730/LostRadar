import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:lostradar/features/admin/admin_page.dart';
import 'package:lostradar/providers/admin_provider.dart';
import 'package:lostradar/providers/auth_provider.dart';

void main() {
  testWidgets('非管理员直接访问后台路由时显示无权限', (WidgetTester tester) async {
    await tester.pumpWidget(
      MultiProvider(
        providers: <ChangeNotifierProvider<ChangeNotifier>>[
          ChangeNotifierProvider<AuthProvider>(create: (_) => AuthProvider()),
          ChangeNotifierProvider<AdminProvider>(create: (_) => AdminProvider()),
        ],
        child: const MaterialApp(home: AdminPage()),
      ),
    );
    await tester.pump();

    expect(find.text('没有管理员权限'), findsOneWidget);
    expect(find.text('用户管理'), findsNothing);
  });
}
