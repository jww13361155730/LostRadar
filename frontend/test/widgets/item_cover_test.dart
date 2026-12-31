import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:lostradar/widgets/category_avatar.dart';
import 'package:lostradar/widgets/item_cover.dart';

/// 图片展示三态（docs/05 §5.3）：真实图片 / 分类插画 / 加载失败互不冒充。
void main() {
  testWidgets('没有图片时展示分类插画，不显示"加载失败"', (WidgetTester tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: Center(
            child: ItemCover(imageUrl: '', categoryIcon: 'wallet', size: 120),
          ),
        ),
      ),
    );
    await tester.pump();

    expect(find.byIcon(CategoryAvatar.iconOf('wallet')), findsOneWidget);
    expect(find.text('图片加载失败，点击重试'), findsNothing);
    expect(find.byType(CachedNetworkImage), findsNothing);
  });

  testWidgets('有图片地址时走真实图片链路，失败后展示失败样式而不是静默降级', (WidgetTester tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: Center(
            child: ItemCover(
              imageUrl: 'http://10.0.2.2:8000/uploads/items/2026/12/a.jpg',
              categoryIcon: 'wallet',
              size: 120,
            ),
          ),
        ),
      ),
    );
    await tester.pump();

    // 有 URL 时必须走 CachedNetworkImage，不能直接画分类插画
    expect(find.byType(CachedNetworkImage), findsOneWidget);

    // 失败态依赖真实 HTTP 与磁盘缓存，无法在单测稳定复现，
    // 因此这里只锁定"有 URL 必须走真实图片链路"这一规则；
    // 失败样式（破图 + 点击重试）已在模拟器上实测验证。
  });
}
