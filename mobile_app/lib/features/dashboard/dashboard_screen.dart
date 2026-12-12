import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/config/env.dart';
import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/features/field/weather_card.dart';
import 'package:brihi/core/router/app_router.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/lands_store.dart';
import 'package:brihi/data/models/advice_record.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/features/auth/auth_controller.dart';
import 'package:brihi/features/dashboard/dashboard_data.dart';
import 'package:brihi/features/history/advice_summary.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/section_card.dart' show Caption;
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
    return Scaffold(
      body: SafeArea(
        bottom: false,
        child: RefreshIndicator(
          onRefresh: _refresh,
          child: ListenableBuilder(
            listenable: Listenable.merge([_lands, _extras]),
            builder: (context, _) => _body(context),
          ),
        ),
      ),
    );
  }

  Widget _body(BuildContext context) {
    final i18n = context.i18n;
    final user = context.watch<AuthController>().user;
    final items = _lands.data;
    final header = _Header(name: user?.fullName ?? '', items: items);

    if (items == null || items.isEmpty) {
      final error = _lands.error;
      return ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
        children: [
          header,
          const SizedBox(height: 20),
          if (items == null && error == null)
            const LoadingView()
          else if (items == null) ...[
            ErrorState(error: error!, onRetry: _lands.reload),
            Center(child: Caption(i18n.t('dash.apiDown', {'url': Env.apiBaseUrl}))),
          ] else
            EmptyState(
              icon: Icons.grass_rounded,
              title: i18n.t('dash.noLands'),
              body: i18n.t('dash.noLandsSub'),
              action: FilledButton.icon(
                onPressed: () => context.push(Routes.newLand),
                icon: const Icon(Icons.add_rounded),
                label: Text(i18n.t('dash.addLand')),
              ),
            ),
        ],
      );
    }

    final extras = _extras.data ?? DashboardExtras.empty;
    final main = items.firstWhere((x) => x.active != null, orElse: () => items.first).land;
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
      children: [
        header,
        const SizedBox(height: 16),
        _AskCard(land: main),
        const SizedBox(height: 16),
        WeatherCard(key: ValueKey(main.id), land: main),
        const SizedBox(height: 24),
        _SectionTitle(i18n.t('dash.quick')),
        const SizedBox(height: 12),
        _QuickGrid(items: items),
        const SizedBox(height: 24),
        _SectionTitle(
          i18n.t('dash.yourLands'),
          action: TextButton(onPressed: () => context.go(Routes.lands), child: Text(i18n.t('dash.seeAll'))),
        ),
        const SizedBox(height: 4),
        SizedBox(
          height: 148,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            clipBehavior: Clip.none,
            itemCount: items.length + 1,
            separatorBuilder: (_, __) => const SizedBox(width: 12),
            itemBuilder: (context, i) => i == items.length
                ? const _AddLandTile()
                : _LandTile(
                    item: items[i],
                    varietyName: items[i].active?.varietyId == null
                        ? null
                        : extras.varieties[items[i].active!.varietyId]?.label(bangla: i18n.isBangla),
                  ),
          ),
        ),
        const SizedBox(height: 24),
        _SectionTitle(i18n.t('dash.recent')),
        const SizedBox(height: 12),
        _RecentAdvice(extras: extras, loading: _extras.loading),
      ],
    );
  }
}

/// Greeting over a green card with the farm in three numbers.
class _Header extends StatelessWidget {
  const _Header({required this.name, required this.items});

