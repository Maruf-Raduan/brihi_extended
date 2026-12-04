import 'package:flutter_test/flutter_test.dart';

import 'package:brihi/features/fertilizer/fertilizer_log_card.dart';

void main() {
  test('cow dung pre-fills N, P, K from FRG-2024 Appendix 6 (per tonne supplied)', () {
    final f = organicNutrientFill('cowdung (decomposed)', 500)!;
    expect(f['N'], 2.5);
    expect(f['P'], 0.75);
    expect(f['K'], 1.15);
  });

  test('no pre-fill for an unlisted manure or a missing amount; missing K stays empty', () {
    expect(organicNutrientFill('Vermicompost', 100), isNull);
    expect(organicNutrientFill('Farmyard manure', null), isNull);
    expect(organicNutrientFill('Bone meal', 1000)!['K'], isNull);
  });
}
