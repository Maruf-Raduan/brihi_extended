/// Error from the backend or the network. [status] 0 means no response (offline / timeout).
class ApiException implements Exception {
  const ApiException(this.message, this.status, [this.detail]);

  final String message;
  final int status;
  final Object? detail;

  bool get isNetwork => status == 0;
  bool get isUnauthorized => status == 401;

  @override
  String toString() => 'ApiException($status): $message';
}

/// The backend's `detail` is either a string or a list of validation problems
/// (`[{loc: ["body", "phone"], msg: "..."}]`).
String messageFromDetail(Object? detail, String fallback) {
  if (detail is String) return detail;
  if (detail is List) {
    return detail.map((d) {
      if (d is Map && d['msg'] != null) {
        final loc = d['loc'] is List ? (d['loc'] as List).where((p) => p != 'body').join('.') : '';
        return loc.isEmpty ? '${d['msg']}' : '$loc: ${d['msg']}';
      }
      return '$d';
    }).join('; ');
  }
  return fallback;
}
