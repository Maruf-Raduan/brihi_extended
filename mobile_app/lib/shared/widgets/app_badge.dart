import 'package:flutter/material.dart';

import 'package:brihi/core/theme/app_theme.dart';

enum BadgeTone { lime, success, warning, secondary, outline, destructive }

/// Small pill used for statuses, seasons, zones and tags.
class AppBadge extends StatelessWidget {
  const AppBadge(this.label, {super.key, this.tone = BadgeTone.secondary, this.icon});

  final String label;
  final BadgeTone tone;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final colors = context.brihi;
    final scheme = context.scheme;
    final (Color bg, Color fg, Color? border) = switch (tone) {
      BadgeTone.lime => (colors.accent, colors.onAccent, null),
      BadgeTone.success => (colors.success.withValues(alpha: 0.14), colors.success, null),
      BadgeTone.warning => (colors.warning.withValues(alpha: 0.16), colors.warning, null),
      BadgeTone.destructive => (scheme.error.withValues(alpha: 0.14), scheme.error, null),
      BadgeTone.secondary => (scheme.secondary, scheme.onSecondary, null),
      BadgeTone.outline => (Colors.transparent, scheme.onSurface, scheme.outline),
    };
    return DecoratedBox(
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(99),
        border: border == null ? null : Border.all(color: border),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (icon != null) ...[Icon(icon, size: 14, color: fg), const SizedBox(width: 4)],
            Flexible(
              child: Text(
                label,
                style: TextStyle(color: fg, fontSize: 12, fontWeight: FontWeight.w700),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
