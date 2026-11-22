import { useEffect, useRef, useState, useCallback } from 'react';
import { TurfSlot, WebSocketSlotEvent, SlotStatus } from '../types/slot';

const TOKEN_STORAGE_KEY = 'pitchbox_token';
const AUTH_CHANGE_EVENT = 'pitchbox:auth-change';

interface UseSlotWebSocketOptions {
  turfId: string;
  initialSlots: TurfSlot[];
  onEventReceived?: (event: WebSocketSlotEvent) => void;
}

const getAuthToken = (): string | null => {
  if (typeof window === 'undefined') {
    return null;
  }
  try {
    const token = window.localStorage.getItem(TOKEN_STORAGE_KEY);
    return token && token.trim().length > 0 ? token.trim() : null;
  } catch {
    return null;
  }
};

export function useSlotWebSocket({
  turfId,
  initialSlots,
  onEventReceived,
}: UseSlotWebSocketOptions) {
  const [slots, setSlots] = useState<TurfSlot[]>(initialSlots);
  const [isConnected, setIsConnected] = useState<boolean>(false);
  const [lastSyncTime, setLastSyncTime] = useState<Date>(new Date());

  const wsRef = useRef<WebSocket | null>(null);
  const activeTokenRef = useRef<string | null>(null);
  const reconnectAttemptsRef = useRef<number>(0);
  const heartbeatIntervalRef = useRef<number | null>(null);
  const reconnectTimeoutRef = useRef<number | null>(null);
  const isUnmountedRef = useRef<boolean>(false);
  const onEventReceivedRef = useRef(onEventReceived);

  useEffect(() => {
    onEventReceivedRef.current = onEventReceived;
  }, [onEventReceived]);

  const clearTimers = useCallback(() => {
    if (heartbeatIntervalRef.current !== null) {
      window.clearInterval(heartbeatIntervalRef.current);
      heartbeatIntervalRef.current = null;
    }
    if (reconnectTimeoutRef.current !== null) {
      window.clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
  }, []);

  const closeWebSocket = useCallback(() => {
    clearTimers();
    const ws = wsRef.current;
    wsRef.current = null;
    activeTokenRef.current = null;

    if (ws) {
      ws.onopen = null;
      ws.onmessage = null;
      ws.onerror = null;
      ws.onclose = null;
      if (
        ws.readyState === WebSocket.OPEN ||
        ws.readyState === WebSocket.CONNECTING
      ) {
        ws.close();
      }
    }

    setIsConnected(false);
  }, [clearTimers]);

  const applyEventToSlots = useCallback((event: WebSocketSlotEvent) => {
    setSlots((prevSlots) =>
      prevSlots.map((slot) => {
        const matchesSlotId = event.data.slot_id && slot.slot_id === event.data.slot_id;
        const matchesBulkSlotId =
          Array.isArray(event.data.slot_ids) && event.data.slot_ids.includes(slot.slot_id);
        const matchesBookingId =
          event.data.booking_id && slot.booking?.booking_id === event.data.booking_id;

        if (!matchesSlotId && !matchesBulkSlotId && !matchesBookingId) {
          return slot;
        }

        let nextStatus: SlotStatus = slot.status;
        if (
          event.event_type === 'SLOT_BOOKED' ||
          event.event_type === 'BOOKING_CREATED' ||
          event.event_type === 'BOOKING_CONFIRMED'
        ) {
          nextStatus = 'BOOKED';
        } else if (
          event.event_type === 'SLOT_HELD' ||
          event.event_type === 'BOOKING_HELD'
        ) {
          nextStatus = 'HELD';
        } else if (
          event.event_type === 'SLOT_AVAILABLE' ||
          event.event_type === 'BOOKING_DELETED'
        ) {
          nextStatus = 'AVAILABLE';
        } else if (event.event_type === 'BOOKING_CANCELLED') {
          nextStatus = 'CANCELLED_CREDITED';
        } else if (event.event_type === 'SLOTS_BULK_BLOCKED' || matchesBulkSlotId) {
          nextStatus = 'BLOCKED';
        } else if (event.event_type === 'SLOT_IN_PLAY' || event.data.status === 'BLUE') {
          nextStatus = 'IN_PLAY';
        } else if (event.event_type === 'SLOT_LATE_OVERDUE') {
          nextStatus = 'LATE_OVERDUE';
        } else if (event.event_type === 'SLOT_COMPLETED' || event.data.status === 'COMPLETED') {
          nextStatus = 'COMPLETED';
        } else if (event.event_type === 'SLOT_NO_SHOW_RELEASED') {
          nextStatus = 'NO_SHOW_RELEASED';
        }

        const isSlotFreed = nextStatus === 'AVAILABLE' || nextStatus === 'BLOCKED' || nextStatus === 'CANCELLED_CREDITED';

        const updatedBooking = slot.booking
          ? {
              ...slot.booking,
              booking_ref: event.data.booking_ref ?? slot.booking.booking_ref,
              captain_name: event.data.captain_name ?? slot.booking.captain_name,
              captain_phone: event.data.captain_phone ?? slot.booking.captain_phone,
              advance_paid: event.data.advance_paid ?? slot.booking.advance_paid,
              balance_due: event.data.balance_due ?? slot.booking.balance_due,
            }
          : event.data.booking_id
          ? {
              booking_id: event.data.booking_id,
              booking_ref: event.data.booking_ref || 'PB-LIVE',
              captain_name: event.data.captain_name || 'Walk-in / Online Squad',
              captain_phone: event.data.captain_phone || '+919876543210',
              total_fee: slot.hourly_rate,
              advance_paid: event.data.advance_paid ?? 100,
              balance_due: event.data.balance_due ?? slot.hourly_rate - 100,
              call_attempts: 0,
            }
          : undefined;

        return {
          ...slot,
          status: nextStatus,
          hold_expires_at: event.data.hold_expires_at ?? slot.hold_expires_at,
          booking: isSlotFreed ? undefined : updatedBooking,
        };
      })
    );
    setLastSyncTime(new Date());
    if (onEventReceivedRef.current) {
      onEventReceivedRef.current(event);
    }
  }, []);

  const connectWebSocket = useCallback(() => {
    if (
      isUnmountedRef.current ||
      typeof window === 'undefined' ||
      typeof WebSocket === 'undefined'
    ) {
      return;
    }

    const token = getAuthToken();
    if (!token) {
      closeWebSocket();
      return;
    }

    if (
      wsRef.current &&
      activeTokenRef.current === token &&
      (wsRef.current.readyState === WebSocket.OPEN ||
        wsRef.current.readyState === WebSocket.CONNECTING)
    ) {
      return;
    }

    closeWebSocket();

    try {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const host = window.location.host || 'localhost:8000';
      const wsUrl = `${protocol}//${host}/api/v1/crm/ws/${turfId}?token=${encodeURIComponent(token)}`;

      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;
      activeTokenRef.current = token;

      ws.onopen = () => {
        if (wsRef.current !== ws || isUnmountedRef.current) {
          return;
        }
        setIsConnected(true);
        reconnectAttemptsRef.current = 0;
        setLastSyncTime(new Date());

        if (heartbeatIntervalRef.current !== null) {
          window.clearInterval(heartbeatIntervalRef.current);
        }
        heartbeatIntervalRef.current = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 30000);
      };

      ws.onmessage = (messageEvent) => {
        if (wsRef.current !== ws || isUnmountedRef.current) {
          return;
        }
        if (messageEvent.data === 'pong') {
          setLastSyncTime(new Date());
          return;
        }
        try {
          const parsed: WebSocketSlotEvent = JSON.parse(messageEvent.data);
          applyEventToSlots(parsed);
        } catch {
          // Ignore malformed WS frames gracefully
        }
      };

      ws.onclose = (closeEvent) => {
        if (wsRef.current !== ws) {
          return;
        }
        wsRef.current = null;
        activeTokenRef.current = null;
        setIsConnected(false);

        if (heartbeatIntervalRef.current !== null) {
          window.clearInterval(heartbeatIntervalRef.current);
          heartbeatIntervalRef.current = null;
        }

        if (isUnmountedRef.current) {
          return;
        }

        // Unauthorized / policy violation: stop reconnecting until a new token is stored
        if (closeEvent.code === 1008) {
          reconnectAttemptsRef.current = 0;
          return;
        }

        // Only reconnect if a token is still present in localStorage
        const currentToken = getAuthToken();
        if (!currentToken) {
          reconnectAttemptsRef.current = 0;
          return;
        }

        const backoffMs = Math.min(1000 * Math.pow(2, reconnectAttemptsRef.current), 15000);
        reconnectAttemptsRef.current += 1;
        reconnectTimeoutRef.current = window.setTimeout(() => {
          connectWebSocket();
        }, backoffMs);
      };

      ws.onerror = () => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.close();
        }
      };
    } catch {
      wsRef.current = null;
      activeTokenRef.current = null;
      setIsConnected(false);
    }
  }, [turfId, applyEventToSlots, closeWebSocket]);

  useEffect(() => {
    isUnmountedRef.current = false;

    const handleAuthChange = () => {
      const token = getAuthToken();
      if (!token) {
        reconnectAttemptsRef.current = 0;
        closeWebSocket();
        return;
      }

      if (
        !wsRef.current ||
        activeTokenRef.current !== token ||
        (wsRef.current.readyState !== WebSocket.OPEN &&
          wsRef.current.readyState !== WebSocket.CONNECTING)
      ) {
        reconnectAttemptsRef.current = 0;
        connectWebSocket();
      }
    };

    const handleStorage = (event: StorageEvent) => {
      if (event.key !== null && event.key !== TOKEN_STORAGE_KEY) {
        return;
      }
      handleAuthChange();
    };

    if (getAuthToken()) {
      connectWebSocket();
    }

    if (typeof window !== 'undefined') {
      window.addEventListener('storage', handleStorage);
      window.addEventListener(AUTH_CHANGE_EVENT, handleAuthChange);
    }

    return () => {
      isUnmountedRef.current = true;
      if (typeof window !== 'undefined') {
        window.removeEventListener('storage', handleStorage);
        window.removeEventListener(AUTH_CHANGE_EVENT, handleAuthChange);
      }
      closeWebSocket();
    };
  }, [connectWebSocket, closeWebSocket]);

  const updateSlotOptimistically = useCallback(
    (slotId: string, updater: (slot: TurfSlot) => TurfSlot) => {
      setSlots((prev) =>
        prev.map((s) => (s.slot_id === slotId ? updater(s) : s))
      );
      setLastSyncTime(new Date());
    },
    []
  );

  return {
    slots,
    setSlots,
    isConnected,
    lastSyncTime,
    applyEventToSlots,
    updateSlotOptimistically,
  };
}
