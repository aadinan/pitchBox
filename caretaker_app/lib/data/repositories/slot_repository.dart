import 'package:dio/dio.dart';
import 'package:drift/drift.dart';
import 'package:intl/intl.dart';
import 'package:uuid/uuid.dart';

import '../../domain/models/outbox_mutation.dart';
import '../../domain/models/pitch_slot.dart';
import '../../domain/models/slot_status.dart';
import '../local/app_database.dart';
import '../services/api_client.dart';
import 'outbox_sync_repository.dart';

/// Result returned from a ground-staff mutation (walk-in, settle, check-in, no-show).
class MutationOutcome {
  const MutationOutcome({
    required this.queuedOffline,
    required this.message,
  });

  final bool queuedOffline;
  final String message;
}

/// Offline-first repository combining Drift (`cached_slots` + `offline_outbox`),
/// REST API (`api.boxmypitch.in`), and WebSocket delta events.
class SlotRepository {
  SlotRepository({
    required AppDatabase db,
    required ApiClient apiClient,
    required OutboxSyncRepository outboxRepository,
    Uuid? uuid,
    DateTime Function()? clock,
  })  : _db = db,
        _apiClient = apiClient,
        _outbox = outboxRepository,
        _uuid = uuid ?? const Uuid(),
        _clock = clock ?? DateTime.now;

  final AppDatabase _db;
  final ApiClient _apiClient;
  final OutboxSyncRepository _outbox;
  final Uuid _uuid;
  final DateTime Function() _clock;

  Stream<List<PitchSlot>> watchSlots(String turfId) {
    return _db.watchSlotsForTurf(turfId).map(
          (rows) => rows.map(_rowToDomain).toList(),
        );
  }

  /// Pulls today + tomorrow slots and active bookings from `api.boxmypitch.in`
  /// and reconciles them into Drift `cached_slots`.
  Future<void> refreshTodayAndTomorrow(String turfId) async {
    final now = _clock();
    final todayStr = DateFormat('yyyy-MM-dd').format(now);

    final rawSlots = await _apiClient.fetchSlots(
      turfId: turfId,
      date: todayStr,
      days: 2,
    );

    await _reconcileRawSlots(turfId: turfId, rawSlots: rawSlots, now: now);

    // Keep a generous 30-day past .. 90-day future window so custom-picked
    // calendar dates cached in Drift are not wiped on background refresh.
    final windowStart =
        DateTime(now.year, now.month, now.day).subtract(const Duration(days: 30)).toUtc();
    final windowEnd =
        DateTime(now.year, now.month, now.day).add(const Duration(days: 91)).toUtc();
    await _db.pruneSlotsOutsideWindow(
      turfId: turfId,
      minStartTime: windowStart,
      maxEndTime: windowEnd,
    );
  }

  /// Fetches and caches slots for any specific calendar date (used by the
  /// 3rd "Select Date" picker and the Reschedule dialog).
  Future<List<PitchSlot>> fetchSlotsForDate(
    String turfId,
    DateTime targetDate,
  ) async {
    final now = _clock();
    final dateStr = DateFormat('yyyy-MM-dd').format(targetDate);
    final rawSlots = await _apiClient.fetchSlots(
      turfId: turfId,
      date: dateStr,
      days: 1,
    );
    return _reconcileRawSlots(turfId: turfId, rawSlots: rawSlots, now: now);
  }

