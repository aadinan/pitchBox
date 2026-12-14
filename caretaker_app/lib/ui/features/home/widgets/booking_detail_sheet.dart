import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../../core/theme/app_theme.dart';
import '../../../../domain/models/outbox_mutation.dart';
import '../../../../domain/models/pitch_slot.dart';
import '../../../../domain/models/slot_status.dart';

/// Bottom sheet displaying booking metadata, one-tap Call Player, Check-In,
/// Balance Settlement (Cash / Soundbox UPI / Split), Reschedule (Change Date/Time),
/// and separate Release Slot (Cancel) & Mark No-Show actions.
class BookingDetailSheet extends StatefulWidget {
  const BookingDetailSheet({
    super.key,
    required this.slot,
    required this.onCheckIn,
    required this.onSettleBalance,
    required this.onReleaseSlot,
    required this.onMarkNoShow,
    required this.onReschedule,
    required this.onFetchAvailableSlots,
    this.availablePitches = const <MapEntry<String, String>>[],
  });

  final PitchSlot slot;
  final Future<void> Function() onCheckIn;
  final Future<void> Function(
    String paymentMode,
    double amount, {
    double? cashAmount,
    double? upiAmount,
  }) onSettleBalance;
  final Future<void> Function() onReleaseSlot;
  final Future<void> Function() onMarkNoShow;
  final Future<void> Function({
    required DateTime newStartTime,
    required DateTime newEndTime,
    String? newGroundId,
  }) onReschedule;
  final Future<List<PitchSlot>> Function(DateTime date) onFetchAvailableSlots;
  final List<MapEntry<String, String>> availablePitches;

  @override
  State<BookingDetailSheet> createState() => _BookingDetailSheetState();
}

class _BookingDetailSheetState extends State<BookingDetailSheet> {
  bool _busy = false;
  String? _errorText;
  bool _showSplitPanel = false;
  late final TextEditingController _splitCashController;
  late final TextEditingController _splitUpiController;

  @override
  void initState() {
    super.initState();
    final half = (widget.slot.balanceDue / 2).floor();
    final rem = (widget.slot.balanceDue - half).round();
    _splitCashController = TextEditingController(text: half.toString());
    _splitUpiController = TextEditingController(text: rem.toString());
  }

  @override
  void dispose() {
    _splitCashController.dispose();
    _splitUpiController.dispose();
    super.dispose();
  }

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

