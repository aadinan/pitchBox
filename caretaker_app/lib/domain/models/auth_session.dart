/// Authenticated caretaker/owner session persisted in flutter_secure_storage.
class AuthSession {
  const AuthSession({
    required this.accessToken,
    required this.turfId,
    required this.userId,
    required this.userName,
    required this.mobile,
    required this.role,
    this.assignedGrounds = const [],
  });

  final String accessToken;
  final String turfId;
  final String userId;
  final String userName;
  final String mobile;
  final String role;
  final List<String> assignedGrounds;

  bool get isValid => accessToken.isNotEmpty && turfId.isNotEmpty;

  Map<String, dynamic> toJson() => {
        'access_token': accessToken,
        'turf_id': turfId,
        'user_id': userId,
        'user_name': userName,
        'mobile': mobile,
        'role': role,
        'assigned_grounds': assignedGrounds,
      };

  factory AuthSession.fromJson(Map<String, dynamic> json) {
    final groundsRaw = json['assigned_grounds'];
    final grounds = groundsRaw is List
        ? groundsRaw.map((e) => e.toString()).toList()
        : <String>[];
    return AuthSession(
      accessToken: (json['access_token'] ?? '').toString(),
      turfId: (json['turf_id'] ?? '').toString(),
      userId: (json['user_id'] ?? '').toString(),
      userName: (json['user_name'] ?? 'Caretaker').toString(),
      mobile: (json['mobile'] ?? '').toString(),
      role: (json['role'] ?? 'CARETAKER').toString().toUpperCase(),
      assignedGrounds: grounds,
    );
  }
}