  Future<List<PitchSlot>> _reconcileRawSlots({
    required String turfId,
    required List<Map<String, dynamic>> rawSlots,
    required DateTime now,
  }) async {
    List<Map<String, dynamic>> rawBookings = const [];
    try {
      rawBookings = await _apiClient.fetchBookings(turfId: turfId);
    } catch (_) {
      // Slot feed alone is still usable if bookings endpoint temporarily fails.
    }

    final bookingsByRef = <String, Map<String, dynamic>>{};
    final bookingsBySlotId = <String, Map<String, dynamic>>{};
    for (final b in rawBookings) {
      final ref = (b['booking_ref'] ?? '').toString().trim();
      final sId = (b['slot_id'] ?? '').toString().trim();
      if (ref.isNotEmpty) bookingsByRef[ref] = b;
      if (sId.isNotEmpty) bookingsBySlotId[sId] = b;
    }

    final pendingOutbox = await _outbox.getPendingEntries();
    final pendingSlotIds = pendingOutbox.map((e) => e.slotId).toSet();

    final companions = <CachedSlotsCompanion>[];
    final parsedSlots = <PitchSlot>[];
    final syncTimestamp = now.toUtc();

    for (final item in rawSlots) {
      final slotId = (item['slot_id'] ?? item['id'] ?? '').toString().trim();
      if (slotId.isEmpty) continue;
      if (pendingSlotIds.contains(slotId)) {
        // Preserve optimistic local state until the queued mutation flushes.
        continue;
      }

      final startTime = _parseDateTime(item['start_time']) ?? now;
      final endTime =
          _parseDateTime(item['end_time']) ?? startTime.add(const Duration(hours: 1));
      final groundId = (item['ground_id'] ?? 'MCGA').toString().trim();
      final pitchName = (item['pitch_name'] ??
              item['ground_name'] ??
              item['court_name'] ??
              groundId)
          .toString()
          .trim();

      final bookingRef = item['booking_ref']?.toString();
      final matchedBooking = bookingsBySlotId[slotId] ??
          (bookingRef != null ? bookingsByRef[bookingRef] : null);

      final rawStatus = item['status']?.toString();
      final parsedStatus = SlotStatusMapper.parse(rawStatus);
      final resolvedStatus = SlotStatusMapper.toWireValue(parsedStatus);

      final playerName =
          (item['player_name'] ?? item['customer_name'] ?? matchedBooking?['customer_name'])
              ?.toString();
      final playerPhone =
          (item['player_phone'] ?? item['customer_phone'] ?? matchedBooking?['customer_phone'])
              ?.toString();
      final bookingId =
          (item['booking_id'] ?? matchedBooking?['booking_id'])?.toString();
      final advancePaid = _parseDouble(
        item['advance_paid'] ?? matchedBooking?['advance_paid'],
      );
      final hourlyRate = _parseDouble(
        item['hourly_rate'] ?? item['price'] ?? matchedBooking?['total_amount'],
      );
      final balanceDue = _parseDouble(
        item['balance_due'] ??
            item['due_balance'] ??
            matchedBooking?['due_balance'] ??
            (resolvedStatus == 'BOOKED' || resolvedStatus == 'IN_PLAY'
                ? (hourlyRate - advancePaid).clamp(0.0, double.infinity)
                : 0.0),
      );
      final holdExpiresAt = _parseDateTime(item['hold_expires_at']) ??
          (resolvedStatus == 'HELD'
              ? syncTimestamp.add(const Duration(minutes: 10))
              : null);

      final resolvedGroundId = groundId.isEmpty ? 'MCGA' : groundId;
      final resolvedRef = bookingRef ?? matchedBooking?['booking_ref']?.toString();

      companions.add(
        CachedSlotsCompanion(
          slotId: Value(slotId),
          turfId: Value(turfId),
          pitchName: Value(pitchName),
          groundId: Value(resolvedGroundId),
          startTime: Value(startTime.toUtc()),
          endTime: Value(endTime.toUtc()),
          status: Value(resolvedStatus),
          playerName: Value(playerName),
          playerPhone: Value(playerPhone),
          bookingId: Value(bookingId),
          bookingRef: Value(resolvedRef),
          advancePaid: Value(advancePaid),
          balanceDue: Value(balanceDue),
          hourlyRate: Value(hourlyRate),
          holdExpiresAt: Value(holdExpiresAt?.toUtc()),
          isOptimisticPending: const Value(false),
          updatedAt: Value(syncTimestamp),
        ),
      );

      parsedSlots.add(
        PitchSlot(
          slotId: slotId,
          turfId: turfId,
          pitchName: pitchName,
          groundId: resolvedGroundId,
          startTime: startTime.toLocal(),
          endTime: endTime.toLocal(),
          status: parsedStatus,
          playerName: playerName,
          playerPhone: playerPhone,
          bookingId: bookingId,
          bookingRef: resolvedRef,
          advancePaid: advancePaid,
          balanceDue: balanceDue,
          hourlyRate: hourlyRate,
          holdExpiresAt: holdExpiresAt?.toLocal(),
          updatedAt: syncTimestamp.toLocal(),
          isOptimisticPending: false,
        ),
      );
    }

    if (companions.isNotEmpty) {
      await _db.upsertSlots(companions);
    }
    return parsedSlots;
  }

