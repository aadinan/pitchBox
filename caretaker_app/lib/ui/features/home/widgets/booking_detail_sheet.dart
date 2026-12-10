import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../../core/theme/app_theme.dart';
import '../../../../domain/models/outbox_mutation.dart';
import '../../../../domain/models/pitch_slot.dart';
import '../../../../domain/models/slot_status.dart';

/// Bottom sheet displaying booking metadata, one-tap Call Player, Check-In,
/// Balance Settlement (Cash / Soundbox UPI), and Mark No-Show.
class BookingDetailSheet extends StatefulWidget {
  const BookingDetailSheet({
    super.key,
    required this.slot,
    required this.onCheckIn,
    required this.onSettleBalance,
    required this.onMarkNoShow,
  });

  final PitchSlot slot;
  final Future<void> Function() onCheckIn;
  final Future<void> Function(String paymentMode, double amount) onSettleBalance;
  final Future<void> Function() onMarkNoShow;

  @override
  State<BookingDetailSheet> createState() => _BookingDetailSheetState();
}

class _BookingDetailSheetState extends State<BookingDetailSheet> {
  bool _busy = false;
  String? _errorText;

  Future<void> _callPlayer() async {
    final phone = (widget.slot.playerPhone ?? '').replaceAll(RegExp(r'\s+'), '');
    if (phone.isEmpty) return;
    final uri = Uri(scheme: 'tel', path: phone);
    await launchUrl(uri);
  }

  Future<void> _runAction(Future<void> Function() action) async {
    setState(() {
      _busy = true;
      _errorText = null;
    });
    try {
      await action();
      if (mounted) Navigator.of(context).pop();
    } catch (e) {
      if (mounted) {
        setState(() {
          _busy = false;
          _errorText = e.toString().replaceFirst('Exception: ', '');
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final slot = widget.slot;
    final style = SlotStatusMapper.styleFor(slot.status);
    final timeRange =
        '${DateFormat('EEE, d MMM • h:mm a').format(slot.startTime)} – ${DateFormat('h:mm a').format(slot.endTime)}';
    final displayBookingId = slot.bookingRef?.isNotEmpty == true
        ? slot.bookingRef!
        : (slot.bookingId ?? slot.slotId);
    final hasPhone = (slot.playerPhone ?? '').trim().isNotEmpty;

    return SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 22),
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Center(
                child: Container(
                  width: 40,
                  height: 4,
                  decoration: BoxDecoration(
                    color: const Color(0xFFCBD5E1),
                    borderRadius: BorderRadius.circular(99),
                  ),
                ),
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          slot.playerName?.isNotEmpty == true
                              ? slot.playerName!
                              : 'Booked Squad',
                          style: const TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.w800,
                            color: AppTheme.inkPrimary,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          '${slot.pitchName} • $timeRange',
                          style: const TextStyle(
                            fontSize: 13,
                            color: AppTheme.inkSecondary,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 5,
                    ),
                    decoration: BoxDecoration(
                      color: style.badgeBackground,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      style.label,
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w800,
                        color: style.textColor,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: AppTheme.slateBg,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: AppTheme.borderSubtle),
                ),
                child: Column(
                  children: [
                    _InfoRow(label: 'Booking ID', value: displayBookingId),
                    const Divider(height: 18),
                    _InfoRow(
                      label: 'Advance Paid',
                      value: '₹${slot.advancePaid.toStringAsFixed(0)}',
                      valueColor: AppTheme.emeraldDark,
                    ),
                    const SizedBox(height: 8),
                    _InfoRow(
                      label: 'Balance Due',
                      value: '₹${slot.balanceDue.toStringAsFixed(0)}',
                      valueColor: slot.balanceDue > 0
                          ? AppTheme.dangerRed
                          : AppTheme.emeraldDark,
                      boldValue: true,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              if (hasPhone)
                OutlinedButton.icon(
                  onPressed: _busy ? null : _callPlayer,
                  icon: const Icon(Icons.call_rounded, size: 19),
                  label: Text('Call Player (${slot.playerPhone})'),
                ),
              if (slot.status == SlotStatus.booked) ...[
                const SizedBox(height: 10),
                FilledButton.icon(
                  style: FilledButton.styleFrom(
                    backgroundColor: const Color(0xFF2563EB),
                  ),
                  onPressed: _busy ? null : () => _runAction(widget.onCheckIn),
                  icon: const Icon(Icons.sports_soccer_rounded, size: 19),
                  label: const Text('Check-In Squad (Start Match)'),
                ),
              ],
              if (slot.balanceDue > 0 && slot.status != SlotStatus.completed) ...[
                const SizedBox(height: 14),
                const Text(
                  'Mark Balance Collected',
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: AppTheme.inkPrimary,
                  ),
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(
                      child: FilledButton.icon(
                        onPressed: _busy
                            ? null
                            : () => _runAction(
                                  () => widget.onSettleBalance(
                                    PaymentMode.cash,
                                    slot.balanceDue,
                                  ),
                                ),
                        icon: const Icon(Icons.payments_outlined, size: 18),
                        label: const Text('Cash'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: FilledButton.icon(
                        style: FilledButton.styleFrom(
                          backgroundColor: const Color(0xFF0F766E),
                        ),
                        onPressed: _busy
                            ? null
                            : () => _runAction(
                                  () => widget.onSettleBalance(
                                    PaymentMode.soundboxUpi,
                                    slot.balanceDue,
                                  ),
                                ),
                        icon: const Icon(Icons.qr_code_2_rounded, size: 18),
                        label: const Text('Soundbox UPI'),
                      ),
                    ),
                  ],
                ),
              ],
              if (slot.status == SlotStatus.booked ||
                  slot.status == SlotStatus.held) ...[
                const SizedBox(height: 12),
                TextButton.icon(
                  style: TextButton.styleFrom(
                    foregroundColor: AppTheme.dangerRed,
                    minimumSize: const Size.fromHeight(46),
                  ),
                  onPressed:
                      _busy ? null : () => _runAction(widget.onMarkNoShow),
                  icon: const Icon(Icons.person_off_outlined, size: 19),
                  label: const Text(
                    'Mark No-Show & Release Slot',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
              ],
              if (_errorText != null) ...[
                const SizedBox(height: 10),
                Text(
                  _errorText!,
                  style: const TextStyle(
                    color: AppTheme.dangerRed,
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _InfoRow extends StatelessWidget {
  const _InfoRow({
    required this.label,
    required this.value,
    this.valueColor,
    this.boldValue = false,
  });

  final String label;
  final String value;
  final Color? valueColor;
  final bool boldValue;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(
          label,
          style: const TextStyle(
            fontSize: 13,
            color: AppTheme.inkSecondary,
            fontWeight: FontWeight.w600,
          ),
        ),
        Text(
          value,
          style: TextStyle(
            fontSize: boldValue ? 16 : 14,
            fontWeight: boldValue ? FontWeight.w800 : FontWeight.w700,
            color: valueColor ?? AppTheme.inkPrimary,
          ),
        ),
      ],
    );
  }
}
