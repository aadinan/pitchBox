import 'dart:convert';

import 'package:boxmypitch_caretaker/data/local/app_database.dart';
import 'package:boxmypitch_caretaker/data/repositories/outbox_sync_repository.dart';
import 'package:boxmypitch_caretaker/data/repositories/slot_repository.dart';
import 'package:boxmypitch_caretaker/data/services/api_client.dart';
import 'package:boxmypitch_caretaker/domain/models/outbox_mutation.dart';
import 'package:boxmypitch_caretaker/domain/models/pitch_slot.dart';
import 'package:boxmypitch_caretaker/domain/models/slot_status.dart';
import 'package:dio/dio.dart';
import 'package:drift/drift.dart' hide isNotNull, isNull;
import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';

class _RecordingOutboxExecutor implements OutboxMutationExecutor {
  final List<String> seenKeys = [];
  final List<String> seenTypes = [];
  final Map<String, Object Function(int attempt)> behaviorByType = {};
  final Map<String, int> attemptsByKey = {};

  @override
  Future<void> execute({
    required String mutationType,
    required String idempotencyKey,
    required String slotId,
    String? bookingId,
    required Map<String, dynamic> payload,
  }) async {
    seenKeys.add(idempotencyKey);
    seenTypes.add(mutationType);
    final attempt = (attemptsByKey[idempotencyKey] ?? 0) + 1;
    attemptsByKey[idempotencyKey] = attempt;

    final handler = behaviorByType[mutationType];
    if (handler != null) {
      final result = handler(attempt);
      if (result is Exception) throw result;
      if (result is Error) throw result;
    }
  }
}

