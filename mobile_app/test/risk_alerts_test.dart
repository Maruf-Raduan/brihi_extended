import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:brihi/core/notifications/risk_alerts.dart';

class FakeAlerts implements AlertDevice {
  final shown = <String>[];

  @override
  Future<void> show(int id, String title, String body, AlertKind kind) async => shown.add('$title|$body');
}

LandRisks land(String id, List<String>? risks, [AlertKind kind = AlertKind.field]) => (landId: id, land: id, kind: kind, flags: risks);

Future<(RiskAlerts, FakeAlerts)> alerts(List<LandRisks> Function() load, {bool enabled = true}) async {
  SharedPreferences.setMockInitialValues({if (enabled) 'brihi.reminders': true});
  final device = FakeAlerts();
  return (RiskAlerts(await SharedPreferences.getInstance(), device, (key) => key, () async => load()), device);
}

void main() {
  test('a risk is announced once, and again only after it has gone away', () async {
    var risks = ['flood'];
    final (service, device) = await alerts(() => [land('North', risks)]);
    await service.check();
    await service.check();
    expect(device.shown, ['North: sat.risk.flood|sat.risk.flood.advice']);
    risks = [];
    await service.check();
    risks = ['flood'];
    await service.check();
    expect(device.shown.length, 2);
  });

  test('a land that could not be judged keeps what was already announced', () async {
    List<String>? risks = ['decline'];
    final (service, device) = await alerts(() => [land('North', risks)]);
    await service.check();
    risks = null; // cloudy month or the satellite service is down
    await service.check();
    risks = ['decline'];
    await service.check();
    expect(device.shown.length, 1);
  });

  test('nothing is sent while reminders are off', () async {
    final (service, device) = await alerts(() => [land('North', ['flood'])], enabled: false);
    await service.check();
    expect(device.shown, isEmpty);
  });

  test('weather and leaf flags are told once each, and one kind failing keeps the others', () async {
    List<String>? sat = ['flood'];
    List<String>? weather = ['storm'];
    final (service, device) = await alerts(() => [
          land('North', sat),
          land('North', weather, AlertKind.weather),
          land('North', ['due'], AlertKind.leaf),
        ]);
    await service.check();
    expect(device.shown, [
      'North: sat.risk.flood|sat.risk.flood.advice',
      'North: weather.warn.storm|weather.tip.storm',
      'North: leaf.due|leaf.dueBody',
    ]);
    weather = null; // forecast service down: the storm must not be told again later
    sat = [];
    await service.check();
    weather = ['storm'];
    sat = ['flood'];
    await service.check();
    expect(device.shown.length, 4); // only the flood, which had gone away
  });
}
