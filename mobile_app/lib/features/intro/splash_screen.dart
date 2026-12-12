import 'package:flutter/material.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/shared/widgets/brand.dart';

/// Opening animation: the logo grows in, the name rises, a quiet loader below.
class SplashScreen extends StatefulWidget {
  const SplashScreen({super.key});

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen> with TickerProviderStateMixin {
  late final AnimationController _intro = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400));
  late final AnimationController _pulse = AnimationController(vsync: this, duration: const Duration(milliseconds: 1800));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _intro.value = 1;
    } else if (!_intro.isAnimating && _intro.value == 0) {
      _intro.forward();
      _pulse.repeat();
    }
  }

  @override
  void dispose() {
    _intro.dispose();
    _pulse.dispose();
    super.dispose();
  }

  Animation<double> _part(double from, double to, [Curve curve = Curves.easeOutCubic]) =>
      CurvedAnimation(parent: _intro, curve: Interval(from, to, curve: curve));

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final logo = _part(0, 0.55, Curves.easeOutBack);
    final name = _part(0.35, 0.8);
    final tagline = _part(0.55, 1);
    return Scaffold(
      body: DecoratedBox(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [Color(0xFF0B3D1E), BrihiPalette.leafDeep, Color(0xFF021A0C)],
          ),
        ),
        child: Stack(
          fit: StackFit.expand,
          children: [
            // soft light behind the logo
            const Align(
              alignment: Alignment(0, -0.25),
              child: SizedBox.square(
                dimension: 360,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: RadialGradient(colors: [Color(0x3384CC16), Color(0x0084CC16)]),
                  ),
                ),
              ),
            ),
            SafeArea(
              child: Column(
                children: [
                  const Spacer(flex: 3),
                  SizedBox.square(
                    dimension: 190,
                    child: Stack(
                      alignment: Alignment.center,
                      children: [
                        AnimatedBuilder(
                          animation: _pulse,
                          builder: (_, __) => Container(
                            width: 120 + 70 * _pulse.value,
                            height: 120 + 70 * _pulse.value,
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              border: Border.all(
                                color: BrihiPalette.lime.withValues(alpha: 0.45 * (1 - _pulse.value)),
                                width: 2,
                              ),
                            ),
                          ),
                        ),
                        ScaleTransition(
                          scale: logo,
                          child: FadeTransition(
                            opacity: logo,
                            child: DecoratedBox(
                              decoration: BoxDecoration(
                                borderRadius: BorderRadius.circular(30),
                                boxShadow: const [BoxShadow(color: Color(0x6684CC16), blurRadius: 40)],
                              ),
                              child: const Logo(size: 116),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 18),
                  _Rise(
                    animation: name,
                    child: const Text(
                      'ব্রীহি',
                      style: TextStyle(color: Colors.white, fontSize: 44, fontWeight: FontWeight.w800, height: 1.1),
                    ),
                  ),
                  _Rise(
                    animation: name,
                    child: const Text(
                      'brihi',
                      style: TextStyle(color: Color(0xFFA3E635), fontSize: 16, fontWeight: FontWeight.w700, letterSpacing: 4),
                    ),
                  ),
                  const SizedBox(height: 16),
                  _Rise(
                    animation: tagline,
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 40),
                      child: Text(
                        i18n.t('brand.tagline'),
                        textAlign: TextAlign.center,
                        style: const TextStyle(color: Color(0xCCFFFFFF), fontSize: 15, height: 1.4),
                      ),
                    ),
                  ),
                  const Spacer(flex: 4),
                  FadeTransition(opacity: tagline, child: _Dots(animation: _pulse)),
                  const SizedBox(height: 36),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Rise extends StatelessWidget {
  const _Rise({required this.animation, required this.child});

  final Animation<double> animation;
  final Widget child;

  @override
  Widget build(BuildContext context) => FadeTransition(
        opacity: animation,
        child: SlideTransition(
          position: Tween(begin: const Offset(0, 0.4), end: Offset.zero).animate(animation),
          child: child,
        ),
      );
}

/// Three dots that light up in turn.
class _Dots extends StatelessWidget {
  const _Dots({required this.animation});

  final Animation<double> animation;

  @override
  Widget build(BuildContext context) => AnimatedBuilder(
        animation: animation,
        builder: (_, __) => Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            for (var i = 0; i < 3; i++)
              Container(
                margin: const EdgeInsets.symmetric(horizontal: 4),
                width: 8,
                height: 8,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: Colors.white.withValues(alpha: (animation.value * 3).floor() % 3 == i ? 0.95 : 0.3),
                ),
              ),
          ],
        ),
      );
}