  /// 5-second Walk-In booking: submits immediately if online, or queues to `offline_outbox`
  /// with optimistic UI update in `cached_slots`.
  Future<MutationOutcome> createWalkIn({
    required PitchSlot slot,
    required String playerName,
    required String playerPhone,
    required double amountCollected,
    required String paymentMode,
    required bool isOnline,
    double? cashAmount,
    double? upiAmount,
  }) async {
    final idempotencyKey = _uuid.v4();
    final now = _clock().toUtc();
    final cleanPhone = playerPhone.replaceAll(RegExp(r'\D'), '');

    final isPayLater = paymentMode == PaymentMode.payLater;
    final isSplit = paymentMode == PaymentMode.split;
    final effectiveCash = isPayLater
        ? 0.0
        : (isSplit
            ? (cashAmount ?? 0.0)
            : (paymentMode == PaymentMode.cash ? amountCollected : 0.0));
    final effectiveUpi = isPayLater
        ? 0.0
        : (isSplit
            ? (upiAmount ?? 0.0)
            : (paymentMode == PaymentMode.soundboxUpi ? amountCollected : 0.0));
    final effectiveCollected = isPayLater
        ? 0.0
        : (isSplit ? (effectiveCash + effectiveUpi) : amountCollected);

    final total = slot.hourlyRate > 0 ? slot.hourlyRate : effectiveCollected;
    final due = (total - effectiveCollected).clamp(0.0, double.infinity);
    final optimisticStatus =
        (!isPayLater && total > 0 && due <= 0) ? 'COMPLETED' : 'BOOKED';
    final optimisticBookingId = 'local_${idempotencyKey.substring(0, 8)}';
    final optimisticRef = 'WLK-${idempotencyKey.substring(0, 6).toUpperCase()}';

    final payload = <String, dynamic>{
      'turf_id': slot.turfId,
      'ground_id': slot.groundId,
      'customer_name': playerName.trim(),
      'customer_phone': cleanPhone,
      'start_time': slot.startTime.toUtc().toIso8601String(),
      'end_time': slot.endTime.toUtc().toIso8601String(),
      'advance_paid': effectiveCollected,
      'payment_mode': paymentMode,
      'cash_amount': effectiveCash,
      'upi_amount': effectiveUpi,
      'notes': 'Walk-in via Caretaker Android App',
    };

    // Optimistic local write first so UI responds in <16ms.
    await _db.upsertSlot(
      CachedSlotsCompanion(
        slotId: Value(slot.slotId),
        turfId: Value(slot.turfId),
        pitchName: Value(slot.pitchName),
        groundId: Value(slot.groundId),
        startTime: Value(slot.startTime.toUtc()),
        endTime: Value(slot.endTime.toUtc()),
        status: Value(optimisticStatus),
        playerName: Value(playerName.trim()),
        playerPhone: Value(cleanPhone),
        bookingId: Value(optimisticBookingId),
        bookingRef: Value(optimisticRef),
        advancePaid: Value(effectiveCollected),
        balanceDue: Value(due),
        hourlyRate: Value(slot.hourlyRate),
        holdExpiresAt: const Value(null),
        isOptimisticPending: const Value(true),
        updatedAt: Value(now),
      ),
    );

    if (isOnline) {
      try {
        final response = await _apiClient.createWalkInBooking(
          payload: payload,
          idempotencyKey: idempotencyKey,
        );
        final serverBookingId =
            response['booking_id']?.toString() ?? optimisticBookingId;
        final serverRef = response['booking_ref']?.toString() ?? optimisticRef;
        final serverDue = _parseDouble(response['due_balance'] ?? due);
        final serverAdv =
            _parseDouble(response['advance_paid'] ?? effectiveCollected);
        final resolvedStatus =
            (!isPayLater && total > 0 && serverDue <= 0) ? 'COMPLETED' : 'BOOKED';

        await _db.upsertSlot(
          CachedSlotsCompanion(
            slotId: Value(slot.slotId),
            turfId: Value(slot.turfId),
            pitchName: Value(slot.pitchName),
            groundId: Value(slot.groundId),
            startTime: Value(slot.startTime.toUtc()),
            endTime: Value(slot.endTime.toUtc()),
            status: Value(resolvedStatus),
            playerName: Value(playerName.trim()),
            playerPhone: Value(cleanPhone),
            bookingId: Value(serverBookingId),
            bookingRef: Value(serverRef),
            advancePaid: Value(serverAdv),
            balanceDue: Value(serverDue),
            hourlyRate: Value(slot.hourlyRate),
            holdExpiresAt: const Value(null),
            isOptimisticPending: const Value(false),
            updatedAt: Value(_clock().toUtc()),
          ),
        );
        return const MutationOutcome(
          queuedOffline: false,
          message: 'Walk-in confirmed and synced live.',
        );
      } on DioException catch (e) {
        if (_isConnectivityFailure(e)) {
          await _outbox.enqueue(
            mutationType: OutboxMutationType.walkInCreate,
            slotId: slot.slotId,
            bookingId: optimisticBookingId,
            payload: payload,
            idempotencyKey: idempotencyKey,
          );
          return const MutationOutcome(
            queuedOffline: true,
            message: 'Saved offline. Will auto-sync when connection returns.',
          );
        }
        // Revert optimistic slot on server validation/conflict rejection.
        await _revertSlot(slot);
        final detail = _extractDioDetail(e);
        throw Exception(detail ?? 'Could not create walk-in booking.');
      }
    }

    await _outbox.enqueue(
      mutationType: OutboxMutationType.walkInCreate,
      slotId: slot.slotId,
      bookingId: optimisticBookingId,
      payload: payload,
      idempotencyKey: idempotencyKey,
    );
    return const MutationOutcome(
      queuedOffline: true,
      message: 'Offline mode: walk-in queued for auto-sync.',
    );
  }

