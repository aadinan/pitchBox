import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../../domain/models/auth_session.dart';

/// Persists JWT and turf session securely in Android Keystore via flutter_secure_storage.
class SecureAuthStorage {
  SecureAuthStorage({FlutterSecureStorage? storage})
      : _storage = storage ??
            const FlutterSecureStorage(
              aOptions: AndroidOptions(
                encryptedSharedPreferences: true,
              ),
            );

  static const String _keyJwt = 'pitchbox_jwt_token';
  static const String _keyTurfId = 'pitchbox_turf_id';
  static const String _keySessionJson = 'pitchbox_session_json';

  final FlutterSecureStorage _storage;

  Future<void> saveSession(AuthSession session) async {
    await _storage.write(key: _keyJwt, value: session.accessToken);
    await _storage.write(key: _keyTurfId, value: session.turfId);
    await _storage.write(
      key: _keySessionJson,
      value: jsonEncode(session.toJson()),
    );
  }

  Future<AuthSession?> readSession() async {
    final raw = await _storage.read(key: _keySessionJson);
    if (raw != null && raw.isNotEmpty) {
      try {
        final decoded = jsonDecode(raw);
        if (decoded is Map<String, dynamic>) {
          final session = AuthSession.fromJson(decoded);
          if (session.isValid) return session;
        }
      } catch (_) {
        // Fallback to raw token/turf keys below.
      }
    }

    final jwt = await _storage.read(key: _keyJwt);
    final turfId = await _storage.read(key: _keyTurfId);
    if (jwt == null || jwt.isEmpty || turfId == null || turfId.isEmpty) {
      return null;
    }
    return AuthSession(
      accessToken: jwt,
      turfId: turfId,
      userId: '',
      userName: 'Caretaker',
      mobile: '',
      role: 'CARETAKER',
    );
  }

  Future<String?> readToken() => _storage.read(key: _keyJwt);

  Future<String?> readTurfId() => _storage.read(key: _keyTurfId);

  Future<void> clearSession() async {
    await _storage.delete(key: _keyJwt);
    await _storage.delete(key: _keyTurfId);
    await _storage.delete(key: _keySessionJson);
  }
}
