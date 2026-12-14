/// Supported offline mutation types stored in `offline_outbox`.
class OutboxMutationType {
  const OutboxMutationType._();

  static const String walkInCreate = 'walk_in_create';
  static const String markBalancePaid = 'mark_balance_paid';
  static const String markNoShow = 'mark_no_show';
  static const String releaseSlot = 'release_slot';
  static const String checkIn = 'check_in';
}

/// Payment settlement channels supported by PitchBox ground staff.
class PaymentMode {
  const PaymentMode._();

  static const String cash = 'CASH';
  static const String soundboxUpi = 'UPI_SOUNDBOX';
  static const String split = 'SPLIT';
  static const String payLater = 'PAY_LATER';
}

/// Result summary from an outbox flush cycle.
class OutboxFlushReport {
  const OutboxFlushReport({
    required this.processed,
    required this.succeeded,
    required this.failed,
    required this.remaining,
  });

  final int processed;
  final int succeeded;
  final int failed;
  final int remaining;
}
