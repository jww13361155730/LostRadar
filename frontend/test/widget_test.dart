import 'package:flutter_test/flutter_test.dart';
import 'package:lostradar/app.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues(<String, Object>{});
  });

  testWidgets('Splash 无 token 时展示游客与登录入口，并可进入登录页', (WidgetTester tester) async {
    await tester.pumpWidget(const LostRadarApp());
    await tester.pumpAndSettle();

    expect(find.text('LostRadar'), findsOneWidget);
    expect(find.text('游客浏览'), findsOneWidget);
    expect(find.text('去登录'), findsOneWidget);

    await tester.tap(find.text('去登录'));
    await tester.pumpAndSettle();

    expect(find.text('欢迎回来'), findsOneWidget);
    expect(find.text('登录'), findsWidgets);
  });
}
