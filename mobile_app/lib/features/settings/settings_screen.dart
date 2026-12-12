import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/config/env.dart';
import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/notifications/reminder_service.dart';
import 'package:brihi/core/router/app_router.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/user.dart';
import 'package:brihi/features/auth/auth_controller.dart';
import 'package:brihi/features/settings/theme_controller.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/brand.dart';
import 'package:brihi/shared/widgets/section_card.dart';
import 'package:brihi/shared/widgets/toast.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late final Resource<Health> _health = Resource(context.read<AgriApi>().health);

  @override
  void dispose() {
    _health.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final auth = context.watch<AuthController>();
    final theme = context.watch<ThemeController>();
    final user = auth.user;

    return Scaffold(
      appBar: AppBar(title: Text(i18n.t('set.title'))),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          SectionCard(
            title: i18n.t('set.profile'),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(user?.fullName ?? '', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
                Text(user?.phone ?? '', style: TextStyle(color: context.brihi.mutedForeground)),
                const SizedBox(height: 12),
                OutlinedButton.icon(
                  onPressed: auth.logout,
                  icon: const Icon(Icons.logout),
                  label: Text(i18n.t('nav.logout')),
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),
          SectionCard(
            title: i18n.t('set.language'),
            child: Row(
              children: [
                const LangToggle(),
                const SizedBox(width: 12),
                Expanded(child: Caption(i18n.t('set.languageHint'))),
              ],
            ),
          ),
          const SizedBox(height: 14),
          SectionCard(
            title: i18n.t('set.theme'),
            child: SegmentedButton<ThemeMode>(
              showSelectedIcon: false,
              segments: [
                ButtonSegment(value: ThemeMode.light, label: Text(i18n.t('set.theme.light'))),
                ButtonSegment(value: ThemeMode.dark, label: Text(i18n.t('set.theme.dark'))),
                ButtonSegment(value: ThemeMode.system, label: Text(i18n.t('set.theme.system'))),
              ],
              selected: {theme.mode},
              onSelectionChanged: (s) => theme.setMode(s.first),
            ),
          ),
          const SizedBox(height: 14),
          SectionCard(
            title: i18n.t('set.reminders'),
            child: SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(i18n.t('set.remindersSwitch')),
              subtitle: Text(i18n.t('set.remindersHint')),
              value: context.watch<ReminderService>().enabled,
              onChanged: (value) async {
                final reminders = context.read<ReminderService>();
                final ok = await reminders.setEnabled(value);
                if (!ok && context.mounted) showToast(context, i18n.t('set.remindersDenied'), isError: true);
              },
            ),
          ),
          const SizedBox(height: 14),
          Card(
            child: ListTile(
              leading: const Icon(Icons.menu_book_rounded),
              title: Text(i18n.t('nav.reference')),
              trailing: const Icon(Icons.chevron_right_rounded),
              onTap: () => context.push(Routes.reference),
            ),
          ),
          const SizedBox(height: 16),
          SectionCard(
            title: i18n.t('set.api'),
            child: ListenableBuilder(
              listenable: _health,
              builder: (context, _) => _ServerStatus(health: _health),
            ),
          ),
        ],
      ),
    );
  }
}

class _ServerStatus extends StatelessWidget {
  const _ServerStatus({required this.health});

  final Resource<Health> health;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final colors = context.brihi;
    final data = health.data;

    final Widget status;
    if (data != null) {
      status = Row(
        children: [
          Icon(Icons.check_circle, size: 18, color: colors.success),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              i18n.t('set.apiOk', {'version': data.version}),
              style: TextStyle(fontWeight: FontWeight.w700, color: colors.success),
            ),
          ),
        ],
      );
    } else if (health.error != null) {
      status = Row(
        children: [
          Icon(Icons.cancel, size: 18, color: context.scheme.error),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              i18n.t('set.apiFail', {'url': Env.apiBaseUrl}),
              style: TextStyle(fontWeight: FontWeight.w700, color: context.scheme.error),
            ),
          ),
        ],
      );
    } else {
      status = Text(i18n.t('common.loading'));
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SelectableText(Env.apiBaseUrl, style: TextStyle(fontFamily: 'monospace', fontSize: 12, color: colors.mutedForeground)),
        const SizedBox(height: 8),
        status,
        TextButton.icon(
          onPressed: health.reload,
          icon: const Icon(Icons.refresh, size: 18),
          label: Text(i18n.t('common.retry')),
        ),
      ],
    );
  }
}
