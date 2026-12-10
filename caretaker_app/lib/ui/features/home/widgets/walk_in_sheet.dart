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
  }) onSubmit;

  @override
  State<WalkInSheet> createState() => _WalkInSheetState();
}

class _WalkInSheetState extends State<WalkInSheet> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _phoneController = TextEditingController();
  late final TextEditingController _amountController;

  String _paymentMode = PaymentMode.cash;
  bool _submitting = false;
  String? _errorText;

  @override
  void initState() {
    super.initState();
    final initialRate = widget.slot.hourlyRate > 0
        ? widget.slot.hourlyRate.toStringAsFixed(0)
        : '100';
    _amountController = TextEditingController(text: initialRate);
  }

  @override
  void dispose() {
    _nameController.dispose();
    _phoneController.dispose();
    _amountController.dispose();
    super.dispose();
  }

  Future<void> _handleConfirm() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    setState(() {
      _submitting = true;
      _errorText = null;
    });
    try {
      final parsedAmount = double.tryParse(_amountController.text.trim()) ?? 0.0;
      await widget.onSubmit(
        playerName: _nameController.text.trim(),
        playerPhone: _phoneController.text.trim(),
        amount: parsedAmount,
        paymentMode: _paymentMode,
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
                Row(
                  children: [
                    Expanded(
                      child: ChoiceChip(
                        label: const Center(child: Text('Cash')),
                        selected: _paymentMode == PaymentMode.cash,
                        onSelected: (_) =>
                            setState(() => _paymentMode = PaymentMode.cash),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: ChoiceChip(
                        label: const Center(child: Text('Soundbox UPI')),
                        selected: _paymentMode == PaymentMode.soundboxUpi,
                        onSelected: (_) => setState(
                          () => _paymentMode = PaymentMode.soundboxUpi,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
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
