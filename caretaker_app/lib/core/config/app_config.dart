/// Central configuration for BoxMyPitch Caretaker Android app.
class AppConfig {
  const AppConfig._();

  static const String apiBaseUrl = 'https://api.boxmypitch.in';
  static const String wsBaseUrl = 'wss://api.boxmypitch.in';

  static const String loginEndpoint = '/api/v1/auth/login';
  static const String meEndpoint = '/api/v1/auth/me';
  static const String crmSlotsBase = '/api/v1/crm/slots';
  static const String crmBookingsEndpoint = '/api/v1/crm/bookings';
  static const String crmCheckinEndpoint = '/api/v1/crm/checkin';
  static const String crmSettleEndpoint = '/api/v1/crm/settle';
  static const String crmNoShowEndpoint = '/api/v1/crm/no-show-release';
  static const String updateCheckEndpoint = '/app/caretaker-version';

  static String crmCancelBookingEndpoint(String bookingId) =>
      '/api/v1/crm/bookings/$bookingId/cancel';

  static String crmRescheduleBookingEndpoint(String bookingId) =>
      '/api/v1/crm/bookings/$bookingId/reschedule';

  static Uri primarySlotsWsUri(String turfId, String token) {
    return Uri.parse('$wsBaseUrl/ws/slots/$turfId').replace(
      queryParameters: {'token': token},
    );
  }

  static Uri fallbackCrmWsUri(String turfId, String token) {
    return Uri.parse('$wsBaseUrl/api/v1/crm/ws/$turfId').replace(
      queryParameters: {'token': token},
    );
  }

  static const Duration httpConnectTimeout = Duration(seconds: 10);
  static const Duration httpReceiveTimeout = Duration(seconds: 15);
  static const Duration wsPingInterval = Duration(seconds: 20);
  static const Duration holdWindow = Duration(minutes: 10);
  static const Duration sosDelayAfterKickoff = Duration(minutes: 5);
}
