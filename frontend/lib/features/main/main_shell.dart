import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/routes/app_routes.dart';
import '../../providers/auth_provider.dart';
import '../../providers/notification_provider.dart';
import '../home/home_page.dart';
import '../items/item_list_page.dart';
import '../notifications/notifications_page.dart';
import '../profile/profile_page.dart';

/// 底部导航容器（docs/05 §3.1）。
///
/// 发布是中间凸起按钮：直接进入发布页；消息角标取未读数。
class MainShell extends StatefulWidget {
  const MainShell({super.key, this.initialTab = 0});

  final int initialTab;

  @override
  State<MainShell> createState() => _MainShellState();
}

class _MainShellState extends State<MainShell> {
  late int _tabIndex = widget.initialTab.clamp(0, 4);

  final GlobalKey<HomePageState> _homeKey = GlobalKey<HomePageState>();
  final GlobalKey<ItemListPageState> _listKey = GlobalKey<ItemListPageState>();
  final GlobalKey<NotificationsPageState> _notificationsKey =
      GlobalKey<NotificationsPageState>();
  final GlobalKey<ProfilePageState> _profileKey = GlobalKey<ProfilePageState>();

  late final List<Widget> _pages = <Widget>[
    HomePage(key: _homeKey),
    ItemListPage(key: _listKey),
    NotificationsPage(key: _notificationsKey),
    ProfilePage(key: _profileKey),
  ];

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) {
        return;
      }
      if (context.read<AuthProvider>().isLoggedIn) {
        context.read<NotificationProvider>().refreshUnreadCount();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final int pageIndex = _tabIndex < 2 ? _tabIndex : _tabIndex - 1;
    final int unreadCount =
        context.watch<NotificationProvider>().unreadCount;

    return Scaffold(
      body: IndexedStack(index: pageIndex, children: _pages),
      bottomNavigationBar: BottomNavigationBar(
        currentIndex: _tabIndex,
        onTap: (int index) {
          if (index == 2) {
            Navigator.of(context).pushNamed(AppRoutes.itemPublish);
            return;
          }
          setState(() => _tabIndex = index);
          // IndexedStack 会保留页面状态，切换 Tab 时主动刷新，避免展示旧数据
          switch (index) {
            case 0:
              _homeKey.currentState?.refresh();
            case 1:
              _listKey.currentState?.refresh();
            case 3:
              _notificationsKey.currentState?.refresh();
            case 4:
              _profileKey.currentState?.refresh();
          }
        },
        items: <BottomNavigationBarItem>[
          const BottomNavigationBarItem(
            icon: Icon(Icons.home_outlined),
            activeIcon: Icon(Icons.home),
            label: '首页',
          ),
          const BottomNavigationBarItem(icon: Icon(Icons.search), label: '寻物'),
          const BottomNavigationBarItem(icon: Icon(Icons.add_circle_outline), label: '发布'),
          BottomNavigationBarItem(
            icon: Badge.count(
              count: unreadCount,
              isLabelVisible: unreadCount > 0,
              child: const Icon(Icons.notifications_outlined),
            ),
            activeIcon: Badge.count(
              count: unreadCount,
              isLabelVisible: unreadCount > 0,
              child: const Icon(Icons.notifications),
            ),
            label: '消息',
          ),
          const BottomNavigationBarItem(
            icon: Icon(Icons.person_outline),
            activeIcon: Icon(Icons.person),
            label: '我的',
          ),
        ],
      ),
    );
  }
}
