// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'app_database.dart';

// ignore_for_file: type=lint
class $CachedSlotsTable extends CachedSlots
    with TableInfo<$CachedSlotsTable, CachedSlotRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $CachedSlotsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _slotIdMeta = const VerificationMeta('slotId');
  @override
  late final GeneratedColumn<String> slotId = GeneratedColumn<String>(
    'slot_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _turfIdMeta = const VerificationMeta('turfId');
  @override
  late final GeneratedColumn<String> turfId = GeneratedColumn<String>(
    'turf_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _pitchNameMeta = const VerificationMeta(
    'pitchName',
  );
  @override
  late final GeneratedColumn<String> pitchName = GeneratedColumn<String>(
    'pitch_name',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _groundIdMeta = const VerificationMeta(
    'groundId',
  );
  @override
  late final GeneratedColumn<String> groundId = GeneratedColumn<String>(
    'ground_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
    defaultValue: const Constant('MCGA'),
  );
  static const VerificationMeta _startTimeMeta = const VerificationMeta(
    'startTime',
  );
  @override
  late final GeneratedColumn<DateTime> startTime = GeneratedColumn<DateTime>(
    'start_time',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _endTimeMeta = const VerificationMeta(
    'endTime',
  );
  @override
  late final GeneratedColumn<DateTime> endTime = GeneratedColumn<DateTime>(
    'end_time',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _statusMeta = const VerificationMeta('status');
  @override
  late final GeneratedColumn<String> status = GeneratedColumn<String>(
    'status',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _playerNameMeta = const VerificationMeta(
    'playerName',
  );
  @override
  late final GeneratedColumn<String> playerName = GeneratedColumn<String>(
    'player_name',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _playerPhoneMeta = const VerificationMeta(
    'playerPhone',
  );
  @override
  late final GeneratedColumn<String> playerPhone = GeneratedColumn<String>(
    'player_phone',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _bookingIdMeta = const VerificationMeta(
    'bookingId',
  );
  @override
  late final GeneratedColumn<String> bookingId = GeneratedColumn<String>(
    'booking_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _bookingRefMeta = const VerificationMeta(
    'bookingRef',
  );
  @override
  late final GeneratedColumn<String> bookingRef = GeneratedColumn<String>(
    'booking_ref',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _advancePaidMeta = const VerificationMeta(
    'advancePaid',
  );
  @override
  late final GeneratedColumn<double> advancePaid = GeneratedColumn<double>(
    'advance_paid',
    aliasedName,
    false,
    type: DriftSqlType.double,
    requiredDuringInsert: false,
    defaultValue: const Constant(0.0),
  );
  static const VerificationMeta _balanceDueMeta = const VerificationMeta(
    'balanceDue',
  );
  @override
  late final GeneratedColumn<double> balanceDue = GeneratedColumn<double>(
    'balance_due',
    aliasedName,
    false,
    type: DriftSqlType.double,
    requiredDuringInsert: false,
    defaultValue: const Constant(0.0),
  );
  static const VerificationMeta _hourlyRateMeta = const VerificationMeta(
    'hourlyRate',
  );
  @override
  late final GeneratedColumn<double> hourlyRate = GeneratedColumn<double>(
    'hourly_rate',
    aliasedName,
    false,
    type: DriftSqlType.double,
    requiredDuringInsert: false,
    defaultValue: const Constant(0.0),
  );
  static const VerificationMeta _holdExpiresAtMeta = const VerificationMeta(
    'holdExpiresAt',
  );
  @override
  late final GeneratedColumn<DateTime> holdExpiresAt =
      GeneratedColumn<DateTime>(
        'hold_expires_at',
        aliasedName,
        true,
        type: DriftSqlType.dateTime,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _isOptimisticPendingMeta =
      const VerificationMeta('isOptimisticPending');
  @override
  late final GeneratedColumn<bool> isOptimisticPending = GeneratedColumn<bool>(
    'is_optimistic_pending',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: false,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("is_optimistic_pending" IN (0, 1))',
    ),
    defaultValue: const Constant(false),
  );
  static const VerificationMeta _updatedAtMeta = const VerificationMeta(
    'updatedAt',
  );
  @override
  late final GeneratedColumn<DateTime> updatedAt = GeneratedColumn<DateTime>(
    'updated_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    slotId,
    turfId,
    pitchName,
    groundId,
    startTime,
    endTime,
    status,
    playerName,
    playerPhone,
    bookingId,
    bookingRef,
    advancePaid,
    balanceDue,
    hourlyRate,
    holdExpiresAt,
    isOptimisticPending,
    updatedAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'cached_slots';
  @override
  VerificationContext validateIntegrity(
    Insertable<CachedSlotRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('slot_id')) {
      context.handle(
        _slotIdMeta,
        slotId.isAcceptableOrUnknown(data['slot_id']!, _slotIdMeta),
      );
    } else if (isInserting) {
      context.missing(_slotIdMeta);
    }
    if (data.containsKey('turf_id')) {
      context.handle(
        _turfIdMeta,
        turfId.isAcceptableOrUnknown(data['turf_id']!, _turfIdMeta),
      );
    } else if (isInserting) {
      context.missing(_turfIdMeta);
    }
    if (data.containsKey('pitch_name')) {
      context.handle(
        _pitchNameMeta,
        pitchName.isAcceptableOrUnknown(data['pitch_name']!, _pitchNameMeta),
      );
    } else if (isInserting) {
      context.missing(_pitchNameMeta);
    }
    if (data.containsKey('ground_id')) {
      context.handle(
        _groundIdMeta,
        groundId.isAcceptableOrUnknown(data['ground_id']!, _groundIdMeta),
      );
    }
    if (data.containsKey('start_time')) {
      context.handle(
        _startTimeMeta,
        startTime.isAcceptableOrUnknown(data['start_time']!, _startTimeMeta),
      );
    } else if (isInserting) {
      context.missing(_startTimeMeta);
    }
    if (data.containsKey('end_time')) {
      context.handle(
        _endTimeMeta,
        endTime.isAcceptableOrUnknown(data['end_time']!, _endTimeMeta),
      );
    } else if (isInserting) {
      context.missing(_endTimeMeta);
    }
    if (data.containsKey('status')) {
      context.handle(
        _statusMeta,
        status.isAcceptableOrUnknown(data['status']!, _statusMeta),
      );
    } else if (isInserting) {
      context.missing(_statusMeta);
    }
    if (data.containsKey('player_name')) {
      context.handle(
        _playerNameMeta,
        playerName.isAcceptableOrUnknown(data['player_name']!, _playerNameMeta),
      );
    }
    if (data.containsKey('player_phone')) {
      context.handle(
        _playerPhoneMeta,
        playerPhone.isAcceptableOrUnknown(
          data['player_phone']!,
          _playerPhoneMeta,
        ),
      );
    }
    if (data.containsKey('booking_id')) {
      context.handle(
        _bookingIdMeta,
        bookingId.isAcceptableOrUnknown(data['booking_id']!, _bookingIdMeta),
      );
    }
    if (data.containsKey('booking_ref')) {
      context.handle(
        _bookingRefMeta,
        bookingRef.isAcceptableOrUnknown(data['booking_ref']!, _bookingRefMeta),
      );
    }
    if (data.containsKey('advance_paid')) {
      context.handle(
        _advancePaidMeta,
        advancePaid.isAcceptableOrUnknown(
          data['advance_paid']!,
          _advancePaidMeta,
        ),
      );
    }
    if (data.containsKey('balance_due')) {
      context.handle(
        _balanceDueMeta,
        balanceDue.isAcceptableOrUnknown(data['balance_due']!, _balanceDueMeta),
      );
    }
    if (data.containsKey('hourly_rate')) {
      context.handle(
        _hourlyRateMeta,
        hourlyRate.isAcceptableOrUnknown(data['hourly_rate']!, _hourlyRateMeta),
      );
    }
    if (data.containsKey('hold_expires_at')) {
      context.handle(
        _holdExpiresAtMeta,
        holdExpiresAt.isAcceptableOrUnknown(
          data['hold_expires_at']!,
          _holdExpiresAtMeta,
        ),
      );
    }
    if (data.containsKey('is_optimistic_pending')) {
      context.handle(
        _isOptimisticPendingMeta,
        isOptimisticPending.isAcceptableOrUnknown(
          data['is_optimistic_pending']!,
          _isOptimisticPendingMeta,
        ),
      );
    }
    if (data.containsKey('updated_at')) {
      context.handle(
        _updatedAtMeta,
        updatedAt.isAcceptableOrUnknown(data['updated_at']!, _updatedAtMeta),
      );
    } else if (isInserting) {
      context.missing(_updatedAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {slotId};
  @override
  CachedSlotRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return CachedSlotRow(
      slotId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}slot_id'],
      )!,
      turfId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}turf_id'],
      )!,
      pitchName: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}pitch_name'],
      )!,
      groundId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}ground_id'],
      )!,
      startTime: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}start_time'],
      )!,
      endTime: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}end_time'],
      )!,
      status: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}status'],
      )!,
      playerName: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}player_name'],
      ),
      playerPhone: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}player_phone'],
      ),
      bookingId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}booking_id'],
      ),
      bookingRef: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}booking_ref'],
      ),
      advancePaid: attachedDatabase.typeMapping.read(
        DriftSqlType.double,
        data['${effectivePrefix}advance_paid'],
      )!,
      balanceDue: attachedDatabase.typeMapping.read(
        DriftSqlType.double,
        data['${effectivePrefix}balance_due'],
      )!,
      hourlyRate: attachedDatabase.typeMapping.read(
        DriftSqlType.double,
        data['${effectivePrefix}hourly_rate'],
      )!,
      holdExpiresAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}hold_expires_at'],
      ),
      isOptimisticPending: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}is_optimistic_pending'],
      )!,
      updatedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}updated_at'],
      )!,
    );
  }

  @override
  $CachedSlotsTable createAlias(String alias) {
    return $CachedSlotsTable(attachedDatabase, alias);
  }
}

