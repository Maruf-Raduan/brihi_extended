/// Tolerant JSON readers: Postgres NUMERIC columns can arrive as strings.
double? asDoubleOrNull(Object? v) {
  if (v == null || v == '') return null;
  if (v is num) return v.toDouble();
  return double.tryParse('$v');
}

double asDouble(Object? v, [double fallback = 0]) => asDoubleOrNull(v) ?? fallback;

int? asIntOrNull(Object? v) => asDoubleOrNull(v)?.round();

int asInt(Object? v, [int fallback = 0]) => asIntOrNull(v) ?? fallback;

String? asStringOrNull(Object? v) => v?.toString();

String asString(Object? v, [String fallback = '']) => v?.toString() ?? fallback;

List<String> asStringList(Object? v) => v is List ? v.map((e) => '$e').toList() : const [];

Map<String, dynamic> asMap(Object? v) => v is Map ? Map<String, dynamic>.from(v) : <String, dynamic>{};

List<T> mapList<T>(Object? v, T Function(Map<String, dynamic> json) fromJson) =>
    v is List ? v.map((e) => fromJson(asMap(e))).toList() : <T>[];
