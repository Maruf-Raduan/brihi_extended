import 'package:flutter/material.dart';

import 'package:brihi/core/theme/app_theme.dart';

void showToast(BuildContext context, String message, {bool isError = false}) {
  final messenger = ScaffoldMessenger.of(context);
  messenger
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        content: Text(message),
        backgroundColor: isError ? context.scheme.error : context.brihi.success,
      ),
    );
}
