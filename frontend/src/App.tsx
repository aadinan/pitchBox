import React, { useState, useEffect, useCallback } from 'react';
import { Wifi, WifiOff, RefreshCw, CheckCircle } from 'lucide-react';
import { TurfSlot, PitchType, PaymentMode } from './types/slot';
import { useSlotWebSocket } from './hooks/useSlotWebSocket';
import {
  getOfflineQueue,
  enqueueOfflineSettlement,
  flushOfflineSettlements,
  generateSwipeToken,
} from './utils/offlineQueue';
import { SlotGrid } from './components/SlotGrid';
import { SoundboxModal } from './components/SoundboxModal';
import { SosAlert } from './components/SosAlert';

const DEFAULT_TURF_ID = '11111111-2222-3333-4444-555555555555';

const INITIAL_DEMO_SLOTS: TurfSlot[] = [
  {
    slot_id: 'slot-7s-1800',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '7s Football',
    start_time: new Date(Date.now() - 10 * 60000).toISOString(),
    end_time: new Date(Date.now() + 50 * 60000).toISOString(),
    status: 'LATE_OVERDUE',
    hourly_rate: 1200,
    booking: {
      booking_id: 'b-overdue-101',
      booking_ref: 'PB-801',
      captain_name: 'Azd Squad',
      captain_phone: '+919876543210',
      total_fee: 1200,
      advance_paid: 100,
      balance_due: 1100,
      call_attempts: 1,
    },
  },
  {
    slot_id: 'slot-7s-1900',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '7s Football',
    start_time: new Date(Date.now() - 25 * 60000).toISOString(),
    end_time: new Date(Date.now() + 35 * 60000).toISOString(),
    status: 'IN_PLAY',
    hourly_rate: 1200,
    booking: {
      booking_id: 'b-inplay-102',
      booking_ref: 'PB-802',
      captain_name: 'Ramesh XI',
      captain_phone: '+919811122233',
      total_fee: 1200,
      advance_paid: 100,
      balance_due: 1100,
      checked_in_at: new Date(Date.now() - 25 * 60000).toISOString(),
      call_attempts: 0,
    },
  },
  {
    slot_id: 'slot-7s-2000',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '7s Football',
    start_time: new Date(Date.now() + 35 * 60000).toISOString(),
    end_time: new Date(Date.now() + 95 * 60000).toISOString(),
    status: 'BOOKED',
    hourly_rate: 1200,
    booking: {
      booking_id: 'b-booked-103',
      booking_ref: 'PB-803',
      captain_name: 'Vikram Strikers',
      captain_phone: '+919900011122',
      total_fee: 1200,
      advance_paid: 100,
      balance_due: 1100,
      call_attempts: 0,
    },
  },
  {
    slot_id: 'slot-7s-2100',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '7s Football',
    start_time: new Date(Date.now() + 95 * 60000).toISOString(),
    end_time: new Date(Date.now() + 155 * 60000).toISOString(),
    status: 'AVAILABLE',
    hourly_rate: 1200,
  },
  {
    slot_id: 'slot-7s-2200',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '7s Football',
    start_time: new Date(Date.now() + 155 * 60000).toISOString(),
    end_time: new Date(Date.now() + 215 * 60000).toISOString(),
    status: 'HELD',
    hourly_rate: 1200,
    hold_expires_at: new Date(Date.now() + 4 * 60000).toISOString(),
  },
  {
    slot_id: 'slot-5s-2000',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '5s Football',
    start_time: new Date(Date.now() + 35 * 60000).toISOString(),
    end_time: new Date(Date.now() + 95 * 60000).toISOString(),
    status: 'AVAILABLE',
    hourly_rate: 800,
  },
  {
    slot_id: 'slot-11s-2000',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '11s Football',
    start_time: new Date(Date.now() + 35 * 60000).toISOString(),
    end_time: new Date(Date.now() + 95 * 60000).toISOString(),
    status: 'AVAILABLE',
    hourly_rate: 2200,
  },
  {
    slot_id: 'slot-box-2000',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: 'Box Cricket',
    start_time: new Date(Date.now() + 35 * 60000).toISOString(),
    end_time: new Date(Date.now() + 95 * 60000).toISOString(),
    status: 'AVAILABLE',
    hourly_rate: 1000,
  },
];

