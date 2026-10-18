import { useEffect, useRef, useState, useCallback } from 'react';
import { TurfSlot, WebSocketSlotEvent, SlotStatus } from '../types/slot';

interface UseSlotWebSocketOptions {
  turfId: string;
  initialSlots: TurfSlot[];
  onEventReceived?: (event: WebSocketSlotEvent) => void;
}

export function useSlotWebSocket({
  turfId,
  initialSlots,
  onEventReceived,
}: UseSlotWebSocketOptions) {
  const [slots, setSlots] = useState<TurfSlot[]>(initialSlots);
  const [isConnected, setIsConnected] = useState<boolean>(false);
  const [lastSyncTime, setLastSyncTime] = useState<Date>(new Date());

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectAttemptsRef = useRef<number>(0);
  const heartbeatIntervalRef = useRef<number | null>(null);
  const reconnectTimeoutRef = useRef<number | null>(null);

  const applyEventToSlots = useCallback((event: WebSocketSlotEvent) => {
    setSlots((prevSlots) =>
      prevSlots.map((slot) => {
        const matchesSlotId = event.data.slot_id && slot.slot_id === event.data.slot_id;
        const matchesBookingId =
          event.data.booking_id && slot.booking?.booking_id === event.data.booking_id;

        if (!matchesSlotId && !matchesBookingId) {
          return slot;
        }

        let nextStatus: SlotStatus = slot.status;
        if (event.event_type === 'SLOT_BOOKED') {
          nextStatus = 'BOOKED';
        } else if (event.event_type === 'SLOT_HELD') {
          nextStatus = 'HELD';
        } else if (event.event_type === 'SLOT_AVAILABLE') {
          nextStatus = 'AVAILABLE';
        } else if (event.event_type === 'SLOT_IN_PLAY' || event.data.status === 'BLUE') {
          nextStatus = 'IN_PLAY';
        } else if (event.event_type === 'SLOT_LATE_OVERDUE') {
          nextStatus = 'LATE_OVERDUE';
        } else if (event.event_type === 'SLOT_COMPLETED' || event.data.status === 'COMPLETED') {
          nextStatus = 'COMPLETED';
        } else if (event.event_type === 'SLOT_NO_SHOW_RELEASED') {
          nextStatus = 'NO_SHOW_RELEASED';
        }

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
          booking: nextStatus === 'AVAILABLE' ? undefined : updatedBooking,
        };
      })
    );
    setLastSyncTime(new Date());
    if (onEventReceived) {
      onEventReceived(event);
    }
  }, [onEventReceived]);

  const connectWebSocket = useCallback(() => {
    if (typeof window === 'undefined' || typeof WebSocket === 'undefined') {
      return;
    }

    try {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const host = window.location.host || 'localhost:8000';
      const wsUrl = `${protocol}//${host}/api/v1/crm/ws/${turfId}`;

      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setIsConnected(true);
        reconnectAttemptsRef.current = 0;
        setLastSyncTime(new Date());

        if (heartbeatIntervalRef.current) {
          window.clearInterval(heartbeatIntervalRef.current);
        }
        heartbeatIntervalRef.current = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 30000);
      };

      ws.onmessage = (messageEvent) => {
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

      ws.onclose = () => {
        setIsConnected(false);
        if (heartbeatIntervalRef.current) {
          window.clearInterval(heartbeatIntervalRef.current);
        }
        const backoffMs = Math.min(1000 * Math.pow(2, reconnectAttemptsRef.current), 15000);
        reconnectAttemptsRef.current += 1;
        reconnectTimeoutRef.current = window.setTimeout(() => {
          connectWebSocket();
        }, backoffMs);
      };

      ws.onerror = () => {
        ws.close();
      };
    } catch {
      setIsConnected(false);
    }
  }, [turfId, applyEventToSlots]);

  useEffect(() => {
    connectWebSocket();
    return () => {
      if (heartbeatIntervalRef.current) {
        window.clearInterval(heartbeatIntervalRef.current);
      }
      if (reconnectTimeoutRef.current) {
        window.clearTimeout(reconnectTimeoutRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [connectWebSocket]);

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
