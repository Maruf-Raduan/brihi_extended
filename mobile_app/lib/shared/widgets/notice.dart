import 'package:flutter/material.dart';

import 'package:brihi/core/theme/app_theme.dart';

enum NoticeTone { info, success, warning, error }

/// Inline message box (the web "Alert"): icon, optional title, body and optional action.
class Notice extends StatelessWidget {
  const Notice({
    super.key,
    this.tone = NoticeTone.info,
    this.title,
    this.message,
    this.child,
    this.action,
    this.icon,
  });

  final NoticeTone tone;
  final String? title;
  final String? message;
  final Widget? child;
  final Widget? action;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final colors = context.brihi;
    final scheme = context.scheme;
    final (Color accent, IconData defaultIcon) = switch (tone) {
      NoticeTone.info => (colors.onAccent, Icons.info_outline),
      NoticeTone.success => (colors.success, Icons.check_circle_outline),
      NoticeTone.warning => (colors.warning, Icons.warning_amber_rounded),
      NoticeTone.error => (scheme.error, Icons.error_outline),
    };
    final background = tone == NoticeTone.info ? colors.accent : accent.withValues(alpha: 0.1);
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: accent.withValues(alpha: 0.35)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon ?? defaultIcon, color: accent, size: 20),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (title != null)
                  Text(title!, style: TextStyle(color: accent, fontWeight: FontWeight.w800)),
                if (message != null)
                  Padding(
                    padding: EdgeInsets.only(top: title != null ? 2 : 0),
                    child: Text(message!, style: TextStyle(color: scheme.onSurface, fontSize: 14)),
                  ),
                if (child != null) child!,
                if (action != null) Padding(padding: const EdgeInsets.only(top: 8), child: action),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