  final String name;
  final List<LandWithCrop>? items;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final hour = DateTime.now().hour;
    final part = hour < 12 ? 'morning' : (hour < 17 ? 'day' : 'evening');
    final lands = items ?? const <LandWithCrop>[];
    final area = lands.fold<double>(0, (sum, x) => sum + x.land.areaDecimal);
    return Container(
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(24),
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFF166534), BrihiPalette.leafDeep],
        ),
      ),
      child: Stack(
        children: [
          Positioned(right: -40, top: -50, child: _Circle(size: 170, alpha: 0.08)),
          Positioned(right: 40, bottom: -70, child: _Circle(size: 140, alpha: 0.06)),
          Positioned(right: 18, top: 18, child: Icon(Icons.grass_rounded, size: 64, color: Colors.white.withValues(alpha: 0.12))),
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 20, 20, 18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  i18n.t('dash.hello.$part'),
                  style: TextStyle(color: Colors.white.withValues(alpha: 0.75), fontSize: 14, fontWeight: FontWeight.w600),
                ),
                const SizedBox(height: 2),
                Text(
                  name,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(color: Colors.white, fontSize: 24, fontWeight: FontWeight.w800),
                ),
                const SizedBox(height: 18),
                Row(
                  children: [
                    _HeaderStat(value: i18n.n(lands.length, 0), label: i18n.t('dash.lands')),
                    _HeaderStat(value: i18n.n(lands.where((x) => x.active != null).length, 0), label: i18n.t('dash.activeCrops')),
                    _HeaderStat(value: i18n.n(area, 0), label: i18n.t('unit.decimal'), last: true),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Circle extends StatelessWidget {
  const _Circle({required this.size, required this.alpha});

  final double size;
  final double alpha;

  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        decoration: BoxDecoration(shape: BoxShape.circle, color: Colors.white.withValues(alpha: alpha)),
      );
}

class _HeaderStat extends StatelessWidget {
  const _HeaderStat({required this.value, required this.label, this.last = false});

  final String value;
  final String label;
  final bool last;

  @override
  Widget build(BuildContext context) => Expanded(
        child: Container(
          margin: EdgeInsets.only(right: last ? 0 : 8),
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: 0.1),
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: Colors.white.withValues(alpha: 0.12)),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(value, style: const TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.w800)),
              ),
              Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(color: Colors.white.withValues(alpha: 0.7), fontSize: 11.5),
              ),
            ],
          ),
        ),
      );
}

/// The quickest way to help: talk to brihi.
class _AskCard extends StatelessWidget {
  const _AskCard({required this.land});

  final Land land;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    const tone = Color(0xFF7C3AED);
    return Material(
      color: Theme.of(context).brightness == Brightness.dark ? const Color(0xFF221A3A) : const Color(0xFFF3EEFF),
      borderRadius: BorderRadius.circular(20),
      child: InkWell(
        borderRadius: BorderRadius.circular(20),
        onTap: () => context.go(Routes.chatAbout(land.id)),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(
            children: [
              Container(
                width: 52,
                height: 52,
                decoration: BoxDecoration(
                  color: tone,
                  borderRadius: BorderRadius.circular(16),
                  boxShadow: [BoxShadow(color: tone.withValues(alpha: 0.3), blurRadius: 14, offset: const Offset(0, 6))],
                ),
                child: const Icon(Icons.mic_rounded, color: Colors.white, size: 26),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(i18n.t('dash.askAi'), style: context.textStyles.titleMedium),
                    const SizedBox(height: 2),
                    Text(i18n.t('dash.askSub'), style: TextStyle(color: context.brihi.mutedForeground, fontSize: 13)),
                  ],
                ),
              ),
              const Icon(Icons.arrow_forward_rounded, color: tone),
            ],
          ),
        ),
      ),
    );
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle(this.title, {this.action});

  final String title;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Row(
        children: [
          Expanded(child: Text(title, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800))),
          if (action != null) action!,
        ],
      );
}

/// Four tasks; each is about one field, so ask which when there are several.
class _QuickGrid extends StatelessWidget {
  const _QuickGrid({required this.items});

  final List<LandWithCrop> items;

  static const _tasks = [
    (tab: 'irrigation', key: 'dash.irrigationToday', icon: Icons.water_drop_rounded, tone: BrihiPalette.sky),
    (tab: 'fertilizer', key: 'dash.fertilizer', icon: Icons.science_rounded, tone: Color(0xFF16A34A)),
    (tab: 'calendar', key: 'lands.detail.calendar', icon: Icons.event_note_rounded, tone: Color(0xFFD97706)),
    (tab: 'variety', key: 'lands.detail.variety', icon: Icons.spa_rounded, tone: Color(0xFFDB2777)),
  ];

