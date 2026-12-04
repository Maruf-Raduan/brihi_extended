import 'package:flutter_test/flutter_test.dart';

import 'package:brihi/core/utils/helpers.dart';

void main() {
  group('parseNum', () {
    test('empty is null', () => expect(parseNum('  '), isNull));
    test('reads Latin and Bangla digits', () {
      expect(parseNum('12.5'), 12.5);
      expect(parseNum('১২.৫'), 12.5);
    });
    test('accepts a decimal comma and a unicode minus', () {
      expect(parseNum('1,5'), 1.5);
      expect(parseNum('−150'), -150);
    });
    test('junk is NaN', () => expect(parseNum('abc')!.isNaN, isTrue));
  });

  test('dateToIso pads month and day', () => expect(dateToIso(DateTime(2026, 3, 7)), '2026-03-07'));

  test('litres: 1 mm over 1 decimal is 40.47 litres', () => expect(litres(1, 1), closeTo(40.47, 0.01)));

  test('toLatinDigits converts a Bangla phone number', () => expect(toLatinDigits('০১৭১২৩৪৫৬৭৮'), '01712345678'));
}
