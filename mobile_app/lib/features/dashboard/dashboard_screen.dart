import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/config/env.dart';
import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/router/app_router.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/lands_store.dart';
import 'package:brihi/data/models/advice_record.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/features/auth/auth_controller.dart';
import 'package:brihi/features/dashboard/dashboard_data.dart';
import 'package:brihi/features/history/advice_summary.dart';
import 'package:brihi/features/lands/widgets/land_card.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/section_card.dart';
import 'package:brihi/shared/widgets/states.dart';

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  late final LandsStore _lands = context.read<LandsStore>();
  late final Resource<DashboardExtras> _extras = Resource(_loadExtras, autoLoad: false);

  Future<DashboardExtras> _loadExtras() async {
    final items = _lands.data;
    if (items == null) return DashboardExtras.empty;
    return DashboardExtras.load(context.read<AgriApi>(), items);
  }

  @override
  void initState() {
    super.initState();
    _lands.addListener(_onLandsChanged);
    _onLandsChanged();
  }

  /// Advice and variety names depend on which lands exist, so reload them whenever the lands change.
  List<LandWithCrop>? _seen;
  void _onLandsChanged() {
    if (identical(_seen, _lands.data)) return;
    _seen = _lands.data;
    if (_seen != null) unawaited(_extras.reload());
  }

  @override
  void dispose() {
    _lands.removeListener(_onLandsChanged);
    _extras.dispose();
    super.dispose();
  }

  Future<void> _refresh() => _lands.reload();

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final user = context.watch<AuthController>().user;
    return Scaffold(
      appBar: AppBar(title: Text(i18n.t('dash.greeting', {'name': user?.fullName ?? ''}))),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => context.push(Routes.newLand),
        icon: const Icon(Icons.add),
        label: Text(i18n.t('lands.new')),
      ),
      body: RefreshIndicator(
        onRefresh: _refresh,
        child: ListenableBuilder(
          listenable: Listenable.merge([_lands, _extras]),
          builder: (context, _) => _body(context),
        ),
      ),
    );
  }

  Widget _body(BuildContext context) {
    final i18n = context.i18n;
    final items = _lands.data;
    if (items == null) {
      final error = _lands.error;
      return ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(16),
        children: [
          if (error == null)
            const LoadingView()
          else ...[
            ErrorState(error: error, onRetry: _lands.reload),
            Center(child: Caption(i18n.t('dash.apiDown', {'url': Env.apiBaseUrl}))),
          ],
        ],
      );
    }
    if (items.isEmpty) {
      return ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(16),
        children: [
          EmptyState(
            icon: Icons.grass,
            title: i18n.t('dash.noLands'),
            body: i18n.t('dash.noLandsSub'),
            action: FilledButton.icon(
              onPressed: () => context.push(Routes.newLand),
              icon: const Icon(Icons.add),
              label: Text(i18n.t('dash.addLand')),
            ),
          ),
        ],
      );
    }

    final extras = _extras.data ?? DashboardExtras.empty;
    final totalArea = items.fold<double>(0, (sum, x) => sum + x.land.areaDecimal);
    final activeCount = items.where((x) => x.active != null).length;
    final focus = items.firstWhere((x) => x.active != null, orElse: () => items.first);

    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(16, 4, 16, 96),
      children: [
        Caption(i18n.t('dash.sub')),
        const SizedBox(height: 12),
        _StatRow(
          stats: [
            (Icons.grass, i18n.t('dash.lands'), i18n.n(items.length, 0)),
            (Icons.agriculture_outlined, i18n.t('dash.activeCrops'), i18n.n(activeCount, 0)),
            (Icons.square_foot, i18n.t('dash.area'), '${i18n.n(totalArea, 2)} ${i18n.t('unit.decimal')}'),
          ],
        ),
        const SizedBox(height: 24),
        _SectionTitle(i18n.t('dash.quick'), trailing: focus.land.name),
        const SizedBox(height: 10),
        _QuickActions(land: focus.land),
        const SizedBox(height: 24),
        _SectionTitle(i18n.t('dash.yourLands')),
        const SizedBox(height: 10),
        for (final item in items) ...[
          LandCard(
            item: item,
            varietyName: item.active?.varietyId == null
                ? null
                : extras.varieties[item.active!.varietyId]?.label(bangla: i18n.isBangla),
          ),
          const SizedBox(height: 12),
        ],
        const SizedBox(height: 12),
        _SectionTitle(i18n.t('dash.recent')),
        const SizedBox(height: 10),
        _RecentAdvice(extras: extras, loading: _extras.loading),
      ],
    );
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle(this.title, {this.trailing});

  final String title;
  final String? trailing;

  @override
  Widget build(BuildContext context) => Row(
        crossAxisAlignment: CrossAxisAlignment.baseline,
        textBaseline: TextBaseline.alphabetic,
        children: [
          Text(title, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
          if (trailing != null) ...[
            const SizedBox(width: 8),
            Flexible(
              child: Text(
                '· $trailing',
                overflow: TextOverflow.ellipsis,
                style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: context.brihi.mutedForeground),
              ),
            ),
          ],
        ],
      );
}