  /// Marks balance collected (Cash, Soundbox UPI, or Split) with optimistic update & offline queue fallback.
  Future<MutationOutcome> markBalancePaid({
    required PitchSlot slot,
    required String paymentMode,
    required double amountCollected,
    required bool isOnline,
    double? cashAmount,
    double? upiAmount,
  }) async {
    final bookingId = slot.bookingId ?? slot.slotId;
    final idempotencyKey = _uuid.v4();
    final now = _clock().toUtc();
    final isSplit = paymentMode == PaymentMode.split;
    final effectiveCash = isSplit
        ? (cashAmount ?? 0.0)
        : (paymentMode == PaymentMode.cash ? amountCollected : 0.0);
    final effectiveUpi = isSplit
        ? (upiAmount ?? 0.0)
        : (paymentMode == PaymentMode.soundboxUpi ? amountCollected : 0.0);
    final effectiveSettled =
        isSplit ? (effectiveCash + effectiveUpi) : amountCollected;
    final newAdvance = slot.advancePaid + effectiveSettled;
    final newDue =
        (slot.balanceDue - effectiveSettled).clamp(0.0, double.infinity);

    await _db.upsertSlot(
      CachedSlotsCompanion(
        slotId: Value(slot.slotId),
        turfId: Value(slot.turfId),
        pitchName: Value(slot.pitchName),
        groundId: Value(slot.groundId),
        startTime: Value(slot.startTime.toUtc()),
        endTime: Value(slot.endTime.toUtc()),
        status: const Value('COMPLETED'),
        playerName: Value(slot.playerName),
        playerPhone: Value(slot.playerPhone),
        bookingId: Value(bookingId),
        bookingRef: Value(slot.bookingRef),
        advancePaid: Value(newAdvance),
        balanceDue: Value(newDue),
        hourlyRate: Value(slot.hourlyRate),
        holdExpiresAt: const Value(null),
        isOptimisticPending: const Value(true),
        updatedAt: Value(now),
      ),
    );

    final payload = <String, dynamic>{
      'booking_id': bookingId,
      'payment_mode': paymentMode,
      'settled_amount': effectiveSettled,
      'cash_amount': effectiveCash,
      'upi_amount': effectiveUpi,
    };

    if (isOnline && !bookingId.startsWith('local_')) {
      try {
        await _apiClient.markBalancePaid(
          bookingId: bookingId,
          paymentMode: paymentMode,
          settledAmount: effectiveSettled,
          cashAmount: effectiveCash,
          upiAmount: effectiveUpi,
          idempotencyKey: idempotencyKey,
        );
        await _clearOptimisticOnSlot(slot.slotId);
        final modeLabel = paymentMode == PaymentMode.cash
            ? 'Cash'
            : (isSplit
                ? 'Split (Cash ₹${effectiveCash.toStringAsFixed(0)} + UPI ₹${effectiveUpi.toStringAsFixed(0)})'
                : 'Soundbox UPI');
        return MutationOutcome(
          queuedOffline: false,
          message: 'Balance settled via $modeLabel.',
        );
      } on DioException catch (e) {
        if (!_isConnectivityFailure(e)) {
          await _revertSlot(slot);
          throw Exception(
            _extractDioDetail(e) ?? 'Failed to settle balance on server.',
          );
        }
      }
    }

    await _outbox.enqueue(
      mutationType: OutboxMutationType.markBalancePaid,
      slotId: slot.slotId,
      bookingId: bookingId,
      payload: payload,
      idempotencyKey: idempotencyKey,
    );
    return const MutationOutcome(
      queuedOffline: true,
      message: 'Settlement saved offline. Queued for sync.',
    );
  }

