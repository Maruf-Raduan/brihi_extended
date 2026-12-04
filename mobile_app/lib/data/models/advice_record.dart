import 'package:brihi/core/utils/json_utils.dart';

enum AdviceKind {
  irrigation,
  fertilizer,
  variety;

  String get labelKey => 'hist.kind.$name';

  static AdviceKind parse(Object? v) => values.firstWhere((k) => k.name == v, orElse: () => AdviceKind.irrigation);
}

class AdviceRecord {
  const AdviceRecord({
    required this.id,
    required this.kind,
    required this.engineVersion,
    required this.input,
    required this.output,
    required this.createdAt,
  });

  factory AdviceRecord.fromJson(Map<String, dynamic> json) => AdviceRecord(
        id: asString(json['id']),
        kind: AdviceKind.parse(json['kind']),
        engineVersion: asString(json['engine_version']),
        input: asMap(json['input']),
        output: asMap(json['output']),
        createdAt: asString(json['created_at']),
      );

  final String id;
  final AdviceKind kind;
  final String engineVersion;
  final Map<String, dynamic> input;
  final Map<String, dynamic> output;
  final String createdAt;
}

/// An advice record tagged with the land it belongs to (dashboard "recent advice").
class RecentAdvice {
  const RecentAdvice({required this.record, required this.landId, required this.landName});

  final AdviceRecord record;
  final String landId;
  final String landName;
}
