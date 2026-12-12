import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/storage/token_storage.dart';

/// SINGLE POINT OF NETWORK ACCESS.
///
/// [publicCall] sends no token (login, register, reference data); [privateCall] adds the Bearer token and,
/// on a 401, clears the session and fires [onUnauthorized] so the app returns to the login screen.
/// Feature code uses the typed wrappers in `AgriApi`, never this class directly.
class ApiClient {
  ApiClient({required this.baseUrl, required TokenStorage tokens, http.Client? client})
      : _tokens = tokens,
        _client = client ?? http.Client();

  /// Irrigation advice replays weather day by day and can take a while.
  static const _timeout = Duration(seconds: 60);

  final String baseUrl;
  final TokenStorage _tokens;
  final http.Client _client;

  /// Set by the auth controller.
  void Function()? onUnauthorized;

  Future<String?> token() => _tokens.read();

  Future<Object?> publicCall(String method, String path, {Object? body, Map<String, Object?>? query}) =>
      _send(method, path, body: body, query: query, authenticated: false);

  Future<Object?> privateCall(String method, String path, {Object? body, Map<String, Object?>? query}) =>
      _send(method, path, body: body, query: query, authenticated: true);

  /// A private call whose answer is a file (audio) instead of JSON.
  Future<Uint8List> privateBytes(String method, String path, {Object? body}) async =>
      await _send(method, path, body: body, authenticated: true, bytes: true) as Uint8List;

  Uri _uri(String path, Map<String, Object?>? query) {
    final root = baseUrl.replaceFirst(RegExp(r'/+$'), '');
    final params = <String, String>{
      for (final e in (query ?? const <String, Object?>{}).entries)
        if (e.value != null && '${e.value}'.isNotEmpty) e.key: '${e.value}',
    };
    return Uri.parse('$root$path').replace(queryParameters: params.isEmpty ? null : params);
  }

  Future<Object?> _send(
    String method,
    String path, {
    required bool authenticated,
    Object? body,
    Map<String, Object?>? query,
    bool bytes = false,
  }) async {
    final headers = <String, String>{'Accept': 'application/json'};
    if (body != null) headers['Content-Type'] = 'application/json';
    if (authenticated) {
      final token = await _tokens.read();
      if (token == null) {
        await _expireSession();
        throw const ApiException('Not signed in', 401);
      }
      headers['Authorization'] = 'Bearer $token';
    }

    final request = http.Request(method, _uri(path, query))..headers.addAll(headers);
    if (body != null) request.body = jsonEncode(body);

    final http.Response response;
    try {
      response = await http.Response.fromStream(await _client.send(request).timeout(_timeout));
    } on TimeoutException {
      throw const ApiException('Request timed out', 0);
    } on SocketException catch (e) {
      throw ApiException('Cannot reach the server', 0, e);
    } on http.ClientException catch (e) {
      throw ApiException('Cannot reach the server', 0, e);
    }

    if (response.statusCode == 204) return null;

    if (bytes && response.statusCode >= 200 && response.statusCode < 300) return response.bodyBytes;

    final payload = _decode(response);
    if (response.statusCode >= 200 && response.statusCode < 300) return payload;

    final detail = payload is Map && payload.containsKey('detail') ? payload['detail'] : payload;
    if (response.statusCode == 401 && authenticated) await _expireSession();
    throw ApiException(
      messageFromDetail(detail, 'Request failed (${response.statusCode})'),
      response.statusCode,
      detail,
    );
  }

  Object? _decode(http.Response response) {
    final text = utf8.decode(response.bodyBytes);
    if (text.isEmpty) return null;
    try {
      return jsonDecode(text);
    } on FormatException {
      return text;
    }
  }

  Future<void> _expireSession() async {
    await _tokens.clear();
    onUnauthorized?.call();
  }
}
