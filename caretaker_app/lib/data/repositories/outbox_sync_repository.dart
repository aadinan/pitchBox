import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart';
import 'package:uuid/uuid.dart';

import '../../domain/models/outbox_mutation.dart';
import '../local/app_database.dart';
import '../services/api_client.dart';

/// Abstraction for executing a single outbox mutation against the backend API.
/// Injectable for deterministic unit tests of idempotent retry & conflict handling.
abstract class OutboxMutationExecutor {
  Future<void> execute({
    required String mutationType,
    required String idempotencyKey,
    required String slotId,
    String? bookingId,
    required Map<String, dynamic> payload,
  });
}

/// Default HTTP executor backed by [ApiClient].
class ApiOutboxMutationExecutor implements OutboxMutationExecutor {
  ApiOutboxMutationExecutor(this._apiClient);

  final ApiClient _apiClient;

  @override
  Future<void> execute({
    required String mutationType,
    required String idempotencyKey,
    required String slotId,
    String? bookingId,
    required Map<String, dynamic> payload,
  }) async {
    switch (mutationType) {
      case OutboxMutationType.walkInCreate:
        await _apiClient.createWalkInBooking(
          payload: payload,
          idempotencyKey: idempotencyKey,
        );
        return;
      case OutboxMutationType.markBalancePaid:
        final targetBookingId =
            (bookingId ?? payload['booking_id'] ?? '').toString();
        await _apiClient.markBalancePaid(
          bookingId: targetBookingId,
          paymentMode:
              (payload['payment_mode'] ?? PaymentMode.cash).toString(),
          settledAmount: (payload['settled_amount'] as num?)?.toDouble() ?? 0.0,
          cashAmount: (payload['cash_amount'] as num?)?.toDouble(),
          upiAmount: (payload['upi_amount'] as num?)?.toDouble(),
          idempotencyKey: idempotencyKey,
        );
        return;
      case OutboxMutationType.markNoShow:
        await _apiClient.markNoShow(
          slotId: slotId,
          turfId: (payload['turf_id'] ?? '').toString(),
          bookingId: bookingId ?? payload['booking_id']?.toString(),
          idempotencyKey: idempotencyKey,
        );
        return;
      case OutboxMutationType.releaseSlot:
        final targetBookingId =
            (bookingId ?? payload['booking_id'] ?? '').toString();
        await _apiClient.cancelBooking(
          bookingId: targetBookingId,
          idempotencyKey: idempotencyKey,
        );
        return;
      case OutboxMutationType.checkIn:
        final targetBookingId =
            (bookingId ?? payload['booking_id'] ?? '').toString();
        await _apiClient.checkInBooking(
          bookingId: targetBookingId,
          idempotencyKey: idempotencyKey,
        );
        return;
      default:
        throw UnsupportedError('Unsupported outbox mutation: $mutationType');
    }
  }
}

/// Manages the Drift `offline_outbox` queue and idempotent background flush.
class OutboxSyncRepository {
  OutboxSyncRepository({
    required AppDatabase db,
    required OutboxMutationExecutor executor,
    Uuid? uuid,
    DateTime Function()? clock,
  })  : _db = db,
        _executor = executor,
        _uuid = uuid ?? const Uuid(),
        _clock = clock ?? DateTime.now;

  final AppDatabase _db;
  final OutboxMutationExecutor _executor;
  final Uuid _uuid;
  final DateTime Function() _clock;

  bool _isFlushing = false;

  Stream<int> watchPendingCount() => _db.watchPendingOutboxCount();

  Stream<List<OutboxEntryRow>> watchPendingEntries() =>
      _db.watchPendingOutbox();

  Future<List<OutboxEntryRow>> getPendingEntries() =>
      _db.getPendingOutboxEntries();

  /// Enqueues a mutation into `offline_outbox` with a unique UUID idempotency key.
  Future<String> enqueue({
    required String mutationType,
    required String slotId,
    String? bookingId,
    required Map<String, dynamic> payload,
    String? idempotencyKey,
  }) async {
    final key =
        (idempotencyKey != null && idempotencyKey.trim().isNotEmpty)
            ? idempotencyKey.trim()
            : _uuid.v4();
    final now = _clock().toUtc();

    await _db.insertOutboxEntry(
      OfflineOutboxCompanion.insert(
        idempotencyKey: key,
        mutationType: mutationType,
        slotId: slotId,
        bookingId: Value(bookingId),
        payloadJson: jsonEncode(payload),
        status: const Value('PENDING'),
        retryCount: const Value(0),
        createdAt: now,
        updatedAt: now,
      ),
    );
    return key;
  }

