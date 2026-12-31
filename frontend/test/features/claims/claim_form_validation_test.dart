import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:lostradar/features/claims/claim_form_page.dart';
import 'package:lostradar/providers/auth_provider.dart';

/// 认领表单校验（后端规则：说明 >= 20 字，特征验证 >= 10 字）。
void main() {
  testWidgets('空表单提交时给出两条字数提示', (WidgetTester tester) async {
    await tester.pumpWidget(
      ChangeNotifierProvider<AuthProvider>(
        create: (_) => AuthProvider(),
        child: const MaterialApp(
          home: ClaimFormPage(itemId: 1, itemTitle: '测试钱包'),
        ),
      ),
    );
    await tester.pump();

    await tester.tap(find.text('提交申请'));
    await tester.pump();

    expect(find.text('认领说明至少 20 个字'), findsOneWidget);
    expect(find.text('特征验证信息至少 10 个字'), findsOneWidget);
  });

  testWidgets('输入达标后错误提示自动消失', (WidgetTester tester) async {
    await tester.pumpWidget(
      ChangeNotifierProvider<AuthProvider>(
        create: (_) => AuthProvider(),
        child: const MaterialApp(
          home: ClaimFormPage(itemId: 1, itemTitle: '测试钱包'),
        ),
      ),
    );
    await tester.pump();

    await tester.tap(find.text('提交申请'));
    await tester.pump();
    expect(find.text('认领说明至少 20 个字'), findsOneWidget);

    await tester.enterText(
      find.byType(TextFormField).first,
      '这是我在图书馆丢失的黑色钱包，里面有校园卡和少量现金',
    );
    await tester.enterText(
      find.byType(TextFormField).last,
      '钱包内侧有划痕和一张旧照片',
    );
    await tester.pump();

    expect(find.text('认领说明至少 20 个字'), findsNothing);
    expect(find.text('特征验证信息至少 10 个字'), findsNothing);
  });
}
