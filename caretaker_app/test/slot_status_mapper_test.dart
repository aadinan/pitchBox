import 'package:boxmypitch_caretaker/domain/models/app_version_info.dart';
import 'package:boxmypitch_caretaker/domain/models/pitch_slot.dart';
import 'package:boxmypitch_caretaker/domain/models/slot_status.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('SlotStatusMapper color & status mapping', () {
    test('maps Booked statuses to Green palette', () {
      for (final raw in ['BOOKED', 'CONFIRMED', 'GREEN', 'booked']) {
        final status = SlotStatusMapper.parse(raw);
        expect(status, SlotStatus.booked);
        final style = SlotStatusMapper.styleFor(status);
        expect(style.label, 'Booked');
        expect(style.borderColor, const Color(0xFF10B981));
        expect(style.backgroundColor, const Color(0xFFECFDF5));
      }
    });

    test('maps In-Play statuses to Blue palette', () {
      for (final raw in ['IN_PLAY', 'CHECKED_IN', 'BLUE']) {
        final status = SlotStatusMapper.parse(raw);
        expect(status, SlotStatus.inPlay);
        final style = SlotStatusMapper.styleFor(status);
        expect(style.label, 'In-Play');
        expect(style.borderColor, const Color(0xFF3B82F6));
        expect(style.backgroundColor, const Color(0xFFEFF6FF));
      }
    });

    test('maps Held statuses to Yellow palette', () {
      for (final raw in ['HELD', 'HOLD', 'PENDING', 'YELLOW']) {
        final status = SlotStatusMapper.parse(raw);
        expect(status, SlotStatus.held);
        final style = SlotStatusMapper.styleFor(status);
        expect(style.label, 'Held');
        expect(style.borderColor, const Color(0xFFEAB308));
        expect(style.backgroundColor, const Color(0xFFFEFCE8));
      }
    });

    test('maps Open/Available statuses to White palette', () {
      for (final raw in ['AVAILABLE', 'OPEN', 'WHITE', '', null]) {
        final status = SlotStatusMapper.parse(raw);
        expect(status, SlotStatus.open);
        final style = SlotStatusMapper.styleFor(status);
        expect(style.label, 'Open');
        expect(style.backgroundColor, const Color(0xFFFFFFFF));
      }
    });

    test('maps No-Show and Cancelled statuses to Red palette', () {
      final noShowStyle = SlotStatusMapper.styleForRaw('NO_SHOW_RELEASED');
      expect(noShowStyle.label, 'No-Show');
      expect(noShowStyle.borderColor, const Color(0xFFEF4444));
      expect(noShowStyle.backgroundColor, const Color(0xFFFEF2F2));

      final cancelledStyle = SlotStatusMapper.styleForRaw('CANCELLED_CREDITED');
      expect(cancelledStyle.label, 'Cancelled');
      expect(cancelledStyle.borderColor, const Color(0xFFEF4444));
      expect(cancelledStyle.backgroundColor, const Color(0xFFFEF2F2));
    });
  });

  group('PitchSlot SOS escalation and 10m hold countdown', () {
    test('flags SOS overdue at kickoff + 5m when still Booked', () {
      final start = DateTime(2026, 12, 9, 19, 0);
      final slot = PitchSlot(
        slotId: 'slot-1',
        turfId: 'turf-1',
        pitchName: '5s Pitch A',
        groundId: 'MCGA',
        startTime: start,
        endTime: start.add(const Duration(hours: 1)),
        status: SlotStatus.booked,
        updatedAt: start,
      );

      expect(slot.isSosOverdue(start.add(const Duration(minutes: 4))), isFalse);
      expect(slot.isSosOverdue(start.add(const Duration(minutes: 5))), isTrue);
      expect(slot.isSosOverdue(start.add(const Duration(minutes: 12))), isTrue);

      final inPlaySlot = slot.copyWith(status: SlotStatus.inPlay);
      expect(
        inPlaySlot.isSosOverdue(start.add(const Duration(minutes: 12))),
        isFalse,
      );
    });

    test('calculates remaining 10m hold countdown cleanly', () {
      final heldAt = DateTime(2026, 12, 9, 18, 0);
      final slot = PitchSlot(
        slotId: 'slot-held',
        turfId: 'turf-1',
        pitchName: '5s Pitch A',
        groundId: 'MCGA',
        startTime: heldAt.add(const Duration(hours: 1)),
        endTime: heldAt.add(const Duration(hours: 2)),
        status: SlotStatus.held,
        holdExpiresAt: heldAt.add(const Duration(minutes: 10)),
        updatedAt: heldAt,
      );

      expect(
        slot.remainingHold(heldAt.add(const Duration(minutes: 3))),
        const Duration(minutes: 7),
      );
      expect(
        slot.remainingHold(heldAt.add(const Duration(minutes: 12))),
        Duration.zero,
      );
    });
  });

  group('AppVersionInfo semantic version comparison', () {
    test('detects newer semver releases accurately', () {
      expect(AppVersionInfo.isNewerVersion('1.0.0', '1.0.1'), isTrue);
      expect(AppVersionInfo.isNewerVersion('1.0.0', '1.2.0'), isTrue);
      expect(AppVersionInfo.isNewerVersion('1.2.0', '1.2.0'), isFalse);
      expect(AppVersionInfo.isNewerVersion('1.2.1', '1.2.0'), isFalse);
    });
  });
}
