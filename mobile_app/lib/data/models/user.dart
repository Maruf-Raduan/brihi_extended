import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/utils/json_utils.dart';

class User {
  const User({required this.id, required this.phone, required this.fullName, required this.language});

  factory User.fromJson(Map<String, dynamic> json) => User(
        id: asString(json['id']),
        phone: asString(json['phone']),
        fullName: asString(json['full_name']),
        language: Lang.fromCode(asStringOrNull(json['language'])),
      );

  final String id;
  final String phone;
  final String fullName;
  final Lang language;
}

class AuthResult {
  const AuthResult({required this.accessToken, this.user});

  factory AuthResult.fromJson(Map<String, dynamic> json) => AuthResult(
        accessToken: asString(json['access_token']),
        user: json['user'] is Map ? User.fromJson(asMap(json['user'])) : null,
      );

  final String accessToken;
  final User? user;
}

class Health {
  const Health({required this.status, required this.version});

  factory Health.fromJson(Map<String, dynamic> json) =>
      Health(status: asString(json['status']), version: asString(json['version']));

  final String status;
  final String version;
}
