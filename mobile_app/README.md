# Brihi — Android app

Flutter port of [`web_frontend`](../web_frontend): the same screens, the same API and the same Bangla/English
strings, laid out for a phone. Rice advice for Bangladeshi farmers — irrigation (AWD), fertilizer (FRG-2024),
variety shortlist, field diary and the chat assistant.

## Run it

1. Install the [Flutter SDK](https://docs.flutter.dev/get-started/install) (≥ 3.29) and Android Studio / an emulator.
2. Generate the Android project once (creates `android/`, grants INTERNET + location, sets minSdk 23, builds the icon):

   ```bash
   ./tool/setup_android.sh
   ```

3. Start the backend (`docker compose up` in the repo root, or `backend/`), then:

   ```bash
   flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
   ```

`10.0.2.2` is the host machine as seen from the Android emulator. On a real phone use your computer's LAN IP, or
the public URL (behind the Caddy proxy that is `https://<host>/api`). Other defines:

| define | default | meaning |
| --- | --- | --- |
| `API_BASE_URL` | `http://10.0.2.2:8000` | backend root, no trailing slash needed |
| `SHOW_DEMO_LOGIN` | `false` | shows the demo-farmer shortcut (`agri-db seed --demo`) |

To keep the settings in a file instead: `cp dart_defines.example.json dart_defines.json`, edit it, and run
`flutter run --dart-define-from-file=dart_defines.json` (`dart_defines.json` is git-ignored).

Release builds: serve the API over HTTPS and delete `android:usesCleartextTraffic` from the manifest.

```bash
flutter test      # unit tests
flutter analyze
flutter build apk --release --dart-define=API_BASE_URL=https://example.com/api
```

## Structure

```
lib/
  main.dart, app.dart        entry point and composition root (Provider)
  core/
    config/                  Env (--dart-define)
    network/                 ApiClient (the only HTTP code), ApiException
    storage/                 TokenStorage (secure storage)
    i18n/                    I18n + strings_bn/en (generated from the web dictionaries)
    theme/                   Brihi palette, light/dark ThemeData
    router/                  go_router, auth redirect
    utils/                   number/date helpers, tolerant JSON readers
  data/
    models/                  plain Dart models, fromJson / toJson
    api/agri_api.dart        one method per backend endpoint
    lands_store.dart         lands + active crop, shared by all screens
  features/                  auth, dashboard, lands, crops, irrigation, fertilizer, variety, history,
                             chat, reference, settings, shell (bottom navigation)
  shared/                    Resource (async loader), reusable widgets
```

Web → mobile mapping: `lib/api.ts` → `ApiClient`, `endpoints.ts` → `AgriApi`, `useResource` → `Resource` +
`ResourceView`, `i18n.tsx` → `I18n`, sidebar → bottom `NavigationBar`, dialogs → pages / bottom sheets.

## Translations

`strings_en.dart` / `strings_bn.dart` are generated from `web_frontend/src/lib/i18n-{en,bn}.ts`, so the two apps
stay word-for-word identical. After editing the web dictionaries, regenerate them with `node tool/gen_strings.mjs`.
