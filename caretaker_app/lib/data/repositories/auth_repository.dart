import 'package:dio/dio.dart';

import '../../domain/models/auth_session.dart';
import '../services/api_client.dart';
import '../services/secure_auth_storage.dart';

class AuthException implements Exception {
  const AuthException(this.message);
  final String message;

  @override
  String toString() => message;
}

class AuthRepository {
  AuthRepository({
    required ApiClient apiClient,
    required SecureAuthStorage storage,
  })  : _apiClient = apiClient,
        _storage = storage;

  final ApiClient _apiClient;
  final SecureAuthStorage _storage;

  static const Set<String> _allowedRoles = {
    'CARETAKER',
    'OWNER',
    'MANAGER',
    'SUPER_ADMIN',
  };

  Future<AuthSession?> restoreSession() => _storage.readSession();

  Future<AuthSession> login({
    required String mobile,
    required String password,
    bool trustedDevice = true,
  }) async {
    final digits = mobile.replaceAll(RegExp(r'\D'), '');
    if (digits.length != 10) {
      throw const AuthException('Enter a valid 10-digit mobile number.');
    }
    if (password.isEmpty) {
      throw const AuthException('Password is required.');
    }

    try {
      final data = await _apiClient.login(
        mobile: digits,
        password: password,
        trustedDevice: trustedDevice,
      );
      final token = (data['access_token'] ?? '').toString().trim();
      final userRaw = data['user'];
      final user = userRaw is Map
          ? userRaw.map((k, v) => MapEntry(k.toString(), v))
          : <String, dynamic>{};

      final role = (user['role'] ?? 'CARETAKER').toString().trim().toUpperCase();
      if (!_allowedRoles.contains(role)) {
        throw const AuthException(
          'This account does not have ground staff or owner access.',
        );
      }

      final turfId = (user['turf_id'] ?? data['turf_id'] ?? '').toString().trim();
      if (token.isEmpty) {
        throw const AuthException('Server returned an empty access token.');
      }
      if (turfId.isEmpty) {
        throw const AuthException(
          'No turf is assigned to this account. Contact your venue owner.',
        );
      }

      final assignedRaw = user['assigned_grounds'];
      final assignedGrounds = assignedRaw is List
          ? assignedRaw.map((e) => e.toString()).toList()
          : <String>[];

      final session = AuthSession(
        accessToken: token,
        turfId: turfId,
        userId: (user['id'] ?? '').toString(),
        userName: (user['name'] ?? 'Caretaker').toString(),
        mobile: (user['mobile'] ?? digits).toString(),
        role: role,
        assignedGrounds: assignedGrounds,
        trustedDevice: trustedDevice,
      );

      await _storage.saveSession(session);
      return session;
    } on AuthException {
      rethrow;
    } on DioException catch (e) {
      final statusCode = e.response?.statusCode;
      final detail = _extractErrorDetail(e.response?.data);
      if (statusCode == 401) {
        throw AuthException(detail ?? 'Invalid mobile number or password.');
      }
      if (statusCode == 403) {
        throw AuthException(
          detail ?? 'Your account is suspended or lacks caretaker access.',
        );
      }
      if (e.type == DioExceptionType.connectionTimeout ||
          e.type == DioExceptionType.receiveTimeout ||
          e.type == DioExceptionType.connectionError) {
        throw const AuthException(
          'Cannot reach api.boxmypitch.in. Check your internet connection.',
        );
      }
      throw AuthException(
        detail ?? 'Login failed (HTTP ${statusCode ?? 'network'}). Please try again.',
      );
    } catch (_) {
      throw const AuthException('Unexpected error while signing in.');
    }
  }

  Future<void> logout() => _storage.clearSession();

  static String? _extractErrorDetail(dynamic body) {
    if (body is Map && body['detail'] != null) {
      return body['detail'].toString();
    }
    return null;
  }
}
