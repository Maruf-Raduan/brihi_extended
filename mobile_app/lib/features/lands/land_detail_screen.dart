import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/router/app_router.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/lands_store.dart';
import 'package:brihi/data/models/crop_cycle.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/features/calendar/calendar_tab.dart';
import 'package:brihi/features/crops/crops_tab.dart';
import 'package:brihi/features/fertilizer/fertilizer_tab.dart';
import 'package:brihi/features/field/disease_tab.dart';
import 'package:brihi/features/field/farm_tab.dart';
import 'package:brihi/features/field/satellite_tab.dart';
import 'package:brihi/features/history/advice_history_tab.dart';
import 'package:brihi/features/irrigation/irrigation_tab.dart';
import 'package:brihi/features/lands/overview_tab.dart';
import 'package:brihi/features/variety/variety_tab.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/aez_widgets.dart';
import 'package:brihi/shared/widgets/confirm_dialog.dart';
import 'package:brihi/shared/widgets/states.dart';
import 'package:brihi/shared/widgets/toast.dart';

const _tabNames = ['overview', 'calendar', 'crops', 'irrigation', 'fertilizer', 'disease', 'farm', 'satellite', 'variety', 'history'];
const _tabIcons = {
  'overview': Icons.dashboard_rounded,
  'calendar': Icons.event_note_rounded,
  'crops': Icons.agriculture_rounded,
  'irrigation': Icons.water_drop_rounded,
  'fertilizer': Icons.science_rounded,
  'disease': Icons.health_and_safety_rounded,
  'farm': Icons.account_balance_wallet_rounded,
  'satellite': Icons.satellite_alt_rounded,
  'variety': Icons.spa_rounded,
  'history': Icons.history_rounded,
};

abstract final class LandTab {
  static const crops = 2;
  static const irrigation = 3;
  static const fertilizer = 4;
}

class LandDetailScreen extends StatefulWidget {
  const LandDetailScreen({super.key, required this.landId, this.initialTab});

  final String landId;
  final String? initialTab;

  @override
  State<LandDetailScreen> createState() => _LandDetailScreenState();
}

class _LandDetailScreenState extends State<LandDetailScreen> with SingleTickerProviderStateMixin {
  late final AgriApi _api = context.read<AgriApi>();
  late final Resource<Land> _land = Resource(() => _api.getLand(widget.landId));
  late final Resource<List<CropCycle>> _cycles = Resource(() => _api.listCycles(widget.landId));
  late final TabController _tabs = TabController(
    length: _tabNames.length,
    vsync: this,
    initialIndex: _initialIndex,
  );

  int get _initialIndex {
    final index = _tabNames.indexOf(widget.initialTab ?? '');
    return index < 0 ? 0 : index;
  }

  @override
  void dispose() {
    _tabs.dispose();
    _land.dispose();
    _cycles.dispose();
    super.dispose();
  }

  Future<void> _edit(Land land) async {
    final saved = await context.push<bool>(Routes.editLand(land.id), extra: land);
    if (saved == true) unawaited(_land.reload());
  }

  Future<void> _delete(Land land) async {
    final i18n = context.i18nRead;
    final lands = context.read<LandsStore>();
    final confirmed = await confirmDestructive(
      context,
      title: i18n.t('lands.deleteTitle'),
      body: i18n.t('lands.deleteBody'),
    );
    if (!confirmed || !mounted) return;
    try {
      await _api.deleteLand(land.id);
      unawaited(lands.reload());
      if (!mounted) return;
      showToast(context, i18n.t('common.deleted'));
      context.pop();
    } catch (e) {
      if (mounted) {
        showToast(
          context,
          errorText(e, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong')),
          isError: true,
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return ListenableBuilder(
      listenable: _land,
      builder: (context, _) {
        final land = _land.data;
        return Scaffold(
          appBar: AppBar(
            title: Text(land?.name ?? ''),
            actions: [
              if (land != null) ...[
                IconButton.filledTonal(
                  tooltip: i18n.t('nav.chat'),
                  icon: const Icon(Icons.mic_rounded),
                  onPressed: () => context.go(Routes.chatAbout(land.id)),
                ),
                PopupMenuButton<String>(
                  icon: const Icon(Icons.more_vert_rounded),
                  onSelected: (value) => value == 'edit' ? _edit(land) : _delete(land),
                  itemBuilder: (_) => [
                    PopupMenuItem(value: 'edit', child: Text(i18n.t('common.edit'))),
                    PopupMenuItem(
                      value: 'delete',
                      child: Text(i18n.t('common.delete'), style: TextStyle(color: context.scheme.error)),
                    ),
                  ],
                ),
              ],
            ],
            bottom: land == null
                ? null
                : PreferredSize(
                    preferredSize: const Size.fromHeight(56),
                    child: Padding(
                      padding: const EdgeInsets.only(bottom: 8),
                      child: TabBar(
                        controller: _tabs,
                        isScrollable: true,
                        padding: const EdgeInsets.symmetric(horizontal: 12),
                        tabs: [
                          for (final name in _tabNames)
                            Tab(
                              height: 40,
                              child: Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Icon(_tabIcons[name], size: 18),
                                  const SizedBox(width: 6),
                                  Text(i18n.t('lands.detail.$name')),
                                ],
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
          ),
          body: land == null ? _placeholder() : _content(land),
        );
      },
    );
  }

  Widget _placeholder() {
    final error = _land.error;
    if (error == null) return const LoadingView();
    if (error is ApiException && error.status == 404) {
      return Center(child: Text(context.i18n.t('lands.detail.notFound')));
    }
    return ErrorState(error: error, onRetry: _land.reload);
  }

  Widget _content(Land land) {
    final i18n = context.i18n;
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 16, 6),
          child: Align(
            alignment: Alignment.centerLeft,
            child: Wrap(
              spacing: 10,
              runSpacing: 6,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                AezBadge(aezNo: land.aezNo, status: land.aezStatus),
                Text(
                  '${i18n.n(land.areaDecimal, 2)} ${i18n.t('unit.decimal')}'
                  '${land.landType == null ? '' : ' · ${i18n.t(land.landType!.labelKey)}'}',
                  style: TextStyle(color: context.brihi.mutedForeground),
                ),
              ],
            ),
          ),
        ),
        Expanded(
          child: ListenableBuilder(
            listenable: _cycles,
            builder: (context, _) {
              final cycles = _cycles.data ?? const <CropCycle>[];
              final active = cycles.where((c) => c.isActive).firstOrNull;
              return TabBarView(
                controller: _tabs,
                children: [
                  OverviewTab(land: land, active: active, onEdit: () => _edit(land)),
                  CalendarTab(
                    key: ValueKey(active?.id),
                    land: land,
                    onGoToCrops: () => _tabs.animateTo(LandTab.crops),
                    onGoToIrrigation: () => _tabs.animateTo(LandTab.irrigation),
                    onGoToFertilizer: () => _tabs.animateTo(LandTab.fertilizer),
                  ),
                  CropsTab(land: land, cycles: _cycles),
                  IrrigationTab(
                    land: land,
                    active: active,
                    onEditLand: () => _edit(land),
                    onGoToCrops: () => _tabs.animateTo(LandTab.crops),
                  ),
                  FertilizerTab(land: land, active: active),
                  DiseaseTab(land: land),
                  FarmTab(land: land),
                  SatelliteTab(land: land),
                  VarietyTab(land: land),
                  AdviceHistoryTab(landId: land.id),
                ],
              );
            },
          ),
        ),
      ],
    );
  }
}
