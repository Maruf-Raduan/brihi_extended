import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/features/intro/intro_state.dart';
import 'package:brihi/shared/widgets/brand.dart';

typedef _Page = ({String key, IconData icon, Color tone, List<IconData> around});

const _pages = <_Page>[
  (key: 'water', icon: Icons.water_drop_rounded, tone: BrihiPalette.sky, around: [Icons.wb_sunny_rounded, Icons.grass_rounded, Icons.straighten_rounded]),
  (key: 'fert', icon: Icons.science_rounded, tone: BrihiPalette.primary, around: [Icons.eco_rounded, Icons.scale_rounded, Icons.menu_book_rounded]),
  (key: 'ask', icon: Icons.mic_rounded, tone: Color(0xFF7C3AED), around: [Icons.chat_bubble_rounded, Icons.notifications_active_rounded, Icons.event_rounded]),
];

/// First-run tour: choose a language, then three short steps about what brihi does.
class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  final _pager = PageController();
  int _at = 0;

  int get _count => _pages.length + 1; // the language step comes first
  bool get _last => _at == _count - 1;

  @override
  void dispose() {
    _pager.dispose();
    super.dispose();
  }

  void _go(int page) {
    if (MediaQuery.disableAnimationsOf(context)) {
      _pager.jumpToPage(page);
    } else {
      _pager.animateToPage(page, duration: const Duration(milliseconds: 380), curve: Curves.easeOutCubic);
    }
  }

  void _finish() => context.read<IntroState>().finishOnboarding();

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final tone = _at == 0 ? context.scheme.primary : _pages[_at - 1].tone;
    return Scaffold(
      body: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 12, 8, 0),
              child: Row(
                children: [
                  Expanded(child: _Progress(count: _count, at: _at, color: tone)),
                  const SizedBox(width: 8),
                  TextButton(
                    onPressed: _last ? null : _finish,
                    child: AnimatedOpacity(
                      opacity: _last ? 0 : 1,
                      duration: const Duration(milliseconds: 200),
                      child: Text(i18n.t('intro.skip')),
                    ),
                  ),
                ],
              ),
            ),
            Expanded(
              child: PageView(
                controller: _pager,
                onPageChanged: (i) => setState(() => _at = i),
                children: [
                  const _LanguageStep(),
                  for (final page in _pages) _FeatureStep(page: page),
                ],
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 20),
              child: Row(
                children: [
                  AnimatedSwitcher(
                    duration: const Duration(milliseconds: 200),
                    child: _at == 0
                        ? const SizedBox(width: 52, height: 52)
                        : IconButton.outlined(
                            key: const ValueKey('back'),
                            tooltip: i18n.t('common.back'),
                            onPressed: () => _go(_at - 1),
                            style: IconButton.styleFrom(
                              minimumSize: const Size(52, 52),
                              side: BorderSide(color: context.scheme.outlineVariant),
                            ),
                            icon: const Icon(Icons.arrow_back_rounded),
                          ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton(
                      style: FilledButton.styleFrom(
                        backgroundColor: tone,
                        minimumSize: const Size.fromHeight(52),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                      ),
                      onPressed: _last ? _finish : () => _go(_at + 1),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Text(i18n.t(_last ? 'intro.start' : 'intro.next')),
                          const SizedBox(width: 8),
                          Icon(_last ? Icons.check_rounded : Icons.arrow_forward_rounded, size: 20),
                        ],
                      ),
                    ),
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

class _Progress extends StatelessWidget {
  const _Progress({required this.count, required this.at, required this.color});

  final int count;
  final int at;
  final Color color;

  @override
  Widget build(BuildContext context) => Semantics(
        label: '${at + 1} / $count',
        child: Row(
          children: [
            for (var i = 0; i < count; i++) ...[
              if (i > 0) const SizedBox(width: 6),
              Expanded(
                flex: i == at ? 3 : 1,
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 300),
                  height: 6,
                  decoration: BoxDecoration(
                    color: i <= at ? color : context.scheme.outlineVariant,
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
              ),
            ],
          ],
        ),
      );
}

class _LanguageStep extends StatelessWidget {
  const _LanguageStep();

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return ListView(
      padding: const EdgeInsets.fromLTRB(24, 32, 24, 16),
      children: [
        const Center(child: Logo(size: 88)),
        const SizedBox(height: 24),
        Text(
          i18n.t('intro.welcome'),
          textAlign: TextAlign.center,
          style: context.textStyles.headlineSmall,
        ),
        const SizedBox(height: 8),
        Text(
          i18n.t('intro.welcomeSub'),
          textAlign: TextAlign.center,
          style: TextStyle(color: context.brihi.mutedForeground, fontSize: 15),
        ),
        const SizedBox(height: 32),
        Text(i18n.t('intro.chooseLang'), style: context.textStyles.titleMedium),
        const SizedBox(height: 12),
        for (final (lang, name, sub) in [(Lang.bn, 'বাংলা', 'Bangla'), (Lang.en, 'English', 'ইংরেজি')]) ...[
          _LangOption(lang: lang, name: name, sub: sub),
          const SizedBox(height: 10),
        ],
      ],
    );
  }
}

class _LangOption extends StatelessWidget {
  const _LangOption({required this.lang, required this.name, required this.sub});

  final Lang lang;
  final String name;
  final String sub;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final on = i18n.lang == lang;
    final scheme = context.scheme;
    return Semantics(
      selected: on,
      button: true,
      child: Material(
        color: on ? scheme.primaryContainer : scheme.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: on ? scheme.primary : scheme.outlineVariant, width: on ? 1.6 : 1),
        ),
        child: InkWell(
          borderRadius: BorderRadius.circular(16),
          onTap: () => i18n.setLang(lang),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
            child: Row(
              children: [
                CircleAvatar(
                  radius: 20,
                  backgroundColor: on ? scheme.primary : scheme.surfaceContainerHighest,
                  child: Text(
                    lang == Lang.bn ? 'অ' : 'A',
                    style: TextStyle(fontWeight: FontWeight.w800, color: on ? scheme.onPrimary : scheme.onSurface),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(name, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                      Text(sub, style: TextStyle(color: context.brihi.mutedForeground, fontSize: 13)),
                    ],
                  ),
                ),
                AnimatedScale(
                  scale: on ? 1 : 0,
                  duration: const Duration(milliseconds: 200),
                  child: Icon(Icons.check_circle_rounded, color: scheme.primary),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _FeatureStep extends StatelessWidget {
  const _FeatureStep({required this.page});

  final _Page page;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return LayoutBuilder(
      builder: (context, box) => SingleChildScrollView(
        padding: const EdgeInsets.symmetric(horizontal: 28),
        child: ConstrainedBox(
          constraints: BoxConstraints(minHeight: box.maxHeight),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              _Illustration(page: page),
              const SizedBox(height: 36),
              Text(
                i18n.t('intro.${page.key}.title'),
                textAlign: TextAlign.center,
                style: context.textStyles.headlineSmall,
              ),
              const SizedBox(height: 10),
              Text(
                i18n.t('intro.${page.key}.body'),
                textAlign: TextAlign.center,
                style: TextStyle(color: context.brihi.mutedForeground, fontSize: 15, height: 1.5),
              ),
              const SizedBox(height: 24),
            ],
          ),
        ),
      ),
    );
  }
}

/// Soft rings, a big icon tile and three small icons floating around it.
class _Illustration extends StatefulWidget {
  const _Illustration({required this.page});

  final _Page page;

  @override
  State<_Illustration> createState() => _IllustrationState();
}

class _IllustrationState extends State<_Illustration> with SingleTickerProviderStateMixin {
  late final AnimationController _float = AnimationController(vsync: this, duration: const Duration(seconds: 4));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!MediaQuery.disableAnimationsOf(context) && !_float.isAnimating) _float.repeat();
  }

  @override
  void dispose() {
    _float.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final tone = widget.page.tone;
    final dark = Theme.of(context).brightness == Brightness.dark;
    const spots = [Alignment(-0.92, -0.55), Alignment(0.95, -0.2), Alignment(-0.6, 0.9)];
    return SizedBox.square(
      dimension: 260,
      child: AnimatedBuilder(
        animation: _float,
        builder: (context, _) => Stack(
          alignment: Alignment.center,
          children: [
            for (final (size, alpha) in [(260.0, 0.07), (200.0, 0.11), (140.0, 0.16)])
              Container(
                width: size,
                height: size,
                decoration: BoxDecoration(shape: BoxShape.circle, color: tone.withValues(alpha: dark ? alpha * 1.6 : alpha)),
              ),
            Transform.translate(
              offset: Offset(0, 4 * math.sin(_float.value * 2 * math.pi)),
              child: Container(
                width: 104,
                height: 104,
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(30),
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [Color.lerp(tone, Colors.white, 0.15)!, tone],
                  ),
                  boxShadow: [BoxShadow(color: tone.withValues(alpha: 0.35), blurRadius: 28, offset: const Offset(0, 12))],
                ),
                child: Icon(widget.page.icon, color: Colors.white, size: 52),
              ),
            ),
            for (var i = 0; i < spots.length; i++)
              Align(
                alignment: spots[i],
                child: Transform.translate(
                  offset: Offset(0, 6 * math.sin((_float.value + i / 3) * 2 * math.pi)),
                  child: Container(
                    width: 50,
                    height: 50,
                    decoration: BoxDecoration(
                      color: context.scheme.surface,
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(color: context.scheme.outlineVariant),
                      boxShadow: const [BoxShadow(color: Color(0x14000000), blurRadius: 16, offset: Offset(0, 6))],
                    ),
                    child: Icon(widget.page.around[i], color: tone, size: 24),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