  Future<void> _open(BuildContext context, String tab, String title) async {
    final id = items.length == 1 ? items.first.land.id : await _pickLand(context, items, title);
    if (id != null && context.mounted) unawaited(context.push(Routes.land(id, tab: tab)));
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return GridView.count(
      crossAxisCount: 2,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      mainAxisSpacing: 12,
      crossAxisSpacing: 12,
      childAspectRatio: 2.3,
      children: [
        for (final task in _tasks)
          Card(
            clipBehavior: Clip.antiAlias,
            child: InkWell(
              onTap: () => _open(context, task.tab, i18n.t(task.key)),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Row(
                  children: [
                    Container(
                      width: 40,
                      height: 40,
                      decoration: BoxDecoration(
                        color: task.tone.withValues(alpha: 0.12),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Icon(task.icon, color: task.tone, size: 22),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        i18n.t(task.key),
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700, height: 1.25),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
      ],
    );
  }
}

Future<String?> _pickLand(BuildContext context, List<LandWithCrop> items, String title) {
  final i18n = context.i18nRead;
  return showModalBottomSheet<String>(
    context: context,
    isScrollControlled: true,
    builder: (context) => SafeArea(
      child: ConstrainedBox(
        constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.7),
        child: ListView(
          shrinkWrap: true,
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
          children: [
            Text(title, style: context.textStyles.titleLarge),
            Text(i18n.t('dash.chooseLand'), style: TextStyle(color: context.brihi.mutedForeground)),
            const SizedBox(height: 12),
            for (final item in items) ...[
              Card(
                child: ListTile(
                  leading: CircleAvatar(
                    backgroundColor: context.scheme.primaryContainer,
                    child: Icon(Icons.grass_rounded, color: context.scheme.onPrimaryContainer),
                  ),
                  title: Text(item.land.name, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700)),
                  subtitle: Text('${i18n.n(item.land.areaDecimal, 0)} ${i18n.t('unit.decimal')}'),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => Navigator.pop(context, item.land.id),
                ),
              ),
              const SizedBox(height: 8),
            ],
          ],
        ),
      ),
    ),
  );
}

class _LandTile extends StatelessWidget {
  const _LandTile({required this.item, this.varietyName});

  final LandWithCrop item;
  final String? varietyName;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final active = item.active;
    return SizedBox(
      width: 230,
      child: Card(
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () => context.push(Routes.land(item.land.id)),
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Container(
                      width: 36,
                      height: 36,
                      decoration: BoxDecoration(color: context.scheme.primaryContainer, borderRadius: BorderRadius.circular(10)),
                      child: Icon(Icons.grass_rounded, size: 20, color: context.scheme.onPrimaryContainer),
                    ),
                    const Spacer(),
                    Text(
                      '${i18n.n(item.land.areaDecimal, 0)} ${i18n.t('unit.decimal')}',
                      style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: context.brihi.mutedForeground),
                    ),
                  ],
                ),
                const Spacer(),
                Text(item.land.name, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700)),
                const SizedBox(height: 6),
                if (active != null)
                  AppBadge(
                    '${i18n.t(active.season.labelKey)}${varietyName == null ? '' : ' · $varietyName'}',
                    tone: BadgeTone.success,
                  )
                else
                  AppBadge(i18n.t('dash.noActiveCrop'), tone: BadgeTone.outline),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _AddLandTile extends StatelessWidget {
  const _AddLandTile();

  @override
  Widget build(BuildContext context) => SizedBox(
        width: 130,
        child: Material(
          color: Colors.transparent,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppTheme.radius),
            side: BorderSide(color: context.scheme.outline),
          ),
          child: InkWell(
            borderRadius: BorderRadius.circular(AppTheme.radius),
            onTap: () => context.push(Routes.newLand),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(Icons.add_circle_outline_rounded, color: context.scheme.primary, size: 30),
                const SizedBox(height: 6),
                Text(context.i18n.t('lands.new'), textAlign: TextAlign.center, style: TextStyle(fontWeight: FontWeight.w700, color: context.scheme.primary)),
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
            if (i > 0) const Divider(indent: 64),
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
    final (icon, tone) = switch (record.kind) {
      AdviceKind.irrigation => (Icons.water_drop_rounded, BrihiPalette.sky),
      AdviceKind.fertilizer => (Icons.science_rounded, const Color(0xFF16A34A)),
      AdviceKind.variety => (Icons.spa_rounded, const Color(0xFFDB2777)),
    };
    return InkWell(
      onTap: () => context.push(Routes.land(advice.landId, tab: 'history')),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              width: 38,
              height: 38,
              decoration: BoxDecoration(color: tone.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(12)),
              child: Icon(icon, color: tone, size: 20),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          '${i18n.t(record.kind.labelKey)} · ${advice.landName}',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                      ),
                      Caption(i18n.d(record.createdAt)),
                    ],
                  ),
                  const SizedBox(height: 2),
                  Text(
                    adviceSummary(i18n, record),
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(color: context.brihi.mutedForeground, fontSize: 13),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
