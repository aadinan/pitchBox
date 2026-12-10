import 'package:flutter/material.dart';

import '../../../../data/services/slot_websocket_service.dart';

/// Persistent top banner displaying Online (Live) vs Offline (X pending sync) badge.
class SyncStatusBanner extends StatelessWidget {
  const SyncStatusBanner({
    super.key,
    required this.isOnline,
    required this.wsState,
    required this.pendingCount,
    required this.isSyncing,
    required this.onSyncTap,
  });

  final bool isOnline;
  final WsConnectionState wsState;
  final int pendingCount;
  final bool isSyncing;
  final VoidCallback onSyncTap;

  @override
  Widget build(BuildContext context) {
    final bool liveConnected = isOnline && wsState == WsConnectionState.connected;

    final Color bgColor;
    final Color fgColor;
    final Color dotColor;
    final String label;

    if (!isOnline) {
      bgColor = const Color(0xFFFEF3C7);
      fgColor = const Color(0xFF92400E);
      dotColor = const Color(0xFFD97706);
      label = pendingCount > 0
          ? 'Offline ($pendingCount pending sync)'
          : 'Offline (Cached mode)';
    } else if (pendingCount > 0) {
      bgColor = const Color(0xFFEFF6FF);
      fgColor = const Color(0xFF1E40AF);
      dotColor = const Color(0xFF2563EB);
      label = isSyncing
          ? 'Syncing $pendingCount pending update${pendingCount == 1 ? '' : 's'}...'
          : 'Online ($pendingCount pending sync)';
    } else if (liveConnected) {
      bgColor = const Color(0xFFECFDF5);
      fgColor = const Color(0xFF065F46);
      dotColor = const Color(0xFF10B981);
      label = 'Online (Live)';
    } else {
      bgColor = const Color(0xFFF0FDF4);
      fgColor = const Color(0xFF166534);
      dotColor = const Color(0xFF22C55E);
      label = isSyncing ? 'Online (Refreshing...)' : 'Online (Reconnecting WS...)';
    }

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
      decoration: BoxDecoration(
        color: bgColor,
        border: Border(
          bottom: BorderSide(color: dotColor.withValues(alpha: 0.28)),
        ),
      ),
      child: Row(
        children: [
          Container(
            width: 9,
            height: 9,
            decoration: BoxDecoration(
              color: dotColor,
              shape: BoxShape.circle,
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              label,
              style: TextStyle(
                color: fgColor,
                fontSize: 13,
                fontWeight: FontWeight.w700,
              ),
            ),
          ),
          if (isOnline && (pendingCount > 0 || !liveConnected))
            InkWell(
              onTap: isSyncing ? null : onSyncTap,
              borderRadius: BorderRadius.circular(8),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                child: Text(
                  isSyncing ? 'Syncing' : 'Sync now',
                  style: TextStyle(
                    color: fgColor,
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                    decoration: TextDecoration.underline,
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}
