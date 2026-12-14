import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:intl/intl.dart';

import '../../../../core/theme/app_theme.dart';
import '../../../../domain/models/outbox_mutation.dart';
import '../../../../domain/models/pitch_slot.dart';

/// 5-Second Walk-In Modal bottom sheet triggered by tapping any Open (White) slot.
class WalkInSheet extends StatefulWidget {
  const WalkInSheet({
    super.key,
    required this.slot,
    required this.isOnline,
    required this.onSubmit,
  });

  final PitchSlot slot;
  final bool isOnline;
  final Future<void> Function({
    required String playerName,
    required String playerPhone,
    required double amount,
    required String paymentMode,
    double? cashAmount,
    double? upiAmount,
  }) onSubmit;

  @override
  State<WalkInSheet> createState() => _WalkInSheetState();
}

class _WalkInSheetState extends State<WalkInSheet> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _phoneController = TextEditingController();
  late final TextEditingController _amountController;
  final _splitCashController = TextEditingController(text: '0');
  final _splitUpiController = TextEditingController(text: '0');

  String _paymentMode = PaymentMode.cash;
  bool _submitting = false;
  String? _errorText;

  double get _slotTotal => widget.slot.hourlyRate > 0 ? widget.slot.hourlyRate : 0.0;

  double get _splitCash =>
      double.tryParse(_splitCashController.text.trim()) ?? 0.0;
  double get _splitUpi =>
      double.tryParse(_splitUpiController.text.trim()) ?? 0.0;
  double get _splitTotalCollected => _splitCash + _splitUpi;
  double get _splitBalanceDue =>
      (_slotTotal - _splitTotalCollected).clamp(0.0, double.infinity);

  @override
  void initState() {
    super.initState();
    final initialRate = widget.slot.hourlyRate > 0
        ? widget.slot.hourlyRate.toStringAsFixed(0)
        : '100';
    _amountController = TextEditingController(text: initialRate);
    final half = (_slotTotal / 2).floor();
    final rem = (_slotTotal - half).round();
    if (_slotTotal > 0) {
      _splitCashController.text = half.toString();
      _splitUpiController.text = rem.toString();
    }
    _splitCashController.addListener(_onSplitChanged);
    _splitUpiController.addListener(_onSplitChanged);
  }

  void _onSplitChanged() {
    if (mounted) setState(() {});
  }

  @override
  void dispose() {
    _splitCashController.removeListener(_onSplitChanged);
    _splitUpiController.removeListener(_onSplitChanged);
    _nameController.dispose();
    _phoneController.dispose();
    _amountController.dispose();
    _splitCashController.dispose();
    _splitUpiController.dispose();
    super.dispose();
  }

  Future<void> _handleConfirm() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    setState(() {
      _submitting = true;
      _errorText = null;
    });
    try {
      double amount;
      double? cashAmount;
      double? upiAmount;

      if (_paymentMode == PaymentMode.payLater) {
        amount = 0.0;
        cashAmount = 0.0;
        upiAmount = 0.0;
      } else if (_paymentMode == PaymentMode.split) {
        cashAmount = _splitCash;
        upiAmount = _splitUpi;
        amount = cashAmount + upiAmount;
      } else {
        amount = double.tryParse(_amountController.text.trim()) ?? 0.0;
        cashAmount = _paymentMode == PaymentMode.cash ? amount : 0.0;
        upiAmount = _paymentMode == PaymentMode.soundboxUpi ? amount : 0.0;
      }

      await widget.onSubmit(
        playerName: _nameController.text.trim(),
        playerPhone: _phoneController.text.trim(),
        amount: amount,
        paymentMode: _paymentMode,
        cashAmount: cashAmount,
        upiAmount: upiAmount,
      );
      if (mounted) Navigator.of(context).pop();
    } catch (e) {
      if (mounted) {
        setState(() {
          _submitting = false;
          _errorText = e.toString().replaceFirst('Exception: ', '');
        });
      }
    }
  }

  Widget _buildModeChip(String label, String value) {
    return ChoiceChip(
      label: Text(
        label,
        style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600),
      ),
      selected: _paymentMode == value,
      onSelected: (_) => setState(() {
        _paymentMode = value;
        _errorText = null;
      }),
    );
  }

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    final timeStr =
        '${DateFormat('h:mm a').format(widget.slot.startTime)} – ${DateFormat('h:mm a').format(widget.slot.endTime)}';

    return SafeArea(
      top: false,
      child: Padding(
        padding: EdgeInsets.fromLTRB(20, 12, 20, 20 + bottomInset),
        child: SingleChildScrollView(
          child: Form(
            key: _formKey,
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
                          const Text(
                            'Quick Walk-In Booking',
                            style: TextStyle(
                              fontSize: 19,
                              fontWeight: FontWeight.w800,
                              color: AppTheme.inkPrimary,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            '${widget.slot.pitchName} • $timeStr',
                            style: const TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w600,
                              color: AppTheme.inkSecondary,
                            ),
                          ),
                        ],
                      ),
                    ),
                    if (!widget.isOnline)
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 5,
                        ),
                        decoration: BoxDecoration(
                          color: const Color(0xFFFEF3C7),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: const Text(
                          'Offline Queue',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                            color: Color(0xFF92400E),
                          ),
                        ),
                      ),
                  ],
                ),
                const SizedBox(height: 18),
                TextFormField(
                  controller: _nameController,
                  textCapitalization: TextCapitalization.words,
                  textInputAction: TextInputAction.next,
                  decoration: const InputDecoration(
                    labelText: 'Player / Squad Name',
                    hintText: 'e.g. Rahul FC',
                  ),
                  validator: (v) {
                    if (v == null || v.trim().isEmpty) {
                      return 'Enter player name';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _phoneController,
                  keyboardType: TextInputType.phone,
                  textInputAction: TextInputAction.next,
                  inputFormatters: [
                    FilteringTextInputFormatter.digitsOnly,
                    LengthLimitingTextInputFormatter(10),
                  ],
                  decoration: const InputDecoration(
                    labelText: '10-Digit Mobile Number',
                    prefixText: '+91 ',
                    hintText: '9876543210',
                  ),
                  validator: (v) {
                    final digits = (v ?? '').replaceAll(RegExp(r'\D'), '');
                    if (digits.length != 10) {
                      return 'Enter a 10-digit mobile number';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: 14),
                const Text(
                  'Payment Mode',
                  style: TextStyle(
                    fontSize: 12.5,
                    fontWeight: FontWeight.w700,
                    color: AppTheme.inkSecondary,
                  ),
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    _buildModeChip('Cash', PaymentMode.cash),
                    _buildModeChip('Soundbox UPI', PaymentMode.soundboxUpi),
                    _buildModeChip('Split (Cash + UPI)', PaymentMode.split),
                    _buildModeChip(
                      'Pay Later (After Play)',
                      PaymentMode.payLater,
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                if (_paymentMode == PaymentMode.split) ...[
                  Row(
                    children: [
                      Expanded(
                        child: TextFormField(
                          controller: _splitCashController,
                          keyboardType: const TextInputType.numberWithOptions(
                            decimal: true,
                          ),
                          textInputAction: TextInputAction.next,
                          decoration: const InputDecoration(
                            labelText: 'Cash ₹',
                            prefixText: '₹ ',
                          ),
                          validator: (v) {
                            final parsed = double.tryParse((v ?? '').trim());
                            if (parsed == null || parsed < 0) {
                              return 'Invalid';
                            }
                            return null;
                          },
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: TextFormField(
                          controller: _splitUpiController,
                          keyboardType: const TextInputType.numberWithOptions(
                            decimal: true,
                          ),
                          textInputAction: TextInputAction.done,
                          decoration: const InputDecoration(
                            labelText: 'UPI ₹',
                            prefixText: '₹ ',
                          ),
                          validator: (v) {
                            final parsed = double.tryParse((v ?? '').trim());
                            if (parsed == null || parsed < 0) {
                              return 'Invalid';
                            }
                            if ((_splitCash + parsed) <= 0) {
                              return 'Enter > 0';
                            }
                            return null;
                          },
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 10,
                    ),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF0FDF4),
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: const Color(0xFFBBF7D0)),
                    ),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Collected: ₹${_splitTotalCollected.toStringAsFixed(0)}',
                          style: const TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: AppTheme.emeraldDark,
                          ),
                        ),
                        Text(
                          'Balance Due: ₹${_splitBalanceDue.toStringAsFixed(0)}',
                          style: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: _splitBalanceDue > 0
                                ? AppTheme.dangerRed
                                : AppTheme.emeraldDark,
                          ),
                        ),
                      ],
                    ),
                  ),
                ] else if (_paymentMode == PaymentMode.payLater) ...[
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: const Color(0xFFFFFBEB),
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: const Color(0xFFFDE68A)),
                    ),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text(
                          'Collected Now: ₹0',
                          style: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: Color(0xFF92400E),
                          ),
                        ),
                        Text(
                          'Balance Due: ₹${_slotTotal.toStringAsFixed(0)}',
                          style: const TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w800,
                            color: AppTheme.dangerRed,
                          ),
                        ),
                      ],
                    ),
                  ),
                ] else ...[
                  TextFormField(
                    controller: _amountController,
                    keyboardType:
                        const TextInputType.numberWithOptions(decimal: true),
                    textInputAction: TextInputAction.done,
                    decoration: const InputDecoration(
                      labelText: 'Amount Collected Now (₹)',
                      prefixText: '₹ ',
                    ),
                    validator: (v) {
                      final parsed = double.tryParse((v ?? '').trim());
                      if (parsed == null || parsed < 0) {
                        return 'Enter a valid amount';
                      }
                      return null;
                    },
                  ),
                ],
                if (_errorText != null) ...[
                  const SizedBox(height: 12),
                  Text(
                    _errorText!,
                    style: const TextStyle(
                      color: AppTheme.dangerRed,
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
                const SizedBox(height: 18),
                FilledButton(
                  onPressed: _submitting ? null : _handleConfirm,
                  child: _submitting
                      ? const SizedBox(
                          width: 20,
                          height: 20,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.5,
                            color: Colors.white,
                          ),
                        )
                      : Text(
                          widget.isOnline
                              ? 'Confirm Walk-In Slot'
                              : 'Queue Walk-In Offline',
                        ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
