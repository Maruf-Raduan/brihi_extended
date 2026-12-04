import 'package:flutter/material.dart';

import 'package:brihi/shared/widgets/brand.dart';

/// Shown while the stored session is being restored.
class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) => const Scaffold(
        body: Center(child: Logo(size: 96)),
      );
}
