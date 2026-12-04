import 'package:brihi/core/i18n/i18n.dart';

enum Season {
  aus('Aus'),
  aman('Aman'),
  boro('Boro');

  const Season(this.wire);
  final String wire;

  String get labelKey => 'season.$wire';
  String get hintKey => 'season.$wire.hint';

  static Season? tryParse(Object? v) {
    for (final s in values) {
      if (s.wire == v) return s;
    }
    return null;
  }
}

enum LandType {
  hl('HL'),
  mhl('MHL'),
  mll('MLL'),
  ll('LL'),
  vll('VLL');

  const LandType(this.wire);
  final String wire;

  String get labelKey => 'landType.$wire';

  static LandType? tryParse(Object? v) {
    for (final t in values) {
      if (t.wire == v) return t;
    }
    return null;
  }
}

enum PercolationScenario {
  low,
  typical,
  high;

  String get wire => name;
  String get labelKey => 'irr.scenario.$name';
}

enum StressNeed {
  salinity,
  drought,
  flood,
  cold,
  tidal,
  haor,
  char;

  String get wire => name;
  String get labelKey => 'var.need.$name';
}

enum Establishment {
  transplanted,
  directSeeded('direct_seeded');

  const Establishment([String? wire]) : _wire = wire;
  final String? _wire;

  String get wire => _wire ?? name;
  String get labelKey => 'crops.$wire';

  static Establishment parse(Object? v) =>
      values.firstWhere((e) => e.wire == v, orElse: () => Establishment.transplanted);
}

enum IrrigationMethod {
  awd('AWD'),
  continuousFlooding('continuous_flooding'),
  other('other');

  const IrrigationMethod(this.wire);
  final String wire;

  String get labelKey => 'irr.method.$wire';

  static IrrigationMethod parse(Object? v) =>
      values.firstWhere((m) => m.wire == v, orElse: () => IrrigationMethod.other);
}

extension LangWire on Lang {
  String get wire => code;
}