export const App: React.FC<{ initialSlotsOverride?: TurfSlot[] }> = ({
  initialSlotsOverride,
}) => {
  const [selectedPitch, setSelectedPitch] = useState<PitchType>('7s Football');
  const [isOnline, setIsOnline] = useState<boolean>(
    typeof navigator !== 'undefined' ? navigator.onLine : true
  );
  const [activeModalSlot, setActiveModalSlot] = useState<TurfSlot | null>(null);
  const [pendingOfflineCount, setPendingOfflineCount] = useState<number>(
    getOfflineQueue().length
  );
  const [statusBanner, setStatusBanner] = useState<string | null>(null);

  const {
    slots,
    isConnected,
    updateSlotOptimistically,
    applyEventToSlots,
  } = useSlotWebSocket({
    turfId: DEFAULT_TURF_ID,
    initialSlots: initialSlotsOverride ?? INITIAL_DEMO_SLOTS,
  });

  const syncOfflineQueue = useCallback(async () => {
    const queued = getOfflineQueue();
    setPendingOfflineCount(queued.length);
    if (queued.length === 0) return;

    try {
      const res = await flushOfflineSettlements(DEFAULT_TURF_ID);
      if (res.drained) {
        setPendingOfflineCount(0);
        setStatusBanner(`Synced ${res.reconciledCount} offline settlement(s) to ledger.`);
      }
    } catch {
      // Keep buffered in localStorage until next online event
    }
  }, []);

  useEffect(() => {
    const handleOnline = () => {
      setIsOnline(true);
      syncOfflineQueue();
    };
    const handleOffline = () => {
      setIsOnline(false);
    };

    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, [syncOfflineQueue]);

  // Expose custom window event hook so tests or external scripts can dispatch simulated WS updates
  useEffect(() => {
    const handleSimulatedWs = (evt: Event) => {
      const custom = evt as CustomEvent;
      if (custom.detail) {
        applyEventToSlots(custom.detail);
      }
    };
    window.addEventListener('pitchbox:ws-event', handleSimulatedWs);
    return () => window.removeEventListener('pitchbox:ws-event', handleSimulatedWs);
  }, [applyEventToSlots]);

  const handleWalkInPing = async (slot: TurfSlot, mode: 'UPI_SOUNDBOX' | 'CASH') => {
    if (!isOnline) {
      setStatusBanner('Cannot lock walk-in slots while offline.');
      return;
    }

    try {
      const res = await fetch('/api/v1/crm/live-ping', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          slot_id: slot.slot_id,
          turf_id: slot.turf_id,
          mode,
        }),
      });

      if (res.ok) {
        const data = await res.json();
        if (data.can_proceed === false) {
          setStatusBanner(data.message || 'Slot already locked online.');
          return;
        }
      }
    } catch {
      // Fallback to optimistic 5-min hold in local/demo environment
    }

    const expiresIso = new Date(Date.now() + 5 * 60000).toISOString();
    updateSlotOptimistically(slot.slot_id, (prev) => ({
      ...prev,
      status: 'HELD',
      hold_expires_at: expiresIso,
    }));
    setStatusBanner(`Slot locked for 5 mins (${mode} walk-in collection).`);
  };

  const handleCheckIn = async (slot: TurfSlot) => {
    if (!slot.booking) return;
    try {
      await fetch('/api/v1/crm/checkin', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ booking_id: slot.booking.booking_id }),
      });
    } catch {
      // Continue with optimistic UI transition
    }

    updateSlotOptimistically(slot.slot_id, (prev) => ({
      ...prev,
      status: 'IN_PLAY',
      booking: prev.booking
        ? { ...prev.booking, checked_in_at: new Date().toISOString() }
        : undefined,
    }));
    setStatusBanner(`Match #${slot.booking.booking_ref} checked in • Slot is IN PLAY.`);
  };

  const handleConfirmSettlement = async (payload: {
    slotId: string;
    bookingId: string;
    paymentMode: PaymentMode;
    settledAmount: number;
    cashComponent: number;
    upiComponent: number;
    swipePercentage: number;
  }) => {
    const swipeToken = generateSwipeToken(payload.bookingId, payload.settledAmount);

    if (!isOnline) {
      const updatedQueue = enqueueOfflineSettlement({
        booking_id: payload.bookingId,
        payment_mode: payload.paymentMode,
        settled_amount: payload.settledAmount,
        cash_component: payload.cashComponent,
        upi_component: payload.upiComponent,
        local_timestamp: new Date().toISOString(),
        swipe_token: swipeToken,
      });
      setPendingOfflineCount(updatedQueue.length);
      updateSlotOptimistically(payload.slotId, (prev) => ({
        ...prev,
        status: 'COMPLETED',
        booking: prev.booking
          ? { ...prev.booking, balance_due: 0, settled_at: new Date().toISOString() }
          : undefined,
      }));
      setStatusBanner(
        `Offline settlement queued (₹${payload.settledAmount}). Will auto-sync when online.`
      );
      return;
    }

    try {
      const response = await fetch('/api/v1/crm/settle', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          booking_id: payload.bookingId,
          payment_mode: payload.paymentMode,
          settled_amount: payload.settledAmount,
        }),
      });
      if (!response.ok) {
        throw new Error('Network error');
      }
    } catch {
      // If fetch fails unexpectedly mid-flight, buffer into offline queue safely
      const updatedQueue = enqueueOfflineSettlement({
        booking_id: payload.bookingId,
        payment_mode: payload.paymentMode,
        settled_amount: payload.settledAmount,
        cash_component: payload.cashComponent,
        upi_component: payload.upiComponent,
        local_timestamp: new Date().toISOString(),
        swipe_token: swipeToken,
      });
      setPendingOfflineCount(updatedQueue.length);
    }

    updateSlotOptimistically(payload.slotId, (prev) => ({
      ...prev,
      status: 'COMPLETED',
      booking: prev.booking
        ? { ...prev.booking, balance_due: 0, settled_at: new Date().toISOString() }
        : undefined,
    }));
    setStatusBanner(`Settled ₹${payload.settledAmount} via ${payload.paymentMode}.`);
  };

  const handleCallCaptain = (slot: TurfSlot) => {
    updateSlotOptimistically(slot.slot_id, (prev) => ({
      ...prev,
      booking: prev.booking
        ? { ...prev.booking, call_attempts: (prev.booking.call_attempts || 0) + 1 }
        : undefined,
    }));
  };

  const handleMarkInTransit = (slot: TurfSlot) => {
    updateSlotOptimistically(slot.slot_id, (prev) => ({
      ...prev,
      booking: prev.booking ? { ...prev.booking, in_transit: true } : undefined,
    }));
    setStatusBanner(`Marked #${slot.booking?.booking_ref} In-Transit (T+15m final grace).`);
  };

  const handleReleaseNoShow = (slot: TurfSlot) => {
    updateSlotOptimistically(slot.slot_id, (prev) => ({
      ...prev,
      status: 'AVAILABLE',
      booking: undefined,
    }));
    setStatusBanner(
      `No-Show Auto-Release triggered for #${slot.booking?.booking_ref}. Advance forfeited to owner; slot AVAILABLE.`
    );
  };

  const overdueSlots = slots.filter((s) => s.status === 'LATE_OVERDUE');

  return (
    <div className="min-h-screen bg-[#090D16] text-white pb-16">
      {/* Top Bar */}
      <header className="sticky top-0 z-30 bg-[#0D1322]/95 backdrop-blur border-b-2 border-gray-800 px-4 py-3">
        <div className="max-w-3xl mx-auto flex items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2">
              <span className="h-3 w-3 rounded-full bg-emerald-400 animate-ping" />
              <h1 className="text-lg sm:text-xl font-black tracking-tight uppercase">
                PitchBox Caretaker CRM
              </h1>
            </div>
            <p className="text-xs font-bold text-gray-400">
              Ramesh (Ground Duty) • Live Socket & Anti-Leakage Ledger
            </p>
          </div>

          <div className="flex items-center gap-2">
            {pendingOfflineCount > 0 && (
              <button
                type="button"
                onClick={syncOfflineQueue}
                data-testid="offline-queue-badge"
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-amber-500 text-black font-black text-xs uppercase border border-white"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                Queue: {pendingOfflineCount}
              </button>
            )}

            <div
              data-testid="network-status-pill"
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl font-black text-xs uppercase border-2 ${
                isOnline
                  ? 'bg-emerald-950 text-emerald-300 border-emerald-500'
                  : 'bg-red-950 text-red-200 border-red-500'
              }`}
            >
              {isOnline ? (
                <>
                  <Wifi className="w-4 h-4 text-emerald-400" />
                  <span>{isConnected ? 'WS LIVE' : '4G ONLINE'}</span>
                </>
              ) : (
                <>
                  <WifiOff className="w-4 h-4 text-red-400" />
                  <span>OFFLINE</span>
                </>
              )}
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-3xl mx-auto px-4 pt-4">
        {statusBanner && (
          <div
            role="status"
            data-testid="status-banner"
            className="mb-4 flex items-center justify-between gap-2 p-3 rounded-xl bg-emerald-950 border-2 border-emerald-400 text-emerald-100 text-xs font-bold"
          >
            <div className="flex items-center gap-2">
              <CheckCircle className="w-4 h-4 text-emerald-400 shrink-0" />
              <span>{statusBanner}</span>
            </div>
            <button
              type="button"
              onClick={() => setStatusBanner(null)}
              className="text-xs font-black underline uppercase ml-2"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* SOS Overdue Alert Banner */}
        <SosAlert
          overdueSlots={overdueSlots}
          onCallCaptain={handleCallCaptain}
          onMarkInTransit={handleMarkInTransit}
          onReleaseNoShow={handleReleaseNoShow}
        />

        {/* Outdoor-Readable Slot Timeline Grid */}
        <SlotGrid
          slots={slots}
          selectedPitch={selectedPitch}
          onSelectPitch={setSelectedPitch}
          isOnline={isOnline}
          onWalkInPing={handleWalkInPing}
          onCheckIn={handleCheckIn}
          onOpenSettleModal={(slot) => setActiveModalSlot(slot)}
        />
      </main>

      {/* Anti-Leakage Soundbox Settle Modal */}
      <SoundboxModal
        slot={activeModalSlot}
        isOpen={Boolean(activeModalSlot)}
        isOnline={isOnline}
        onClose={() => setActiveModalSlot(null)}
        onConfirmSettlement={handleConfirmSettlement}
      />
    </div>
  );
};

export default App;
