import 'package:brihi/core/i18n/i18n.dart';

/// One known engine message: its English pattern, the UI key, and the placeholders taken from the match.
class _Pattern {
  const _Pattern(this.re, this.key, [this.vars]);

  final String re;
  final String key;
  final Map<String, Object?> Function(RegExpMatch m, I18n i18n)? vars;
}

String _season(String s, I18n i) => const ['Aus', 'Aman', 'Boro'].contains(s) ? i.t('season.$s') : s;

// "5.0, 6.0, 7.5" -> "5, 6, 7.5" in the reader's digits
String _goals(String list, I18n i) => list.split(',').map((g) => i.n(double.parse(g.trim()), 1)).join(', ');

/// The advice engines (irrigation, fertilizer) write their errors and warnings in English. These patterns turn the
/// known ones into the reader's language, with numbers, dates and seasons formatted for it; anything not listed is
/// shown as sent. Same list as the web app (`web_frontend/src/lib/advice-messages.ts`).
final List<_Pattern> _patterns = [
  // ---- irrigation: warnings
  const _Pattern(r'^advice assumes the crop is not flowering; from flowering keep 2-4 cm of standing water',
      'irr.warn.notFlowering'),
  _Pattern(r'^forecast: assumes you irrigate about (\d+(?:\.\d+)?) mm on (\d{4}-\d{2}-\d{2}) as advised',
      'irr.warn.forecastAssumed', (m, i) => {'mm': i.n(double.parse(m.group(1)!), 0), 'date': i.d(m.group(2)!)}),
  const _Pattern(r'^no sowing_date: the Kc stage clock starts from transplanting_date', 'irr.warn.noSowing'),
  const _Pattern(r'^variety has no plant height', 'irr.warn.noHeight'),
  _Pattern(r'^no stored water state: assumed the field was at the target level \(\+?(-?\d+) mm\)', 'irr.warn.noState',
      (m, i) => {'mm': i.n(int.parse(m.group(1)!), 0)}),
  const _Pattern(r'^land has no elevation_m', 'irr.warn.noElevation'),
  const _Pattern(r'^the crop is past its maturity duration', 'irr.warn.pastMaturity'),
  _Pattern(r'^already logged (\d+) mm of irrigation on (\d{4}-\d{2}-\d{2}); about (\d+) mm more is needed',
      'irr.warn.loggedMore',
      (m, i) => {'done': i.n(int.parse(m.group(1)!), 0), 'date': i.d(m.group(2)!), 'more': i.n(int.parse(m.group(3)!), 0)}),
  _Pattern(r'^already logged (\d+) mm of irrigation on (\d{4}-\d{2}-\d{2}); no more is needed today',
      'irr.warn.loggedEnough', (m, i) => {'done': i.n(int.parse(m.group(1)!), 0), 'date': i.d(m.group(2)!)}),
  const _Pattern(r"^yesterday's tube reading is above the irrigation level", 'irr.warn.waitForPipe'),
  _Pattern(r'^last weeks before harvest: stop irrigating from (\d{4}-\d{2}-\d{2}) \(expected harvest (\d{4}-\d{2}-\d{2})\)',
      'irr.warn.harvestStop', (m, i) => {'from': i.d(m.group(1)!), 'harvest': i.d(m.group(2)!)}),
  // ---- irrigation: errors
  _Pattern(r'^water state unknown: the field reached the AWD trigger on (\d{4}-\d{2}-\d{2})', 'irr.err.unknown',
      (m, i) => {'date': i.d(m.group(1)!)}),
  _Pattern(r'^the computed irrigation \((\d+) mm\) is more than one irrigation can be \(about (\d+) mm\)',
      'irr.err.tooMuch', (m, i) => {'mm': i.n(int.parse(m.group(1)!), 0), 'max': i.n(int.parse(m.group(2)!), 0)}),
  const _Pattern(r'^no transplanting date', 'irr.err.noTransplanting'),
  _Pattern(r'^the crop is still in the seedbed \(transplanting on (\d{4}-\d{2}-\d{2})\)', 'irr.err.seedbed',
      (m, i) => {'date': i.d(m.group(1)!)}),
  const _Pattern(r'^the crop cycle has not started yet', 'irr.err.notStarted'),
  const _Pattern(r'^no active crop cycle', 'irr.err.noCycle'),
  const _Pattern(r'^the crop cycle has no variety', 'irr.err.noVariety'),
  const _Pattern(r'^land has no soil_type', 'irr.err.noSoil'),
  const _Pattern(r'^land has no bund_height_mm', 'irr.err.noBund'),
  const _Pattern(r'^no sourced .*percolation', 'irr.err.noPerc'),
  const _Pattern(r'^last water state is more than \d+ days old', 'irr.err.tooOld'),
  _Pattern(r'^weather missing for (\d+) day\(s\), e\.g\. (\d{4}-\d{2}-\d{2})', 'irr.err.weatherMissing',
      (m, i) => {'n': i.n(int.parse(m.group(1)!), 0), 'date': i.d(m.group(2)!)}),
  // ---- fertilizer: warnings
  const _Pattern(r'^Appendix 9 organic-manure adjustment not applied', 'fert.warn.organicNotApplied'),
  _Pattern(r'^(\w+): no soil-test value given, no dose computed', 'fert.warn.noSoilValue',
      (m, i) => {'nut': m.group(1)}),
  _Pattern(r'^(\w+): no dose row for ', 'fert.warn.noDoseRow', (m, i) => {'nut': m.group(1)}),
  // ---- fertilizer: errors
  _Pattern(r'^FRG Ch\.8 prints no (\w+) pattern for AEZ (\d+) at yield goal ([\d.]+)', 'fert.err.noPatternGoal',
      (m, i) => {
            'season': _season(m.group(1)!, i),
            'aez': i.n(int.parse(m.group(2)!), 0),
            'goal': i.n(double.parse(m.group(3)!), 1),
          }),
  _Pattern(r'^FRG Ch\.8 prints no (\w+) pattern for AEZ (\d+)', 'fert.err.noPattern',
      (m, i) => {'season': _season(m.group(1)!, i), 'aez': i.n(int.parse(m.group(2)!), 0)}),
  const _Pattern(r'^land has no AEZ', 'fert.err.noAez'),
  _Pattern(r'^yield_goal_t_ha required for (\w+); available: \[([^\]]*)\]', 'fert.err.needGoal',
      (m, i) => {'season': _season(m.group(1)!, i), 'goals': _goals(m.group(2)!, i)}),
  _Pattern(r'^no (\w+) table for yield goal ([\d.]+); available: \[([^\]]*)\]', 'fert.err.noGoal',
      (m, i) => {
            'season': _season(m.group(1)!, i),
            'goal': i.n(double.parse(m.group(2)!), 1),
            'goals': _goals(m.group(3)!, i),
          }),
];

/// The engine's message in the reader's language (unknown messages are shown as sent).
String adviceMessage(I18n i18n, String msg) {
  for (final p in _patterns) {
    final m = RegExp(p.re).firstMatch(msg);
    if (m != null) return i18n.t(p.key, p.vars?.call(m, i18n));
  }
  return msg;
}
