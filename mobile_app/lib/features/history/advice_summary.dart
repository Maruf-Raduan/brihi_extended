import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/utils/json_utils.dart';
import 'package:brihi/data/models/advice_record.dart';
import 'package:brihi/data/models/enums.dart';
import 'package:brihi/shared/widgets/app_badge.dart';

BadgeTone adviceKindTone(AdviceKind kind) => switch (kind) {
      AdviceKind.irrigation => BadgeTone.lime,
      AdviceKind.fertilizer => BadgeTone.warning,
      AdviceKind.variety => BadgeTone.secondary,
    };

/// One-line human summary of a stored advice record.
String adviceSummary(I18n i18n, AdviceRecord record) {
  final output = record.output;
  switch (record.kind) {
    case AdviceKind.irrigation:
      return output['irrigate'] == true
          ? i18n.t('hist.summary.irrigate', {'mm': i18n.n(asDouble(output['irrigation_mm']), 0)})
          : i18n.t('hist.summary.noIrrigate');
    case AdviceKind.fertilizer:
      final options = output['options'] is List ? (output['options'] as List).length : 0;
      final method = output['method'] == 'soil_test' ? 'soil_test' : 'zone_pattern';
      return i18n.t('hist.summary.fert', {'n': i18n.n(options, 0), 'method': i18n.t('fert.method.$method')});
    case AdviceKind.variety:
      final count = output['recommended'] is List ? (output['recommended'] as List).length : 0;
      final season = Season.tryParse(output['season']) ?? Season.boro;
      return i18n.t('hist.summary.variety', {'n': i18n.n(count, 0), 'season': i18n.t(season.labelKey)});
  }
}
