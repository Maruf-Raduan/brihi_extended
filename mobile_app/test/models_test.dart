import 'package:flutter_test/flutter_test.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/utils/crop_names.dart';
import 'package:brihi/data/models/chat.dart';
import 'package:brihi/data/models/enums.dart';
import 'package:brihi/data/models/fertilizer.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/features/chat/chat_bubble.dart';

void main() {
  test('Land reads NUMERIC columns that arrive as strings', () {
    final land = Land.fromJson({
      'id': 'l1',
      'name': 'Pukur par',
      'latitude': '24.6',
      'longitude': 90.4,
      'area_decimal': '33.5',
      'land_type': 'MHL',
      'bund_height_mm': '100',
    });
    expect(land.latitude, 24.6);
    expect(land.areaDecimal, 33.5);
    expect(land.landType, LandType.mhl);
    expect(land.bundHeightMm, 100);
    expect(land.readyForIrrigation, isFalse); // no soil type yet
  });

  test('LandInput sends the wire names the API expects', () {
    const input = LandInput(name: 'A', latitude: 1, longitude: 2, areaDecimal: 3, landType: LandType.vll);
    expect(input.toJson()['land_type'], 'VLL');
    expect(input.toJson()['area_decimal'], 3);
  });

  test('FertilizerLogInput only sends nutrients for manure', () {
    const chemical = FertilizerLogInput(appliedOn: '2026-01-01', organic: false, materialName: 'Urea', amountKg: 2);
    expect(chemical.toJson()['material_kind'], 'chemical');
    expect(chemical.toJson()['n_kg'], isNull);

    const manure = FertilizerLogInput(
      appliedOn: '2026-01-01',
      organic: true,
      materialName: 'Cow dung',
      amountKg: 50,
      nutrientsKg: {'N': 0.5},
    );
    expect(manure.toJson()['n_kg'], 0.5);
  });

  test('chat bubbles fold tool-call rows into the answer that used them', () {
    final bubbles = ChatBubbleData.fromMessages(const [
      ChatMessage(id: 1, role: 'user', content: 'Irrigate?', toolNames: []),
      ChatMessage(id: 2, role: 'assistant', content: '', toolNames: ['get_irrigation_advice']),
      ChatMessage(id: 3, role: 'assistant', content: 'Yes, 50 mm.', toolNames: []),
    ]);
    expect(bubbles.map((b) => b.fromUser), [true, false]);
    expect(bubbles.last.text, 'Yes, 50 mm.');
    expect(bubbles.last.tools, ['get_irrigation_advice']);
  });

  group('messageFromDetail', () {
    test('string detail is used as is', () => expect(messageFromDetail('nope', 'x'), 'nope'));

    test('validation list is joined without the body prefix', () {
      final detail = [
        {'loc': ['body', 'phone'], 'msg': 'too short'},
        {'loc': ['body'], 'msg': 'bad'},
      ];
      expect(messageFromDetail(detail, 'x'), 'phone: too short; bad');
    });

    test('unknown shapes use the fallback', () => expect(messageFromDetail(null, 'fallback'), 'fallback'));
  });

  test('FertilizerOption reads the cropping patterns that share a dose', () {
    final withPatterns = FertilizerOption.fromJson({
      'doses': [],
      'pages': ['163'],
      'warnings': [],
      'patterns': ['Boro - Fallow - T. Aman', 'Boro - T. Aus - T. Aman'],
    });
    expect(withPatterns.patterns, hasLength(2));
    expect(FertilizerOption.fromJson({'doses': [], 'pages': [], 'warnings': []}).patterns, isEmpty);
  });

  test('patternLabel translates FRG crop names to Bangla and keeps unknown ones', () {
    expect(patternLabel('Boro - Fallow - T. Aman', Lang.bn), 'বোরো – পতিত – রোপা আমন');
    expect(patternLabel('Boro - Fallow - T. Aman', Lang.en), 'Boro – Fallow – T. Aman');
    expect(patternLabel('Boro - Kaon', Lang.bn), 'বোরো – Kaon');
  });

  test('NutrientDose reads what is still needed after logged applications', () {
    final d = NutrientDose.fromJson({
      'nutrient': 'N',
      'min_kg_ha': 120,
      'max_kg_ha': 140,
      'applied_kg_ha': 30.5,
      'enough_applied': false,
      'for_land_still_needed_product_kg_min': 1.6,
      'for_land_still_needed_product_kg_max': 1.95,
    });
    expect(d.hasApplied, isTrue);
    expect(d.enoughApplied, isFalse);
    expect(d.forLandStillNeededProductKgMax, 1.95);
    expect(NutrientDose.fromJson({'nutrient': 'B', 'min_kg_ha': 1, 'max_kg_ha': 1}).hasApplied, isFalse);
  });
}
