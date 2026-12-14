import 'dart:async';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../data/local/app_database.dart';
import '../../data/repositories/auth_repository.dart';
import '../../data/repositories/outbox_sync_repository.dart';
import '../../data/repositories/slot_repository.dart';
import '../../data/services/api_client.dart';
import '../../data/services/secure_auth_storage.dart';
import '../../data/services/slot_websocket_service.dart';
import '../../data/services/update_checker_service.dart';
import '../../domain/models/auth_session.dart';
import '../../domain/models/pitch_slot.dart';

// -----------------------------------------------------------------------------
// Core Singletons
// -----------------------------------------------------------------------------

final appDatabaseProvider = Provider<AppDatabase>((ref) {
  final db = AppDatabase();
  ref.onDispose(db.close);
  return db;
});

final secureAuthStorageProvider = Provider<SecureAuthStorage>((ref) {
  return SecureAuthStorage();
});

final connectivityProvider = Provider<Connectivity>((ref) => Connectivity());

// -----------------------------------------------------------------------------
// Auth State & Controller
// -----------------------------------------------------------------------------

class AuthState {
  const AuthState({
    required this.isInitialized,
    this.session,
    this.isSubmitting = false,
    this.errorMessage,
  });

  final bool isInitialized;
  final AuthSession? session;
  final bool isSubmitting;
  final String? errorMessage;

  bool get isAuthenticated => session != null && session!.isValid;