class CachedSlotRow extends DataClass implements Insertable<CachedSlotRow> {
  final String slotId;
  final String turfId;
  final String pitchName;
  final String groundId;
  final DateTime startTime;
  final DateTime endTime;
  final String status;
  final String? playerName;
  final String? playerPhone;
  final String? bookingId;
  final String? bookingRef;
  final double advancePaid;
  final double balanceDue;
  final double hourlyRate;
  final DateTime? holdExpiresAt;
  final bool isOptimisticPending;
  final DateTime updatedAt;
  const CachedSlotRow({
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
    required this.advancePaid,
    required this.balanceDue,
    required this.hourlyRate,
    this.holdExpiresAt,
    required this.isOptimisticPending,
    required this.updatedAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['slot_id'] = Variable<String>(slotId);
    map['turf_id'] = Variable<String>(turfId);
    map['pitch_name'] = Variable<String>(pitchName);
    map['ground_id'] = Variable<String>(groundId);
    map['start_time'] = Variable<DateTime>(startTime);
    map['end_time'] = Variable<DateTime>(endTime);
    map['status'] = Variable<String>(status);
    if (!nullToAbsent || playerName != null) {
      map['player_name'] = Variable<String>(playerName);
    }
    if (!nullToAbsent || playerPhone != null) {
      map['player_phone'] = Variable<String>(playerPhone);
    }
    if (!nullToAbsent || bookingId != null) {
      map['booking_id'] = Variable<String>(bookingId);
    }
    if (!nullToAbsent || bookingRef != null) {
      map['booking_ref'] = Variable<String>(bookingRef);
    }
    map['advance_paid'] = Variable<double>(advancePaid);
    map['balance_due'] = Variable<double>(balanceDue);
    map['hourly_rate'] = Variable<double>(hourlyRate);
    if (!nullToAbsent || holdExpiresAt != null) {
      map['hold_expires_at'] = Variable<DateTime>(holdExpiresAt);
    }
    map['is_optimistic_pending'] = Variable<bool>(isOptimisticPending);
    map['updated_at'] = Variable<DateTime>(updatedAt);
    return map;
  }

  CachedSlotsCompanion toCompanion(bool nullToAbsent) {
    return CachedSlotsCompanion(
      slotId: Value(slotId),
      turfId: Value(turfId),
      pitchName: Value(pitchName),
      groundId: Value(groundId),
      startTime: Value(startTime),
      endTime: Value(endTime),
      status: Value(status),
      playerName: playerName == null && nullToAbsent
          ? const Value.absent()
          : Value(playerName),
      playerPhone: playerPhone == null && nullToAbsent
          ? const Value.absent()
          : Value(playerPhone),
      bookingId: bookingId == null && nullToAbsent
          ? const Value.absent()
          : Value(bookingId),
      bookingRef: bookingRef == null && nullToAbsent
          ? const Value.absent()
          : Value(bookingRef),
      advancePaid: Value(advancePaid),
      balanceDue: Value(balanceDue),
      hourlyRate: Value(hourlyRate),
      holdExpiresAt: holdExpiresAt == null && nullToAbsent
          ? const Value.absent()
          : Value(holdExpiresAt),
      isOptimisticPending: Value(isOptimisticPending),
      updatedAt: Value(updatedAt),
    );
  }

  factory CachedSlotRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return CachedSlotRow(
      slotId: serializer.fromJson<String>(json['slotId']),
      turfId: serializer.fromJson<String>(json['turfId']),
      pitchName: serializer.fromJson<String>(json['pitchName']),
      groundId: serializer.fromJson<String>(json['groundId']),
      startTime: serializer.fromJson<DateTime>(json['startTime']),
      endTime: serializer.fromJson<DateTime>(json['endTime']),
      status: serializer.fromJson<String>(json['status']),
      playerName: serializer.fromJson<String?>(json['playerName']),
      playerPhone: serializer.fromJson<String?>(json['playerPhone']),
      bookingId: serializer.fromJson<String?>(json['bookingId']),
      bookingRef: serializer.fromJson<String?>(json['bookingRef']),
      advancePaid: serializer.fromJson<double>(json['advancePaid']),
      balanceDue: serializer.fromJson<double>(json['balanceDue']),
      hourlyRate: serializer.fromJson<double>(json['hourlyRate']),
      holdExpiresAt: serializer.fromJson<DateTime?>(json['holdExpiresAt']),
      isOptimisticPending: serializer.fromJson<bool>(
        json['isOptimisticPending'],
      ),
      updatedAt: serializer.fromJson<DateTime>(json['updatedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'slotId': serializer.toJson<String>(slotId),
      'turfId': serializer.toJson<String>(turfId),
      'pitchName': serializer.toJson<String>(pitchName),
      'groundId': serializer.toJson<String>(groundId),
      'startTime': serializer.toJson<DateTime>(startTime),
      'endTime': serializer.toJson<DateTime>(endTime),
      'status': serializer.toJson<String>(status),
      'playerName': serializer.toJson<String?>(playerName),
      'playerPhone': serializer.toJson<String?>(playerPhone),
      'bookingId': serializer.toJson<String?>(bookingId),
      'bookingRef': serializer.toJson<String?>(bookingRef),
      'advancePaid': serializer.toJson<double>(advancePaid),
      'balanceDue': serializer.toJson<double>(balanceDue),
      'hourlyRate': serializer.toJson<double>(hourlyRate),
      'holdExpiresAt': serializer.toJson<DateTime?>(holdExpiresAt),
      'isOptimisticPending': serializer.toJson<bool>(isOptimisticPending),
      'updatedAt': serializer.toJson<DateTime>(updatedAt),
    };
  }

  CachedSlotRow copyWith({
    String? slotId,
    String? turfId,
    String? pitchName,
    String? groundId,
    DateTime? startTime,
    DateTime? endTime,
    String? status,
    Value<String?> playerName = const Value.absent(),
    Value<String?> playerPhone = const Value.absent(),
    Value<String?> bookingId = const Value.absent(),
    Value<String?> bookingRef = const Value.absent(),
    double? advancePaid,
    double? balanceDue,
    double? hourlyRate,
    Value<DateTime?> holdExpiresAt = const Value.absent(),
    bool? isOptimisticPending,
    DateTime? updatedAt,
  }) => CachedSlotRow(
    slotId: slotId ?? this.slotId,
    turfId: turfId ?? this.turfId,
    pitchName: pitchName ?? this.pitchName,
    groundId: groundId ?? this.groundId,
    startTime: startTime ?? this.startTime,
    endTime: endTime ?? this.endTime,
    status: status ?? this.status,
    playerName: playerName.present ? playerName.value : this.playerName,
    playerPhone: playerPhone.present ? playerPhone.value : this.playerPhone,
    bookingId: bookingId.present ? bookingId.value : this.bookingId,
    bookingRef: bookingRef.present ? bookingRef.value : this.bookingRef,
    advancePaid: advancePaid ?? this.advancePaid,
    balanceDue: balanceDue ?? this.balanceDue,
    hourlyRate: hourlyRate ?? this.hourlyRate,
    holdExpiresAt: holdExpiresAt.present
        ? holdExpiresAt.value
        : this.holdExpiresAt,
    isOptimisticPending: isOptimisticPending ?? this.isOptimisticPending,
    updatedAt: updatedAt ?? this.updatedAt,
  );
  CachedSlotRow copyWithCompanion(CachedSlotsCompanion data) {
    return CachedSlotRow(
      slotId: data.slotId.present ? data.slotId.value : this.slotId,
      turfId: data.turfId.present ? data.turfId.value : this.turfId,
      pitchName: data.pitchName.present ? data.pitchName.value : this.pitchName,
      groundId: data.groundId.present ? data.groundId.value : this.groundId,
      startTime: data.startTime.present ? data.startTime.value : this.startTime,
      endTime: data.endTime.present ? data.endTime.value : this.endTime,
      status: data.status.present ? data.status.value : this.status,
      playerName: data.playerName.present
          ? data.playerName.value
          : this.playerName,
      playerPhone: data.playerPhone.present
          ? data.playerPhone.value
          : this.playerPhone,
      bookingId: data.bookingId.present ? data.bookingId.value : this.bookingId,
      bookingRef: data.bookingRef.present
          ? data.bookingRef.value
          : this.bookingRef,
      advancePaid: data.advancePaid.present
          ? data.advancePaid.value
          : this.advancePaid,
      balanceDue: data.balanceDue.present
          ? data.balanceDue.value
          : this.balanceDue,
      hourlyRate: data.hourlyRate.present
          ? data.hourlyRate.value
          : this.hourlyRate,
      holdExpiresAt: data.holdExpiresAt.present
          ? data.holdExpiresAt.value
          : this.holdExpiresAt,
      isOptimisticPending: data.isOptimisticPending.present
          ? data.isOptimisticPending.value
          : this.isOptimisticPending,
      updatedAt: data.updatedAt.present ? data.updatedAt.value : this.updatedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('CachedSlotRow(')
          ..write('slotId: $slotId, ')
          ..write('turfId: $turfId, ')
          ..write('pitchName: $pitchName, ')
          ..write('groundId: $groundId, ')
          ..write('startTime: $startTime, ')
          ..write('endTime: $endTime, ')
          ..write('status: $status, ')
          ..write('playerName: $playerName, ')
          ..write('playerPhone: $playerPhone, ')
          ..write('bookingId: $bookingId, ')
          ..write('bookingRef: $bookingRef, ')
          ..write('advancePaid: $advancePaid, ')
          ..write('balanceDue: $balanceDue, ')
          ..write('hourlyRate: $hourlyRate, ')
          ..write('holdExpiresAt: $holdExpiresAt, ')
          ..write('isOptimisticPending: $isOptimisticPending, ')
          ..write('updatedAt: $updatedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    slotId,
    turfId,
    pitchName,
    groundId,
    startTime,
    endTime,
    status,
    playerName,
    playerPhone,
    bookingId,
    bookingRef,
    advancePaid,
    balanceDue,
    hourlyRate,
    holdExpiresAt,
    isOptimisticPending,
    updatedAt,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is CachedSlotRow &&
          other.slotId == this.slotId &&
          other.turfId == this.turfId &&
          other.pitchName == this.pitchName &&
          other.groundId == this.groundId &&
          other.startTime == this.startTime &&
          other.endTime == this.endTime &&
          other.status == this.status &&
          other.playerName == this.playerName &&
          other.playerPhone == this.playerPhone &&
          other.bookingId == this.bookingId &&
          other.bookingRef == this.bookingRef &&
          other.advancePaid == this.advancePaid &&
          other.balanceDue == this.balanceDue &&
          other.hourlyRate == this.hourlyRate &&
          other.holdExpiresAt == this.holdExpiresAt &&
          other.isOptimisticPending == this.isOptimisticPending &&
          other.updatedAt == this.updatedAt);
}

class CachedSlotsCompanion extends UpdateCompanion<CachedSlotRow> {
  final Value<String> slotId;
  final Value<String> turfId;
  final Value<String> pitchName;
  final Value<String> groundId;
  final Value<DateTime> startTime;
  final Value<DateTime> endTime;
  final Value<String> status;
  final Value<String?> playerName;
  final Value<String?> playerPhone;
  final Value<String?> bookingId;
  final Value<String?> bookingRef;
  final Value<double> advancePaid;
  final Value<double> balanceDue;
  final Value<double> hourlyRate;
  final Value<DateTime?> holdExpiresAt;
  final Value<bool> isOptimisticPending;
  final Value<DateTime> updatedAt;
  final Value<int> rowid;
  const CachedSlotsCompanion({
    this.slotId = const Value.absent(),
    this.turfId = const Value.absent(),
    this.pitchName = const Value.absent(),
    this.groundId = const Value.absent(),
    this.startTime = const Value.absent(),
    this.endTime = const Value.absent(),
    this.status = const Value.absent(),
    this.playerName = const Value.absent(),
    this.playerPhone = const Value.absent(),
    this.bookingId = const Value.absent(),
    this.bookingRef = const Value.absent(),
    this.advancePaid = const Value.absent(),
    this.balanceDue = const Value.absent(),
    this.hourlyRate = const Value.absent(),
    this.holdExpiresAt = const Value.absent(),
    this.isOptimisticPending = const Value.absent(),
    this.updatedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  CachedSlotsCompanion.insert({
    required String slotId,
    required String turfId,
    required String pitchName,
    this.groundId = const Value.absent(),
    required DateTime startTime,
    required DateTime endTime,
    required String status,
    this.playerName = const Value.absent(),
    this.playerPhone = const Value.absent(),
    this.bookingId = const Value.absent(),
    this.bookingRef = const Value.absent(),
    this.advancePaid = const Value.absent(),
    this.balanceDue = const Value.absent(),
    this.hourlyRate = const Value.absent(),
    this.holdExpiresAt = const Value.absent(),
    this.isOptimisticPending = const Value.absent(),
    required DateTime updatedAt,
    this.rowid = const Value.absent(),
  }) : slotId = Value(slotId),
       turfId = Value(turfId),
       pitchName = Value(pitchName),
       startTime = Value(startTime),
       endTime = Value(endTime),
       status = Value(status),
       updatedAt = Value(updatedAt);
  static Insertable<CachedSlotRow> custom({
    Expression<String>? slotId,
    Expression<String>? turfId,
    Expression<String>? pitchName,
    Expression<String>? groundId,
    Expression<DateTime>? startTime,
    Expression<DateTime>? endTime,
    Expression<String>? status,
    Expression<String>? playerName,
    Expression<String>? playerPhone,
    Expression<String>? bookingId,
    Expression<String>? bookingRef,
    Expression<double>? advancePaid,
    Expression<double>? balanceDue,
    Expression<double>? hourlyRate,
    Expression<DateTime>? holdExpiresAt,
    Expression<bool>? isOptimisticPending,
    Expression<DateTime>? updatedAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (slotId != null) 'slot_id': slotId,
      if (turfId != null) 'turf_id': turfId,
      if (pitchName != null) 'pitch_name': pitchName,
      if (groundId != null) 'ground_id': groundId,
      if (startTime != null) 'start_time': startTime,
      if (endTime != null) 'end_time': endTime,
      if (status != null) 'status': status,
      if (playerName != null) 'player_name': playerName,
      if (playerPhone != null) 'player_phone': playerPhone,
      if (bookingId != null) 'booking_id': bookingId,
      if (bookingRef != null) 'booking_ref': bookingRef,
      if (advancePaid != null) 'advance_paid': advancePaid,
      if (balanceDue != null) 'balance_due': balanceDue,
      if (hourlyRate != null) 'hourly_rate': hourlyRate,
      if (holdExpiresAt != null) 'hold_expires_at': holdExpiresAt,
      if (isOptimisticPending != null)
        'is_optimistic_pending': isOptimisticPending,
      if (updatedAt != null) 'updated_at': updatedAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  CachedSlotsCompanion copyWith({
    Value<String>? slotId,
    Value<String>? turfId,
    Value<String>? pitchName,
    Value<String>? groundId,
    Value<DateTime>? startTime,
    Value<DateTime>? endTime,
    Value<String>? status,
    Value<String?>? playerName,
    Value<String?>? playerPhone,
    Value<String?>? bookingId,
    Value<String?>? bookingRef,
    Value<double>? advancePaid,
    Value<double>? balanceDue,
    Value<double>? hourlyRate,
    Value<DateTime?>? holdExpiresAt,
    Value<bool>? isOptimisticPending,
    Value<DateTime>? updatedAt,
    Value<int>? rowid,
  }) {
    return CachedSlotsCompanion(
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
      isOptimisticPending: isOptimisticPending ?? this.isOptimisticPending,
      updatedAt: updatedAt ?? this.updatedAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (slotId.present) {
      map['slot_id'] = Variable<String>(slotId.value);
    }
    if (turfId.present) {
      map['turf_id'] = Variable<String>(turfId.value);
    }
    if (pitchName.present) {
      map['pitch_name'] = Variable<String>(pitchName.value);
    }
    if (groundId.present) {
      map['ground_id'] = Variable<String>(groundId.value);
    }
    if (startTime.present) {
      map['start_time'] = Variable<DateTime>(startTime.value);
    }
    if (endTime.present) {
      map['end_time'] = Variable<DateTime>(endTime.value);
    }
    if (status.present) {
      map['status'] = Variable<String>(status.value);
    }
    if (playerName.present) {
      map['player_name'] = Variable<String>(playerName.value);
    }
    if (playerPhone.present) {
      map['player_phone'] = Variable<String>(playerPhone.value);
    }
    if (bookingId.present) {
      map['booking_id'] = Variable<String>(bookingId.value);
    }
    if (bookingRef.present) {
      map['booking_ref'] = Variable<String>(bookingRef.value);
    }
    if (advancePaid.present) {
      map['advance_paid'] = Variable<double>(advancePaid.value);
    }
    if (balanceDue.present) {
      map['balance_due'] = Variable<double>(balanceDue.value);
    }
    if (hourlyRate.present) {
      map['hourly_rate'] = Variable<double>(hourlyRate.value);
    }
    if (holdExpiresAt.present) {
      map['hold_expires_at'] = Variable<DateTime>(holdExpiresAt.value);
    }
    if (isOptimisticPending.present) {
      map['is_optimistic_pending'] = Variable<bool>(isOptimisticPending.value);
    }
    if (updatedAt.present) {
      map['updated_at'] = Variable<DateTime>(updatedAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('CachedSlotsCompanion(')
          ..write('slotId: $slotId, ')
          ..write('turfId: $turfId, ')
          ..write('pitchName: $pitchName, ')
          ..write('groundId: $groundId, ')
          ..write('startTime: $startTime, ')
          ..write('endTime: $endTime, ')
          ..write('status: $status, ')
          ..write('playerName: $playerName, ')
          ..write('playerPhone: $playerPhone, ')
          ..write('bookingId: $bookingId, ')
          ..write('bookingRef: $bookingRef, ')
          ..write('advancePaid: $advancePaid, ')
          ..write('balanceDue: $balanceDue, ')
          ..write('hourlyRate: $hourlyRate, ')
          ..write('holdExpiresAt: $holdExpiresAt, ')
          ..write('isOptimisticPending: $isOptimisticPending, ')
          ..write('updatedAt: $updatedAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $OfflineOutboxTable extends OfflineOutbox
    with TableInfo<$OfflineOutboxTable, OutboxEntryRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $OfflineOutboxTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<int> id = GeneratedColumn<int>(
    'id',
    aliasedName,
    false,
    hasAutoIncrement: true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'PRIMARY KEY AUTOINCREMENT',
    ),
  );
  static const VerificationMeta _idempotencyKeyMeta = const VerificationMeta(
    'idempotencyKey',
  );
  @override
  late final GeneratedColumn<String> idempotencyKey = GeneratedColumn<String>(
    'idempotency_key',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways('UNIQUE'),
  );
  static const VerificationMeta _mutationTypeMeta = const VerificationMeta(
    'mutationType',
  );
  @override
  late final GeneratedColumn<String> mutationType = GeneratedColumn<String>(
    'mutation_type',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _slotIdMeta = const VerificationMeta('slotId');
  @override
  late final GeneratedColumn<String> slotId = GeneratedColumn<String>(
    'slot_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _bookingIdMeta = const VerificationMeta(
    'bookingId',
  );
  @override
  late final GeneratedColumn<String> bookingId = GeneratedColumn<String>(
    'booking_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _payloadJsonMeta = const VerificationMeta(
    'payloadJson',
  );
  @override
  late final GeneratedColumn<String> payloadJson = GeneratedColumn<String>(
    'payload_json',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _statusMeta = const VerificationMeta('status');
  @override
  late final GeneratedColumn<String> status = GeneratedColumn<String>(
    'status',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
    defaultValue: const Constant('PENDING'),
  );
  static const VerificationMeta _retryCountMeta = const VerificationMeta(
    'retryCount',
  );
  @override
  late final GeneratedColumn<int> retryCount = GeneratedColumn<int>(
    'retry_count',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
    defaultValue: const Constant(0),
  );
  static const VerificationMeta _lastErrorMeta = const VerificationMeta(
    'lastError',
  );
  @override
  late final GeneratedColumn<String> lastError = GeneratedColumn<String>(
    'last_error',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _createdAtMeta = const VerificationMeta(
    'createdAt',
  );
  @override
  late final GeneratedColumn<DateTime> createdAt = GeneratedColumn<DateTime>(
    'created_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _updatedAtMeta = const VerificationMeta(
    'updatedAt',
  );
  @override
  late final GeneratedColumn<DateTime> updatedAt = GeneratedColumn<DateTime>(
    'updated_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    idempotencyKey,
    mutationType,
    slotId,
    bookingId,
    payloadJson,
    status,
    retryCount,
    lastError,
    createdAt,
    updatedAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'offline_outbox';
  @override
  VerificationContext validateIntegrity(
    Insertable<OutboxEntryRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    }
    if (data.containsKey('idempotency_key')) {
      context.handle(
        _idempotencyKeyMeta,
        idempotencyKey.isAcceptableOrUnknown(
          data['idempotency_key']!,
          _idempotencyKeyMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_idempotencyKeyMeta);
    }
    if (data.containsKey('mutation_type')) {
      context.handle(
        _mutationTypeMeta,
        mutationType.isAcceptableOrUnknown(
          data['mutation_type']!,
          _mutationTypeMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_mutationTypeMeta);
    }
    if (data.containsKey('slot_id')) {
      context.handle(
        _slotIdMeta,
        slotId.isAcceptableOrUnknown(data['slot_id']!, _slotIdMeta),
      );
    } else if (isInserting) {
      context.missing(_slotIdMeta);
    }
    if (data.containsKey('booking_id')) {
      context.handle(
        _bookingIdMeta,
        bookingId.isAcceptableOrUnknown(data['booking_id']!, _bookingIdMeta),
      );
    }
    if (data.containsKey('payload_json')) {
      context.handle(
        _payloadJsonMeta,
        payloadJson.isAcceptableOrUnknown(
          data['payload_json']!,
          _payloadJsonMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_payloadJsonMeta);
    }
    if (data.containsKey('status')) {
      context.handle(
        _statusMeta,
        status.isAcceptableOrUnknown(data['status']!, _statusMeta),
      );
    }
    if (data.containsKey('retry_count')) {
      context.handle(
        _retryCountMeta,
        retryCount.isAcceptableOrUnknown(data['retry_count']!, _retryCountMeta),
      );
    }
    if (data.containsKey('last_error')) {
      context.handle(
        _lastErrorMeta,
        lastError.isAcceptableOrUnknown(data['last_error']!, _lastErrorMeta),
      );
    }
    if (data.containsKey('created_at')) {
      context.handle(
        _createdAtMeta,
        createdAt.isAcceptableOrUnknown(data['created_at']!, _createdAtMeta),
      );
    } else if (isInserting) {
      context.missing(_createdAtMeta);
    }
    if (data.containsKey('updated_at')) {
      context.handle(
        _updatedAtMeta,
        updatedAt.isAcceptableOrUnknown(data['updated_at']!, _updatedAtMeta),
      );
    } else if (isInserting) {
      context.missing(_updatedAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  OutboxEntryRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return OutboxEntryRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}id'],
      )!,
      idempotencyKey: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}idempotency_key'],
      )!,
      mutationType: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}mutation_type'],
      )!,
      slotId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}slot_id'],
      )!,
      bookingId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}booking_id'],
      ),
      payloadJson: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}payload_json'],
      )!,
      status: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}status'],
      )!,
      retryCount: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}retry_count'],
      )!,
      lastError: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}last_error'],
      ),
      createdAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}created_at'],
      )!,
      updatedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}updated_at'],
      )!,
    );
  }

  @override
  $OfflineOutboxTable createAlias(String alias) {
    return $OfflineOutboxTable(attachedDatabase, alias);
  }
}

