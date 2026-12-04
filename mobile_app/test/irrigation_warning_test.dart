import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/features/advice_messages.dart';

const _forecast =
    'forecast: assumes you irrigate about 87 mm on 2026-10-24 as advised; if you do not, ask again on that day';

Future<I18n> _i18n(String lang) async {
  SharedPreferences.setMockInitialValues({'brihi.lang': lang});
  return I18n(await SharedPreferences.getInstance());
}

void main() {
  setUpAll(initializeDateFormatting);

  test('forecast warning is shown in Bangla in Bangla mode', () async {
    final text = adviceMessage(await _i18n('bn'), _forecast);
    expect(text, startsWith('পূর্বাভাস'));
    expect(text, contains('৮৭')); // amount in Bangla digits
  });

  test('forecast warning stays English in English mode', () async {
    final text = adviceMessage(await _i18n('en'), _forecast);
    expect(text, startsWith('Forecast:'));
    expect(text, contains('87 mm'));
  });

  test('unknown warnings are shown as sent', () async {
    expect(adviceMessage(await _i18n('bn'), 'something new'), 'something new');
  });

  test('engine errors are shown in Bangla in Bangla mode and stay English in English mode', () async {
    const tooMuch =
        'the computed irrigation (136 mm) is more than one irrigation can be (about 106 mm); '
        "the field's recorded water state is not reliable. Enter today's tube reading (water observation), then ask again";
    final bn = adviceMessage(await _i18n('bn'), tooMuch);
    expect(bn, contains('১৩৬'));
    expect(bn, contains('১০৬'));
    expect(adviceMessage(await _i18n('en'), tooMuch), contains('136 mm'));
    expect(
      adviceMessage(await _i18n('bn'), 'no transplanting date: for transplanted rice ...'),
      startsWith('চারা রোপণের তারিখ'),
    );
    expect(
      adviceMessage(
        await _i18n('bn'),
        'water state unknown: the field reached the AWD trigger on 2026-10-24 and no',
      ),
      contains('২৪'),
    );
  });

  test('fertilizer and irrigation notes are shown in Bangla in Bangla mode', () async {
    final bn = await _i18n('bn');
    final noPattern = adviceMessage(bn, 'FRG Ch.8 prints no Boro pattern for AEZ 22 at yield goal 4.0');
    expect(noPattern, contains('বোরো'));
    expect(noPattern, contains('২২'));
    expect(adviceMessage(bn, 'land has no elevation_m; 0 m used (affects pressure/Rso slightly)'), startsWith('জমির উচ্চতা'));
    expect(adviceMessage(bn, 'yield_goal_t_ha required for Boro; available: [5.0, 6.0, 7.5]'), contains('৭.৫'));
    final en = await _i18n('en');
    expect(adviceMessage(en, 'FRG Ch.8 prints no Boro pattern for AEZ 22'), contains('Boro dose for zone 22'));
  });

  test('pre-harvest stop is shown in Bangla in Bangla mode', () async {
    const msg = 'last weeks before harvest: stop irrigating from 2026-11-01 (expected harvest 2026-11-16); let the field dry';
    final bn = adviceMessage(await _i18n('bn'), msg);
    expect(bn, contains('সেচ বন্ধ'));
    expect(bn, contains('১৬'));
    expect(adviceMessage(await _i18n('en'), msg), startsWith('Last weeks before harvest'));
  });

  test('irrigation already logged today is explained in Bangla', () async {
    final bn = await _i18n('bn');
    final more = adviceMessage(bn, 'already logged 30 mm of irrigation on 2026-10-23; about 32 mm more is needed');
    expect(more, contains('৩২'));
    expect(more, contains('আরও'));
    expect(adviceMessage(bn, 'already logged 80 mm of irrigation on 2026-10-23; no more is needed today'), contains('লাগবে না'));
  });

  test('wait-for-pipe warning is shown in Bangla in Bangla mode', () async {
    const wait = "yesterday's tube reading is above the irrigation level: do not irrigate yet; read the pipe again "
        'and irrigate when it reaches the irrigation level';
    expect(adviceMessage(await _i18n('bn'), wait), contains('এখনই সেচ দেবেন না'));
    expect(adviceMessage(await _i18n('en'), wait), startsWith("Yesterday's pipe reading"));
  });
}
