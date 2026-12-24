import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../../core/theme/app_theme.dart';
import '../../../domain/models/pitch_slot.dart';
import '../../providers/app_providers.dart';
import '../updates/update_available_dialog.dart';
import 'widgets/booking_detail_sheet.dart';
import 'widgets/slot_card.dart';
import 'widgets/sos_escalation_banner.dart';
import 'widgets/walk_in_sheet.dart';

/// Live Slot Grid Home Screen for ground staff.
/// Features Today/Tomorrow/Select Date switcher, Pitch filter pills, compact AppBar
/// Online/Offline status pill, sticky SOS escalation alert, 10m live hold countdown,
/// layout-matching skeleton cards, distinct EMPTY vs NO RESULTS cards, inline error
/// and slow-network recovery banners, and Frost Blue receipt-style success toasts.
class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  int _selectedDayOffset = 0; // 0 = Today, 1 = Tomorrow, 2 = Custom Date
  DateTime? _customDate;
  bool _loadingCustomDate = false;
  String? _customDateError;
  String _selectedPitch = 'ALL';
  DateTime _now = DateTime.now();
  Timer? _clockTimer;
  Timer? _slowSyncTimer;
  Timer? _slowTimeoutTimer;
  int _slowSyncStage = 0; // 0 = normal, 1 = slow (>=3s), 2 = timeout (>=10s)
  DateTime? _lastBackPressedAt;
  bool _updateChecked = false;
  bool _dismissedSyncError = false;

  @override
  void initState() {
    super.initState();
    _clockTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) {
        setState(() => _now = DateTime.now());
      }
    });

    WidgetsBinding.instance.addPostFrameCallback((_) {
      _runWithSlowTracking(() =>
          ref.read(syncCoordinatorProvider.notifier).flushAndRefresh());
      _checkAppUpdateOnce();
    });
  }

  @override
  void dispose() {
    _clockTimer?.cancel();
    _cancelSlowTimers();
    super.dispose();
  }

  void _cancelSlowTimers() {
    _slowSyncTimer?.cancel();
    _slowSyncTimer = null;
    _slowTimeoutTimer?.cancel();
    _slowTimeoutTimer = null;
  }

  Future<void> _runWithSlowTracking(Future<void> Function() task) async {
    _cancelSlowTimers();
    if (mounted) setState(() => _slowSyncStage = 0);
    _slowSyncTimer = Timer(const Duration(seconds: 3), () {
      if (mounted) setState(() => _slowSyncStage = 1);
    });
    _slowTimeoutTimer = Timer(const Duration(seconds: 10), () {
      if (mounted) setState(() => _slowSyncStage = 2);
    });
    try {
      await task();
    } finally {
      _cancelSlowTimers();
      if (mounted) setState(() => _slowSyncStage = 0);
    }
  }

  Future<void> _checkAppUpdateOnce() async {
    if (_updateChecked) return;
    _updateChecked = true;
    final info = await ref.read(updateCheckerServiceProvider).checkForUpdate();
    if (!mounted || info == null) return;
    await showDialog<void>(
      context: context,
      barrierDismissible: !info.forceUpdate,
      builder: (_) => UpdateAvailableDialog(versionInfo: info),
    );
  }

  void _showFeedback(
    String message, {
    bool isError = false,
    bool isSuccess = false,
  }) {
    if (!mounted) return;
    final bg = isError
        ? AppTheme.dangerRed
        : (isSuccess ? AppTheme.brunswickGreen : AppTheme.obsidianBlack);
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          backgroundColor: bg,
          duration: const Duration(seconds: 3),
          content: Row(
            children: [
              Icon(
                isError
                    ? Icons.error_outline_rounded
                    : (isSuccess
                        ? Icons.check_circle_rounded
                        : Icons.info_outline_rounded),
                size: 18,
                color: isSuccess ? AppTheme.frostBlue : Colors.white,
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  message,
                  style: const TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w500,
                    color: Colors.white,
                    fontFeatures: AppTheme.tabularFigures,
                  ),
                ),
              ),
            ],
          ),
        ),
      );
  }

  Future<void> _pickCustomDate() async {
    final now = DateTime.now();
    final initial = _customDate ?? now;
    final picked = await showDatePicker(
      context: context,
      initialDate: initial,
      firstDate: now.subtract(const Duration(days: 30)),
      lastDate: now.add(const Duration(days: 90)),
    );
    if (picked == null || !mounted) return;
    setState(() {
      _customDate = picked;
      _selectedDayOffset = 2;
      _loadingCustomDate = true;
      _customDateError = null;
    });
    final turfId = ref.read(authControllerProvider).session?.turfId;
    if (turfId != null && turfId.isNotEmpty) {
      try {
        await _runWithSlowTracking(() =>
            ref.read(slotRepositoryProvider).fetchSlotsForDate(turfId, picked));
      } catch (_) {
        if (mounted) {
          setState(() {
            _customDateError =
                'Could not fetch live slots for ${DateFormat('d MMM').format(picked)}. Showing cached schedule safely.';
          });
        }
      } finally {
        if (mounted) {
          setState(() => _loadingCustomDate = false);
        }
      }
    } else if (mounted) {
      setState(() => _loadingCustomDate = false);
    }
  }

  Future<void> _refreshCurrentView() async {
    setState(() {
      _dismissedSyncError = false;
      _customDateError = null;
    });
    await _runWithSlowTracking(() async {
      await ref.read(syncCoordinatorProvider.notifier).flushAndRefresh();
      if (_selectedDayOffset == 2 && _customDate != null) {
        final turfId = ref.read(authControllerProvider).session?.turfId;
        if (turfId != null && turfId.isNotEmpty) {
          try {
            await ref
                .read(slotRepositoryProvider)
                .fetchSlotsForDate(turfId, _customDate!);
          } catch (_) {
            if (mounted) {
              setState(() {
                _customDateError =
                    'Could not refresh ${DateFormat('d MMM').format(_customDate!)}. Cached slots stay safe.';
              });
            }
          }
        }
      }
    });
  }

  Future<void> _openSlotInteraction(
    PitchSlot slot,
    bool isOnline,
    List<MapEntry<String, String>> availablePitches,
  ) async {
    if (slot.isOpen) {
      await showModalBottomSheet<void>(
        context: context,
        isScrollControlled: true,
        backgroundColor: Colors.white,
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
        ),
        builder: (_) => WalkInSheet(
          slot: slot,
          isOnline: isOnline,
          onSubmit: ({
            required String playerName,
            required String playerPhone,
            required double amount,
            required String paymentMode,
            double? cashAmount,
            double? upiAmount,
          }) async {
            final outcome = await ref.read(slotRepositoryProvider).createWalkIn(
                  slot: slot,
                  playerName: playerName,
                  playerPhone: playerPhone,
                  amountCollected: amount,
                  paymentMode: paymentMode,
                  cashAmount: cashAmount,
                  upiAmount: upiAmount,
                  isOnline: isOnline,
                );
            _showFeedback(outcome.message, isSuccess: true);
          },
        ),
      );
      return;
    }

    if (slot.isActionableBooking || slot.remainingHold(_now) != null) {
      await showModalBottomSheet<void>(
        context: context,
        isScrollControlled: true,
        backgroundColor: Colors.white,
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
        ),
        builder: (_) => BookingDetailSheet(
          slot: slot,
          availablePitches: availablePitches,
          onCheckIn: () async {
            final outcome = await ref.read(slotRepositoryProvider).checkIn(
                  slot: slot,
                  isOnline: isOnline,
                );
            _showFeedback(outcome.message, isSuccess: true);
          },
          onSettleBalance: (
            paymentMode,
            amount, {
            double? cashAmount,
            double? upiAmount,
          }) async {
            final outcome =
                await ref.read(slotRepositoryProvider).markBalancePaid(
                      slot: slot,
                      paymentMode: paymentMode,
                      amountCollected: amount,
                      cashAmount: cashAmount,
                      upiAmount: upiAmount,
                      isOnline: isOnline,
                    );
            _showFeedback(outcome.message, isSuccess: true);
          },
          onReleaseSlot: () async {
            final outcome = await ref.read(slotRepositoryProvider).releaseSlot(
                  slot: slot,
                  isOnline: isOnline,
                );
            _showFeedback(outcome.message, isSuccess: true);
          },
          onMarkNoShow: () async {
            final outcome = await ref.read(slotRepositoryProvider).markNoShow(
                  slot: slot,
                  isOnline: isOnline,
                );
            _showFeedback(outcome.message);
          },
          onReschedule: ({
            required DateTime newStartTime,
            required DateTime newEndTime,
            String? newGroundId,
          }) async {
            final outcome =
                await ref.read(slotRepositoryProvider).rescheduleSlot(
                      slot: slot,
                      newStartTime: newStartTime,
                      newEndTime: newEndTime,
                      newGroundId: newGroundId,
                    );
            _showFeedback(outcome.message, isSuccess: true);
          },
          onFetchAvailableSlots: (date) async {
            return ref
                .read(slotRepositoryProvider)
                .fetchSlotsForDate(slot.turfId, date);
          },
        ),
      );
    }
  }

  bool _isSameCalendarDay(DateTime a, DateTime b) {
    return a.year == b.year && a.month == b.month && a.day == b.day;
  }

  void _handlePopAttempt(bool didPop) {
    if (didPop) return;
    final now = DateTime.now();
    if (_lastBackPressedAt == null ||
        now.difference(_lastBackPressedAt!) > const Duration(seconds: 2)) {
      _lastBackPressedAt = now;
      _showFeedback('Press back again to exit BoxMyPitch');
      return;
    }
    SystemNavigator.pop();
  }

  @override
  Widget build(BuildContext context) {
    final authState = ref.watch(authControllerProvider);
    final syncState = ref.watch(syncCoordinatorProvider);
    final isOnline = ref.watch(connectivityStatusProvider).valueOrNull ?? true;
    final pendingCount = ref.watch(pendingOutboxCountProvider).valueOrNull ?? 0;
    final slotsAsync = ref.watch(cachedSlotsProvider);

    final allSlots = slotsAsync.valueOrNull ?? const <PitchSlot>[];
    final targetDate = _selectedDayOffset == 2 && _customDate != null
        ? DateTime(_customDate!.year, _customDate!.month, _customDate!.day)
        : DateTime(
            _now.year,
            _now.month,
            _now.day + _selectedDayOffset,
          );

    final daySlots = allSlots
        .where((slot) => _isSameCalendarDay(slot.startTime, targetDate))
        .toList();

    final pitches = <String>{'ALL'};
    final groundMap = <String, String>{};
    for (final slot in allSlots) {
      if (slot.pitchName.trim().isNotEmpty) {
        pitches.add(slot.pitchName.trim());
        groundMap[slot.groundId] = slot.pitchName.trim();
      }
    }
    final pitchList = pitches.toList();
    final availablePitches = groundMap.entries.toList();
    final effectivePitch =
        pitchList.contains(_selectedPitch) ? _selectedPitch : 'ALL';

    final filteredSlots = daySlots.where((slot) {
      return effectivePitch == 'ALL' || slot.pitchName.trim() == effectivePitch;
    }).toList();

    final sosOverdueSlots =
        allSlots.where((slot) => slot.isSosOverdue(_now)).toList();

    final isInitialLoading =
        (slotsAsync.isLoading && allSlots.isEmpty) ||
            (_loadingCustomDate && filteredSlots.isEmpty) ||
            (syncState.isRefreshing && allSlots.isEmpty);

    final activeError = _customDateError ??
        ((!_dismissedSyncError && syncState.lastSyncError != null && isOnline)
            ? 'Could not sync latest slots with BoxMyPitch server. Cached bookings stay safe.'
            : null);

    // Compact AppBar Online/Offline pill directly left of Refresh (no full-width banner)
    final pillBg = !isOnline
        ? AppTheme.amberSoftBg
        : (pendingCount > 0 ? AppTheme.amberSoftBg : AppTheme.frostBlue);
    final pillBorder = !isOnline
        ? const Color(0xFFFCD34D)
        : (pendingCount > 0
            ? const Color(0xFFFDE68A)
            : AppTheme.forestGreen.withValues(alpha: 0.3));
    final pillDot = !isOnline
        ? AppTheme.amberWarn
        : (pendingCount > 0 ? AppTheme.amberWarn : AppTheme.forestGreen);
    final pillTextColor = !isOnline
        ? AppTheme.amberText
        : (pendingCount > 0 ? AppTheme.amberText : AppTheme.brunswickGreen);
    final pillLabel = !isOnline
        ? (pendingCount > 0 ? 'Offline · $pendingCount Pending' : 'Offline')
        : (pendingCount > 0 ? '$pendingCount Pending Sync' : 'Online');

    final lastSyncedStr = syncState.lastSyncedAt != null
        ? DateFormat('h:mm a').format(syncState.lastSyncedAt!)
        : null;

    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) => _handlePopAttempt(didPop),
      child: Scaffold(
        backgroundColor: AppTheme.chalkWhite,
        appBar: AppBar(
          title: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text('BoxMyPitch Live Board'),
              if (authState.session != null)
                Text(
                  '${authState.session!.userName} • ${authState.session!.role}${lastSyncedStr != null ? ' • Synced $lastSyncedStr' : ''}',
                  style: const TextStyle(
                    fontSize: 11.5,
                    fontWeight: FontWeight.w500,
                    color: AppTheme.textSecondary,
                    fontFeatures: AppTheme.tabularFigures,
                  ),
                ),
            ],
          ),
          actions: [
            Center(
              child: InkWell(
                onTap: syncState.isRefreshing ? null : _refreshCurrentView,
                borderRadius: BorderRadius.circular(9999),
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 5,
                  ),
                  decoration: BoxDecoration(
                    color: pillBg,
                    borderRadius: BorderRadius.circular(9999),
                    border: Border.all(color: pillBorder),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Container(
                        width: 7,
                        height: 7,
                        decoration: BoxDecoration(
                          color: pillDot,
                          shape: BoxShape.circle,
                        ),
                      ),
                      const SizedBox(width: 5),
                      Text(
                        pillLabel,
                        style: TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                          color: pillTextColor,
                          fontFeatures: AppTheme.tabularFigures,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
            IconButton(
              tooltip: 'Refresh slots',
              onPressed: (syncState.isRefreshing || _loadingCustomDate)
                  ? null
                  : _refreshCurrentView,
              icon: (syncState.isRefreshing || _loadingCustomDate)
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                        color: AppTheme.forestGreen,
                      ),
                    )
                  : const Icon(Icons.refresh_rounded),
            ),
            IconButton(
              tooltip: 'Sign out',
              onPressed: () async {
                final confirmed = await showDialog<bool>(
                  context: context,
                  builder: (ctx) => AlertDialog(
                    title: const Text('Sign out?'),
                    content: Text(
                      pendingCount > 0
                          ? 'You have $pendingCount unsynced offline changes. Sign out anyway?'
                          : 'Sign out of BoxMyPitch Caretaker?',
                    ),
                    actions: [
                      TextButton(
                        onPressed: () => Navigator.of(ctx).pop(false),
                        child: const Text('Cancel'),
                      ),
                      FilledButton(
                        style: FilledButton.styleFrom(
                          backgroundColor: AppTheme.dangerRed,
                          minimumSize: const Size(96, 44),
                        ),
                        onPressed: () => Navigator.of(ctx).pop(true),
                        child: const Text('Sign Out'),
                      ),
                    ],
                  ),
                );
                if (confirmed == true) {
                  await ref.read(authControllerProvider.notifier).logout();
                }
              },
              icon: const Icon(Icons.logout_rounded),
            ),
          ],
        ),
        body: SafeArea(
          top: false,
          child: Column(
            children: [
              SosEscalationBanner(
                overdueSlots: sosOverdueSlots,
                now: _now,
                onCheckIn: (slot) async {
                  try {
                    final outcome =
                        await ref.read(slotRepositoryProvider).checkIn(
                              slot: slot,
                              isOnline: isOnline,
                            );
                    _showFeedback(outcome.message, isSuccess: true);
                  } catch (e) {
                    _showFeedback(
                      e.toString().replaceFirst('Exception: ', ''),
                      isError: true,
                    );
                  }
                },
                onMarkNoShow: (slot) async {
                  try {
                    final outcome =
                        await ref.read(slotRepositoryProvider).markNoShow(
                              slot: slot,
                              isOnline: isOnline,
                            );
                    _showFeedback(outcome.message);
                  } catch (e) {
                    _showFeedback(
                      e.toString().replaceFirst('Exception: ', ''),
                      isError: true,
                    );
                  }
                },
              ),

              // State 5: Slow network stepped progress notice
              if ((syncState.isRefreshing || _loadingCustomDate) &&
                  _slowSyncStage > 0)
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 10, 16, 0),
                  child: Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: AppTheme.amberSoftBg,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: const Color(0xFFFCD34D)),
                    ),
                    child: Row(
                      children: [
                        const Icon(
                          Icons.schedule_rounded,
                          size: 18,
                          color: AppTheme.amberText,
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                _slowSyncStage == 2
                                    ? 'Sync taking longer than usual'
                                    : 'Connecting → Syncing → Confirming',
                                style: const TextStyle(
                                  fontSize: 12.5,
                                  fontWeight: FontWeight.w700,
                                  color: AppTheme.amberText,
                                ),
                              ),
                              const Text(
                                'Showing your cached schedule safely while syncing.',
                                style: TextStyle(
                                  fontSize: 11.5,
                                  color: AppTheme.amberText,
                                ),
                              ),
                            ],
                          ),
                        ),
                        if (_slowSyncStage == 2)
                          TextButton(
                            onPressed: _refreshCurrentView,
                            child: const Text(
                              'Retry',
                              style: TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w700,
                                color: AppTheme.brunswickGreen,
                              ),
                            ),
                          ),
                      ],
                    ),
                  ),
                ),

              // State 3: Inline Bordered Error Alert
              if (activeError != null)
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 10, 16, 0),
                  child: Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: AppTheme.dangerSoftBg,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: const Color(0xFFFECACA)),
                    ),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(
                          Icons.error_outline_rounded,
                          size: 18,
                          color: AppTheme.dangerRed,
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                activeError,
                                style: const TextStyle(
                                  fontSize: 12.5,
                                  fontWeight: FontWeight.w600,
                                  color: Color(0xFF991B1B),
                                ),
                              ),
                              const SizedBox(height: 6),
                              Wrap(
                                spacing: 14,
                                children: [
                                  GestureDetector(
                                    onTap: _refreshCurrentView,
                                    child: const Text(
                                      'Retry',
                                      style: TextStyle(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w700,
                                        color: AppTheme.forestGreen,
                                        decoration: TextDecoration.underline,
                                      ),
                                    ),
                                  ),
                                  GestureDetector(
                                    onTap: () => setState(() {
                                      _dismissedSyncError = true;
                                      _customDateError = null;
                                    }),
                                    child: const Text(
                                      'Keep Cached View',
                                      style: TextStyle(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w600,
                                        color: AppTheme.textSecondary,
                                        decoration: TextDecoration.underline,
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                ),

              // 3-Option Date Switcher (Today / Tomorrow / Select Date)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 6),
                child: Row(
                  children: [
                    Expanded(
                      child: SegmentedButton<int>(
                        showSelectedIcon: false,
                        segments: [
                          const ButtonSegment<int>(
                            value: 0,
                            label: Text('Today'),
                          ),
                          const ButtonSegment<int>(
                            value: 1,
                            label: Text('Tomorrow'),
                          ),
                          ButtonSegment<int>(
                            value: 2,
                            icon: const Icon(
                              Icons.calendar_month_rounded,
                              size: 16,
                            ),
                            label: Text(
                              _selectedDayOffset == 2 && _customDate != null
                                  ? DateFormat('d MMM').format(_customDate!)
                                  : 'Select Date',
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontFeatures: AppTheme.tabularFigures,
                              ),
                            ),
                          ),
                        ],
                        selected: {_selectedDayOffset},
                        onSelectionChanged: (selection) {
                          final next = selection.first;
                          if (next == 2) {
                            _pickCustomDate();
                          } else {
                            setState(() => _selectedDayOffset = next);
                          }
                        },
                      ),
                    ),
                    if (_selectedDayOffset == 2) ...[
                      const SizedBox(width: 6),
                      IconButton(
                        tooltip: 'Pick another date',
                        onPressed: _pickCustomDate,
                        icon: const Icon(
                          Icons.edit_calendar_rounded,
                          size: 20,
                          color: AppTheme.brunswickGreen,
                        ),
                      ),
                    ],
                  ],
                ),
              ),

              SizedBox(
                height: 46,
                child: ListView.separated(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  scrollDirection: Axis.horizontal,
                  itemCount: pitchList.length,
                  separatorBuilder: (_, __) => const SizedBox(width: 8),
                  itemBuilder: (context, index) {
                    final pitch = pitchList[index];
                    final selected = pitch == effectivePitch;
                    return ChoiceChip(
                      label: Text(pitch == 'ALL' ? 'All Pitches' : pitch),
                      selected: selected,
                      onSelected: (_) => setState(() => _selectedPitch = pitch),
                    );
                  },
                ),
              ),
              const SizedBox(height: 4),
              Expanded(
                child: RefreshIndicator(
                  color: AppTheme.forestGreen,
                  onRefresh: _refreshCurrentView,
                  child: isInitialLoading
                      // State 2: Layout-matching skeleton grid (no full-screen blocking spinner)
                      ? GridView.builder(
                          physics: const AlwaysScrollableScrollPhysics(),
                          padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
                          gridDelegate:
                              const SliverGridDelegateWithFixedCrossAxisCount(
                            crossAxisCount: 2,
                            mainAxisSpacing: 12,
                            crossAxisSpacing: 12,
                            childAspectRatio: 1.05,
                          ),
                          itemCount: 6,
                          itemBuilder: (_, __) => const _SlotCardSkeleton(),
                        )
                      : filteredSlots.isEmpty
                          ? ListView(
                              physics: const AlwaysScrollableScrollPhysics(),
                              padding: const EdgeInsets.all(20),
                              children: [
                                const SizedBox(height: 36),
                                // Distinguish State 6 (NO RESULTS) vs State 1 (EMPTY)
                                if (effectivePitch != 'ALL' &&
                                    daySlots.isNotEmpty)
                                  _StatusEmptyCard(
                                    icon: Icons.filter_alt_off_outlined,
                                    title:
                                        "No slots found for '$effectivePitch'",
                                    subtitle:
                                        'No pitch slots matched $effectivePitch on ${DateFormat('EEE, d MMM').format(targetDate)}. Switch back to All Pitches to see every open slot.',
                                    ctaLabel: 'Show All Pitches',
                                    onCta: () =>
                                        setState(() => _selectedPitch = 'ALL'),
                                  )
                                else
                                  _StatusEmptyCard(
                                    icon: Icons.calendar_today_outlined,
                                    title:
                                        'No slots scheduled for ${DateFormat('EEE, d MMM').format(targetDate)}',
                                    subtitle: isOnline
                                        ? 'No slots are loaded yet for this day. Refresh to fetch live availability from BoxMyPitch.'
                                        : 'You are offline and no slots are cached for this date. Reconnect to sync the live schedule.',
                                    ctaLabel: 'Refresh Schedule',
                                    onCta: _refreshCurrentView,
                                  ),
                              ],
                            )
                          : GridView.builder(
                              physics: const AlwaysScrollableScrollPhysics(),
                              padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
                              gridDelegate:
                                  const SliverGridDelegateWithFixedCrossAxisCount(
                                crossAxisCount: 2,
                                mainAxisSpacing: 12,
                                crossAxisSpacing: 12,
                                childAspectRatio: 1.05,
                              ),
                              itemCount: filteredSlots.length,
                              itemBuilder: (context, index) {
                                final slot = filteredSlots[index];
                                return SlotCard(
                                  slot: slot,
                                  now: _now,
                                  onTap: () => _openSlotInteraction(
                                    slot,
                                    isOnline,
                                    availablePitches,
                                  ),
                                );
                              },
                            ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SlotCardSkeleton extends StatelessWidget {
  const _SlotCardSkeleton();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(13),
      decoration: BoxDecoration(
        color: AppTheme.cardSurface,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: AppTheme.borderSubtle),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Container(
            height: 14,
            width: 96,
            decoration: BoxDecoration(
              color: AppTheme.cardMuted,
              borderRadius: BorderRadius.circular(6),
            ),
          ),
          Container(
            height: 12,
            width: 72,
            decoration: BoxDecoration(
              color: AppTheme.cardMuted,
              borderRadius: BorderRadius.circular(6),
            ),
          ),
          Container(
            height: 16,
            width: double.infinity,
            decoration: BoxDecoration(
              color: AppTheme.cardMuted,
              borderRadius: BorderRadius.circular(6),
            ),
          ),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Container(
                height: 22,
                width: 56,
                decoration: BoxDecoration(
                  color: AppTheme.frostBlue.withValues(alpha: 0.7),
                  borderRadius: BorderRadius.circular(8),
                ),
              ),
              Container(
                height: 14,
                width: 44,
                decoration: BoxDecoration(
                  color: AppTheme.cardMuted,
                  borderRadius: BorderRadius.circular(6),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _StatusEmptyCard extends StatelessWidget {
  const _StatusEmptyCard({
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.ctaLabel,
    required this.onCta,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final String ctaLabel;
  final VoidCallback onCta;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: AppTheme.cardSurface,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: AppTheme.borderSubtle),
      ),
      child: Column(
        children: [
          Container(
            width: 52,
            height: 52,
            decoration: const BoxDecoration(
              color: AppTheme.frostBlue,
              shape: BoxShape.circle,
            ),
            child: Icon(
              icon,
              size: 26,
              color: AppTheme.forestGreen,
            ),
          ),
          const SizedBox(height: 14),
          Text(
            title,
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w700,
              color: AppTheme.obsidianBlack,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            subtitle,
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontSize: 13,
              color: AppTheme.textSecondary,
              height: 1.4,
            ),
          ),
          const SizedBox(height: 18),
          FilledButton(
            onPressed: onCta,
            child: Text(ctaLabel),
          ),
        ],
      ),
    );
  }
}