  Future<void> _confirmAndRun({
    required String title,
    required String message,
    required String confirmLabel,
    required Color confirmColor,
    required Future<void> Function() action,
  }) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(title),
        content: Text(message),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: confirmColor,
              minimumSize: const Size(110, 42),
            ),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: Text(confirmLabel),
          ),
        ],
      ),
    );
    if (confirmed == true) {
      await _runAction(action);
    }
  }

  Future<void> _openRescheduleDialog() async {
    final now = DateTime.now();
    var pickedDate = DateTime(
      widget.slot.startTime.year,
      widget.slot.startTime.month,
      widget.slot.startTime.day,
    );
    var selectedGroundId = widget.slot.groundId;
    PitchSlot? selectedTargetSlot;
    var loadingSlots = true;
    String? dialogError;
    var daySlots = <PitchSlot>[];

    final pitchOptions = <String, String>{
      widget.slot.groundId: widget.slot.pitchName,
      for (final entry in widget.availablePitches) entry.key: entry.value,
    };

    Future<void> loadSlots(StateSetter setDialogState) async {
      setDialogState(() {
        loadingSlots = true;
        dialogError = null;
        selectedTargetSlot = null;
      });
      try {
        final fetched = await widget.onFetchAvailableSlots(pickedDate);
        for (final s in fetched) {
          pitchOptions.putIfAbsent(s.groundId, () => s.pitchName);
        }
        setDialogState(() {
          daySlots = fetched;
          loadingSlots = false;
        });
      } catch (e) {
        setDialogState(() {
          loadingSlots = false;
          dialogError = e.toString().replaceFirst('Exception: ', '');
        });
      }
    }

    var initialized = false;

    final result = await showDialog<PitchSlot>(
      context: context,
      builder: (ctx) {
        return StatefulBuilder(
          builder: (ctx, setDialogState) {
            if (!initialized) {
              initialized = true;
              Future.microtask(() => loadSlots(setDialogState));
            }
            final openForPitch = daySlots
                .where(
                  (s) =>
                      s.isOpen &&
                      s.groundId == selectedGroundId &&
                      s.slotId != widget.slot.slotId,
                )
                .toList()
              ..sort((a, b) => a.startTime.compareTo(b.startTime));

            return AlertDialog(
              title: const Text('Change Date / Time'),
              content: SizedBox(
                width: 340,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    OutlinedButton.icon(
                      onPressed: () async {
                        final chosen = await showDatePicker(
                          context: ctx,
                          initialDate: pickedDate,
                          firstDate: now.subtract(const Duration(days: 1)),
                          lastDate: now.add(const Duration(days: 90)),
                        );
                        if (chosen != null) {
                          pickedDate = chosen;
                          await loadSlots(setDialogState);
                        }
                      },
                      icon: const Icon(Icons.calendar_month_rounded, size: 18),
                      label: Text(DateFormat('EEE, d MMM yyyy').format(pickedDate)),
                    ),
                    const SizedBox(height: 12),
                    DropdownButtonFormField<String>(
                      value: pitchOptions.containsKey(selectedGroundId)
                          ? selectedGroundId
                          : pitchOptions.keys.first,
                      decoration: const InputDecoration(
                        labelText: 'Pitch',
                        isDense: true,
                      ),
                      items: pitchOptions.entries
                          .map(
                            (e) => DropdownMenuItem<String>(
                              value: e.key,
                              child: Text(e.value),
                            ),
                          )
                          .toList(),
                      onChanged: (val) {
                        if (val != null) {
                          setDialogState(() {
                            selectedGroundId = val;
                            selectedTargetSlot = null;
                          });
                        }
                      },
                    ),
                    const SizedBox(height: 12),
                    if (loadingSlots)
                      const Padding(
                        padding: EdgeInsets.symmetric(vertical: 16),
                        child: Center(
                          child: CircularProgressIndicator(strokeWidth: 2),
                        ),
                      )
                    else if (dialogError != null)
                      Text(
                        dialogError!,
                        style: const TextStyle(
                          color: AppTheme.dangerRed,
                          fontSize: 12.5,
                        ),
                      )
                    else if (openForPitch.isEmpty)
                      const Text(
                        'No open slots available for this date & pitch.',
                        style: TextStyle(
                          fontSize: 12.5,
                          color: AppTheme.inkSecondary,
                        ),
                      )
                    else
                      DropdownButtonFormField<PitchSlot>(
                        value: selectedTargetSlot,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Available Time Slot',
                          isDense: true,
                        ),
                        items: openForPitch
                            .map(
                              (s) => DropdownMenuItem<PitchSlot>(
                                value: s,
                                child: Text(
                                  '${DateFormat('h:mm a').format(s.startTime)} – ${DateFormat('h:mm a').format(s.endTime)}',
                                ),
                              ),
                            )
                            .toList(),
                        onChanged: (val) {
                          setDialogState(() => selectedTargetSlot = val);
                        },
                      ),
                  ],
                ),
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.of(ctx).pop(null),
                  child: const Text('Cancel'),
                ),
                FilledButton(
                  onPressed: selectedTargetSlot == null
                      ? null
                      : () => Navigator.of(ctx).pop(selectedTargetSlot),
                  child: const Text('Confirm Reschedule'),
                ),
              ],
            );
          },
        );
      },
    );

    if (result != null) {
      await _runAction(
        () => widget.onReschedule(
          newStartTime: result.startTime,
          newEndTime: result.endTime,
          newGroundId: result.groundId,
        ),
      );
    }
  }

  Future<void> _submitSplitSettlement() async {
    final cashVal = double.tryParse(_splitCashController.text.trim()) ?? -1;
    final upiVal = double.tryParse(_splitUpiController.text.trim()) ?? -1;
    if (cashVal < 0 || upiVal < 0 || (cashVal + upiVal) <= 0) {
      setState(() {
        _errorText = 'Enter valid Cash and UPI split amounts (> ₹0).';
      });
      return;
    }
    await _runAction(
      () => widget.onSettleBalance(
        PaymentMode.split,
        cashVal + upiVal,
        cashAmount: cashVal,
        upiAmount: upiVal,
      ),
    );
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
    final canReschedule = slot.status == SlotStatus.booked ||
        slot.status == SlotStatus.inPlay ||
        slot.status == SlotStatus.completed;
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;

    return SafeArea(
      top: false,
      child: Padding(
        padding: EdgeInsets.fromLTRB(20, 12, 20, 22 + bottomInset),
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
              const SizedBox(height: 14),
              if (hasPhone)
                OutlinedButton.icon(
                  onPressed: _busy ? null : _callPlayer,
                  icon: const Icon(Icons.call_rounded, size: 19),
                  label: Text('Call Player (${slot.playerPhone})'),
                ),
              if (canReschedule) ...[
                const SizedBox(height: 10),
                OutlinedButton.icon(
                  onPressed: _busy ? null : _openRescheduleDialog,
                  icon: const Icon(Icons.edit_calendar_rounded, size: 19),
                  label: const Text('Change Date / Time'),
                ),
              ],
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
                                    cashAmount: slot.balanceDue,
                                    upiAmount: 0,
                                  ),
                                ),
                        icon: const Icon(Icons.payments_outlined, size: 17),
                        label: const Text('Cash'),
                      ),
                    ),
                    const SizedBox(width: 8),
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
                                    cashAmount: 0,
                                    upiAmount: slot.balanceDue,
                                  ),
                                ),
                        icon: const Icon(Icons.qr_code_2_rounded, size: 17),
                        label: const Text('UPI'),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: _busy
                            ? null
                            : () => setState(
                                  () => _showSplitPanel = !_showSplitPanel,
                                ),
                        icon: const Icon(Icons.call_split_rounded, size: 17),
                        label: const Text('Split'),
                      ),
                    ),
                  ],
                ),
                if (_showSplitPanel) ...[
                  const SizedBox(height: 10),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: AppTheme.slateBg,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: AppTheme.borderSubtle),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: TextField(
                                controller: _splitCashController,
                                keyboardType:
                                    const TextInputType.numberWithOptions(
                                  decimal: true,
                                ),
                                decoration: const InputDecoration(
                                  labelText: 'Cash ₹',
                                  prefixText: '₹ ',
                                  isDense: true,
                                ),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: TextField(
                                controller: _splitUpiController,
                                keyboardType:
                                    const TextInputType.numberWithOptions(
                                  decimal: true,
                                ),
                                decoration: const InputDecoration(
                                  labelText: 'UPI ₹',
                                  prefixText: '₹ ',
                                  isDense: true,
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        FilledButton(
                          onPressed: _busy ? null : _submitSplitSettlement,
                          child: const Text('Confirm Split Settlement'),
                        ),
                      ],
                    ),
                  ),
                ],
              ],
              if (slot.status == SlotStatus.booked ||
                  slot.status == SlotStatus.held) ...[
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton.icon(
                        style: OutlinedButton.styleFrom(
                          foregroundColor: const Color(0xFFB45309),
                          side: const BorderSide(color: Color(0xFFFCD34D)),
                          minimumSize: const Size.fromHeight(44),
                        ),
                        onPressed: _busy
                            ? null
                            : () => _confirmAndRun(
                                  title: 'Release Slot (Cancel)?',
                                  message:
                                      'This cancels the booking and opens the slot back up without marking a No-Show.',
                                  confirmLabel: 'Release Slot',
                                  confirmColor: const Color(0xFFD97706),
                                  action: widget.onReleaseSlot,
                                ),
                        icon: const Icon(Icons.event_busy_outlined, size: 17),
                        label: const Text(
                          'Release Slot',
                          style: TextStyle(
                            fontSize: 12.5,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: OutlinedButton.icon(
                        style: OutlinedButton.styleFrom(
                          foregroundColor: AppTheme.dangerRed,
                          side: const BorderSide(color: Color(0xFFFECACA)),
                          minimumSize: const Size.fromHeight(44),
                        ),
                        onPressed: _busy
                            ? null
                            : () => _confirmAndRun(
                                  title: 'Mark No-Show?',
                                  message:
                                      'Flag this booking as a No-Show and release the slot for waiting squads?',
                                  confirmLabel: 'Mark No-Show',
                                  confirmColor: AppTheme.dangerRed,
                                  action: widget.onMarkNoShow,
                                ),
                        icon: const Icon(Icons.person_off_outlined, size: 17),
                        label: const Text(
                          'Mark No-Show',
                          style: TextStyle(
                            fontSize: 12.5,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                    ),
                  ],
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
