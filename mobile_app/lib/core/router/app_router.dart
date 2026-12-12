import 'package:flutter/foundation.dart';
import 'package:go_router/go_router.dart';

import 'package:brihi/data/models/land.dart';
import 'package:brihi/features/auth/auth_controller.dart';
import 'package:brihi/features/auth/login_screen.dart';
import 'package:brihi/features/auth/register_screen.dart';
import 'package:brihi/features/chat/chat_screen.dart';
import 'package:brihi/features/dashboard/dashboard_screen.dart';
import 'package:brihi/features/lands/land_detail_screen.dart';
import 'package:brihi/features/lands/land_form_screen.dart';
import 'package:brihi/features/lands/lands_screen.dart';
import 'package:brihi/features/reference/reference_screen.dart';
import 'package:brihi/features/settings/settings_screen.dart';
import 'package:brihi/features/shell/app_shell.dart';
import 'package:brihi/features/intro/intro_state.dart';
import 'package:brihi/features/intro/onboarding_screen.dart';
import 'package:brihi/features/intro/splash_screen.dart';

abstract final class Routes {
  static const splash = '/splash';
  static const welcome = '/welcome';
  static const login = '/login';
  static const register = '/register';
  static const home = '/home';
  static const lands = '/lands';
  static const newLand = '/lands/new';
  static const chat = '/chat';
  static const reference = '/reference';
  static const settings = '/settings';

  static String land(String id, {String? tab}) => '/lands/$id${tab == null ? '' : '?tab=$tab'}';
  static String editLand(String id) => '/lands/$id/edit';
  static String chatAbout(String landId) => '$chat?land=$landId';
}

const _authPages = {Routes.login, Routes.register};

GoRouter buildRouter(AuthController auth, IntroState intro) => GoRouter(
      initialLocation: Routes.home,
      refreshListenable: Listenable.merge([auth, intro]),
      redirect: (context, state) {
        final location = state.matchedLocation;
        if (!intro.splashDone || auth.status == AuthStatus.loading) {
          return location == Routes.splash ? null : Routes.splash;
        }
        switch (auth.status) {
          case AuthStatus.loading:
            return null;
          case AuthStatus.anonymous:
            if (!intro.onboarded) return location == Routes.welcome ? null : Routes.welcome;
            return _authPages.contains(location) ? null : Routes.login;
          case AuthStatus.authenticated:
            final entry = _authPages.contains(location) || location == Routes.splash || location == Routes.welcome;
            return entry ? Routes.home : null;
        }
      },
      routes: [
        GoRoute(path: Routes.splash, builder: (_, __) => const SplashScreen()),
        GoRoute(path: Routes.welcome, builder: (_, __) => const OnboardingScreen()),
        GoRoute(path: Routes.login, builder: (_, __) => const LoginScreen()),
        GoRoute(path: Routes.register, builder: (_, __) => const RegisterScreen()),
        StatefulShellRoute.indexedStack(
          builder: (_, __, shell) => AppShell(navigationShell: shell),
          branches: [
            StatefulShellBranch(routes: [GoRoute(path: Routes.home, builder: (_, __) => const DashboardScreen())]),
            StatefulShellBranch(routes: [GoRoute(path: Routes.lands, builder: (_, __) => const LandsScreen())]),
            StatefulShellBranch(routes: [
              GoRoute(
                path: Routes.chat,
                builder: (_, state) => ChatScreen(initialLandId: state.uri.queryParameters['land']),
              ),
            ]),
            StatefulShellBranch(routes: [GoRoute(path: Routes.settings, builder: (_, __) => const SettingsScreen())]),
          ],
        ),
        GoRoute(path: Routes.reference, builder: (_, __) => const ReferenceScreen()),
        GoRoute(path: Routes.newLand, builder: (_, __) => const LandFormScreen()),
        GoRoute(
          path: '/lands/:id',
          builder: (_, state) => LandDetailScreen(
            landId: state.pathParameters['id']!,
            initialTab: state.uri.queryParameters['tab'],
          ),
          routes: [
            GoRoute(
              path: 'edit',
              builder: (_, state) => LandFormScreen(land: state.extra as Land?),
            ),
          ],
        ),
      ],
    );
