import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:brihi/core/i18n/i18n.dart';

/// Bottom navigation around the four top-level sections.
class AppShell extends StatelessWidget {
  const AppShell({super.key, required this.navigationShell});

  final StatefulNavigationShell navigationShell;

  static const _destinations = [
    (key: 'nav.dashboard', icon: Icons.home_outlined, selectedIcon: Icons.home_rounded),
    (key: 'nav.lands', icon: Icons.grass_outlined, selectedIcon: Icons.grass_rounded),
    (key: 'nav.chatShort', icon: Icons.chat_bubble_outline_rounded, selectedIcon: Icons.chat_bubble_rounded),
    (key: 'nav.settings', icon: Icons.person_outline_rounded, selectedIcon: Icons.person_rounded),
  ];

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return Scaffold(
      body: navigationShell,
      bottomNavigationBar: DecoratedBox(
        decoration: BoxDecoration(border: Border(top: BorderSide(color: Theme.of(context).colorScheme.outlineVariant))),
        child: NavigationBar(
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
      ),
    );
  }
}