class OutboxEntryRow extends DataClass implements Insertable<OutboxEntryRow> {
  final int id;
  final String idempotencyKey;
  final String mutationType;
  final String slotId;
  final String? bookingId;
  final String payloadJson;
  final String status;
  final int retryCount;
  final String? lastError;
  final DateTime createdAt;
  final DateTime updatedAt;
  const OutboxEntryRow({
    required this.id,
    required this.idempotencyKey,
    required this.mutationType,
    required this.slotId,
    this.bookingId,
    required this.payloadJson,
    required this.status,
    required this.retryCount,
    this.lastError,
    required this.createdAt,
    required this.updatedAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<int>(id);
    map['idempotency_key'] = Variable<String>(idempotencyKey);
    map['mutation_type'] = Variable<String>(mutationType);
    map['slot_id'] = Variable<String>(slotId);
    if (!nullToAbsent || bookingId != null) {
      map['booking_id'] = Variable<String>(bookingId);
    }
    map['payload_json'] = Variable<String>(payloadJson);
    map['status'] = Variable<String>(status);
    map['retry_count'] = Variable<int>(retryCount);
    if (!nullToAbsent || lastError != null) {
      map['last_error'] = Variable<String>(lastError);
    }
    map['created_at'] = Variable<DateTime>(createdAt);
    map['updated_at'] = Variable<DateTime>(updatedAt);
    return map;
  }

  OfflineOutboxCompanion toCompanion(bool nullToAbsent) {
    return OfflineOutboxCompanion(
      id: Value(id),
      idempotencyKey: Value(idempotencyKey),
      mutationType: Value(mutationType),
      slotId: Value(slotId),
      bookingId: bookingId == null && nullToAbsent
          ? const Value.absent()
          : Value(bookingId),
      payloadJson: Value(payloadJson),
      status: Value(status),
      retryCount: Value(retryCount),
      lastError: lastError == null && nullToAbsent
          ? const Value.absent()
          : Value(lastError),
      createdAt: Value(createdAt),
      updatedAt: Value(updatedAt),
    );
  }

  factory OutboxEntryRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return OutboxEntryRow(
      id: serializer.fromJson<int>(json['id']),
      idempotencyKey: serializer.fromJson<String>(json['idempotencyKey']),
      mutationType: serializer.fromJson<String>(json['mutationType']),
      slotId: serializer.fromJson<String>(json['slotId']),
      bookingId: serializer.fromJson<String?>(json['bookingId']),
      payloadJson: serializer.fromJson<String>(json['payloadJson']),
      status: serializer.fromJson<String>(json['status']),
      retryCount: serializer.fromJson<int>(json['retryCount']),
      lastError: serializer.fromJson<String?>(json['lastError']),
      createdAt: serializer.fromJson<DateTime>(json['createdAt']),
      updatedAt: serializer.fromJson<DateTime>(json['updatedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<int>(id),
      'idempotencyKey': serializer.toJson<String>(idempotencyKey),
      'mutationType': serializer.toJson<String>(mutationType),
      'slotId': serializer.toJson<String>(slotId),
      'bookingId': serializer.toJson<String?>(bookingId),
      'payloadJson': serializer.toJson<String>(payloadJson),
      'status': serializer.toJson<String>(status),
      'retryCount': serializer.toJson<int>(retryCount),
      'lastError': serializer.toJson<String?>(lastError),
      'createdAt': serializer.toJson<DateTime>(createdAt),
      'updatedAt': serializer.toJson<DateTime>(updatedAt),
    };
  }

  OutboxEntryRow copyWith({
    int? id,
    String? idempotencyKey,
    String? mutationType,
    String? slotId,
    Value<String?> bookingId = const Value.absent(),
    String? payloadJson,
    String? status,
    int? retryCount,
    Value<String?> lastError = const Value.absent(),
    DateTime? createdAt,
    DateTime? updatedAt,
  }) => OutboxEntryRow(
    id: id ?? this.id,
    idempotencyKey: idempotencyKey ?? this.idempotencyKey,
    mutationType: mutationType ?? this.mutationType,
    slotId: slotId ?? this.slotId,
    bookingId: bookingId.present ? bookingId.value : this.bookingId,
    payloadJson: payloadJson ?? this.payloadJson,
    status: status ?? this.status,
    retryCount: retryCount ?? this.retryCount,
    lastError: lastError.present ? lastError.value : this.lastError,
    createdAt: createdAt ?? this.createdAt,
    updatedAt: updatedAt ?? this.updatedAt,
  );
  OutboxEntryRow copyWithCompanion(OfflineOutboxCompanion data) {
    return OutboxEntryRow(
      id: data.id.present ? data.id.value : this.id,
      idempotencyKey: data.idempotencyKey.present
          ? data.idempotencyKey.value
          : this.idempotencyKey,
      mutationType: data.mutationType.present
          ? data.mutationType.value
          : this.mutationType,
      slotId: data.slotId.present ? data.slotId.value : this.slotId,
      bookingId: data.bookingId.present ? data.bookingId.value : this.bookingId,
      payloadJson: data.payloadJson.present
          ? data.payloadJson.value
          : this.payloadJson,
      status: data.status.present ? data.status.value : this.status,
      retryCount: data.retryCount.present
          ? data.retryCount.value
          : this.retryCount,
      lastError: data.lastError.present ? data.lastError.value : this.lastError,
      createdAt: data.createdAt.present ? data.createdAt.value : this.createdAt,
      updatedAt: data.updatedAt.present ? data.updatedAt.value : this.updatedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('OutboxEntryRow(')
          ..write('id: $id, ')
          ..write('idempotencyKey: $idempotencyKey, ')
          ..write('mutationType: $mutationType, ')
          ..write('slotId: $slotId, ')
          ..write('bookingId: $bookingId, ')
          ..write('payloadJson: $payloadJson, ')
          ..write('status: $status, ')
          ..write('retryCount: $retryCount, ')
          ..write('lastError: $lastError, ')
          ..write('createdAt: $createdAt, ')
          ..write('updatedAt: $updatedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    idempotencyKey,
    mutationType,
    slotId,
    bookingId,
    payloadJson,
    status,
    retryCount,
    lastError,
    createdAt,
    updatedAt,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is OutboxEntryRow &&
          other.id == this.id &&
          other.idempotencyKey == this.idempotencyKey &&
          other.mutationType == this.mutationType &&
          other.slotId == this.slotId &&
          other.bookingId == this.bookingId &&
          other.payloadJson == this.payloadJson &&
          other.status == this.status &&
          other.retryCount == this.retryCount &&
          other.lastError == this.lastError &&
          other.createdAt == this.createdAt &&
          other.updatedAt == this.updatedAt);
}

class OfflineOutboxCompanion extends UpdateCompanion<OutboxEntryRow> {
  final Value<int> id;
  final Value<String> idempotencyKey;
  final Value<String> mutationType;
  final Value<String> slotId;
  final Value<String?> bookingId;
  final Value<String> payloadJson;
  final Value<String> status;
  final Value<int> retryCount;
  final Value<String?> lastError;
  final Value<DateTime> createdAt;
  final Value<DateTime> updatedAt;
  const OfflineOutboxCompanion({
    this.id = const Value.absent(),
    this.idempotencyKey = const Value.absent(),
    this.mutationType = const Value.absent(),
    this.slotId = const Value.absent(),
    this.bookingId = const Value.absent(),
    this.payloadJson = const Value.absent(),
    this.status = const Value.absent(),
    this.retryCount = const Value.absent(),
    this.lastError = const Value.absent(),
    this.createdAt = const Value.absent(),
    this.updatedAt = const Value.absent(),
  });
  OfflineOutboxCompanion.insert({
    this.id = const Value.absent(),
    required String idempotencyKey,
    required String mutationType,
    required String slotId,
    this.bookingId = const Value.absent(),
    required String payloadJson,
    this.status = const Value.absent(),
    this.retryCount = const Value.absent(),
    this.lastError = const Value.absent(),
    required DateTime createdAt,
    required DateTime updatedAt,
  }) : idempotencyKey = Value(idempotencyKey),
       mutationType = Value(mutationType),
       slotId = Value(slotId),
       payloadJson = Value(payloadJson),
       createdAt = Value(createdAt),
       updatedAt = Value(updatedAt);
  static Insertable<OutboxEntryRow> custom({
    Expression<int>? id,
    Expression<String>? idempotencyKey,
    Expression<String>? mutationType,
    Expression<String>? slotId,
    Expression<String>? bookingId,
    Expression<String>? payloadJson,
    Expression<String>? status,
    Expression<int>? retryCount,
    Expression<String>? lastError,
    Expression<DateTime>? createdAt,
    Expression<DateTime>? updatedAt,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (idempotencyKey != null) 'idempotency_key': idempotencyKey,
      if (mutationType != null) 'mutation_type': mutationType,
      if (slotId != null) 'slot_id': slotId,
      if (bookingId != null) 'booking_id': bookingId,
      if (payloadJson != null) 'payload_json': payloadJson,
      if (status != null) 'status': status,
      if (retryCount != null) 'retry_count': retryCount,
      if (lastError != null) 'last_error': lastError,
      if (createdAt != null) 'created_at': createdAt,
      if (updatedAt != null) 'updated_at': updatedAt,
    });
  }

  OfflineOutboxCompanion copyWith({
    Value<int>? id,
    Value<String>? idempotencyKey,
    Value<String>? mutationType,
    Value<String>? slotId,
    Value<String?>? bookingId,
    Value<String>? payloadJson,
    Value<String>? status,
    Value<int>? retryCount,
    Value<String?>? lastError,
    Value<DateTime>? createdAt,
    Value<DateTime>? updatedAt,
  }) {
    return OfflineOutboxCompanion(
      id: id ?? this.id,
      idempotencyKey: idempotencyKey ?? this.idempotencyKey,
      mutationType: mutationType ?? this.mutationType,
      slotId: slotId ?? this.slotId,
      bookingId: bookingId ?? this.bookingId,
      payloadJson: payloadJson ?? this.payloadJson,
      status: status ?? this.status,
      retryCount: retryCount ?? this.retryCount,
      lastError: lastError ?? this.lastError,
      createdAt: createdAt ?? this.createdAt,
      updatedAt: updatedAt ?? this.updatedAt,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<int>(id.value);
    }
    if (idempotencyKey.present) {
      map['idempotency_key'] = Variable<String>(idempotencyKey.value);
    }
    if (mutationType.present) {
      map['mutation_type'] = Variable<String>(mutationType.value);
    }
    if (slotId.present) {
      map['slot_id'] = Variable<String>(slotId.value);
    }
    if (bookingId.present) {
      map['booking_id'] = Variable<String>(bookingId.value);
    }
    if (payloadJson.present) {
      map['payload_json'] = Variable<String>(payloadJson.value);
    }
    if (status.present) {
      map['status'] = Variable<String>(status.value);
    }
    if (retryCount.present) {
      map['retry_count'] = Variable<int>(retryCount.value);
    }
    if (lastError.present) {
      map['last_error'] = Variable<String>(lastError.value);
    }
    if (createdAt.present) {
      map['created_at'] = Variable<DateTime>(createdAt.value);
    }
    if (updatedAt.present) {
      map['updated_at'] = Variable<DateTime>(updatedAt.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('OfflineOutboxCompanion(')
          ..write('id: $id, ')
          ..write('idempotencyKey: $idempotencyKey, ')
          ..write('mutationType: $mutationType, ')
          ..write('slotId: $slotId, ')
          ..write('bookingId: $bookingId, ')
          ..write('payloadJson: $payloadJson, ')
          ..write('status: $status, ')
          ..write('retryCount: $retryCount, ')
          ..write('lastError: $lastError, ')
          ..write('createdAt: $createdAt, ')
          ..write('updatedAt: $updatedAt')
          ..write(')'))
        .toString();
  }
}

abstract class _$AppDatabase extends GeneratedDatabase {
  _$AppDatabase(QueryExecutor e) : super(e);
  $AppDatabaseManager get managers => $AppDatabaseManager(this);
  late final $CachedSlotsTable cachedSlots = $CachedSlotsTable(this);
  late final $OfflineOutboxTable offlineOutbox = $OfflineOutboxTable(this);
  @override
  Iterable<TableInfo<Table, Object?>> get allTables =>
      allSchemaEntities.whereType<TableInfo<Table, Object?>>();
  @override
  List<DatabaseSchemaEntity> get allSchemaEntities => [
    cachedSlots,
    offlineOutbox,
  ];
}

typedef $$CachedSlotsTableCreateCompanionBuilder =
    CachedSlotsCompanion Function({
      required String slotId,
      required String turfId,
      required String pitchName,
      Value<String> groundId,
      required DateTime startTime,
      required DateTime endTime,
      required String status,
      Value<String?> playerName,
      Value<String?> playerPhone,
      Value<String?> bookingId,
      Value<String?> bookingRef,
      Value<double> advancePaid,
      Value<double> balanceDue,
      Value<double> hourlyRate,
      Value<DateTime?> holdExpiresAt,
      Value<bool> isOptimisticPending,
      required DateTime updatedAt,
      Value<int> rowid,
    });
typedef $$CachedSlotsTableUpdateCompanionBuilder =
    CachedSlotsCompanion Function({
      Value<String> slotId,
      Value<String> turfId,
      Value<String> pitchName,
      Value<String> groundId,
      Value<DateTime> startTime,
      Value<DateTime> endTime,
      Value<String> status,
      Value<String?> playerName,
      Value<String?> playerPhone,
      Value<String?> bookingId,
      Value<String?> bookingRef,
      Value<double> advancePaid,
      Value<double> balanceDue,
      Value<double> hourlyRate,
      Value<DateTime?> holdExpiresAt,
      Value<bool> isOptimisticPending,
      Value<DateTime> updatedAt,
      Value<int> rowid,
    });

class $$CachedSlotsTableFilterComposer
    extends Composer<_$AppDatabase, $CachedSlotsTable> {
  $$CachedSlotsTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get slotId => $composableBuilder(
    column: $table.slotId,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get turfId => $composableBuilder(
    column: $table.turfId,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get pitchName => $composableBuilder(
    column: $table.pitchName,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get groundId => $composableBuilder(
    column: $table.groundId,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<DateTime> get startTime => $composableBuilder(
    column: $table.startTime,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<DateTime> get endTime => $composableBuilder(
    column: $table.endTime,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get status => $composableBuilder(
    column: $table.status,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get playerName => $composableBuilder(
    column: $table.playerName,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get playerPhone => $composableBuilder(
    column: $table.playerPhone,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get bookingId => $composableBuilder(
    column: $table.bookingId,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get bookingRef => $composableBuilder(
    column: $table.bookingRef,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<double> get advancePaid => $composableBuilder(
    column: $table.advancePaid,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<double> get balanceDue => $composableBuilder(
    column: $table.balanceDue,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<double> get hourlyRate => $composableBuilder(
    column: $table.hourlyRate,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<DateTime> get holdExpiresAt => $composableBuilder(
    column: $table.holdExpiresAt,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<bool> get isOptimisticPending => $composableBuilder(
    column: $table.isOptimisticPending,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<DateTime> get updatedAt => $composableBuilder(
    column: $table.updatedAt,
    builder: (column) => ColumnFilters(column),
  );
}

class $$CachedSlotsTableOrderingComposer
    extends Composer<_$AppDatabase, $CachedSlotsTable> {
  $$CachedSlotsTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get slotId => $composableBuilder(
    column: $table.slotId,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get turfId => $composableBuilder(
    column: $table.turfId,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get pitchName => $composableBuilder(
    column: $table.pitchName,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get groundId => $composableBuilder(
    column: $table.groundId,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<DateTime> get startTime => $composableBuilder(
    column: $table.startTime,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<DateTime> get endTime => $composableBuilder(
    column: $table.endTime,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get status => $composableBuilder(
    column: $table.status,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get playerName => $composableBuilder(
    column: $table.playerName,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get playerPhone => $composableBuilder(
    column: $table.playerPhone,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get bookingId => $composableBuilder(
    column: $table.bookingId,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get bookingRef => $composableBuilder(
    column: $table.bookingRef,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<double> get advancePaid => $composableBuilder(
    column: $table.advancePaid,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<double> get balanceDue => $composableBuilder(
    column: $table.balanceDue,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<double> get hourlyRate => $composableBuilder(
    column: $table.hourlyRate,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<DateTime> get holdExpiresAt => $composableBuilder(
    column: $table.holdExpiresAt,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<bool> get isOptimisticPending => $composableBuilder(
    column: $table.isOptimisticPending,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<DateTime> get updatedAt => $composableBuilder(
    column: $table.updatedAt,
    builder: (column) => ColumnOrderings(column),
  );
}

class $$CachedSlotsTableAnnotationComposer
    extends Composer<_$AppDatabase, $CachedSlotsTable> {
  $$CachedSlotsTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get slotId =>
      $composableBuilder(column: $table.slotId, builder: (column) => column);

  GeneratedColumn<String> get turfId =>
      $composableBuilder(column: $table.turfId, builder: (column) => column);

  GeneratedColumn<String> get pitchName =>
      $composableBuilder(column: $table.pitchName, builder: (column) => column);

  GeneratedColumn<String> get groundId =>
      $composableBuilder(column: $table.groundId, builder: (column) => column);

  GeneratedColumn<DateTime> get startTime =>
      $composableBuilder(column: $table.startTime, builder: (column) => column);

  GeneratedColumn<DateTime> get endTime =>
      $composableBuilder(column: $table.endTime, builder: (column) => column);

  GeneratedColumn<String> get status =>
      $composableBuilder(column: $table.status, builder: (column) => column);

  GeneratedColumn<String> get playerName => $composableBuilder(
    column: $table.playerName,
    builder: (column) => column,
  );

  GeneratedColumn<String> get playerPhone => $composableBuilder(
    column: $table.playerPhone,
    builder: (column) => column,
  );

  GeneratedColumn<String> get bookingId =>
      $composableBuilder(column: $table.bookingId, builder: (column) => column);

  GeneratedColumn<String> get bookingRef => $composableBuilder(
    column: $table.bookingRef,
    builder: (column) => column,
  );

  GeneratedColumn<double> get advancePaid => $composableBuilder(
    column: $table.advancePaid,
    builder: (column) => column,
  );

  GeneratedColumn<double> get balanceDue => $composableBuilder(
    column: $table.balanceDue,
    builder: (column) => column,
  );

  GeneratedColumn<double> get hourlyRate => $composableBuilder(
    column: $table.hourlyRate,
    builder: (column) => column,
  );

  GeneratedColumn<DateTime> get holdExpiresAt => $composableBuilder(
    column: $table.holdExpiresAt,
    builder: (column) => column,
  );

  GeneratedColumn<bool> get isOptimisticPending => $composableBuilder(
    column: $table.isOptimisticPending,
    builder: (column) => column,
  );

  GeneratedColumn<DateTime> get updatedAt =>
      $composableBuilder(column: $table.updatedAt, builder: (column) => column);
}

class $$CachedSlotsTableTableManager
    extends
        RootTableManager<
          _$AppDatabase,
          $CachedSlotsTable,
          CachedSlotRow,
          $$CachedSlotsTableFilterComposer,
          $$CachedSlotsTableOrderingComposer,
          $$CachedSlotsTableAnnotationComposer,
          $$CachedSlotsTableCreateCompanionBuilder,
          $$CachedSlotsTableUpdateCompanionBuilder,
          (
            CachedSlotRow,
            BaseReferences<_$AppDatabase, $CachedSlotsTable, CachedSlotRow>,
          ),
          CachedSlotRow,
          PrefetchHooks Function()
        > {
  $$CachedSlotsTableTableManager(_$AppDatabase db, $CachedSlotsTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () =>
              $$CachedSlotsTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () =>
              $$CachedSlotsTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$CachedSlotsTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback:
              ({
                Value<String> slotId = const Value.absent(),
                Value<String> turfId = const Value.absent(),
                Value<String> pitchName = const Value.absent(),
                Value<String> groundId = const Value.absent(),
                Value<DateTime> startTime = const Value.absent(),
                Value<DateTime> endTime = const Value.absent(),
                Value<String> status = const Value.absent(),
                Value<String?> playerName = const Value.absent(),
                Value<String?> playerPhone = const Value.absent(),
                Value<String?> bookingId = const Value.absent(),
                Value<String?> bookingRef = const Value.absent(),
                Value<double> advancePaid = const Value.absent(),
                Value<double> balanceDue = const Value.absent(),
                Value<double> hourlyRate = const Value.absent(),
                Value<DateTime?> holdExpiresAt = const Value.absent(),
                Value<bool> isOptimisticPending = const Value.absent(),
                Value<DateTime> updatedAt = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => CachedSlotsCompanion(
                slotId: slotId,
                turfId: turfId,
                pitchName: pitchName,
                groundId: groundId,
                startTime: startTime,
                endTime: endTime,
                status: status,
                playerName: playerName,
                playerPhone: playerPhone,
                bookingId: bookingId,
                bookingRef: bookingRef,
                advancePaid: advancePaid,
                balanceDue: balanceDue,
                hourlyRate: hourlyRate,
                holdExpiresAt: holdExpiresAt,
                isOptimisticPending: isOptimisticPending,
                updatedAt: updatedAt,
                rowid: rowid,
              ),
          createCompanionCallback:
              ({
                required String slotId,
                required String turfId,
                required String pitchName,
                Value<String> groundId = const Value.absent(),
                required DateTime startTime,
                required DateTime endTime,
                required String status,
                Value<String?> playerName = const Value.absent(),
                Value<String?> playerPhone = const Value.absent(),
                Value<String?> bookingId = const Value.absent(),
                Value<String?> bookingRef = const Value.absent(),
                Value<double> advancePaid = const Value.absent(),
                Value<double> balanceDue = const Value.absent(),
                Value<double> hourlyRate = const Value.absent(),
                Value<DateTime?> holdExpiresAt = const Value.absent(),
                Value<bool> isOptimisticPending = const Value.absent(),
                required DateTime updatedAt,
                Value<int> rowid = const Value.absent(),
              }) => CachedSlotsCompanion.insert(
                slotId: slotId,
                turfId: turfId,
                pitchName: pitchName,
                groundId: groundId,
                startTime: startTime,
                endTime: endTime,
                status: status,
                playerName: playerName,
                playerPhone: playerPhone,
                bookingId: bookingId,
                bookingRef: bookingRef,
                advancePaid: advancePaid,
                balanceDue: balanceDue,
                hourlyRate: hourlyRate,
                holdExpiresAt: holdExpiresAt,
                isOptimisticPending: isOptimisticPending,
                updatedAt: updatedAt,
                rowid: rowid,
              ),
          withReferenceMapper: (p0) => p0
              .map((e) => (e.readTable(table), BaseReferences(db, table, e)))
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$CachedSlotsTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDatabase,
      $CachedSlotsTable,
      CachedSlotRow,
      $$CachedSlotsTableFilterComposer,
      $$CachedSlotsTableOrderingComposer,
      $$CachedSlotsTableAnnotationComposer,
      $$CachedSlotsTableCreateCompanionBuilder,
      $$CachedSlotsTableUpdateCompanionBuilder,
      (
        CachedSlotRow,
        BaseReferences<_$AppDatabase, $CachedSlotsTable, CachedSlotRow>,
      ),
      CachedSlotRow,
      PrefetchHooks Function()
    >;
typedef $$OfflineOutboxTableCreateCompanionBuilder =
    OfflineOutboxCompanion Function({
      Value<int> id,
      required String idempotencyKey,
      required String mutationType,
      required String slotId,
      Value<String?> bookingId,
      required String payloadJson,
      Value<String> status,
      Value<int> retryCount,
      Value<String?> lastError,
      required DateTime createdAt,
      required DateTime updatedAt,
    });
typedef $$OfflineOutboxTableUpdateCompanionBuilder =
    OfflineOutboxCompanion Function({
      Value<int> id,
      Value<String> idempotencyKey,
      Value<String> mutationType,
      Value<String> slotId,
      Value<String?> bookingId,
      Value<String> payloadJson,
      Value<String> status,
      Value<int> retryCount,
      Value<String?> lastError,
      Value<DateTime> createdAt,
      Value<DateTime> updatedAt,
    });

class $$OfflineOutboxTableFilterComposer
    extends Composer<_$AppDatabase, $OfflineOutboxTable> {
  $$OfflineOutboxTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<int> get id => $composableBuilder(
    column: $table.id,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get idempotencyKey => $composableBuilder(
    column: $table.idempotencyKey,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get mutationType => $composableBuilder(
    column: $table.mutationType,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get slotId => $composableBuilder(
    column: $table.slotId,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get bookingId => $composableBuilder(
    column: $table.bookingId,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get payloadJson => $composableBuilder(
    column: $table.payloadJson,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get status => $composableBuilder(
    column: $table.status,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<int> get retryCount => $composableBuilder(
    column: $table.retryCount,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get lastError => $composableBuilder(
    column: $table.lastError,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<DateTime> get createdAt => $composableBuilder(
    column: $table.createdAt,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<DateTime> get updatedAt => $composableBuilder(
    column: $table.updatedAt,
    builder: (column) => ColumnFilters(column),
  );
}

class $$OfflineOutboxTableOrderingComposer
    extends Composer<_$AppDatabase, $OfflineOutboxTable> {
  $$OfflineOutboxTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<int> get id => $composableBuilder(
    column: $table.id,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get idempotencyKey => $composableBuilder(
    column: $table.idempotencyKey,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get mutationType => $composableBuilder(
    column: $table.mutationType,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get slotId => $composableBuilder(
    column: $table.slotId,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get bookingId => $composableBuilder(
    column: $table.bookingId,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get payloadJson => $composableBuilder(
    column: $table.payloadJson,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get status => $composableBuilder(
    column: $table.status,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<int> get retryCount => $composableBuilder(
    column: $table.retryCount,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get lastError => $composableBuilder(
    column: $table.lastError,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<DateTime> get createdAt => $composableBuilder(
    column: $table.createdAt,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<DateTime> get updatedAt => $composableBuilder(
    column: $table.updatedAt,
    builder: (column) => ColumnOrderings(column),
  );
}

class $$OfflineOutboxTableAnnotationComposer
    extends Composer<_$AppDatabase, $OfflineOutboxTable> {
  $$OfflineOutboxTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<int> get id =>
      $composableBuilder(column: $table.id, builder: (column) => column);

  GeneratedColumn<String> get idempotencyKey => $composableBuilder(
    column: $table.idempotencyKey,
    builder: (column) => column,
  );

  GeneratedColumn<String> get mutationType => $composableBuilder(
    column: $table.mutationType,
    builder: (column) => column,
  );

  GeneratedColumn<String> get slotId =>
      $composableBuilder(column: $table.slotId, builder: (column) => column);

  GeneratedColumn<String> get bookingId =>
      $composableBuilder(column: $table.bookingId, builder: (column) => column);

  GeneratedColumn<String> get payloadJson => $composableBuilder(
    column: $table.payloadJson,
    builder: (column) => column,
  );

  GeneratedColumn<String> get status =>
      $composableBuilder(column: $table.status, builder: (column) => column);

  GeneratedColumn<int> get retryCount => $composableBuilder(
    column: $table.retryCount,
    builder: (column) => column,
  );

  GeneratedColumn<String> get lastError =>
      $composableBuilder(column: $table.lastError, builder: (column) => column);

  GeneratedColumn<DateTime> get createdAt =>
      $composableBuilder(column: $table.createdAt, builder: (column) => column);

  GeneratedColumn<DateTime> get updatedAt =>
      $composableBuilder(column: $table.updatedAt, builder: (column) => column);
}

class $$OfflineOutboxTableTableManager
    extends
        RootTableManager<
          _$AppDatabase,
          $OfflineOutboxTable,
          OutboxEntryRow,
          $$OfflineOutboxTableFilterComposer,
          $$OfflineOutboxTableOrderingComposer,
          $$OfflineOutboxTableAnnotationComposer,
          $$OfflineOutboxTableCreateCompanionBuilder,
          $$OfflineOutboxTableUpdateCompanionBuilder,
          (
            OutboxEntryRow,
            BaseReferences<_$AppDatabase, $OfflineOutboxTable, OutboxEntryRow>,
          ),
          OutboxEntryRow,
          PrefetchHooks Function()
        > {
  $$OfflineOutboxTableTableManager(_$AppDatabase db, $OfflineOutboxTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () =>
              $$OfflineOutboxTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () =>
              $$OfflineOutboxTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$OfflineOutboxTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback:
              ({
                Value<int> id = const Value.absent(),
                Value<String> idempotencyKey = const Value.absent(),
                Value<String> mutationType = const Value.absent(),
                Value<String> slotId = const Value.absent(),
                Value<String?> bookingId = const Value.absent(),
                Value<String> payloadJson = const Value.absent(),
                Value<String> status = const Value.absent(),
                Value<int> retryCount = const Value.absent(),
                Value<String?> lastError = const Value.absent(),
                Value<DateTime> createdAt = const Value.absent(),
                Value<DateTime> updatedAt = const Value.absent(),
              }) => OfflineOutboxCompanion(
                id: id,
                idempotencyKey: idempotencyKey,
                mutationType: mutationType,
                slotId: slotId,
                bookingId: bookingId,
                payloadJson: payloadJson,
                status: status,
                retryCount: retryCount,
                lastError: lastError,
                createdAt: createdAt,
                updatedAt: updatedAt,
              ),
          createCompanionCallback:
              ({
                Value<int> id = const Value.absent(),
                required String idempotencyKey,
                required String mutationType,
                required String slotId,
                Value<String?> bookingId = const Value.absent(),
                required String payloadJson,
                Value<String> status = const Value.absent(),
                Value<int> retryCount = const Value.absent(),
                Value<String?> lastError = const Value.absent(),
                required DateTime createdAt,
                required DateTime updatedAt,
              }) => OfflineOutboxCompanion.insert(
                id: id,
                idempotencyKey: idempotencyKey,
                mutationType: mutationType,
                slotId: slotId,
                bookingId: bookingId,
                payloadJson: payloadJson,
                status: status,
                retryCount: retryCount,
                lastError: lastError,
                createdAt: createdAt,
                updatedAt: updatedAt,
              ),
          withReferenceMapper: (p0) => p0
              .map((e) => (e.readTable(table), BaseReferences(db, table, e)))
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$OfflineOutboxTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDatabase,
      $OfflineOutboxTable,
      OutboxEntryRow,
      $$OfflineOutboxTableFilterComposer,
      $$OfflineOutboxTableOrderingComposer,
      $$OfflineOutboxTableAnnotationComposer,
      $$OfflineOutboxTableCreateCompanionBuilder,
      $$OfflineOutboxTableUpdateCompanionBuilder,
      (
        OutboxEntryRow,
        BaseReferences<_$AppDatabase, $OfflineOutboxTable, OutboxEntryRow>,
      ),
      OutboxEntryRow,
      PrefetchHooks Function()
    >;

class $AppDatabaseManager {
  final _$AppDatabase _db;
  $AppDatabaseManager(this._db);
  $$CachedSlotsTableTableManager get cachedSlots =>
      $$CachedSlotsTableTableManager(_db, _db.cachedSlots);
  $$OfflineOutboxTableTableManager get offlineOutbox =>
      $$OfflineOutboxTableTableManager(_db, _db.offlineOutbox);
}
