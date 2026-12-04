#!/usr/bin/env bash
# One-time setup: generates the android/ project around lib/, then applies Brihi's manifest and Gradle settings.
# Requires the Flutter SDK (https://docs.flutter.dev/get-started/install) on PATH.
set -euo pipefail
cd "$(dirname "$0")/.."

flutter create --platforms=android --org org.brihi --project-name brihi --no-overwrite .
rm -f test/widget_test.dart   # the template test targets a counter app that does not exist here
python3 tool/patch_android.py
flutter pub get
dart run flutter_launcher_icons
