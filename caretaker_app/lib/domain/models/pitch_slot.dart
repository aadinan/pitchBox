import 'slot_status.dart';

/// Immutable domain representation of a single turf pitch slot.
class PitchSlot {
  const PitchSlot({
    required this.slotId,
    required this.turfId,
    required this.pitchName,
    required this.groundId,
    required this.startTime,
    required this.endTime,
    required this.status,
    this.playerName,
    this.playerPhone,
    this.bookingId,
    this.bookingRef,
    this.advancePaid = 0,
    this.balanceDue = 0,
    this.hourlyRate = 0,
    this.holdExpiresAt,
    required this.updatedAt,
    this.isOptimisticPending = false,
  });

  final String slotId;
  final String turfId;
  final String pitchName;
  final String groundId;
  final DateTime startTime;
  final DateTime endTime;
  final SlotStatus status;
  final String? playerName;
  final String? playerPhone;
  final String? bookingId;
  final String? bookingRef;
  final double advancePaid;
  final double balanceDue;
  final double hourlyRate;
  final DateTime? holdExpiresAt;
  final DateTime updatedAt;
  final bool isOptimisticPending;

  double get totalAmount =>
      (advancePaid + balanceDue) > 0 ? (advancePaid + balanceDue) : hourlyRate;

  bool get isOpen => status == SlotStatus.open;

  bool get isActionableBooking =>
      status == SlotStatus.booked ||
      status == SlotStatus.inPlay ||
      status == SlotStatus.completed;

  /// True when a booked slot is >= 5 minutes past kickoff without check-in.
  bool isSosOverdue(DateTime now) {
    if (status != SlotStatus.booked) return false;
    final sosThreshold = startTime.add(const Duration(minutes: 5));
    return !now.isBefore(sosThreshold) && now.isBefore(endTime.add(const Duration(minutes: 15)));
  }

  /// Remaining hold countdown duration (defaults to 10 minutes from [updatedAt] if server omits expiry).
  Duration? remainingHold(DateTime now) {
    if (status != SlotStatus.held) return null;
    final expires = holdExpiresAt ?? updatedAt.add(const Duration(minutes: 10));
    final diff = expires.difference(now);
    return diff.isNegative ? Duration.zero : diff;
  }

  PitchSlot copyWith({
    String? slotId,
    String? turfId,
    String? pitchName,
    String? groundId,
    DateTime? startTime,
    DateTime? endTime,
    SlotStatus? status,
    String? playerName,
    String? playerPhone,
    String? bookingId,
    String? bookingRef,
    double? advancePaid,
    double? balanceDue,
    double? hourlyRate,
    DateTime? holdExpiresAt,
    DateTime? updatedAt,
    bool? isOptimisticPending,
  }) {
    return PitchSlot(
      slotId: slotId ?? this.slotId,
      turfId: turfId ?? this.turfId,
      pitchName: pitchName ?? this.pitchName,
      groundId: groundId ?? this.groundId,
      startTime: startTime ?? this.startTime,
      endTime: endTime ?? this.endTime,
      status: status ?? this.status,
      playerName: playerName ?? this.playerName,
      playerPhone: playerPhone ?? this.playerPhone,
      bookingId: bookingId ?? this.bookingId,
      bookingRef: bookingRef ?? this.bookingRef,
      advancePaid: advancePaid ?? this.advancePaid,
      balanceDue: balanceDue ?? this.balanceDue,
      hourlyRate: hourlyRate ?? this.hourlyRate,
      holdExpiresAt: holdExpiresAt ?? this.holdExpiresAt,
      updatedAt: updatedAt ?? this.updatedAt,
      isOptimisticPending: isOptimisticPending ?? this.isOptimisticPending,
    );
  }
}
