import 'package:flutter/material.dart';

import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/states.dart';

/// Renders a [Resource]: spinner on first load, [ErrorState] on failure, [builder] once there is data.
/// Data stays on screen while a reload is running.
class ResourceView<T> extends StatelessWidget {
  const ResourceView({super.key, required this.resource, required this.builder, this.loading});

  final Resource<T> resource;
  final Widget Function(BuildContext context, T data) builder;
  final Widget? loading;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: resource,
        builder: (context, _) {
          final data = resource.data;
          if (data != null) return builder(context, data);
          final error = resource.error;
          if (error != null) return ErrorState(error: error, onRetry: resource.reload);
          return loading ?? const LoadingView();
        },
      );
}