  /// Marks a booked slot as checked-in (`IN_PLAY` / Blue).
  Future<MutationOutcome> checkIn({
    required PitchSlot slot,
    required bool isOnline,
  }) async {
    final bookingId = slot.bookingId ?? slot.slotId;
    final idempotencyKey = _uuid.v4();
    final now = _clock().toUtc();

    await _db.upsertSlot(
      CachedSlotsCompanion(
        slotId: Value(slot.slotId),
        turfId: Value(slot.turfId),
        pitchName: Value(slot.pitchName),
        groundId: Value(slot.groundId),
        startTime: Value(slot.startTime.toUtc()),
        endTime: Value(slot.endTime.toUtc()),
        status: const Value('IN_PLAY'),
        playerName: Value(slot.playerName),
        playerPhone: Value(slot.playerPhone),
        bookingId: Value(bookingId),
        bookingRef: Value(slot.bookingRef),
        advancePaid: Value(slot.advancePaid),
        balanceDue: Value(slot.balanceDue),
        hourlyRate: Value(slot.hourlyRate),
        holdExpiresAt: const Value(null),
        isOptimisticPending: const Value(true),
        updatedAt: Value(now),
      ),
    );

    if (isOnline && !bookingId.startsWith('local_')) {
      try {
        await _apiClient.checkInBooking(
          bookingId: bookingId,
          idempotencyKey: idempotencyKey,
        );
        await _clearOptimisticOnSlot(slot.slotId);
        return const MutationOutcome(
          queuedOffline: false,
          message: 'Squad checked in — slot is now In-Play.',
        );
      } on DioException catch (e) {
        if (!_isConnectivityFailure(e)) {
          await _revertSlot(slot);
          throw Exception(_extractDioDetail(e) ?? 'Failed to check in squad.');
        }
      }
    }

    await _outbox.enqueue(
      mutationType: OutboxMutationType.checkIn,
      slotId: slot.slotId,
      bookingId: bookingId,
      payload: {'booking_id': bookingId},
      idempotencyKey: idempotencyKey,
    );
    return const MutationOutcome(
      queuedOffline: true,
      message: 'Check-in saved offline. Queued for sync.',
    );
  }

