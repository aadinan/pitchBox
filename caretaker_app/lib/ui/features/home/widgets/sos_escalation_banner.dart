import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../../domain/models/pitch_slot.dart';

/// Sticky red escalation banner when a booked slot is >= kickoff + 5m without check-in.
class SosEscalationBanner extends StatelessWidget {
  const SosEscalationBanner({
    super.key,
    required this.overdueSlots,
    required this.now,
    required this.onCheckIn,
    required this.onMarkNoShow,
  });

  final List<PitchSlot> overdueSlots;
  final DateTime now;
  final void Function(PitchSlot slot) onCheckIn;
  final void Function(PitchSlot slot) onMarkNoShow;

  @override
  Widget build(BuildContext context) {
    if (overdueSlots.isEmpty) return const SizedBox.shrink();

    final primary = overdueSlots.first;
    final lateMins = now.difference(primary.startTime).inMinutes.clamp(5, 999);
    final timeStr = DateFormat('h:mm a').format(primary.startTime);
    final extraCount = overdueSlots.length - 1;

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
      decoration: const BoxDecoration(
        color: Color(0xFFDC2626),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(
                Icons.warning_amber_rounded,
                color: Colors.white,
                size: 20,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'SOS OVERDUE (+${lateMins}m): ${primary.playerName ?? 'Booked Squad'} • ${primary.pitchName} ($timeStr)${extraCount > 0 ? ' +$extraCount more' : ''}',
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    height: 1.3,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: FilledButton.icon(
                  style: FilledButton.styleFrom(
                    backgroundColor: Colors.white,
                    foregroundColor: const Color(0xFF065F46),
                    minimumSize: const Size(0, 42),
                    padding: const EdgeInsets.symmetric(horizontal: 10),
                  ),
                  onPressed: () => onCheckIn(primary),
                  icon: const Icon(Icons.check_circle_rounded, size: 18),
                  label: const Text(
                    'Check-In',
                    style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: Colors.white,
                    side: const BorderSide(color: Colors.white70, width: 1.4),
                    minimumSize: const Size(0, 42),
                    padding: const EdgeInsets.symmetric(horizontal: 10),
                  ),
                  onPressed: () => onMarkNoShow(primary),
                  icon: const Icon(Icons.person_off_rounded, size: 18),
                  label: const Text(
                    'Mark No-Show',
                    style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
