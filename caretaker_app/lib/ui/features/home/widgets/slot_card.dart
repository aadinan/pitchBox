import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../../core/theme/app_theme.dart';
import '../../../../domain/models/pitch_slot.dart';
import '../../../../domain/models/slot_status.dart';

/// Color-coded thumb-friendly slot card for the live pitch grid.
class SlotCard extends StatelessWidget {
  const SlotCard({
    super.key,
    required this.slot,
    required this.now,
    required this.onTap,
  });

  final PitchSlot slot;
  final DateTime now;
  final VoidCallback onTap;

  String _formatCountdown(Duration d) {
    final mins = d.inMinutes.remainder(60).toString().padLeft(2, '0');
    final secs = d.inSeconds.remainder(60).toString().padLeft(2, '0');
    return '$mins:$secs';
  }

  @override
  Widget build(BuildContext context) {
    final isSos = slot.isSosOverdue(now);
    final style = isSos
        ? SlotStatusMapper.styleFor(SlotStatus.noShow)
        : SlotStatusMapper.styleFor(slot.status);

    final startStr = DateFormat('h:mm a').format(slot.startTime);
    final endStr = DateFormat('h:mm a').format(slot.endTime);
    final holdRemaining = slot.remainingHold(now);

    return Material(
      color: style.backgroundColor,
      borderRadius: BorderRadius.circular(14),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(14),
        child: Container(
          padding: const EdgeInsets.all(13),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(14),
            border: Border.all(
              color: style.borderColor,
              width: isSos ? 2.0 : 1.4,
            ),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      '$startStr – $endStr',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w800,
                        color: style.textColor,
                        fontFeatures: AppTheme.tabularFigures,
                      ),
                    ),
                  ),
                  if (slot.isOptimisticPending)
                    Padding(
                      padding: const EdgeInsets.only(left: 4),
                      child: Tooltip(
                        message: 'Pending sync',
                        child: Icon(
                          Icons.cloud_upload_outlined,
                          size: 16,
                          color: style.accentColor,
                        ),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 6),
              Text(
                slot.pitchName,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: style.textColor.withValues(alpha: 0.78),
                ),
              ),
              const SizedBox(height: 8),
              if (slot.playerName != null && slot.playerName!.trim().isNotEmpty)
                Text(
                  slot.playerName!.trim(),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                    color: style.textColor,
                  ),
                )
              else
                Text(
                  slot.isOpen ? 'Tap for Walk-In' : 'Unassigned',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w500,
                    color: style.textColor.withValues(alpha: 0.65),
                  ),
                ),
              const SizedBox(height: 10),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 8,
                      vertical: 4,
                    ),
                    decoration: BoxDecoration(
                      color: style.badgeBackground,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      isSos
                          ? 'OVERDUE'
                          : (holdRemaining != null
                              ? 'Held ${_formatCountdown(holdRemaining)}'
                              : style.label),
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w800,
                        color: style.textColor,
                        fontFeatures: AppTheme.tabularFigures,
                      ),
                    ),
                  ),
                  if (slot.balanceDue > 0 && slot.isActionableBooking)
                    Text(
                      'Due ₹${slot.balanceDue.toStringAsFixed(0)}',
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w800,
                        color: style.accentColor,
                        fontFeatures: AppTheme.tabularFigures,
                      ),
                    )
                  else if (slot.hourlyRate > 0)
                    Text(
                      '₹${slot.hourlyRate.toStringAsFixed(0)}',
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w700,
                        color: style.textColor.withValues(alpha: 0.78),
                        fontFeatures: AppTheme.tabularFigures,
                      ),
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
