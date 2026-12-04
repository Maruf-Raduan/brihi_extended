import 'package:flutter/material.dart';

import 'package:brihi/core/i18n/i18n.dart';

/// Asks for confirmation of a destructive action; resolves to `true` when confirmed.
Future<bool> confirmDestructive(
  BuildContext context, {
  required String title,
  String? body,
}) async {
  final i18n = context.i18nRead;
  final result = await showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: Text(title),
      content: body == null ? null : Text(body),
      actions: [
        TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(i18n.t('common.cancel'))),
        FilledButton(
          style: FilledButton.styleFrom(backgroundColor: Theme.of(ctx).colorScheme.error),
          onPressed: () => Navigator.pop(ctx, true),
          child: Text(i18n.t('common.delete')),
        ),
      ],
    ),
  );
  return result ?? false;
}
