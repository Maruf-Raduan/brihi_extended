import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/router/app_router.dart';
import 'package:brihi/data/lands_store.dart';
import 'package:brihi/features/lands/widgets/land_card.dart';
import 'package:brihi/shared/widgets/section_card.dart';
import 'package:brihi/shared/widgets/states.dart';

class LandsScreen extends StatelessWidget {
  const LandsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final store = context.watch<LandsStore>();
    final items = store.data;

    return Scaffold(
      appBar: AppBar(title: Text(i18n.t('lands.title'))),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => context.push(Routes.newLand),
        icon: const Icon(Icons.add),
        label: Text(i18n.t('lands.new')),
      ),
      body: RefreshIndicator(
        onRefresh: store.reload,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(16, 4, 16, 96),
          children: [
            Caption(i18n.t('lands.sub')),
            const SizedBox(height: 12),
            if (items == null && store.error != null)
              ErrorState(error: store.error!, onRetry: store.reload)
            else if (items == null)
              const LoadingView()
            else if (items.isEmpty)
              EmptyState(icon: Icons.grass, title: i18n.t('lands.empty'), body: i18n.t('dash.noLandsSub'))
            else
              for (final item in items) ...[LandCard(item: item), const SizedBox(height: 12)],
          ],
        ),
      ),
    );
  }
}
