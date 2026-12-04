/// Build-time configuration, overridable with `--dart-define`.
abstract final class Env {
  /// Backend root. `10.0.2.2` is the host machine as seen from the Android emulator;
  /// the API listens on port 8000 (see `backend/docker-compose.yml`).
  /// Behind the Caddy proxy use e.g. `--dart-define=API_BASE_URL=https://example.com/api`.
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000',
  );

  /// Shows the "demo farmer" shortcut on the login screen (matches `agri-db seed --demo`).
  static const bool showDemoLogin = bool.fromEnvironment('SHOW_DEMO_LOGIN');
}
