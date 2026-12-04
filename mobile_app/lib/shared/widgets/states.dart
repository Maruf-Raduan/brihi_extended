import 'package:flutter/material.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';

class LoadingView extends StatelessWidget {
  const LoadingView({super.key});

  @override
  Widget build(BuildContext context) => const Padding(
        padding: EdgeInsets.symmetric(vertical: 48),
        child: Center(child: CircularProgressIndicator()),
      );
}

class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.icon, required this.title, this.body, this.action});

  final IconData icon;
  final String title;
  final String? body;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final colors = context.brihi;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 32, horizontal: 16),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          CircleAvatar(
            radius: 28,
            backgroundColor: colors.accent,
            child: Icon(icon, color: context.scheme.primary, size: 28),
          ),
          const SizedBox(height: 14),
          Text(title, textAlign: TextAlign.center, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
          if (body != null) ...[
            const SizedBox(height: 6),
            Text(body!, textAlign: TextAlign.center, style: TextStyle(color: colors.mutedForeground)),
          ],
          if (action != null) ...[const SizedBox(height: 16), action!],
        ],
      ),
    );
  }
}

/// Failure with a retry button; network errors get a friendlier message.
class ErrorState extends StatelessWidget {
  const ErrorState({super.key, required this.error, required this.onRetry});

  final Object error;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final isNetwork = error is ApiException && (error as ApiException).isNetwork;
    final message = errorText(
      error,
      networkMessage: i18n.t('common.networkError'),
      fallback: i18n.t('common.somethingWrong'),
    );
    return EmptyState(
      icon: isNetwork ? Icons.wifi_off_rounded : Icons.error_outline,
      title: message,
      action: OutlinedButton.icon(
        onPressed: onRetry,
        icon: const Icon(Icons.refresh),
        label: Text(i18n.t('common.retry')),
      ),
    );
  }
}
