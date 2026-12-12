import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_client.dart';
import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/storage/token_storage.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/features/auth/auth_controller.dart';

class MemoryTokens implements TokenStorage {
  String? token = 'saved';

  @override
  Future<String?> read() async => token;

  @override
  Future<void> write(String value) async => token = value;

  @override
  Future<void> clear() async => token = null;
}

(AgriApi, ApiClient) api(MemoryTokens tokens, MockClientHandler handler) {
  final client = ApiClient(baseUrl: 'http://test', tokens: tokens, client: MockClient(handler));
  return (AgriApi(client), client);
}

Future<MemoryTokens> restoreWith(MockClientHandler handler) async {
  SharedPreferences.setMockInitialValues({});
  final tokens = MemoryTokens();
  final (agri, client) = api(tokens, handler);
  final auth = AuthController(
    api: agri,
    client: client,
    tokens: tokens,
    i18n: I18n(await SharedPreferences.getInstance()),
  );
  await auth.restore();
  return tokens;
}

void main() {
  test('starting without a network keeps the session', () async {
    final tokens = await restoreWith((_) async => throw const SocketException('offline'));
    expect(tokens.token, 'saved');
  });

  test('an expired session is dropped', () async {
    final tokens = await restoreWith((_) async => http.Response('{}', 401));
    expect(tokens.token, isNull);
  });

  test('a failed crop request is not mistaken for a land without a crop', () async {
    final (agri, _) = api(MemoryTokens(), (request) async {
      if (request.url.path != '/lands') return http.Response('{}', 500);
      return http.Response(jsonEncode([{'id': 'l1', 'name': 'Plot'}]), 200);
    });
    expect((await agri.listLandsWithCrops()).single.active, isNull);
    await expectLater(agri.listLandsWithCrops(strict: true), throwsA(isA<ApiException>()));
  });
}
