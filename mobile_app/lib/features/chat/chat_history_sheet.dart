import 'package:flutter/material.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/data/models/chat.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/resource_view.dart';
import 'package:brihi/shared/widgets/section_card.dart';

/// Lists earlier chats; resolves to the one the farmer picked.
Future<ChatSession?> showChatHistorySheet(
  BuildContext context, {
  required Resource<List<ChatSession>> sessions,
  required String? currentId,
}) =>
    showModalBottomSheet<ChatSession>(
      context: context,
      useSafeArea: true,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (_) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.6,
        maxChildSize: 0.9,
        builder: (context, controller) => _HistoryList(sessions: sessions, currentId: currentId, controller: controller),
      ),
    );

class _HistoryList extends StatelessWidget {
  const _HistoryList({required this.sessions, required this.currentId, required this.controller});

  final Resource<List<ChatSession>> sessions;
  final String? currentId;
  final ScrollController controller;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return ResourceView<List<ChatSession>>(
      resource: sessions,
      builder: (context, items) {
        if (items.isEmpty) {
          return Padding(padding: const EdgeInsets.all(24), child: Caption(i18n.t('chat.noSessions')));
        }
        return ListView(
          controller: controller,
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
          children: [
            Text(i18n.t('chat.history'), style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
            const SizedBox(height: 8),
            for (final session in items)
              ListTile(
                selected: session.id == currentId,
                title: Text(
                  session.title?.isNotEmpty == true ? session.title! : '…',
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                subtitle: Text(i18n.d(session.createdAt, withTime: true)),
                onTap: () => Navigator.pop(context, session),
              ),
          ],
        );
      },
    );
  }
}
