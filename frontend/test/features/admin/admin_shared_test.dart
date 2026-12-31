import 'package:flutter_test/flutter_test.dart';
import 'package:lostradar/features/admin/admin_shared.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  testWidgets('选填文本对话框区分取消与确认留空', (WidgetTester tester) async {
    String? result = 'initial';
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Builder(
            builder: (BuildContext context) => TextButton(
              onPressed: () async {
                result = await showAdminTextPrompt(
                  context,
                  title: '处理备注',
                  label: '备注（选填）',
                );
              },
              child: const Text('打开'),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.text('打开'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('确定'));
    await tester.pumpAndSettle();
    expect(result, isEmpty);

    await tester.tap(find.text('打开'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('取消'));
    await tester.pumpAndSettle();
    expect(result, isNull);
  });
}