  /// Marks a booked / SOS overdue slot as No-Show and releases it.
  Future<MutationOutcome> markNoShow({
    required PitchSlot slot,
    required bool isOnline,
  }) async {
    final idempotencyKey = _uuid.v4();
    final now = _clock().toUtc();

    await _db.upsertSlot(
      CachedSlotsCompanion(
        slotId: Value(slot.slotId),
        turfId: Value(slot.turfId),
        pitchName: Value(slot.pitchName),
        groundId: Value(slot.groundId),
        startTime: Value(slot.startTime.toUtc()),
        endTime: Value(slot.endTime.toUtc()),
        status: const Value('NO_SHOW'),
        playerName: Value(slot.playerName),
        playerPhone: Value(slot.playerPhone),
        bookingId: Value(slot.bookingId),
        bookingRef: Value(slot.bookingRef),
        advancePaid: Value(slot.advancePaid),
        balanceDue: const Value(0.0),
        hourlyRate: Value(slot.hourlyRate),
        holdExpiresAt: const Value(null),
        isOptimisticPending: const Value(true),
        updatedAt: Value(now),
      ),
    );

    final payload = <String, dynamic>{
      'slot_id': slot.slotId,
      'turf_id': slot.turfId,
      if (slot.bookingId != null && !slot.bookingId!.startsWith('local_'))
        'booking_id': slot.bookingId,
    };

    if (isOnline) {
      try {
        await _apiClient.markNoShow(
          slotId: slot.slotId,
          turfId: slot.turfId,
          bookingId:
              (slot.bookingId != null && !slot.bookingId!.startsWith('local_'))
                  ? slot.bookingId
                  : null,
          idempotencyKey: idempotencyKey,
        );
        await _clearOptimisticOnSlot(slot.slotId);
        return const MutationOutcome(
          queuedOffline: false,
          message: 'Marked No-Show and synced.',
        );
      } on DioException catch (e) {
        if (!_isConnectivityFailure(e)) {
          await _revertSlot(slot);
          throw Exception(_extractDioDetail(e) ?? 'Failed to mark no-show.');
        }
      }
    }

    await _outbox.enqueue(
      mutationType: OutboxMutationType.markNoShow,
      slotId: slot.slotId,
      bookingId: slot.bookingId,
      payload: payload,
      idempotencyKey: idempotencyKey,
    );
    return const MutationOutcome(
      queuedOffline: true,
      message: 'No-Show recorded offline. Queued for sync.',
    );
  }

  /// Releases/cancels a booking and frees the slot back to Open without flagging a no-show.
  Future<MutationOutcome> releaseSlot({
    required PitchSlot slot,
    required bool isOnline,
  }) async {
    final bookingId = slot.bookingId;
    if (bookingId == null || bookingId.isEmpty) {
      throw Exception('Cannot release slot: booking ID missing.');
    }
    final idempotencyKey = _uuid.v4();
    final now = _clock().toUtc();

    await _db.upsertSlot(
      CachedSlotsCompanion(
        slotId: Value(slot.slotId),
        turfId: Value(slot.turfId),
        pitchName: Value(slot.pitchName),
        groundId: Value(slot.groundId),
        startTime: Value(slot.startTime.toUtc()),
        endTime: Value(slot.endTime.toUtc()),
        status: const Value('AVAILABLE'),
        playerName: const Value(null),
        playerPhone: const Value(null),
        bookingId: const Value(null),
        bookingRef: const Value(null),
        advancePaid: const Value(0.0),
        balanceDue: const Value(0.0),
        hourlyRate: Value(slot.hourlyRate),
        holdExpiresAt: const Value(null),
        isOptimisticPending: const Value(true),
        updatedAt: Value(now),
      ),
    );

    final payload = <String, dynamic>{
      'booking_id': bookingId,
      'slot_id': slot.slotId,
      'turf_id': slot.turfId,
    };

    if (isOnline && !bookingId.startsWith('local_')) {
      try {
        await _apiClient.cancelBooking(
          bookingId: bookingId,
          idempotencyKey: idempotencyKey,
        );
        await _clearOptimisticOnSlot(slot.slotId);
        return const MutationOutcome(
          queuedOffline: false,
          message: 'Slot released and returned to Open.',
        );
      } on DioException catch (e) {
        if (!_isConnectivityFailure(e)) {
          await _revertSlot(slot);
          throw Exception(_extractDioDetail(e) ?? 'Failed to release slot.');
        }
      }
    }

    await _outbox.enqueue(
      mutationType: OutboxMutationType.releaseSlot,
      slotId: slot.slotId,
      bookingId: bookingId,
      payload: payload,
      idempotencyKey: idempotencyKey,
    );
    return const MutationOutcome(
      queuedOffline: true,
      message: 'Slot release queued offline.',
    );
  }