void main() {
  late AppDatabase db;
  late _RecordingOutboxExecutor executor;
  late OutboxSyncRepository outboxRepo;
  late DateTime fakeNow;

  setUp(() {
    fakeNow = DateTime.utc(2026, 12, 9, 14, 0, 0);
    db = AppDatabase(NativeDatabase.memory());
    executor = _RecordingOutboxExecutor();
    outboxRepo = OutboxSyncRepository(
      db: db,
      executor: executor,
      clock: () {
        fakeNow = fakeNow.add(const Duration(seconds: 1));
        return fakeNow;
      },
    );
  });

  tearDown(() async {
    await db.close();
  });

  test('queues walk_in_create, mark_balance_paid, and mark_no_show with UUID keys in FIFO order', () async {
    final k1 = await outboxRepo.enqueue(
      mutationType: OutboxMutationType.walkInCreate,
      slotId: 'slot-100',
      payload: {'customer_name': 'Arjun', 'customer_phone': '9876543210'},
    );
    final k2 = await outboxRepo.enqueue(
      mutationType: OutboxMutationType.markBalancePaid,
      slotId: 'slot-101',
      bookingId: 'bk-101',
      payload: {'payment_mode': PaymentMode.soundboxUpi, 'settled_amount': 900},
    );
    final k3 = await outboxRepo.enqueue(
      mutationType: OutboxMutationType.markNoShow,
      slotId: 'slot-102',
      bookingId: 'bk-102',
      payload: {'turf_id': 'turf-1'},
    );

    expect({k1, k2, k3}.length, 3);
    final pending = await outboxRepo.getPendingEntries();
    expect(pending.length, 3);
    expect(pending.map((e) => e.mutationType).toList(), [
      OutboxMutationType.walkInCreate,
      OutboxMutationType.markBalancePaid,
      OutboxMutationType.markNoShow,
    ]);
    expect(pending.every((e) => e.status == 'PENDING'), isTrue);
    expect(pending.every((e) => e.retryCount == 0), isTrue);

    // Re-enqueuing with the exact same idempotency key is deduplicated cleanly.
    await outboxRepo.enqueue(
      mutationType: OutboxMutationType.walkInCreate,
      slotId: 'slot-100',
      payload: {'customer_name': 'Arjun'},
      idempotencyKey: k1,
    );
    expect((await outboxRepo.getPendingEntries()).length, 3);
  });

  test('retries failed sync with identical UUID idempotency key and clears queue on recovery', () async {
    final key = await outboxRepo.enqueue(
      mutationType: OutboxMutationType.walkInCreate,
      slotId: 'slot-200',
      payload: {'customer_name': 'Vikram', 'customer_phone': '9999988888'},
    );

    executor.behaviorByType[OutboxMutationType.walkInCreate] = (attempt) {
      if (attempt == 1) {
        return DioException(
          requestOptions: RequestOptions(path: '/api/v1/crm/bookings'),
          type: DioExceptionType.connectionError,
          message: 'No internet connection',
        );
      }
      return 'OK';
    };

    // First flush fails transiently -> kept in outbox with retryCount = 1.
    final firstReport = await outboxRepo.flushPending();
    expect(firstReport.processed, 1);
    expect(firstReport.succeeded, 0);
    expect(firstReport.failed, 1);
    expect(firstReport.remaining, 1);

    final afterFailure = await outboxRepo.getPendingEntries();
    expect(afterFailure.length, 1);
    expect(afterFailure.first.status, 'FAILED');
    expect(afterFailure.first.retryCount, 1);
    expect(afterFailure.first.idempotencyKey, key);

    // Second flush succeeds -> exact same idempotency key sent, outbox cleared.
    final secondReport = await outboxRepo.flushPending();
    expect(secondReport.processed, 1);
    expect(secondReport.succeeded, 1);
    expect(secondReport.failed, 0);
    expect(secondReport.remaining, 0);

    expect(executor.seenKeys, [key, key]);
    expect(await outboxRepo.getPendingEntries(), isEmpty);
  });

  test('treats HTTP 409 Conflict as idempotently applied and clears optimistic flag on cached_slots', () async {
    await db.upsertSlot(
      CachedSlotsCompanion.insert(
        slotId: 'slot-300',
        turfId: 'turf-1',
        pitchName: '5s Pitch A',
        startTime: DateTime.utc(2026, 12, 9, 15, 0),
        endTime: DateTime.utc(2026, 12, 9, 16, 0),
        status: 'COMPLETED',
        isOptimisticPending: const Value(true),
        updatedAt: DateTime.utc(2026, 12, 9, 14, 0),
      ),
    );

    await outboxRepo.enqueue(
      mutationType: OutboxMutationType.markBalancePaid,
      slotId: 'slot-300',
      bookingId: 'bk-300',
      payload: {'payment_mode': PaymentMode.cash, 'settled_amount': 800},
    );

    executor.behaviorByType[OutboxMutationType.markBalancePaid] = (_) {
      return DioException(
        requestOptions: RequestOptions(path: '/api/v1/crm/settle'),
        response: Response(
          requestOptions: RequestOptions(path: '/api/v1/crm/settle'),
          statusCode: 409,
          data: {'detail': 'Booking already settled'},
        ),
        type: DioExceptionType.badResponse,
      );
    };

    final report = await outboxRepo.flushPending();
    expect(report.succeeded, 1);
    expect(report.remaining, 0);

    final slotRow = await db.getSlotById('slot-300');
    expect(slotRow, isNotNull);
    expect(slotRow!.isOptimisticPending, isFalse);
  });

  test('stops flushing on HTTP 401 without losing queued mutations', () async {
    await outboxRepo.enqueue(
      mutationType: OutboxMutationType.markNoShow,
      slotId: 'slot-400',
      payload: {'turf_id': 'turf-1'},
    );
    await outboxRepo.enqueue(
      mutationType: OutboxMutationType.walkInCreate,
      slotId: 'slot-401',
      payload: {'customer_name': 'Kiran'},
    );

    executor.behaviorByType[OutboxMutationType.markNoShow] = (_) {
      return DioException(
        requestOptions: RequestOptions(path: '/api/v1/crm/no-show-release'),
        response: Response(
          requestOptions: RequestOptions(path: '/api/v1/crm/no-show-release'),
          statusCode: 401,
        ),
        type: DioExceptionType.badResponse,
      );
    };

    final report = await outboxRepo.flushPending();
    expect(report.processed, 1);
    expect(report.failed, 1);
    expect(report.remaining, 2);
    expect(executor.seenTypes, [OutboxMutationType.markNoShow]);
  });

  test('Split Payment and Pay Later walk-in bookings compute amounts and queue clean payloads', () async {
    final slotRepo = SlotRepository(
      db: db,
      apiClient: ApiClient(),
      outboxRepository: outboxRepo,
      clock: () => DateTime.utc(2026, 12, 9, 14, 0, 0),
    );

    final openSlot1 = PitchSlot(
      slotId: 'slot-split-1',
      turfId: 'turf-1',
      pitchName: '7s Pitch A',
      groundId: 'MCGA',
      startTime: DateTime.utc(2026, 12, 9, 18, 0),
      endTime: DateTime.utc(2026, 12, 9, 19, 0),
      status: SlotStatus.open,
      hourlyRate: 1200,
      updatedAt: DateTime.utc(2026, 12, 9, 14, 0),
    );

    // 1. Split Payment (Cash ₹500 + UPI ₹400 on ₹1200 slot -> ₹900 collected, ₹300 due)
    await slotRepo.createWalkIn(
      slot: openSlot1,
      playerName: 'Split Squad',
      playerPhone: '9876543210',
      amountCollected: 900,
      paymentMode: PaymentMode.split,
      cashAmount: 500,
      upiAmount: 400,
      isOnline: false,
    );

    final splitRow = await db.getSlotById('slot-split-1');
    expect(splitRow, isNotNull);
    expect(splitRow!.advancePaid, 900);
    expect(splitRow.balanceDue, 300);
    expect(splitRow.status, 'BOOKED');

    final openSlot2 = PitchSlot(
      slotId: 'slot-paylater-1',
      turfId: 'turf-1',
      pitchName: '5s Pitch B',
      groundId: 'MCGB',
      startTime: DateTime.utc(2026, 12, 9, 19, 0),
      endTime: DateTime.utc(2026, 12, 9, 20, 0),
      status: SlotStatus.open,
      hourlyRate: 1000,
      updatedAt: DateTime.utc(2026, 12, 9, 14, 0),
    );

    // 2. Pay Later -> ₹0 collected, full ₹1000 balance due, status BOOKED
    await slotRepo.createWalkIn(
      slot: openSlot2,
      playerName: 'Pay Later FC',
      playerPhone: '9123456780',
      amountCollected: 500, // ignored when PAY_LATER
      paymentMode: PaymentMode.payLater,
      isOnline: false,
    );

    final payLaterRow = await db.getSlotById('slot-paylater-1');
    expect(payLaterRow, isNotNull);
    expect(payLaterRow!.advancePaid, 0);
    expect(payLaterRow.balanceDue, 1000);
    expect(payLaterRow.status, 'BOOKED');

    final queued = await outboxRepo.getPendingEntries();
    expect(queued.length, 2);
    final splitPayload = jsonDecode(queued[0].payloadJson) as Map<String, dynamic>;
    expect(splitPayload['payment_mode'], PaymentMode.split);
    expect(splitPayload['cash_amount'], 500);
    expect(splitPayload['upi_amount'], 400);
    expect(splitPayload['advance_paid'], 900);

    final payLaterPayload = jsonDecode(queued[1].payloadJson) as Map<String, dynamic>;
    expect(payLaterPayload['payment_mode'], PaymentMode.payLater);
    expect(payLaterPayload['advance_paid'], 0);
    expect(payLaterPayload['cash_amount'], 0);
    expect(payLaterPayload['upi_amount'], 0);
  });

  test('ApiClient sends trusted_device and only triggers onUnauthorized on explicit HTTP 401', () async {
    var unauthorizedCalls = 0;
    Map<String, dynamic>? capturedLoginBody;

    final dio = Dio(BaseOptions(baseUrl: 'https://api.boxmypitch.in'));
    dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) {
          if (options.path == '/api/v1/auth/login') {
            capturedLoginBody = Map<String, dynamic>.from(options.data as Map);
            handler.resolve(
              Response(
                requestOptions: options,
                statusCode: 200,
                data: {'access_token': 'tok-90d', 'user': {'role': 'CARETAKER'}},
              ),
            );
            return;
          }
          if (options.path == '/offline-test') {
            handler.reject(
              DioException(
                requestOptions: options,
                type: DioExceptionType.connectionError,
                message: 'No internet',
              ),
              true,
            );
            return;
          }
          if (options.path == '/unauthorized-test') {
            handler.reject(
              DioException(
                requestOptions: options,
                type: DioExceptionType.badResponse,
                response: Response(
                  requestOptions: options,
                  statusCode: 401,
                  data: {'detail': 'Token expired'},
                ),
              ),
              true,
            );
            return;
          }
          handler.next(options);
        },
      ),
    );

    final client = ApiClient(
      dio: dio,
      onUnauthorized: () => unauthorizedCalls++,
    );

    // 1. Login sends trusted_device: true by default
    await client.login(mobile: '9999999999', password: 'secret', trustedDevice: true);
    expect(capturedLoginBody?['trusted_device'], isTrue);

    // 2. Network / offline error must NOT trigger onUnauthorized
    await expectLater(
      () => client.dio.get<dynamic>('/offline-test'),
      throwsA(isA<DioException>()),
    );
    expect(unauthorizedCalls, 0);

    // 3. Explicit HTTP 401 badResponse MUST trigger onUnauthorized
    await expectLater(
      () => client.dio.get<dynamic>('/unauthorized-test'),
      throwsA(isA<DioException>()),
    );
    expect(unauthorizedCalls, 1);
  });
}
