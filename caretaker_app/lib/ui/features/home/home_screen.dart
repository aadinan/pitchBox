import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../../core/theme/app_theme.dart';
import '../../../data/services/slot_websocket_service.dart';
import '../../../domain/models/pitch_slot.dart';
import '../../providers/app_providers.dart';
import '../updates/update_available_dialog.dart';
import 'widgets/booking_detail_sheet.dart';
import 'widgets/slot_card.dart';
import 'widgets/sos_escalation_banner.dart';
import 'widgets/sync_status_banner.dart';
import 'widgets/walk_in_sheet.dart';

/// Live Slot Grid Home Screen for ground staff.
/// Features Today/Tomorrow switcher, Pitch filter pills, persistent sync status banner,
/// sticky SOS escalation alert, 10m live hold countdown, double-tap hardware back guard,
/// and non-blocking startup update checker.
class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  int _selectedDayOffset = 0; // 0 = Today, 1 = Tomorrow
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

  Future<void> _openSlotInteraction(PitchSlot slot, bool isOnline) async {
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
          }) async {
            final outcome = await ref.read(slotRepositoryProvider).createWalkIn(
                  slot: slot,
                  playerName: playerName,
                  playerPhone: playerPhone,
                  amountCollected: amount,
                  paymentMode: paymentMode,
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
          onCheckIn: () async {
            final outcome = await ref.read(slotRepositoryProvider).checkIn(
                  slot: slot,
                  isOnline: isOnline,
                );
            _showFeedback(outcome.message);
          },
          onSettleBalance: (paymentMode, amount) async {
            final outcome =
                await ref.read(slotRepositoryProvider).markBalancePaid(
                      slot: slot,
                      paymentMode: paymentMode,
                      amountCollected: amount,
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
    final wsState = ref.watch(wsConnectionStateProvider).valueOrNull ??
        WsConnectionState.disconnected;
    final slotsAsync = ref.watch(cachedSlotsProvider);

    final allSlots = slotsAsync.valueOrNull ?? const <PitchSlot>[];
    final targetDate = DateTime(
      _now.year,
      _now.month,
      _now.day + _selectedDayOffset,
    );

    final pitches = <String>{'ALL'};
    for (final slot in allSlots) {
      if (slot.pitchName.trim().isNotEmpty) {
        pitches.add(slot.pitchName.trim());
      }
    }
    final pitchList = pitches.toList();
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
            IconButton(
              tooltip: 'Refresh slots',
              onPressed: syncState.isRefreshing
                  ? null
                  : () => ref
                      .read(syncCoordinatorProvider.notifier)
                      .flushAndRefresh(),
              icon: syncState.isRefreshing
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
              SyncStatusBanner(
                isOnline: isOnline,
                wsState: wsState,
                pendingCount: pendingCount,
                isSyncing: syncState.isRefreshing || syncState.isFlushingOutbox,
                onSyncTap: () => ref
                    .read(syncCoordinatorProvider.notifier)
                    .flushAndRefresh(),
              ),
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
                        segments: [
                          ButtonSegment<int>(
                            value: 0,
                            label: Text(
                              'Today (${DateFormat('d MMM').format(_now)})',
                            ),
                          ),
                          ButtonSegment<int>(
                            value: 1,
                            label: Text(
                              'Tomorrow (${DateFormat('d MMM').format(_now.add(const Duration(days: 1)))})',
                            ),
                          ),
                        ],
                        selected: {_selectedDayOffset},
                        onSelectionChanged: (selection) {
                          setState(() => _selectedDayOffset = selection.first);
                        },
                      ),
                    ),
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
                  onRefresh: () => ref
                      .read(syncCoordinatorProvider.notifier)
                      .flushAndRefresh(),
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
                              syncState.isRefreshing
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
                              onTap: () => _openSlotInteraction(slot, isOnline),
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
