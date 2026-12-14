import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;

import 'package:web_socket_channel/web_socket_channel.dart';

import '../../core/config/app_config.dart';

/// Connection state emitted by [SlotWebSocketService].
enum WsConnectionState {
  disconnected,
  connecting,
  connected,
}

/// Real-time WebSocket client for `/ws/slots/{turf_id}` with automatic ping/pong
/// heartbeat, exponential-backoff reconnect, and fallback to `/api/v1/crm/ws/{turf_id}`.
class SlotWebSocketService {
  SlotWebSocketService({
    WebSocketChannel Function(Uri uri)? channelFactory,
    Duration pingInterval = AppConfig.wsPingInterval,
  })  : _channelFactory = channelFactory ?? WebSocketChannel.connect,
        _pingInterval = pingInterval;

  final WebSocketChannel Function(Uri uri) _channelFactory;
  final Duration _pingInterval;

  final _eventsController = StreamController<Map<String, dynamic>>.broadcast();
  final _stateController = StreamController<WsConnectionState>.broadcast();

  Stream<Map<String, dynamic>> get events => _eventsController.stream;
  Stream<WsConnectionState> get connectionState => _stateController.stream;

  WsConnectionState _currentState = WsConnectionState.disconnected;
  WsConnectionState get currentState => _currentState;

  WebSocketChannel? _channel;
  StreamSubscription<dynamic>? _subscription;
  Timer? _pingTimer;
  Timer? _reconnectTimer;

  String? _turfId;
  String? _token;
  bool _manuallyStopped = false;
  bool _useFallbackEndpoint = false;
  int _reconnectAttempt = 0;

  void connect({
    required String turfId,
    required String token,
  }) {
    if (turfId.isEmpty || token.isEmpty) return;
    _turfId = turfId;
    _token = token;
    _manuallyStopped = false;
    _reconnectAttempt = 0;
    _openSocket();
  }

  /// Called on `AppLifecycleState.resumed` or network restoration.
  void reconnectNow() {
    if (_manuallyStopped || _turfId == null || _token == null) return;
    _reconnectTimer?.cancel();
    _reconnectAttempt = 0;
    if (_currentState == WsConnectionState.connected) {
      _sendPing();
      return;
    }
    _openSocket();
  }

  void disconnect() {
    _manuallyStopped = true;
    _cleanupSocket();
    _setState(WsConnectionState.disconnected);
  }

  void dispose() {
    disconnect();
    _eventsController.close();
    _stateController.close();
  }

  void _openSocket() {
    if (_manuallyStopped || _turfId == null || _token == null) return;
    _cleanupSocket();
    _setState(WsConnectionState.connecting);

    final uri = _useFallbackEndpoint
        ? AppConfig.fallbackCrmWsUri(_turfId!, _token!)
        : AppConfig.primarySlotsWsUri(_turfId!, _token!);

    try {
      final channel = _channelFactory(uri);
      _channel = channel;

      channel.ready.then((_) {
        if (_channel != channel || _manuallyStopped) return;
        _reconnectAttempt = 0;
        _setState(WsConnectionState.connected);
        _startHeartbeat();
      }).catchError((Object _) {
        if (_channel != channel || _manuallyStopped) return;
        // Toggle endpoint on handshake failure so both /ws/slots/{turf_id} and
        // /api/v1/crm/ws/{turf_id} work seamlessly across backend revisions.
        _useFallbackEndpoint = !_useFallbackEndpoint;
        _handleDisconnect();
      });

      _subscription = channel.stream.listen(
        (dynamic raw) {
          if (_currentState != WsConnectionState.connected) {
            _reconnectAttempt = 0;
            _setState(WsConnectionState.connected);
            _startHeartbeat();
          }
          _handleMessage(raw);
        },
        onError: (_) {
          _handleDisconnect();
        },
        onDone: () {
          _handleDisconnect();
        },
        cancelOnError: true,
      );
    } catch (_) {
      _handleDisconnect();
    }
  }

  void _handleMessage(dynamic raw) {
    if (raw is! String) return;
    final trimmed = raw.trim();
    if (trimmed.isEmpty || trimmed == 'pong') return;
    if (trimmed == 'ping') {
      try {
        _channel?.sink.add('pong');
      } catch (_) {}
      return;
    }

    try {
      final decoded = jsonDecode(trimmed);
      if (decoded is Map<String, dynamic>) {
        _eventsController.add(decoded);
      } else if (decoded is Map) {
        _eventsController.add(
          decoded.map((k, v) => MapEntry(k.toString(), v)),
        );
      }
    } catch (_) {
      // Ignore malformed frames cleanly.
    }
  }

  void _startHeartbeat() {
    _pingTimer?.cancel();
    _pingTimer = Timer.periodic(_pingInterval, (_) => _sendPing());
  }

  void _sendPing() {
    try {
      _channel?.sink.add('ping');
    } catch (_) {
      _handleDisconnect();
    }
  }

  void _handleDisconnect() {
    _cleanupSocket();
    _setState(WsConnectionState.disconnected);
    if (_manuallyStopped) return;

    final delaySeconds = math.min(30, math.pow(2, _reconnectAttempt).toInt());
    _reconnectAttempt = math.min(_reconnectAttempt + 1, 5);
    _reconnectTimer?.cancel();
    _reconnectTimer = Timer(Duration(seconds: delaySeconds), _openSocket);
  }

  void _cleanupSocket() {
    _pingTimer?.cancel();
    _pingTimer = null;
    _reconnectTimer?.cancel();
    _reconnectTimer = null;
    _subscription?.cancel();
    _subscription = null;
    try {
      _channel?.sink.close();
    } catch (_) {}
    _channel = null;
  }

  void _setState(WsConnectionState next) {
    if (_currentState == next) return;
    _currentState = next;
    if (!_stateController.isClosed) {
      _stateController.add(next);
    }
  }
}
