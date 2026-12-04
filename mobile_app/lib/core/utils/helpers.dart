import 'package:brihi/core/network/api_exception.dart';

/// Today's date (plus [offsetDays]) as `YYYY-MM-DD` in the local timezone.
String todayIso([int offsetDays = 0]) => dateToIso(DateTime.now().add(Duration(days: offsetDays)));

String dateToIso(DateTime d) =>
    '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

const _banglaDigits = '০১২৩৪৫৬৭৮৯';

/// Replaces Bangla digits (typed on a Bangla keyboard) with Latin ones; the API wants Latin digits.
String toLatinDigits(String s) =>
    s.replaceAllMapped(RegExp('[০-৯]'), (m) => '${_banglaDigits.indexOf(m[0]!)}');

/// Parses a number field. Empty -> `null`, junk -> `double.nan` (check with [isValidNumber]).
double? parseNum(String v) {
  final s = toLatinDigits(v.trim()).replaceAll('−', '-').replaceAll(',', '.');
  if (s.isEmpty) return null;
  return double.tryParse(s) ?? double.nan;
}

bool isValidNumber(String v) {
  final n = parseNum(v);
  return n != null && !n.isNaN;
}

/// Optional number field: empty or invalid -> `null`.
double? parseOptionalNum(String v) {
  final n = parseNum(v);
  return n == null || n.isNaN ? null : n;
}

const _sqmPerDecimal = 40.46856;

/// Litres in [mm] millimetres of water over [decimal] decimal of land (1 mm over 1 m² = 1 litre).
double litres(double mm, double decimal) => mm * decimal * _sqmPerDecimal;

/// User-facing text for any error thrown by a call.
String errorText(Object? e, {required String networkMessage, required String fallback}) {
  if (e is ApiException) return e.isNetwork ? networkMessage : e.message;
  if (e is Exception || e is Error) return '$e'.replaceFirst(RegExp(r'^\w+: '), '');
  return fallback;
}
