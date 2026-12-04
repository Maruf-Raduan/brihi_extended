import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:brihi/core/i18n/i18n.dart';

/// Bottom navigation around the five top-level sections.
class AppShell extends StatelessWidget {
  const AppShell({super.key, required this.navigationShell});

  final StatefulNavigationShell navigationShell;

  static const _destinations = [
    (key: 'nav.dashboard', icon: Icons.home_outlined, selectedIcon: Icons.home),
    (key: 'nav.lands', icon: Icons.grass_outlined, selectedIcon: Icons.grass),
    (key: 'nav.chatShort', icon: Icons.chat_bubble_outline, selectedIcon: Icons.chat_bubble),
    (key: 'nav.reference', icon: Icons.menu_book_outlined, selectedIcon: Icons.menu_book),
    (key: 'nav.settings', icon: Icons.settings_outlined, selectedIcon: Icons.settings),
  ];

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return Scaffold(
      body: navigationShell,
      bottomNavigationBar: NavigationBar(
        selectedIndex: navigationShell.currentIndex,
        onDestinationSelected: (index) =>
            navigationShell.goBranch(index, initialLocation: index == navigationShell.currentIndex),
        destinations: [
          for (final d in _destinations)
            NavigationDestination(
              icon: Icon(d.icon),
              selectedIcon: Icon(d.selectedIcon),
              label: i18n.t(d.key),
            ),
        ],
      ),
    );
  }
}