  /// Reschedules an active booking to a new date/time/pitch and refreshes both dates.
  Future<MutationOutcome> rescheduleSlot({
    required PitchSlot slot,
    required DateTime newStartTime,
    required DateTime newEndTime,
    String? newGroundId,
  }) async {
    final bookingId = slot.bookingId;
    if (bookingId == null || bookingId.isEmpty || bookingId.startsWith('local_')) {
      throw Exception('Sync this booking online before rescheduling.');
    }
    try {
      await _apiClient.rescheduleBooking(
        bookingId: bookingId,
        newStartTime: newStartTime,
        newEndTime: newEndTime,
        newGroundId: newGroundId ?? slot.groundId,
        staffOverride: true,
      );
      await fetchSlotsForDate(slot.turfId, slot.startTime);
      if (slot.startTime.year != newStartTime.year ||
          slot.startTime.month != newStartTime.month ||
          slot.startTime.day != newStartTime.day) {
        await fetchSlotsForDate(slot.turfId, newStartTime);
      }
      return const MutationOutcome(
        queuedOffline: false,
        message: 'Booking rescheduled and slot grid refreshed.',
      );
    } on DioException catch (e) {
      throw Exception(_extractDioDetail(e) ?? 'Failed to reschedule booking.');
    }
  }

  /// Applies an incoming WebSocket delta event directly to Drift `cached_slots`.
  Future<bool> applyWebSocketEvent(
    String turfId,
    Map<String, dynamic> event,
  ) async {
    final dataRaw = event['data'];
    final data = dataRaw is Map
        ? dataRaw.map((k, v) => MapEntry(k.toString(), v))
        : event;
    final slotId = (data['slot_id'] ?? event['slot_id'] ?? '').toString().trim();
    if (slotId.isEmpty) return false;

    final existing = await _db.getSlotById(slotId);
    if (existing == null) return false;

    final rawStatus =
        (data['status'] ?? event['status'] ?? event['event'] ?? '').toString();
    final mappedStatus = _statusFromWsEvent(rawStatus);
    if (mappedStatus == null) return false;

    final now = _clock().toUtc();
    await _db.upsertSlot(
      existing.toCompanion(true).copyWith(
            status: Value(SlotStatusMapper.toWireValue(mappedStatus)),
            playerName: data['customer_name'] != null
                ? Value(data['customer_name'].toString())
                : const Value.absent(),
            bookingId: data['booking_id'] != null
                ? Value(data['booking_id'].toString())
                : const Value.absent(),
            bookingRef: data['booking_ref'] != null
                ? Value(data['booking_ref'].toString())
                : const Value.absent(),
            balanceDue: mappedStatus == SlotStatus.completed
                ? const Value(0.0)
                : const Value.absent(),
            holdExpiresAt: mappedStatus == SlotStatus.held
                ? Value(now.add(const Duration(minutes: 10)))
                : const Value(null),
            isOptimisticPending: const Value(false),
            updatedAt: Value(now),
          ),
    );
    return true;
  }

