import 'package:dio/dio.dart';

import '../../core/config/app_config.dart';

/// Typed HTTP client wrapper around [Dio] targeting `https://api.boxmypitch.in`.
class ApiClient {
  ApiClient({
    Dio? dio,
    Future<String?> Function()? tokenProvider,
    void Function()? onUnauthorized,
  })  : _tokenProvider = tokenProvider,
        _onUnauthorized = onUnauthorized,
        dio = dio ??
            Dio(
              BaseOptions(
                baseUrl: AppConfig.apiBaseUrl,
                connectTimeout: AppConfig.httpConnectTimeout,
                receiveTimeout: AppConfig.httpReceiveTimeout,
                headers: const {
                  'Accept': 'application/json',
                  'Content-Type': 'application/json',
                },
              ),
            ) {
    this.dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) async {
          final tokenProvider = _tokenProvider;
          if (tokenProvider != null &&
              !options.headers.containsKey('Authorization')) {
            final token = await tokenProvider();
            if (token != null && token.isNotEmpty) {
              options.headers['Authorization'] = 'Bearer $token';
            }
          }
          handler.next(options);
        },
        onError: (error, handler) {
          final status = error.response?.statusCode;
          final isLogin = error.requestOptions.path.contains('/auth/login');
          final onUnauthorized = _onUnauthorized;
          // Only clear tokens & force re-login on an explicit HTTP 401 from
          // the server — never on offline, DNS, timeout, or transport errors.
          if (error.type == DioExceptionType.badResponse &&
              status == 401 &&
              !isLogin &&
              onUnauthorized != null) {
            onUnauthorized();
          }
          handler.next(error);
        },
      ),
    );
  }

  final Dio dio;
  final Future<String?> Function()? _tokenProvider;
  final void Function()? _onUnauthorized;

  Future<Map<String, dynamic>> login({
    required String mobile,
    required String password,
    bool trustedDevice = true,
    String acceptedTermsVersion = '2026-12-v2',
  }) async {
    final response = await dio.post<dynamic>(
      AppConfig.loginEndpoint,
      data: {
        'mobile': mobile.trim(),
        'password': password,
        'trusted_device': trustedDevice,
        'accepted_terms_version': acceptedTermsVersion,
      },
    );
    return _asMap(response.data);
  }

  Future<List<Map<String, dynamic>>> fetchSlots({
    required String turfId,
    required String date,
    int days = 2,
  }) async {
    final response = await dio.get<dynamic>(
      '${AppConfig.crmSlotsBase}/$turfId',
      queryParameters: {
        'date': date,
        'days': days,
      },
    );
    return _asMapList(response.data);
  }

  Future<List<Map<String, dynamic>>> fetchBookings({
    required String turfId,
  }) async {
    final response = await dio.get<dynamic>(
      AppConfig.crmBookingsEndpoint,
      queryParameters: {
        'turf_id': turfId,
      },
    );
    return _asMapList(response.data);
  }

  Future<Map<String, dynamic>> createWalkInBooking({
    required Map<String, dynamic> payload,
    required String idempotencyKey,
  }) async {
    final response = await dio.post<dynamic>(
      AppConfig.crmBookingsEndpoint,
      data: payload,
      options: Options(
        headers: {'Idempotency-Key': idempotencyKey},
      ),
    );
    return _asMap(response.data);
  }

  Future<Map<String, dynamic>> checkInBooking({
    required String bookingId,
    required String idempotencyKey,
  }) async {
    final response = await dio.post<dynamic>(
      AppConfig.crmCheckinEndpoint,
      data: {'booking_id': bookingId},
      options: Options(
        headers: {'Idempotency-Key': idempotencyKey},
      ),
    );
    return _asMap(response.data);
  }

  Future<Map<String, dynamic>> markBalancePaid({
    required String bookingId,
    required String paymentMode,
    required double settledAmount,
    required String idempotencyKey,
    double? cashAmount,
    double? upiAmount,
  }) async {
    final response = await dio.post<dynamic>(
      AppConfig.crmSettleEndpoint,
      data: {
        'booking_id': bookingId,
        'payment_mode': paymentMode,
        'settled_amount': settledAmount,
        if (cashAmount != null) 'cash_amount': cashAmount,
        if (upiAmount != null) 'upi_amount': upiAmount,
      },
      options: Options(
        headers: {'Idempotency-Key': idempotencyKey},
      ),
    );
    return _asMap(response.data);
  }

  Future<Map<String, dynamic>> cancelBooking({
    required String bookingId,
    required String idempotencyKey,
  }) async {
    final response = await dio.post<dynamic>(
      AppConfig.crmCancelBookingEndpoint(bookingId),
      options: Options(
        headers: {'Idempotency-Key': idempotencyKey},
      ),
    );
    return _asMap(response.data);
  }

  Future<Map<String, dynamic>> rescheduleBooking({
    required String bookingId,
    required DateTime newStartTime,
    required DateTime newEndTime,
    String? newGroundId,
    bool staffOverride = true,
  }) async {
    final response = await dio.post<dynamic>(
      AppConfig.crmRescheduleBookingEndpoint(bookingId),
      data: {
        'new_start_time': newStartTime.toUtc().toIso8601String(),
        'new_end_time': newEndTime.toUtc().toIso8601String(),
        if (newGroundId != null && newGroundId.isNotEmpty)
          'new_ground_id': newGroundId,
        'staff_override': staffOverride,
      },
    );
    return _asMap(response.data);
  }

  Future<Map<String, dynamic>> markNoShow({
    required String slotId,
    required String turfId,
    String? bookingId,
    required String idempotencyKey,
  }) async {
    final response = await dio.post<dynamic>(
      AppConfig.crmNoShowEndpoint,
      data: {
        'slot_id': slotId,
        'turf_id': turfId,
        if (bookingId != null && bookingId.isNotEmpty) 'booking_id': bookingId,
      },
      options: Options(
        headers: {'Idempotency-Key': idempotencyKey},
      ),
    );
    return _asMap(response.data);
  }

  Future<Response<dynamic>> fetchCaretakerVersion() {
    return dio.get<dynamic>(
      AppConfig.updateCheckEndpoint,
      options: Options(
        validateStatus: (status) => status != null && status < 500,
      ),
    );
  }

  static Map<String, dynamic> _asMap(dynamic data) {
    if (data is Map<String, dynamic>) return data;
    if (data is Map) {
      return data.map((k, v) => MapEntry(k.toString(), v));
    }
    return <String, dynamic>{};
  }

  static List<Map<String, dynamic>> _asMapList(dynamic data) {
    if (data is List) {
      return data.map(_asMap).toList();
    }
    return const [];
  }
}
