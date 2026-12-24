import 'dart:async';

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/theme/app_theme.dart';
import '../../providers/app_providers.dart';

/// 10-digit mobile + password login screen for BoxMyPitch ground staff & owners.
/// Displays the official BoxMyPitch wordmark, compact Terms & Partner Agreement
/// acceptance notice, and full 10-state UI feedback (inline validation, offline
/// pill, slow-network stepped progress, session-expired restore notice, and
/// structured error recovery).
class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  static final Uri _hqWhatsAppUri = Uri.parse(
    'https://wa.me/918921075089?text=Hi%20BoxMyPitch%20HQ%2C%20I%20need%20help%20with%20Caretaker%20App%20login%20credentials.',
  );
  static final Uri _termsUri = Uri.parse('https://boxmypitch.in/terms');
  static final Uri _refundPolicyUri =
      Uri.parse('https://boxmypitch.in/refund-policy');

  final _formKey = GlobalKey<FormState>();
  final _mobileController = TextEditingController();
  final _passwordController = TextEditingController();
  late final TapGestureRecognizer _hqTapRecognizer;
  late final TapGestureRecognizer _termsTapRecognizer;
  late final TapGestureRecognizer _refundTapRecognizer;

  bool _obscurePassword = true;
  bool _trustThisDevice = true;
  bool _mobileTouched = false;
  bool _passwordTouched = false;

  Timer? _slowTimer;
  Timer? _timeoutTimer;
  int _slowStage = 0; // 0 = normal, 1 = slow (>=3s), 2 = timeout (>=10s)

  @override
  void initState() {
    super.initState();
    _hqTapRecognizer = TapGestureRecognizer()..onTap = _openHqSupport;
    _termsTapRecognizer = TapGestureRecognizer()
      ..onTap = () => _openExternalLink(_termsUri, 'boxmypitch.in/terms');
    _refundTapRecognizer = TapGestureRecognizer()
      ..onTap = () =>
          _openExternalLink(_refundPolicyUri, 'boxmypitch.in/refund-policy');
  }

  @override
  void dispose() {
    _cancelTimers();
    _hqTapRecognizer.dispose();
    _termsTapRecognizer.dispose();
    _refundTapRecognizer.dispose();
    _mobileController.dispose();
    _passwordController.dispose();
    super.dispose();
  }

  void _cancelTimers() {
    _slowTimer?.cancel();
    _slowTimer = null;
    _timeoutTimer?.cancel();
    _timeoutTimer = null;
  }

  Future<void> _openExternalLink(Uri uri, String fallbackLabel) async {
    final launched = await launchUrl(
      uri,
      mode: LaunchMode.externalApplication,
    );
    if (!launched && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Could not open browser. Visit $fallbackLabel directly.'),
        ),
      );
    }
  }

  Future<void> _openHqSupport() async {
    final launched = await launchUrl(
      _hqWhatsAppUri,
      mode: LaunchMode.externalApplication,
    );
    if (!launched && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Unable to open WhatsApp. Contact +91 89210 75089.'),
        ),
      );
    }
  }

  String get _mobileDigits =>
      _mobileController.text.replaceAll(RegExp(r'\D'), '');

  String? get _inlineMobileError {
    if (!_mobileTouched) return null;
    if (_mobileDigits.length != 10) {
      return 'Enter a 10-digit Indian mobile number (e.g., 9876543210).';
    }
    return null;
  }

  String? get _inlinePasswordError {
    if (!_passwordTouched) return null;
    if (_passwordController.text.isEmpty) {
      return 'Enter your staff password to continue.';
    }
    return null;
  }

  Future<void> _submit() async {
    FocusScope.of(context).unfocus();
    setState(() {
      _mobileTouched = true;
      _passwordTouched = true;
    });
    if (_mobileDigits.length != 10 || _passwordController.text.isEmpty) return;

    _cancelTimers();
    setState(() => _slowStage = 0);
    _slowTimer = Timer(const Duration(seconds: 3), () {
      if (mounted) setState(() => _slowStage = 1);
    });
    _timeoutTimer = Timer(const Duration(seconds: 10), () {
      if (mounted) setState(() => _slowStage = 2);
    });

    try {
      await ref.read(authControllerProvider.notifier).login(
            mobile: _mobileDigits,
            password: _passwordController.text,
            trustedDevice: _trustThisDevice,
          );
    } finally {
      _cancelTimers();
      if (mounted) setState(() => _slowStage = 0);
    }
  }

  Widget _buildFieldHint({
    required String? error,
    required bool isValid,
    required String validText,
    String? helperText,
  }) {
    if (error != null) {
      return Padding(
        padding: const EdgeInsets.only(top: 6),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Icon(
              Icons.error_outline_rounded,
              size: 15,
              color: AppTheme.dangerRed,
            ),
            const SizedBox(width: 6),
            Expanded(
              child: Text(
                error,
                style: const TextStyle(
                  fontSize: 12,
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
        padding: const EdgeInsets.only(top: 6),
        child: Row(
          children: [
            const Icon(
              Icons.check_circle_rounded,
              size: 15,
              color: AppTheme.forestGreen,
            ),
            const SizedBox(width: 6),
            Text(
              validText,
              style: const TextStyle(
                fontSize: 12,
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
        padding: const EdgeInsets.only(top: 6),
        child: Text(
          helperText,
          style: const TextStyle(
            fontSize: 12,
            color: AppTheme.textMuted,
          ),
        ),
      );
    }
    return const SizedBox.shrink();
  }

  @override
  Widget build(BuildContext context) {
    final authState = ref.watch(authControllerProvider);
    final isOnline = ref.watch(connectivityStatusProvider).valueOrNull ?? true;
    final errorMsg = authState.errorMessage;
    final isSessionExpired =
        errorMsg != null && errorMsg.toLowerCase().contains('expired');

    return Scaffold(
      backgroundColor: AppTheme.chalkWhite,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 20),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  // Official BoxMyPitch Wordmark (minWidth 152px, clear space)
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: 8),
                    child: Center(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(
                          minWidth: 152,
                          maxWidth: 230,
                          maxHeight: 58,
                        ),
                        child: Image.asset(
                          'assets/images/boxmypitch-wordmark.png',
                          semanticLabel: 'BoxMyPitch',
                          fit: BoxFit.contain,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 10),
                  const Text(
                    'Caretaker Slot Board',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: 22,
                      fontWeight: FontWeight.w700,
                      color: AppTheme.obsidianBlack,
                      letterSpacing: -0.3,
                    ),
                  ),
                  const SizedBox(height: 6),
                  const Text(
                    'Sign in with your registered staff mobile number to manage live pitch slots.',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: 13.5,
                      color: AppTheme.textSecondary,
                      height: 1.4,
                    ),
                  ),
                  if (!isOnline) ...[
                    const SizedBox(height: 14),
                    Center(
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 12,
                          vertical: 7,
                        ),
                        decoration: BoxDecoration(
                          color: AppTheme.amberSoftBg,
                          borderRadius: BorderRadius.circular(9999),
                          border: Border.all(
                            color: const Color(0xFFFCD34D),
                          ),
                        ),
                        child: const Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              Icons.wifi_off_rounded,
                              size: 15,
                              color: AppTheme.amberText,
                            ),
                            SizedBox(width: 6),
                            Text(
                              'Offline · Reconnect to sign in',
                              style: TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color: AppTheme.amberText,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                  const SizedBox(height: 22),
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(20),
                      child: Form(
                        key: _formKey,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            // State 8: Session Expired banner
                            if (isSessionExpired) ...[
                              Container(
                                margin: const EdgeInsets.only(bottom: 16),
                                padding: const EdgeInsets.all(12),
                                decoration: BoxDecoration(
                                  color: AppTheme.amberSoftBg,
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(
                                    color: const Color(0xFFFCD34D),
                                  ),
                                ),
                                child: const Row(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Icon(
                                      Icons.lock_clock_rounded,
                                      size: 18,
                                      color: AppTheme.amberText,
                                    ),
                                    SizedBox(width: 8),
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.start,
                                        children: [
                                          Text(
                                            'Your session expired for security',
                                            style: TextStyle(
                                              fontSize: 13,
                                              fontWeight: FontWeight.w700,
                                              color: AppTheme.amberText,
                                            ),
                                          ),
                                          SizedBox(height: 2),
                                          Text(
                                            'Your cached schedule and pending offline changes are safely saved on this device. Sign in to restore sync.',
                                            style: TextStyle(
                                              fontSize: 12,
                                              color: AppTheme.amberText,
                                              height: 1.35,
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ],

                            const Text(
                              'Mobile Number',
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                                color: AppTheme.obsidianBlack,
                              ),
                            ),
                            const SizedBox(height: 8),
                            TextFormField(
                              controller: _mobileController,
                              keyboardType: TextInputType.phone,
                              textInputAction: TextInputAction.next,
                              autofillHints: const [
                                AutofillHints.telephoneNumber,
                              ],
                              style: const TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.w600,
                                color: AppTheme.obsidianBlack,
                                fontFeatures: AppTheme.tabularFigures,
                              ),
                              inputFormatters: [
                                FilteringTextInputFormatter.digitsOnly,
                                LengthLimitingTextInputFormatter(10),
                              ],
                              onChanged: (_) {
                                setState(() => _mobileTouched = true);
                              },
                              decoration: InputDecoration(
                                prefixText: '+91  ',
                                prefixStyle: const TextStyle(
                                  color: AppTheme.obsidianBlack,
                                  fontWeight: FontWeight.w600,
                                  fontSize: 15,
                                  fontFeatures: AppTheme.tabularFigures,
                                ),
                                hintText: '9876543210',
                                enabledBorder: _inlineMobileError != null
                                    ? const OutlineInputBorder(
                                        borderRadius: BorderRadius.all(
                                          Radius.circular(10),
                                        ),
                                        borderSide: BorderSide(
                                          color: AppTheme.dangerRed,
                                          width: 1.5,
                                        ),
                                      )
                                    : null,
                              ),
                            ),
                            _buildFieldHint(
                              error: _inlineMobileError,
                              isValid: _mobileTouched &&
                                  _mobileDigits.length == 10,
                              validText: 'Valid 10-digit mobile number',
                              helperText: 'Registered staff mobile number',
                            ),
                            const SizedBox(height: 16),
                            const Text(
                              'Password',
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                                color: AppTheme.obsidianBlack,
                              ),
                            ),
                            const SizedBox(height: 8),
                            TextFormField(
                              controller: _passwordController,
                              obscureText: _obscurePassword,
                              textInputAction: TextInputAction.done,
                              autofillHints: const [AutofillHints.password],
                              onChanged: (_) {
                                setState(() => _passwordTouched = true);
                              },
                              onFieldSubmitted: (_) => _submit(),
                              decoration: InputDecoration(
                                hintText: 'Enter your password',
                                enabledBorder: _inlinePasswordError != null
                                    ? const OutlineInputBorder(
                                        borderRadius: BorderRadius.all(
                                          Radius.circular(10),
                                        ),
                                        borderSide: BorderSide(
                                          color: AppTheme.dangerRed,
                                          width: 1.5,
                                        ),
                                      )
                                    : null,
                                suffixIcon: IconButton(
                                  tooltip: _obscurePassword
                                      ? 'Show password'
                                      : 'Hide password',
                                  onPressed: () {
                                    setState(() {
                                      _obscurePassword = !_obscurePassword;
                                    });
                                  },
                                  icon: Icon(
                                    _obscurePassword
                                        ? Icons.visibility_outlined
                                        : Icons.visibility_off_outlined,
                                    color: AppTheme.textSecondary,
                                  ),
                                ),
                              ),
                            ),
                            _buildFieldHint(
                              error: _inlinePasswordError,
                              isValid: _passwordTouched &&
                                  _passwordController.text.isNotEmpty,
                              validText: 'Password entered',
                            ),
                            const SizedBox(height: 8),
                            CheckboxListTile(
                              value: _trustThisDevice,
                              onChanged: authState.isSubmitting
                                  ? null
                                  : (value) {
                                      setState(() {
                                        _trustThisDevice = value ?? true;
                                      });
                                    },
                              contentPadding: EdgeInsets.zero,
                              dense: true,
                              controlAffinity: ListTileControlAffinity.leading,
                              activeColor: AppTheme.forestGreen,
                              title: const Text(
                                'Trust this device (Stay signed in)',
                                style: TextStyle(
                                  fontSize: 13,
                                  fontWeight: FontWeight.w600,
                                  color: AppTheme.obsidianBlack,
                                ),
                              ),
                            ),

                            // State 5: Slow network stepped progress
                            if (authState.isSubmitting && _slowStage > 0) ...[
                              const SizedBox(height: 12),
                              Container(
                                padding: const EdgeInsets.all(12),
                                decoration: BoxDecoration(
                                  color: AppTheme.amberSoftBg,
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(
                                    color: const Color(0xFFFCD34D),
                                  ),
                                ),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      _slowStage == 2
                                          ? 'Still connecting (slow network)'
                                          : 'Verifying → Syncing Venue → Loading Board',
                                      style: const TextStyle(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w700,
                                        color: AppTheme.amberText,
                                      ),
                                    ),
                                    const SizedBox(height: 3),
                                    const Text(
                                      'Your bookings and cached schedule stay safe. Keep this screen open.',
                                      style: TextStyle(
                                        fontSize: 11.5,
                                        color: AppTheme.amberText,
                                      ),
                                    ),
                                    if (_slowStage == 2) ...[
                                      const SizedBox(height: 8),
                                      Row(
                                        children: [
                                          TextButton(
                                            onPressed: () =>
                                                setState(() => _slowStage = 1),
                                            child: const Text(
                                              'Keep Waiting',
                                              style: TextStyle(
                                                fontSize: 12,
                                                fontWeight: FontWeight.w700,
                                                color: AppTheme.amberText,
                                              ),
                                            ),
                                          ),
                                          const SizedBox(width: 8),
                                          TextButton(
                                            onPressed: _submit,
                                            child: const Text(
                                              'Retry Now',
                                              style: TextStyle(
                                                fontSize: 12,
                                                fontWeight: FontWeight.w700,
                                                color: AppTheme.brunswickGreen,
                                              ),
                                            ),
                                          ),
                                        ],
                                      ),
                                    ],
                                  ],
                                ),
                              ),
                            ],

                            // State 3: Structured Error Alert
                            if (errorMsg != null &&
                                errorMsg.isNotEmpty &&
                                !isSessionExpired) ...[
                              const SizedBox(height: 14),
                              Container(
                                padding: const EdgeInsets.all(12),
                                decoration: BoxDecoration(
                                  color: AppTheme.dangerSoftBg,
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(
                                    color: const Color(0xFFFECACA),
                                  ),
                                ),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Row(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        const Icon(
                                          Icons.error_outline_rounded,
                                          size: 18,
                                          color: AppTheme.dangerRed,
                                        ),
                                        const SizedBox(width: 8),
                                        Expanded(
                                          child: Text(
                                            errorMsg,
                                            style: const TextStyle(
                                              fontSize: 13,
                                              color: Color(0xFF991B1B),
                                              fontWeight: FontWeight.w600,
                                            ),
                                          ),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 4),
                                    const Padding(
                                      padding: EdgeInsets.only(left: 26),
                                      child: Text(
                                        'No active bookings or cached data were affected.',
                                        style: TextStyle(
                                          fontSize: 11.5,
                                          color: AppTheme.brunswickGreen,
                                          fontWeight: FontWeight.w500,
                                        ),
                                      ),
                                    ),
                                    const SizedBox(height: 8),
                                    Padding(
                                      padding: const EdgeInsets.only(left: 26),
                                      child: Wrap(
                                        spacing: 12,
                                        children: [
                                          GestureDetector(
                                            onTap: authState.isSubmitting
                                                ? null
                                                : _submit,
                                            child: const Text(
                                              'Retry Sign In',
                                              style: TextStyle(
                                                fontSize: 12,
                                                fontWeight: FontWeight.w700,
                                                color: AppTheme.forestGreen,
                                                decoration:
                                                    TextDecoration.underline,
                                              ),
                                            ),
                                          ),
                                          GestureDetector(
                                            onTap: _openHqSupport,
                                            child: const Text(
                                              'Message HQ',
                                              style: TextStyle(
                                                fontSize: 12,
                                                fontWeight: FontWeight.w600,
                                                color: AppTheme.textSecondary,
                                                decoration:
                                                    TextDecoration.underline,
                                              ),
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ],

                            const SizedBox(height: 20),
                            FilledButton(
                              onPressed: (authState.isSubmitting || !isOnline)
                                  ? null
                                  : _submit,
                              child: authState.isSubmitting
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
                                              ? 'Syncing Venue...'
                                              : 'Signing In...',
                                        ),
                                      ],
                                    )
                                  : Text(
                                      isSessionExpired
                                          ? 'Sign In & Restore'
                                          : 'Sign In to Slot Board',
                                    ),
                            ),

                            // Compact Terms & Partner Agreement Notice below Sign In button
                            const SizedBox(height: 14),
                            Text.rich(
                              TextSpan(
                                text:
                                    'By signing in or continuing, you automatically accept the BoxMyPitch ',
                                style: const TextStyle(
                                  fontSize: 11,
                                  color: AppTheme.textMuted,
                                  height: 1.45,
                                ),
                                children: [
                                  TextSpan(
                                    text: 'Terms & Partner Agreement',
                                    recognizer: _termsTapRecognizer,
                                    style: const TextStyle(
                                      color: AppTheme.forestGreen,
                                      fontWeight: FontWeight.w600,
                                      decoration: TextDecoration.underline,
                                      decorationColor: AppTheme.forestGreen,
                                    ),
                                  ),
                                  const TextSpan(
                                    text:
                                        ' (including applicable platform fees and revisions). View our ',
                                  ),
                                  TextSpan(
                                    text: 'Refund Policy',
                                    recognizer: _refundTapRecognizer,
                                    style: const TextStyle(
                                      color: AppTheme.forestGreen,
                                      fontWeight: FontWeight.w600,
                                      decoration: TextDecoration.underline,
                                      decorationColor: AppTheme.forestGreen,
                                    ),
                                  ),
                                  const TextSpan(text: '.'),
                                ],
                              ),
                              textAlign: TextAlign.center,
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 18),
                  Center(
                    child: InkWell(
                      onTap: _openHqSupport,
                      borderRadius: BorderRadius.circular(8),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 6,
                        ),
                        child: Text.rich(
                          TextSpan(
                            text:
                                'Need staff credentials? Contact your turf owner or ',
                            style: const TextStyle(
                              fontSize: 12.5,
                              color: AppTheme.textSecondary,
                              height: 1.4,
                            ),
                            children: [
                              TextSpan(
                                text: 'BoxMyPitch HQ',
                                recognizer: _hqTapRecognizer,
                                style: const TextStyle(
                                  color: AppTheme.brunswickGreen,
                                  fontWeight: FontWeight.w700,
                                  decoration: TextDecoration.underline,
                                  decorationColor: AppTheme.brunswickGreen,
                                ),
                              ),
                              const TextSpan(text: '.'),
                            ],
                          ),
                          textAlign: TextAlign.center,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