class _StatRow extends StatelessWidget {
  const _StatRow({required this.stats});

  final List<(IconData, String, String)> stats;

  @override
  Widget build(BuildContext context) => Row(
        children: [
          for (var i = 0; i < stats.length; i++) ...[
            if (i > 0) const SizedBox(width: 10),
            Expanded(child: _Stat(icon: stats[i].$1, label: stats[i].$2, value: stats[i].$3)),
          ],
        ],
      );
}

class _Stat extends StatelessWidget {
  const _Stat({required this.icon, required this.label, required this.value});

  final IconData icon;
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Card(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              CircleAvatar(
                radius: 16,
                backgroundColor: context.brihi.accent,
                child: Icon(icon, size: 18, color: context.scheme.primary),
              ),
              const SizedBox(height: 10),
              FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(
                  value,
                  style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: context.scheme.primary),
                ),
              ),
              const SizedBox(height: 2),
              Text(label, style: TextStyle(fontSize: 12, color: context.brihi.mutedForeground)),
            ],
          ),
        ),
      );
}

class _QuickActions extends StatelessWidget {
  const _QuickActions({required this.land});

  final Land land;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final colors = context.brihi;
    final scheme = context.scheme;
    return Column(
      children: [
        _QuickAction(
          icon: Icons.water_drop_outlined,
          label: i18n.t('dash.irrigationToday'),
          background: scheme.primary,
          foreground: scheme.onPrimary,
          onTap: () => context.push(Routes.land(land.id, tab: 'irrigation')),
        ),
        const SizedBox(height: 10),
        _QuickAction(
          icon: Icons.science_outlined,
          label: i18n.t('dash.fertilizer'),
          background: colors.gold,
          foreground: const Color(0xFF2B2108),
          onTap: () => context.push(Routes.land(land.id, tab: 'fertilizer')),
        ),
        const SizedBox(height: 10),
        _QuickAction(
          icon: Icons.chat_bubble_outline,
          label: i18n.t('dash.askAi'),
          background: colors.accent,
          foreground: colors.onAccent,
          onTap: () => context.go(Routes.chatAbout(land.id)),
        ),
      ],
    );
  }
}

class _QuickAction extends StatelessWidget {
  const _QuickAction({
    required this.icon,
    required this.label,
    required this.background,
    required this.foreground,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final Color background;
  final Color foreground;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Material(
        color: background,
        borderRadius: BorderRadius.circular(16),
        child: InkWell(
          borderRadius: BorderRadius.circular(16),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
            child: Row(
              children: [
                Icon(icon, color: foreground),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(label, style: TextStyle(color: foreground, fontSize: 16, fontWeight: FontWeight.w700)),
                ),
                Icon(Icons.arrow_forward, color: foreground, size: 20),
              ],
            ),
          ),
        ),
      );
}

class _RecentAdvice extends StatelessWidget {
  const _RecentAdvice({required this.extras, required this.loading});

  final DashboardExtras extras;
  final bool loading;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    if (extras.recent.isEmpty) {
      return Caption(loading ? i18n.t('common.loading') : i18n.t('dash.noRecent'));
    }
    return Card(
      child: Column(
        children: [
          for (var i = 0; i < extras.recent.length; i++) ...[
            if (i > 0) const Divider(),
            _RecentTile(advice: extras.recent[i]),
          ],
        ],
      ),
    );
  }
}

class _RecentTile extends StatelessWidget {
  const _RecentTile({required this.advice});

  final RecentAdvice advice;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final record = advice.record;
    return InkWell(
      onTap: () => context.push(Routes.land(advice.landId, tab: 'history')),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                AppBadge(i18n.t(record.kind.labelKey), tone: adviceKindTone(record.kind)),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(advice.landName, style: const TextStyle(fontWeight: FontWeight.w700)),
                ),
                Caption(i18n.d(record.createdAt, withTime: true)),
              ],
            ),
            const SizedBox(height: 6),
            Text(adviceSummary(i18n, record), style: TextStyle(color: context.brihi.mutedForeground)),
          ],
        ),
      ),
    );
  }
}
