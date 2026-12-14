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
/// double-tap hardware back guard, and non-blocking startup update checker.
class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  int _selectedDayOffset = 0; // 0 = Today, 1 = Tomorrow, 2 = Custom Date
  DateTime? _customDate;
  bool _loadingCustomDate = false;
  String _selectedPitch = 'ALL';
  DateTime _now = DateTime.now();
  Timer? _clockTimer;
  DateTime? _lastBackPressedAt;
  bool _updateChecked = false;

  @override
  void initState() {
    super.initState();
    // 1-second ticker drives live Held 10m countdowns and SOS kickoff+5m checks.
    _clockTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) {
        setState(() => _now = DateTime.now());
      }
    });

    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(syncCoordinatorProvider.notifier).flushAndRefresh();
      _checkAppUpdateOnce();
    });
  }

  @override
  void dispose() {
    _clockTimer?.cancel();
    super.dispose();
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

  void _showFeedback(String message, {bool isError = false}) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          content: Text(message),
          backgroundColor: isError ? AppTheme.dangerRed : AppTheme.inkPrimary,
          duration: const Duration(seconds: 2),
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
    });
    final turfId = ref.read(authControllerProvider).session?.turfId;
    if (turfId != null && turfId.isNotEmpty) {
      try {
        await ref.read(slotRepositoryProvider).fetchSlotsForDate(turfId, picked);
      } catch (e) {
        _showFeedback('Offline: showing cached slots for ${DateFormat('d MMM').format(picked)}');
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
    await ref.read(syncCoordinatorProvider.notifier).flushAndRefresh();
    if (_selectedDayOffset == 2 && _customDate != null) {
      final turfId = ref.read(authControllerProvider).session?.turfId;
      if (turfId != null && turfId.isNotEmpty) {
        try {
          await ref
              .read(slotRepositoryProvider)
              .fetchSlotsForDate(turfId, _customDate!);
        } catch (_) {}
      }
    }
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
            _showFeedback(outcome.message);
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
            _showFeedback(outcome.message);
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
            _showFeedback(outcome.message);
          },
          onReleaseSlot: () async {
            final outcome = await ref.read(slotRepositoryProvider).releaseSlot(
                  slot: slot,
                  isOnline: isOnline,
                );
            _showFeedback(outcome.message);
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
            _showFeedback(outcome.message);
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

    final filteredSlots = allSlots.where((slot) {
      final matchesDay = _isSameCalendarDay(slot.startTime, targetDate);
      final matchesPitch =
          effectivePitch == 'ALL' || slot.pitchName.trim() == effectivePitch;
      return matchesDay && matchesPitch;
    }).toList();

    final sosOverdueSlots =
        allSlots.where((slot) => slot.isSosOverdue(_now)).toList();

    final pillBg = !isOnline
        ? const Color(0xFFFEF2F2)
        : (pendingCount > 0
            ? const Color(0xFFFFFBEB)
            : const Color(0xFFECFDF5));
    final pillBorder = !isOnline
        ? const Color(0xFFFECACA)
        : (pendingCount > 0
            ? const Color(0xFFFDE68A)
            : const Color(0xFFA7F3D0));
    final pillDot = !isOnline
        ? AppTheme.dangerRed
        : (pendingCount > 0 ? AppTheme.amberWarn : AppTheme.emeraldPrimary);
    final pillTextColor = !isOnline
        ? const Color(0xFF991B1B)
        : (pendingCount > 0
            ? const Color(0xFF92400E)
            : AppTheme.emeraldDark);
    final pillLabel = !isOnline
        ? (pendingCount > 0 ? 'Offline ($pendingCount)' : 'Offline')
        : (pendingCount > 0 ? 'Online ($pendingCount)' : 'Online');

    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) => _handlePopAttempt(didPop),
      child: Scaffold(
        backgroundColor: AppTheme.slateBg,
        appBar: AppBar(
          title: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text('BoxMyPitch Live Board'),
              if (authState.session != null)
                Text(
                  '${authState.session!.userName} • ${authState.session!.role}',
                  style: const TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w500,
                    color: AppTheme.inkSecondary,
                  ),
                ),
            ],
          ),
          actions: [
            Center(
              child: InkWell(
                onTap: syncState.isRefreshing ? null : _refreshCurrentView,
                borderRadius: BorderRadius.circular(99),
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 9,
                    vertical: 5,
                  ),
                  decoration: BoxDecoration(
                    color: pillBg,
                    borderRadius: BorderRadius.circular(99),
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
                          fontSize: 11.5,
                          fontWeight: FontWeight.w700,
                          color: pillTextColor,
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
                      child: CircularProgressIndicator(strokeWidth: 2),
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
                          minimumSize: const Size(96, 42),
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
                    _showFeedback(outcome.message);
                  } catch (e) {
                    _showFeedback(e.toString(), isError: true);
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
                    _showFeedback(e.toString(), isError: true);
                  }
                },
              ),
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
                          color: AppTheme.emeraldDark,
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
                  onRefresh: _refreshCurrentView,
                  child: filteredSlots.isEmpty
                      ? ListView(
                          physics: const AlwaysScrollableScrollPhysics(),
                          padding: const EdgeInsets.all(32),
                          children: [
                            const SizedBox(height: 48),
                            Icon(
                              Icons.calendar_today_outlined,
                              size: 44,
                              color: AppTheme.inkSecondary.withValues(alpha: 0.5),
                            ),
                            const SizedBox(height: 14),
                            Text(
                              (syncState.isRefreshing || _loadingCustomDate)
                                  ? 'Loading live pitch schedule...'
                                  : 'No slots cached for ${DateFormat('EEE, d MMM').format(targetDate)}.',
                              textAlign: TextAlign.center,
                              style: const TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.w600,
                                color: AppTheme.inkSecondary,
                              ),
                            ),
                            const SizedBox(height: 8),
                            const Text(
                              'Pull down to refresh from api.boxmypitch.in.',
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                fontSize: 13,
                                color: AppTheme.inkSecondary,
                              ),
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
