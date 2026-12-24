import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:intl/intl.dart';

import '../../../../core/theme/app_theme.dart';
import '../../../../domain/models/outbox_mutation.dart';
import '../../../../domain/models/pitch_slot.dart';

/// 5-Second Walk-In Modal bottom sheet triggered by tapping any Open slot.
/// Enforces inline per-field validation, offline queueing pill, slow-network
/// stepped progress, structured error alerts, tabular figures, and a
/// Frost Blue / Forest Green receipt-style confirmation view.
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

  bool _nameTouched = false;
  bool _phoneTouched = false;
  bool _amountTouched = false;
  bool _splitTouched = false;

  Timer? _slowTimer;
  Timer? _timeoutTimer;
  int _slowStage = 0; // 0 = normal, 1 = slow (>=3s), 2 = timeout (>=10s)

  // State 10: Receipt-style confirmation after submit succeeds
  _WalkInReceipt? _receipt;

  double get _slotTotal =>
      widget.slot.hourlyRate > 0 ? widget.slot.hourlyRate : 0.0;

  double get _splitCash =>
      double.tryParse(_splitCashController.text.trim()) ?? 0.0;
  double get _splitUpi =>
      double.tryParse(_splitUpiController.text.trim()) ?? 0.0;
  double get _splitTotalCollected => _splitCash + _splitUpi;
  double get _splitBalanceDue =>
      (_slotTotal - _splitTotalCollected).clamp(0.0, double.infinity);

  String get _phoneDigits =>
      _phoneController.text.replaceAll(RegExp(r'\D'), '');

  String? get _nameError {
    if (!_nameTouched) return null;
    if (_nameController.text.trim().length < 2) {
      return 'Enter player or squad name (at least 2 characters).';
    }
    return null;
  }

  String? get _phoneError {
    if (!_phoneTouched) return null;
    if (_phoneDigits.length != 10) {
      return 'Enter a 10-digit Indian mobile number (e.g., 9876543210).';
    }
    return null;
  }

  String? get _amountError {
    if (!_amountTouched || _paymentMode == PaymentMode.split || _paymentMode == PaymentMode.payLater) {
      return null;
    }
    final parsed = double.tryParse(_amountController.text.trim());
    if (parsed == null || parsed < 0) {
      return 'Enter a valid collection amount (₹0 or more).';
    }
    return null;
  }

  String? get _splitError {
    if (!_splitTouched || _paymentMode != PaymentMode.split) return null;
    final cashParsed = double.tryParse(_splitCashController.text.trim());
    final upiParsed = double.tryParse(_splitUpiController.text.trim());
    if (cashParsed == null || cashParsed < 0 || upiParsed == null || upiParsed < 0) {
      return 'Enter valid Cash and UPI amounts (₹0 or more).';
    }
    if ((cashParsed + upiParsed) <= 0) {
      return 'Total collected (Cash + UPI) must be greater than ₹0.';
    }
    return null;
  }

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
    if (mounted) {
      setState(() => _splitTouched = true);
    }
  }

  void _cancelTimers() {
    _slowTimer?.cancel();
    _slowTimer = null;
    _timeoutTimer?.cancel();
    _timeoutTimer = null;
  }

  @override
  void dispose() {
    _cancelTimers();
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
    FocusScope.of(context).unfocus();
    setState(() {
      _nameTouched = true;
      _phoneTouched = true;
      _amountTouched = true;
      _splitTouched = true;
      _errorText = null;
    });

    if (_nameError != null ||
        _phoneError != null ||
        _amountError != null ||
        _splitError != null) {
      return;
    }

    setState(() {
      _submitting = true;
      _errorText = null;
      _slowStage = 0;
    });

    _cancelTimers();
    _slowTimer = Timer(const Duration(seconds: 3), () {
      if (mounted) setState(() => _slowStage = 1);
    });
    _timeoutTimer = Timer(const Duration(seconds: 10), () {
      if (mounted) setState(() => _slowStage = 2);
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
        playerPhone: _phoneDigits,
        amount: amount,
        paymentMode: _paymentMode,
        cashAmount: cashAmount,
        upiAmount: upiAmount,
      );

      if (mounted) {
        final balanceDue =
            (_slotTotal - amount).clamp(0.0, double.infinity);
        setState(() {
          _submitting = false;
          _receipt = _WalkInReceipt(
            playerName: _nameController.text.trim(),
            playerPhone: _phoneDigits,
            pitchName: widget.slot.pitchName,
            timeRange:
                '${DateFormat('h:mm a').format(widget.slot.startTime)} – ${DateFormat('h:mm a').format(widget.slot.endTime)} IST',
            collectedNow: amount,
            balanceDue: balanceDue,
            paymentModeLabel: _labelForMode(_paymentMode),
            queuedOffline: !widget.isOnline,
          );
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _submitting = false;
          _errorText = e.toString().replaceFirst('Exception: ', '');
        });
      }
    } finally {
      _cancelTimers();
      if (mounted) setState(() => _slowStage = 0);
    }
  }

  String _labelForMode(String mode) {
    switch (mode) {
      case PaymentMode.soundboxUpi:
        return 'Soundbox UPI';
      case PaymentMode.split:
        return 'Split (Cash + UPI)';
      case PaymentMode.payLater:
        return 'Pay Later';
      case PaymentMode.cash:
      default:
        return 'Cash';
    }
  }

  Widget _buildModeChip(String label, String value) {
    final selected = _paymentMode == value;
    return ChoiceChip(
      label: Text(
        label,
        style: TextStyle(
          fontSize: 12.5,
          fontWeight: FontWeight.w600,
          color: selected ? AppTheme.brunswickGreen : AppTheme.obsidianBlack,
        ),
      ),
      selectedColor: AppTheme.frostBlue,
      selected: selected,
      onSelected: (_) => setState(() {
        _paymentMode = value;
        _errorText = null;
      }),
    );
  }

  Widget _buildFieldFeedback({
    required String? error,
    required bool isValid,
    required String validText,
    String? helperText,
  }) {
    if (error != null) {
      return Padding(
        padding: const EdgeInsets.only(top: 5),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Icon(
              Icons.error_outline_rounded,
              size: 14,
              color: AppTheme.dangerRed,
            ),
            const SizedBox(width: 5),
            Expanded(
              child: Text(
                error,
                style: const TextStyle(
                  fontSize: 11.5,
                  color: AppTheme.dangerRed,
                  fontWeight: FontWeight.w500,
                ),
              ),
            ),
          ],
        ),
      );
    }
    if (isValid) {
      return Padding(
        padding: const EdgeInsets.only(top: 5),
        child: Row(
          children: [
            const Icon(
              Icons.check_circle_rounded,
              size: 14,
              color: AppTheme.forestGreen,
            ),
            const SizedBox(width: 5),
            Text(
              validText,
              style: const TextStyle(
                fontSize: 11.5,
                color: AppTheme.forestGreen,
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ),
      );
    }
    if (helperText != null) {
      return Padding(
        padding: const EdgeInsets.only(top: 5),
        child: Text(
          helperText,
          style: const TextStyle(
            fontSize: 11.5,
            color: AppTheme.textMuted,
          ),
        ),
      );
    }
    return const SizedBox.shrink();
  }

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    final timeStr =
        '${DateFormat('h:mm a').format(widget.slot.startTime)} – ${DateFormat('h:mm a').format(widget.slot.endTime)} IST';

    // State 10: Frost Blue / Forest Green receipt-style success card
    final receipt = _receipt;
    if (receipt != null) {
      return SafeArea(
        top: false,
        child: Padding(
          padding: EdgeInsets.fromLTRB(20, 12, 20, 22 + bottomInset),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Center(
                child: Container(
                  width: 40,
                  height: 4,
                  decoration: BoxDecoration(
                    color: AppTheme.borderSubtle,
                    borderRadius: BorderRadius.circular(99),
                  ),
                ),
              ),
              const SizedBox(height: 16),
              Container(
                padding: const EdgeInsets.all(18),
                decoration: BoxDecoration(
                  color: AppTheme.frostBlue,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(
                    color: AppTheme.forestGreen.withValues(alpha: 0.35),
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 36,
                          height: 36,
                          decoration: const BoxDecoration(
                            color: AppTheme.forestGreen,
                            shape: BoxShape.circle,
                          ),
                          child: const Icon(
                            Icons.check_rounded,
                            color: Colors.white,
                            size: 20,
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                receipt.queuedOffline
                                    ? 'Walk-In Queued Offline'
                                    : 'Walk-In Slot Confirmed',
                                style: const TextStyle(
                                  fontSize: 16,
                                  fontWeight: FontWeight.w700,
                                  color: AppTheme.brunswickGreen,
                                ),
                              ),
                              Text(
                                receipt.queuedOffline
                                    ? 'Will auto-sync when internet returns'
                                    : '${receipt.pitchName} • ${receipt.timeRange}',
                                style: const TextStyle(
                                  fontSize: 12,
                                  color: AppTheme.brunswickGreen,
                                  fontFeatures: AppTheme.tabularFigures,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),
                    const Divider(height: 1, color: Color(0xFFBBF7D0)),
                    const SizedBox(height: 12),
                    _ReceiptRow(
                      label: 'Player / Squad',
                      value: receipt.playerName,
                    ),
                    const SizedBox(height: 6),
                    _ReceiptRow(
                      label: 'Mobile',
                      value: '+91 ${receipt.playerPhone}',
                      tabular: true,
                    ),
                    const SizedBox(height: 6),
                    _ReceiptRow(
                      label: 'Payment Mode',
                      value: receipt.paymentModeLabel,
                    ),
                    const SizedBox(height: 6),
                    _ReceiptRow(
                      label: 'Collected Now',
                      value: '₹${receipt.collectedNow.toStringAsFixed(0)}',
                      valueColor: AppTheme.forestGreen,
                      tabular: true,
                      bold: true,
                    ),
                    const SizedBox(height: 6),
                    _ReceiptRow(
                      label: 'Balance Due at Turf',
                      value: '₹${receipt.balanceDue.toStringAsFixed(0)}',
                      valueColor: receipt.balanceDue > 0
                          ? AppTheme.dangerRed
                          : AppTheme.brunswickGreen,
                      tabular: true,
                      bold: true,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              FilledButton(
                onPressed: () => Navigator.of(context).pop(),
                child: const Text('Back to Live Board'),
              ),
            ],
          ),
        ),
      );
    }

    final splitDelta = _slotTotal - _splitTotalCollected;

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
                      color: AppTheme.borderSubtle,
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
                              fontWeight: FontWeight.w700,
                              color: AppTheme.obsidianBlack,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            '${widget.slot.pitchName} • $timeStr',
                            style: const TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w600,
                              color: AppTheme.textSecondary,
                              fontFeatures: AppTheme.tabularFigures,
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
                          color: AppTheme.amberSoftBg,
                          borderRadius: BorderRadius.circular(9999),
                          border: Border.all(
                            color: const Color(0xFFFCD34D),
                          ),
                        ),
                        child: const Text(
                          'Offline Queue',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                            color: AppTheme.amberText,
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
                  onChanged: (_) => setState(() => _nameTouched = true),
                  decoration: const InputDecoration(
                    labelText: 'Player / Squad Name',
                    hintText: 'e.g. Rahul FC',
                  ),
                ),
                _buildFieldFeedback(
                  error: _nameError,
                  isValid: _nameTouched &&
                      _nameController.text.trim().length >= 2,
                  validText: 'Player name looks good',
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _phoneController,
                  keyboardType: TextInputType.phone,
                  textInputAction: TextInputAction.next,
                  style: const TextStyle(
                    fontFeatures: AppTheme.tabularFigures,
                    fontWeight: FontWeight.w600,
                  ),
                  inputFormatters: [
                    FilteringTextInputFormatter.digitsOnly,
                    LengthLimitingTextInputFormatter(10),
                  ],
                  onChanged: (_) => setState(() => _phoneTouched = true),
                  decoration: const InputDecoration(
                    labelText: '10-Digit Mobile Number',
                    prefixText: '+91 ',
                    prefixStyle: TextStyle(
                      fontFeatures: AppTheme.tabularFigures,
                      fontWeight: FontWeight.w600,
                      color: AppTheme.obsidianBlack,
                    ),
                    hintText: '9876543210',
                  ),
                ),
                _buildFieldFeedback(
                  error: _phoneError,
                  isValid: _phoneTouched && _phoneDigits.length == 10,
                  validText: 'Valid mobile number',
                  helperText: 'Used for Match Pass & settlement receipt',
                ),
                const SizedBox(height: 14),
                const Text(
                  'Payment Mode',
                  style: TextStyle(
                    fontSize: 12.5,
                    fontWeight: FontWeight.w700,
                    color: AppTheme.textSecondary,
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
                          style: const TextStyle(
                            fontFeatures: AppTheme.tabularFigures,
                            fontWeight: FontWeight.w600,
                          ),
                          decoration: const InputDecoration(
                            labelText: 'Cash ₹',
                            prefixText: '₹ ',
                          ),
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
                          style: const TextStyle(
                            fontFeatures: AppTheme.tabularFigures,
                            fontWeight: FontWeight.w600,
                          ),
                          decoration: const InputDecoration(
                            labelText: 'UPI ₹',
                            prefixText: '₹ ',
                          ),
                        ),
                      ),
                    ],
                  ),
                  _buildFieldFeedback(
                    error: _splitError,
                    isValid: _splitTouched &&
                        _splitError == null &&
                        _slotTotal > 0 &&
                        splitDelta <= 0,
                    validText:
                        'Full tariff covered (₹${_splitTotalCollected.toStringAsFixed(0)})',
                    helperText: (_splitError == null &&
                            _slotTotal > 0 &&
                            splitDelta > 0)
                        ? 'Cash (₹${_splitCash.toStringAsFixed(0)}) + UPI (₹${_splitUpi.toStringAsFixed(0)}) equals ₹${_splitTotalCollected.toStringAsFixed(0)}, which is ₹${splitDelta.toStringAsFixed(0)} short of ₹${_slotTotal.toStringAsFixed(0)}.'
                        : null,
                  ),
                  const SizedBox(height: 10),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 10,
                    ),
                    decoration: BoxDecoration(
                      color: AppTheme.frostBlue,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(
                        color: AppTheme.forestGreen.withValues(alpha: 0.25),
                      ),
                    ),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Collected: ₹${_splitTotalCollected.toStringAsFixed(0)}',
                          style: const TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: AppTheme.brunswickGreen,
                            fontFeatures: AppTheme.tabularFigures,
                          ),
                        ),
                        Text(
                          'Balance Due: ₹${_splitBalanceDue.toStringAsFixed(0)}',
                          style: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: _splitBalanceDue > 0
                                ? AppTheme.dangerRed
                                : AppTheme.brunswickGreen,
                            fontFeatures: AppTheme.tabularFigures,
                          ),
                        ),
                      ],
                    ),
                  ),
                ] else if (_paymentMode == PaymentMode.payLater) ...[
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: AppTheme.amberSoftBg,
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
                            color: AppTheme.amberText,
                            fontFeatures: AppTheme.tabularFigures,
                          ),
                        ),
                        Text(
                          'Balance Due: ₹${_slotTotal.toStringAsFixed(0)}',
                          style: const TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w800,
                            color: AppTheme.dangerRed,
                            fontFeatures: AppTheme.tabularFigures,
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
                    onChanged: (_) => setState(() => _amountTouched = true),
                    style: const TextStyle(
                      fontFeatures: AppTheme.tabularFigures,
                      fontWeight: FontWeight.w600,
                    ),
                    decoration: const InputDecoration(
                      labelText: 'Amount Collected Now (₹)',
                      prefixText: '₹ ',
                    ),
                  ),
                  _buildFieldFeedback(
                    error: _amountError,
                    isValid: _amountTouched && _amountError == null,
                    validText: 'Collection amount recorded',
                    helperText: _slotTotal > 0
                        ? 'Slot tariff: ₹${_slotTotal.toStringAsFixed(0)}/hr'
                        : null,
                  ),
                ],

                // State 5: Slow Network stepped progress
                if (_submitting && _slowStage > 0) ...[
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: AppTheme.amberSoftBg,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: const Color(0xFFFCD34D)),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          _slowStage == 2
                              ? 'Still confirming slot lock (slow network)'
                              : 'Saving → Syncing → Confirming',
                          style: const TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: AppTheme.amberText,
                          ),
                        ),
                        const SizedBox(height: 2),
                        const Text(
                          'Do not close this sheet — no duplicate booking will be created.',
                          style: TextStyle(
                            fontSize: 11.5,
                            color: AppTheme.amberText,
                          ),
                        ),
                        if (_slowStage == 2) ...[
                          const SizedBox(height: 6),
                          TextButton(
                            onPressed: () => setState(() => _slowStage = 1),
                            child: const Text(
                              'Keep Waiting',
                              style: TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w700,
                                color: AppTheme.brunswickGreen,
                              ),
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ],

                // State 3: Structured Error Alert
                if (_errorText != null) ...[
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: AppTheme.dangerSoftBg,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: const Color(0xFFFECACA)),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Icon(
                              Icons.error_outline_rounded,
                              size: 16,
                              color: AppTheme.dangerRed,
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                _errorText!,
                                style: const TextStyle(
                                  color: Color(0xFF991B1B),
                                  fontSize: 12.5,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 4),
                        const Padding(
                          padding: EdgeInsets.only(left: 24),
                          child: Text(
                            'No duplicate booking was created. Your entries are preserved.',
                            style: TextStyle(
                              fontSize: 11.5,
                              color: AppTheme.brunswickGreen,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
                const SizedBox(height: 18),
                FilledButton(
                  onPressed: _submitting ? null : _handleConfirm,
                  child: _submitting
                      ? Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const SizedBox(
                              width: 18,
                              height: 18,
                              child: CircularProgressIndicator(
                                strokeWidth: 2.2,
                                color: Colors.white,
                              ),
                            ),
                            const SizedBox(width: 10),
                            Text(
                              _slowStage >= 1
                                  ? 'Syncing Slot...'
                                  : 'Saving Walk-In...',
                            ),
                          ],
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

class _WalkInReceipt {
  const _WalkInReceipt({
    required this.playerName,
    required this.playerPhone,
    required this.pitchName,
    required this.timeRange,
    required this.collectedNow,
    required this.balanceDue,
    required this.paymentModeLabel,
    required this.queuedOffline,
  });

  final String playerName;
  final String playerPhone;
  final String pitchName;
  final String timeRange;
  final double collectedNow;
  final double balanceDue;
  final String paymentModeLabel;
  final bool queuedOffline;
}

class _ReceiptRow extends StatelessWidget {
  const _ReceiptRow({
    required this.label,
    required this.value,
    this.valueColor,
    this.tabular = false,
    this.bold = false,
  });

  final String label;
  final String value;
  final Color? valueColor;
  final bool tabular;
  final bool bold;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(
          label,
          style: const TextStyle(
            fontSize: 12.5,
            color: AppTheme.brunswickGreen,
          ),
        ),
        Text(
          value,
          style: TextStyle(
            fontSize: 13,
            fontWeight: bold ? FontWeight.w700 : FontWeight.w600,
            color: valueColor ?? AppTheme.obsidianBlack,
            fontFeatures: tabular ? AppTheme.tabularFigures : null,
          ),
        ),
      ],
    );
  }
}
