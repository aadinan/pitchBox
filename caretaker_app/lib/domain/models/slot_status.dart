import 'package:flutter/material.dart';

/// Normalized operational status for a pitch slot.
enum SlotStatus {
  open,
  held,
  booked,
  inPlay,
  completed,
  noShow,
  cancelled,
}

/// Visual color palette mapping for each slot state in the live grid.
class SlotStatusStyle {
  const SlotStatusStyle({
    required this.label,
    required this.backgroundColor,
    required this.borderColor,
    required this.accentColor,
    required this.textColor,
    required this.badgeBackground,
  });

  final String label;
  final Color backgroundColor;
  final Color borderColor;
  final Color accentColor;
  final Color textColor;
  final Color badgeBackground;
}

/// Maps backend / local slot status strings to [SlotStatus] and outdoor-readable colors.
///
/// Color contract:
/// - Green: Booked (and Completed)
/// - Blue: In-Play
/// - Yellow: Held (10m countdown)
/// - White: Open / Available
/// - Red: No-Show / Cancelled / Late Overdue
class SlotStatusMapper {
  const SlotStatusMapper._();

  static SlotStatus parse(String? rawStatus) {
    final normalized = (rawStatus ?? '').trim().toUpperCase().replaceAll('-', '_');
    switch (normalized) {
      case 'BOOKED':
      case 'CONFIRMED':
      case 'GREEN':
        return SlotStatus.booked;
      case 'IN_PLAY':
      case 'CHECKED_IN':
      case 'BLUE':
        return SlotStatus.inPlay;
      case 'COMPLETED':
      case 'SETTLED':
        return SlotStatus.completed;
      case 'HELD':
      case 'HOLD':
      case 'PENDING':
      case 'YELLOW':
        return SlotStatus.held;
      case 'NO_SHOW':
      case 'NO_SHOW_RELEASED':
      case 'LATE_OVERDUE':
        return SlotStatus.noShow;
      case 'CANCELLED':
      case 'CANCELLED_CREDITED':
      case 'CANCELLED_PARTIAL':
      case 'FORFEITED':
      case 'RED':
        return SlotStatus.cancelled;
      case 'AVAILABLE':
      case 'OPEN':
      case 'WHITE':
      default:
        return SlotStatus.open;
    }
  }

  static String toWireValue(SlotStatus status) {
    switch (status) {
      case SlotStatus.open:
        return 'AVAILABLE';
      case SlotStatus.held:
        return 'HELD';
      case SlotStatus.booked:
        return 'BOOKED';
      case SlotStatus.inPlay:
        return 'IN_PLAY';
      case SlotStatus.completed:
        return 'COMPLETED';
      case SlotStatus.noShow:
        return 'NO_SHOW';
      case SlotStatus.cancelled:
        return 'CANCELLED';
    }
  }

  static SlotStatusStyle styleFor(SlotStatus status) {
    switch (status) {
      case SlotStatus.booked:
        return const SlotStatusStyle(
          label: 'Booked',
          backgroundColor: Color(0xFFECFDF5),
          borderColor: Color(0xFF10B981),
          accentColor: Color(0xFF059669),
          textColor: Color(0xFF065F46),
          badgeBackground: Color(0xFFD1FAE5),
        );
      case SlotStatus.completed:
        return const SlotStatusStyle(
          label: 'Settled',
          backgroundColor: Color(0xFFF0FDF4),
          borderColor: Color(0xFF22C55E),
          accentColor: Color(0xFF15803D),
          textColor: Color(0xFF166534),
          badgeBackground: Color(0xFFDCFCE7),
        );
      case SlotStatus.inPlay:
        return const SlotStatusStyle(
          label: 'In-Play',
          backgroundColor: Color(0xFFEFF6FF),
          borderColor: Color(0xFF3B82F6),
          accentColor: Color(0xFF2563EB),
          textColor: Color(0xFF1E40AF),
          badgeBackground: Color(0xFFDBEAFE),
        );
      case SlotStatus.held:
        return const SlotStatusStyle(
          label: 'Held',
          backgroundColor: Color(0xFFFEFCE8),
          borderColor: Color(0xFFEAB308),
          accentColor: Color(0xFFCA8A04),
          textColor: Color(0xFF854D0E),
          badgeBackground: Color(0xFFFEF9C3),
        );
      case SlotStatus.noShow:
        return const SlotStatusStyle(
          label: 'No-Show',
          backgroundColor: Color(0xFFFEF2F2),
          borderColor: Color(0xFFEF4444),
          accentColor: Color(0xFFDC2626),
          textColor: Color(0xFF991B1B),
          badgeBackground: Color(0xFFFEE2E2),
        );
      case SlotStatus.cancelled:
        return const SlotStatusStyle(
          label: 'Cancelled',
          backgroundColor: Color(0xFFFEF2F2),
          borderColor: Color(0xFFEF4444),
          accentColor: Color(0xFFDC2626),
          textColor: Color(0xFF991B1B),
          badgeBackground: Color(0xFFFEE2E2),
        );
      case SlotStatus.open:
        return const SlotStatusStyle(
          label: 'Open',
          backgroundColor: Color(0xFFFFFFFF),
          borderColor: Color(0xFFCBD5E1),
          accentColor: Color(0xFF64748B),
          textColor: Color(0xFF0F172A),
          badgeBackground: Color(0xFFF1F5F9),
        );
    }
  }

  static SlotStatusStyle styleForRaw(String? rawStatus) {
    return styleFor(parse(rawStatus));
  }
}