  Future<void> _clearOptimisticOnSlot(String slotId) async {
    final cached = await _db.getSlotById(slotId);
    if (cached != null) {
      await _db.upsertSlot(
        cached.toCompanion(true).copyWith(
              isOptimisticPending: const Value(false),
              updatedAt: Value(_clock().toUtc()),
            ),
      );
    }
  }

  Future<void> _revertSlot(PitchSlot original) {
    return _db.upsertSlot(
      CachedSlotsCompanion(
        slotId: Value(original.slotId),
        turfId: Value(original.turfId),
        pitchName: Value(original.pitchName),
        groundId: Value(original.groundId),
        startTime: Value(original.startTime.toUtc()),
        endTime: Value(original.endTime.toUtc()),
        status: Value(SlotStatusMapper.toWireValue(original.status)),
        playerName: Value(original.playerName),
        playerPhone: Value(original.playerPhone),
        bookingId: Value(original.bookingId),
        bookingRef: Value(original.bookingRef),
        advancePaid: Value(original.advancePaid),
        balanceDue: Value(original.balanceDue),
        hourlyRate: Value(original.hourlyRate),
        holdExpiresAt: Value(original.holdExpiresAt?.toUtc()),
        isOptimisticPending: Value(original.isOptimisticPending),
        updatedAt: Value(original.updatedAt.toUtc()),
      ),
    );
  }

  PitchSlot _rowToDomain(CachedSlotRow row) {
    return PitchSlot(
      slotId: row.slotId,
      turfId: row.turfId,
      pitchName: row.pitchName,
      groundId: row.groundId,
      startTime: row.startTime.toLocal(),
      endTime: row.endTime.toLocal(),
      status: SlotStatusMapper.parse(row.status),
      playerName: row.playerName,
      playerPhone: row.playerPhone,
      bookingId: row.bookingId,
      bookingRef: row.bookingRef,
      advancePaid: row.advancePaid,
      balanceDue: row.balanceDue,
      hourlyRate: row.hourlyRate,
      holdExpiresAt: row.holdExpiresAt?.toLocal(),
      updatedAt: row.updatedAt.toLocal(),
      isOptimisticPending: row.isOptimisticPending,
    );
  }

  static SlotStatus? _statusFromWsEvent(String raw) {
    final upper = raw.trim().toUpperCase();
    if (upper.isEmpty) return null;
    if (upper.contains('IN_PLAY') || upper == 'BLUE') return SlotStatus.inPlay;
    if (upper.contains('COMPLETED') || upper.contains('SETTLED')) {
      return SlotStatus.completed;
    }
    if (upper.contains('NO_SHOW')) return SlotStatus.noShow;
    if (upper.contains('CANCEL')) return SlotStatus.cancelled;
    if (upper.contains('HELD') || upper == 'YELLOW') return SlotStatus.held;
    if (upper.contains('RELEASE') || upper.contains('AVAILABLE')) {
      return SlotStatus.open;
    }
    if (upper.contains('BOOKED') || upper == 'GREEN') return SlotStatus.booked;
    return SlotStatusMapper.parse(upper);
  }

  static bool _isConnectivityFailure(DioException e) {
    return e.type == DioExceptionType.connectionError ||
        e.type == DioExceptionType.connectionTimeout ||
        e.type == DioExceptionType.receiveTimeout ||
        e.type == DioExceptionType.sendTimeout ||
        e.response == null;
  }

  static String? _extractDioDetail(DioException e) {
    final body = e.response?.data;
    if (body is Map && body['detail'] != null) {
      return body['detail'].toString();
    }
    return e.message;
  }

  static DateTime? _parseDateTime(dynamic raw) {
    if (raw == null) return null;
    if (raw is DateTime) return raw;
    return DateTime.tryParse(raw.toString());
  }

  static double _parseDouble(dynamic raw) {
    if (raw == null) return 0.0;
    if (raw is num) return raw.toDouble();
    return double.tryParse(raw.toString()) ?? 0.0;
  }
}
