import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/i18n/strings_bn.dart';
import 'package:brihi/core/i18n/strings_en.dart';

void main() {
  test('Bangla and English define the same keys', () {
    expect(stringsBn.keys.toSet(), stringsEn.keys.toSet());
  });

  group('I18n', () {
    late I18n i18n;

    setUp(() async {
      SharedPreferences.setMockInitialValues({});
      i18n = I18n(await SharedPreferences.getInstance());
    });

    test('defaults to Bangla', () => expect(i18n.lang, Lang.bn));

    test('fills placeholders', () async {
      await i18n.setLang(Lang.en);
      expect(i18n.t('dash.greeting', {'name': 'Rahim'}), 'Hello, Rahim');
    });

    test('tx falls back for unknown keys', () => expect(i18n.tx('nope.nope', 'x'), 'x'));

    test('range collapses equal bounds', () async {
      await i18n.setLang(Lang.en);
      expect(i18n.range(10, 10, 0), '10');
      expect(i18n.range(10, 20, 0), '10–20');
      expect(i18n.range(null, null), '—');
    });

    test('remembers the language', () async {
      await i18n.setLang(Lang.en);
      expect(Lang.fromCode((await SharedPreferences.getInstance()).getString('brihi.lang')), Lang.en);
    });
  });
}
