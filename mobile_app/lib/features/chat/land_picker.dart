import 'package:flutter/material.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/models/land.dart';

/// "Which land is this question about?": a rounded button showing the chosen land, opening a bottom sheet with the
/// farmer's lands. Locked (no sheet, lock icon) once the conversation has started, because a chat stays on one land.
class ChatLandPicker extends StatelessWidget {
  const ChatLandPicker({super.key, required this.lands, required this.landId, required this.onChanged});

  final List<LandWithCrop> lands;
  final String? landId;

  /// Null once the conversation has started.
  final ValueChanged<String?>? onChanged;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final scheme = context.scheme;
    final chosen = lands.where((x) => x.land.id == landId).firstOrNull;
    final locked = onChanged == null;
    return Material(
      color: context.brihi.accent.withValues(alpha: 0.55),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: scheme.outlineVariant),
      ),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: locked ? () => _showLocked(context) : () => _pick(context),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          child: Row(
            children: [
              _LandIcon(general: chosen == null),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      i18n.t('chat.land'),
                      style: TextStyle(fontSize: 12, color: context.brihi.mutedForeground),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      chosen?.land.name ?? i18n.t('chat.landAny'),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
                    ),
                    if (chosen != null)
                      Text(
                        landSummary(i18n, chosen),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(fontSize: 12, color: context.brihi.mutedForeground),
                      ),
                  ],
                ),
              ),
              Icon(locked ? Icons.lock_outline : Icons.expand_more, color: scheme.primary),
            ],
          ),
        ),
      ),
    );
  }

  void _showLocked(BuildContext context) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(context.i18nRead.t('chat.landLocked'))));
  }

  Future<void> _pick(BuildContext context) async {
    final picked = await showModalBottomSheet<_Choice>(
      context: context,
      showDragHandle: true,
      useSafeArea: true,
      isScrollControlled: true,
      builder: (_) => _LandSheet(lands: lands, landId: landId),
    );
    if (picked != null) onChanged?.call(picked.landId);
  }
}

/// "12 decimal · Low land · Boro" for one land.
String landSummary(I18n i18n, LandWithCrop x) => [
      '${i18n.n(x.land.areaDecimal, 1)} ${i18n.t('unit.decimal')}',
      if (x.land.landType != null) i18n.t(x.land.landType!.labelKey),
      if (x.active != null) i18n.t(x.active!.season.labelKey),
    ].join(' · ');

/// The sheet's answer; a class so that "no specific land" (null id) differs from "closed without choosing".
class _Choice {
  const _Choice(this.landId);

  final String? landId;
}

class _LandSheet extends StatelessWidget {
  const _LandSheet({required this.lands, required this.landId});

  final List<LandWithCrop> lands;
  final String? landId;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return ConstrainedBox(
      constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.7),
      child: ListView(
        shrinkWrap: true,
        padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
        children: [
          Text(i18n.t('chat.landPickTitle'), style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
          const SizedBox(height: 12),
          for (final x in lands) ...[
            _SheetTile(
              general: false,
              title: x.land.name,
              subtitle: landSummary(i18n, x),
              selected: x.land.id == landId,
              onTap: () => Navigator.pop(context, _Choice(x.land.id)),
            ),
            const SizedBox(height: 8),
          ],
          _SheetTile(
            general: true,
            title: i18n.t('chat.landAny'),
            subtitle: i18n.t('chat.landAnySub'),
            selected: landId == null,
            onTap: () => Navigator.pop(context, const _Choice(null)),
          ),
        ],
      ),
    );
  }
}

class _SheetTile extends StatelessWidget {
  const _SheetTile({
    required this.general,
    required this.title,
    required this.subtitle,
    required this.selected,
    required this.onTap,
  });

  final bool general;
  final String title;
  final String subtitle;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    return Material(
      color: selected ? scheme.primary.withValues(alpha: 0.08) : scheme.surface,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: BorderSide(color: selected ? scheme.primary : scheme.outlineVariant, width: selected ? 1.5 : 1),
      ),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Row(
            children: [
              _LandIcon(general: general),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w800)),
                    const SizedBox(height: 2),
                    Text(subtitle, style: TextStyle(fontSize: 12, color: context.brihi.mutedForeground)),
                  ],
                ),
              ),
              if (selected) Icon(Icons.check_circle, color: scheme.primary),
            ],
          ),
        ),
      ),
    );
  }
}

class _LandIcon extends StatelessWidget {
  const _LandIcon({required this.general});

  final bool general;

  @override
  Widget build(BuildContext context) => CircleAvatar(
        radius: 20,
        backgroundColor: context.scheme.primary.withValues(alpha: 0.12),
        child: Icon(general ? Icons.forum_outlined : Icons.grass, size: 22, color: context.scheme.primary),
      );
}