  /// Flushes all pending/failed outbox rows in FIFO order with idempotency keys.
  ///
  /// - 2xx or 409 (already applied on server): removes row and clears optimistic flag.
  /// - 401/403: pauses flush without deleting queued rows so staff can re-authenticate.
  /// - Network/5xx errors: increments `retry_count` and preserves entry for next retry.
  Future<OutboxFlushReport> flushPending() async {
    if (_isFlushing) {
      final remaining = (await _db.getPendingOutboxEntries()).length;
      return OutboxFlushReport(
        processed: 0,
        succeeded: 0,
        failed: 0,
        remaining: remaining,
      );
    }

    _isFlushing = true;
    var processed = 0;
    var succeeded = 0;
    var failed = 0;

    try {
      final entries = await _db.getPendingOutboxEntries();
      for (final entry in entries) {
        processed++;
        final now = _clock().toUtc();
        await _db.updateOutboxEntryStatus(
          id: entry.id,
          status: 'SYNCING',
          retryCount: entry.retryCount,
          lastError: entry.lastError,
          updatedAt: now,
        );

        Map<String, dynamic> payload = <String, dynamic>{};
        try {
          final decoded = jsonDecode(entry.payloadJson);
          if (decoded is Map<String, dynamic>) {
            payload = decoded;
          } else if (decoded is Map) {
            payload = decoded.map((k, v) => MapEntry(k.toString(), v));
          }
        } catch (_) {
          // Malformed payload cannot succeed; prune to avoid infinite poison pill.
          await _db.deleteOutboxEntry(entry.id);
          failed++;
          continue;
        }

        try {
          await _executor.execute(
            mutationType: entry.mutationType,
            idempotencyKey: entry.idempotencyKey,
            slotId: entry.slotId,
            bookingId: entry.bookingId,
            payload: payload,
          );
          await _db.deleteOutboxEntry(entry.id);
          await _clearOptimisticFlagIfNoMorePending(entry.slotId);
          succeeded++;
        } on DioException catch (e) {
          final status = e.response?.statusCode;
          if (status == 409) {
            // Idempotent conflict (already applied on server): treat as resolved.
            await _db.deleteOutboxEntry(entry.id);
            await _clearOptimisticFlagIfNoMorePending(entry.slotId);
            succeeded++;
            continue;
          }
          final nextRetry = entry.retryCount + 1;
          await _db.updateOutboxEntryStatus(
            id: entry.id,
            status: 'FAILED',
            retryCount: nextRetry,
            lastError: e.message ?? 'HTTP ${status ?? 'network'}',
            updatedAt: _clock().toUtc(),
          );
          failed++;
          if (status == 401 || status == 403) {
            // Stop flushing remaining mutations until session is refreshed.
            break;
          }
        } catch (e) {
          final nextRetry = entry.retryCount + 1;
          await _db.updateOutboxEntryStatus(
            id: entry.id,
            status: 'FAILED',
            retryCount: nextRetry,
            lastError: e.toString(),
            updatedAt: _clock().toUtc(),
          );
          failed++;
        }
      }

      final remaining = (await _db.getPendingOutboxEntries()).length;
      return OutboxFlushReport(
        processed: processed,
        succeeded: succeeded,
        failed: failed,
        remaining: remaining,
      );
    } finally {
      _isFlushing = false;
    }
  }

  Future<void> _clearOptimisticFlagIfNoMorePending(String slotId) async {
    final remaining = await _db.getPendingOutboxEntries();
    final stillPendingForSlot = remaining.any((row) => row.slotId == slotId);
    if (stillPendingForSlot) return;

    final cached = await _db.getSlotById(slotId);
    if (cached != null && cached.isOptimisticPending) {
      await _db.upsertSlot(
        cached.toCompanion(true).copyWith(
              isOptimisticPending: const Value(false),
              updatedAt: Value(_clock().toUtc()),
            ),
      );
    }
  }
}