  AuthState copyWith({
    bool? isInitialized,
    AuthSession? session,
    bool clearSession = false,
    bool? isSubmitting,
    String? errorMessage,
    bool clearError = false,
  }) {
    return AuthState(
      isInitialized: isInitialized ?? this.isInitialized,
      session: clearSession ? null : (session ?? this.session),
      isSubmitting: isSubmitting ?? this.isSubmitting,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}

class AuthController extends StateNotifier<AuthState> {
  AuthController(this._repository)
      : super(const AuthState(isInitialized: false)) {
    _restore();
  }

  final AuthRepository _repository;

  Future<void> _restore() async {
    try {
      final restored = await _repository.restoreSession();
      state = AuthState(
        isInitialized: true,
        session: restored,
      );
    } catch (_) {
      state = const AuthState(isInitialized: true);
    }
  }

  Future<bool> login({
    required String mobile,
    required String password,
    bool trustedDevice = true,
  }) async {
    state = state.copyWith(isSubmitting: true, clearError: true);
    try {
      final session = await _repository.login(
        mobile: mobile,
        password: password,
        trustedDevice: trustedDevice,
      );
      state = AuthState(
        isInitialized: true,
        session: session,
      );
      return true;
    } on AuthException catch (e) {
      state = state.copyWith(
        isSubmitting: false,
        errorMessage: e.message,
      );
      return false;
    } catch (_) {
      state = state.copyWith(
        isSubmitting: false,
        errorMessage: 'Unable to sign in. Please try again.',
      );
      return false;
    }
  }

  Future<void> logout() async {
    await _repository.logout();
    state = const AuthState(isInitialized: true);
  }

  Future<void> handleUnauthorized() async {
    if (!state.isAuthenticated) return;
    await _repository.logout();
    state = const AuthState(
      isInitialized: true,
      errorMessage: 'Session expired. Please sign in again.',
    );
  }
}

final Provider<ApiClient> apiClientProvider = Provider<ApiClient>((ref) {
  final storage = ref.watch(secureAuthStorageProvider);
  return ApiClient(
    tokenProvider: storage.readToken,
    onUnauthorized: () {
      ref.read(authControllerProvider.notifier).handleUnauthorized();
    },
  );
});

final Provider<AuthRepository> authRepositoryProvider =
    Provider<AuthRepository>((ref) {
  return AuthRepository(
    apiClient: ref.watch(apiClientProvider),
    storage: ref.watch(secureAuthStorageProvider),
  );
});

final StateNotifierProvider<AuthController, AuthState> authControllerProvider =
    StateNotifierProvider<AuthController, AuthState>((ref) {
  return AuthController(ref.watch(authRepositoryProvider));
});

// -----------------------------------------------------------------------------
// Repositories & Realtime Services
// -----------------------------------------------------------------------------

final outboxSyncRepositoryProvider = Provider<OutboxSyncRepository>((ref) {
  final db = ref.watch(appDatabaseProvider);
  final api = ref.watch(apiClientProvider);
  return OutboxSyncRepository(
    db: db,
    executor: ApiOutboxMutationExecutor(api),
  );
});

final slotRepositoryProvider = Provider<SlotRepository>((ref) {
  return SlotRepository(
    db: ref.watch(appDatabaseProvider),
    apiClient: ref.watch(apiClientProvider),
    outboxRepository: ref.watch(outboxSyncRepositoryProvider),
  );
});

final slotWebSocketServiceProvider = Provider<SlotWebSocketService>((ref) {
  final service = SlotWebSocketService();
  ref.onDispose(service.dispose);
  return service;
});

final updateCheckerServiceProvider = Provider<UpdateCheckerService>((ref) {
  return UpdateCheckerService(apiClient: ref.watch(apiClientProvider));
});

// -----------------------------------------------------------------------------
// Reactive Streams (Connectivity, Outbox Count, WebSocket State, Cached Slots)
// -----------------------------------------------------------------------------

bool hasNetworkConnection(List<ConnectivityResult> results) {
  return results.any((r) => r != ConnectivityResult.none);
}

final connectivityStatusProvider = StreamProvider<bool>((ref) async* {
  final connectivity = ref.watch(connectivityProvider);
  try {
    final initial = await connectivity.checkConnectivity();
    yield hasNetworkConnection(initial);
  } catch (_) {
    yield true;
  }
  await for (final results in connectivity.onConnectivityChanged) {
    yield hasNetworkConnection(results);
  }
});

final pendingOutboxCountProvider = StreamProvider<int>((ref) {
  return ref.watch(outboxSyncRepositoryProvider).watchPendingCount();
});

final wsConnectionStateProvider = StreamProvider<WsConnectionState>((ref) async* {
  final ws = ref.watch(slotWebSocketServiceProvider);
  yield ws.currentState;
  yield* ws.connectionState;
});

final cachedSlotsProvider = StreamProvider<List<PitchSlot>>((ref) {
  final session = ref.watch(authControllerProvider).session;
  if (session == null || !session.isValid) {
    return Stream.value(const <PitchSlot>[]);
  }
  return ref.watch(slotRepositoryProvider).watchSlots(session.turfId);
});

// -----------------------------------------------------------------------------
// Sync Coordinator (Connectivity + Lifecycle + WebSocket + Outbox Flush)
// -----------------------------------------------------------------------------

class SyncUiState {
  const SyncUiState({
    this.isRefreshing = false,
    this.isFlushingOutbox = false,
    this.lastSyncedAt,
    this.lastSyncError,
  });

  final bool isRefreshing;
  final bool isFlushingOutbox;
  final DateTime? lastSyncedAt;
  final String? lastSyncError;

  SyncUiState copyWith({
    bool? isRefreshing,
    bool? isFlushingOutbox,
    DateTime? lastSyncedAt,
    String? lastSyncError,
    bool clearError = false,
  }) {
    return SyncUiState(
      isRefreshing: isRefreshing ?? this.isRefreshing,
      isFlushingOutbox: isFlushingOutbox ?? this.isFlushingOutbox,
      lastSyncedAt: lastSyncedAt ?? this.lastSyncedAt,
      lastSyncError: clearError ? null : (lastSyncError ?? this.lastSyncError),
    );
  }
}

class SyncCoordinator extends StateNotifier<SyncUiState> {
  SyncCoordinator(this._ref) : super(const SyncUiState()) {
    _startListeners();
  }

  final Ref _ref;
  StreamSubscription<List<ConnectivityResult>>? _connSub;
  StreamSubscription<Map<String, dynamic>>? _wsSub;
  String? _activeTurfId;
  bool _isOnline = true;

  void _startListeners() {
    final connectivity = _ref.read(connectivityProvider);
    connectivity.checkConnectivity().then((results) {
      _isOnline = hasNetworkConnection(results);
      _syncForCurrentSession();
    }).catchError((_) {});

    _connSub = connectivity.onConnectivityChanged.listen((results) {
      final onlineNow = hasNetworkConnection(results);
      final restored = onlineNow && !_isOnline;
      _isOnline = onlineNow;

      final ws = _ref.read(slotWebSocketServiceProvider);
      if (!onlineNow) {
        ws.disconnect();
      } else {
        if (restored) {
          _onNetworkRestored();
        } else {
          ws.reconnectNow();
        }
      }
    });

    final ws = _ref.read(slotWebSocketServiceProvider);
    _wsSub = ws.events.listen(_handleWsEvent);

    _ref.listen<AuthState>(authControllerProvider, (prev, next) {
      final prevTurf = prev?.session?.turfId;
      final nextTurf = next.session?.turfId;
      if (next.isAuthenticated && nextTurf != null) {
        if (prevTurf != nextTurf || _activeTurfId != nextTurf) {
          _activeTurfId = nextTurf;
          _syncForCurrentSession();
        }
      } else {
        _activeTurfId = null;
        _ref.read(slotWebSocketServiceProvider).disconnect();
      }
    });
  }

  Future<void> _syncForCurrentSession() async {
    final session = _ref.read(authControllerProvider).session;
    if (session == null || !session.isValid) return;
    _activeTurfId = session.turfId;

    if (_isOnline) {
      _ref.read(slotWebSocketServiceProvider).connect(
            turfId: session.turfId,
            token: session.accessToken,
          );
      await flushAndRefresh();
    }
  }

  Future<void> _onNetworkRestored() async {
    final session = _ref.read(authControllerProvider).session;
    if (session == null || !session.isValid) return;

    _ref.read(slotWebSocketServiceProvider).connect(
          turfId: session.turfId,
          token: session.accessToken,
        );
    await flushAndRefresh();
  }

  /// Triggered when app returns to foreground (`AppLifecycleState.resumed`).
  Future<void> onAppResumed() async {
    final session = _ref.read(authControllerProvider).session;
    if (session == null || !session.isValid) return;
    if (!_isOnline) return;

    _ref.read(slotWebSocketServiceProvider).reconnectNow();
    await flushAndRefresh();
  }

  Future<void> flushAndRefresh() async {
    final session = _ref.read(authControllerProvider).session;
    if (session == null || !session.isValid) return;

    state = state.copyWith(
      isRefreshing: true,
      isFlushingOutbox: true,
      clearError: true,
    );

    try {
      await _ref.read(outboxSyncRepositoryProvider).flushPending();
      await _ref
          .read(slotRepositoryProvider)
          .refreshTodayAndTomorrow(session.turfId);
      state = state.copyWith(
        isRefreshing: false,
        isFlushingOutbox: false,
        lastSyncedAt: DateTime.now(),
        clearError: true,
      );
    } catch (e) {
      state = state.copyWith(
        isRefreshing: false,
        isFlushingOutbox: false,
        lastSyncError: e.toString(),
      );
    }
  }

  Future<void> _handleWsEvent(Map<String, dynamic> event) async {
    final turfId = _activeTurfId;
    if (turfId == null || turfId.isEmpty) return;

    final applied =
        await _ref.read(slotRepositoryProvider).applyWebSocketEvent(turfId, event);
    if (!applied && _isOnline) {
      await _ref.read(slotRepositoryProvider).refreshTodayAndTomorrow(turfId);
    }
  }

  @override
  void dispose() {
    _connSub?.cancel();
    _wsSub?.cancel();
    super.dispose();
  }
}

final syncCoordinatorProvider =
    StateNotifierProvider<SyncCoordinator, SyncUiState>((ref) {
  return SyncCoordinator(ref);
});
