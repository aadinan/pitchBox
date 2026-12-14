import 'package:drift/drift.dart';
import 'package:drift_flutter/drift_flutter.dart';

part 'app_database.g.dart';

/// Local cache of today's and tomorrow's pitch slots for offline-first ground operations.
@DataClassName('CachedSlotRow')
class CachedSlots extends Table {
  @override
  String get tableName => 'cached_slots';

  TextColumn get slotId => text().named('slot_id')();
  TextColumn get turfId => text().named('turf_id')();
  TextColumn get pitchName => text().named('pitch_name')();
  TextColumn get groundId =>
      text().named('ground_id').withDefault(const Constant('MCGA'))();
  DateTimeColumn get startTime => dateTime().named('start_time')();
  DateTimeColumn get endTime => dateTime().named('end_time')();
  TextColumn get status => text().named('status')();
  TextColumn get playerName => text().named('player_name').nullable()();
  TextColumn get playerPhone => text().named('player_phone').nullable()();
  TextColumn get bookingId => text().named('booking_id').nullable()();
  TextColumn get bookingRef => text().named('booking_ref').nullable()();
  RealColumn get advancePaid =>
      real().named('advance_paid').withDefault(const Constant(0.0))();
  RealColumn get balanceDue =>
      real().named('balance_due').withDefault(const Constant(0.0))();
  RealColumn get hourlyRate =>
      real().named('hourly_rate').withDefault(const Constant(0.0))();
  DateTimeColumn get holdExpiresAt =>
      dateTime().named('hold_expires_at').nullable()();
  BoolColumn get isOptimisticPending => boolean()
      .named('is_optimistic_pending')
      .withDefault(const Constant(false))();
  DateTimeColumn get updatedAt => dateTime().named('updated_at')();

  @override
  Set<Column> get primaryKey => {slotId};
}

/// Durable offline mutation outbox with UUID idempotency keys.
@DataClassName('OutboxEntryRow')
class OfflineOutbox extends Table {
  @override
  String get tableName => 'offline_outbox';

  IntColumn get id => integer().autoIncrement()();
  TextColumn get idempotencyKey =>
      text().named('idempotency_key').unique()();
  TextColumn get mutationType => text().named('mutation_type')();
  TextColumn get slotId => text().named('slot_id')();
  TextColumn get bookingId => text().named('booking_id').nullable()();
  TextColumn get payloadJson => text().named('payload_json')();
  TextColumn get status =>
      text().named('status').withDefault(const Constant('PENDING'))();
  IntColumn get retryCount =>
      integer().named('retry_count').withDefault(const Constant(0))();
  TextColumn get lastError => text().named('last_error').nullable()();
  DateTimeColumn get createdAt => dateTime().named('created_at')();
  DateTimeColumn get updatedAt => dateTime().named('updated_at')();
}

@DriftDatabase(tables: [CachedSlots, OfflineOutbox])
class AppDatabase extends _$AppDatabase {
  AppDatabase([QueryExecutor? executor]) : super(executor ?? _openConnection());

  @override
  int get schemaVersion => 1;

  static QueryExecutor _openConnection() {
    return driftDatabase(name: 'boxmypitch_caretaker_db');
  }

  // ---------------------------------------------------------------------------
  // Cached Slots DAO helpers
  // ---------------------------------------------------------------------------

  Stream<List<CachedSlotRow>> watchSlotsForTurf(String turfId) {
    return (select(cachedSlots)
          ..where((t) => t.turfId.equals(turfId))
          ..orderBy([(t) => OrderingTerm.asc(t.startTime)]))
        .watch();
  }

  Future<List<CachedSlotRow>> getSlotsForTurf(String turfId) {
    return (select(cachedSlots)
          ..where((t) => t.turfId.equals(turfId))
          ..orderBy([(t) => OrderingTerm.asc(t.startTime)]))
        .get();
  }

  Future<CachedSlotRow?> getSlotById(String slotId) {
    return (select(cachedSlots)..where((t) => t.slotId.equals(slotId)))
        .getSingleOrNull();
  }

  Future<void> upsertSlots(List<CachedSlotsCompanion> rows) async {
    await batch((b) {
      b.insertAllOnConflictUpdate(cachedSlots, rows);
    });
  }

  Future<void> upsertSlot(CachedSlotsCompanion row) {
    return into(cachedSlots).insertOnConflictUpdate(row);
  }

  Future<int> pruneSlotsOutsideWindow({
    required String turfId,
    required DateTime minStartTime,
    required DateTime maxEndTime,
  }) {
    return (delete(cachedSlots)
          ..where(
            (t) =>
                t.turfId.equals(turfId) &
                t.isOptimisticPending.equals(false) &
                (t.startTime.isSmallerThanValue(minStartTime) |
                    t.startTime.isBiggerThanValue(maxEndTime)),
          ))
        .go();
  }

  Future<int> clearSlotsForTurf(String turfId) {
    return (delete(cachedSlots)..where((t) => t.turfId.equals(turfId))).go();
  }

  // ---------------------------------------------------------------------------
  // Offline Outbox DAO helpers
  // ---------------------------------------------------------------------------

  Stream<List<OutboxEntryRow>> watchPendingOutbox() {
    return (select(offlineOutbox)
          ..orderBy([(t) => OrderingTerm.asc(t.createdAt)]))
        .watch();
  }

  Stream<int> watchPendingOutboxCount() {
    final countExp = offlineOutbox.id.count();
    final query = selectOnly(offlineOutbox)..addColumns([countExp]);
    return query.watchSingle().map((row) => row.read(countExp) ?? 0);
  }

  Future<List<OutboxEntryRow>> getPendingOutboxEntries() {
    return (select(offlineOutbox)
          ..orderBy([(t) => OrderingTerm.asc(t.createdAt)]))
        .get();
  }

  Future<OutboxEntryRow?> getOutboxByIdempotencyKey(String key) {
    return (select(offlineOutbox)
          ..where((t) => t.idempotencyKey.equals(key)))
        .getSingleOrNull();
  }

  Future<int> insertOutboxEntry(OfflineOutboxCompanion entry) {
    return into(offlineOutbox).insert(entry, mode: InsertMode.insertOrIgnore);
  }

  Future<int> updateOutboxEntryStatus({
    required int id,
    required String status,
    required int retryCount,
    String? lastError,
    required DateTime updatedAt,
  }) {
    return (update(offlineOutbox)..where((t) => t.id.equals(id))).write(
      OfflineOutboxCompanion(
        status: Value(status),
        retryCount: Value(retryCount),
        lastError: Value(lastError),
        updatedAt: Value(updatedAt),
      ),
    );
  }

  Future<int> deleteOutboxEntry(int id) {
    return (delete(offlineOutbox)..where((t) => t.id.equals(id))).go();
  }

  Future<int> clearOutbox() => delete(offlineOutbox).go();
}
