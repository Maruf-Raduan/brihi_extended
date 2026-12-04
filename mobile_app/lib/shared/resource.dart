import 'dart:async';

import 'package:flutter/foundation.dart';

/// Loads one value asynchronously and notifies listeners as it moves between loading, loaded and failed.
/// A reload that finishes after a newer one started is ignored. Dispose it with the owning State.
class Resource<T> extends ChangeNotifier {
  Resource(this._fetch, {bool autoLoad = true}) {
    if (autoLoad) unawaited(reload());
  }

  final Future<T> Function() _fetch;
  int _run = 0;
  bool _disposed = false;

  T? data;
  Object? error;
  bool loading = false;

  bool get hasData => data != null;

  Future<void> reload() async {
    final id = ++_run;
    loading = true;
    error = null;
    _notify();
    try {
      final result = await _fetch();
      if (id != _run) return;
      data = result;
    } catch (e) {
      if (id != _run) return;
      error = e;
    }
    loading = false;
    _notify();
  }

  /// Drops the data and cancels any in-flight load (e.g. on sign-out).
  void clear() {
    _run++;
    data = null;
    error = null;
    loading = false;
    _notify();
  }

  void _notify() {
    if (!_disposed) notifyListeners();
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }
}
