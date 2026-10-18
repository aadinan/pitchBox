import React, { useState, useEffect } from 'react';
import {
  Phone,
  Lock,
  Play,
  CheckCircle2,
  Clock,
  AlertTriangle,
  IndianRupee,
  WifiOff,
  Zap,
} from 'lucide-react';
import { TurfSlot, PitchType, SlotStatus } from '../types/slot';

interface SlotGridProps {
  slots: TurfSlot[];
  selectedPitch: PitchType;
  onSelectPitch: (pitch: PitchType) => void;
  isOnline: boolean;
  onWalkInPing: (slot: TurfSlot, mode: 'UPI_SOUNDBOX' | 'CASH') => Promise<void>;
  onCheckIn: (slot: TurfSlot) => Promise<void>;
  onOpenSettleModal: (slot: TurfSlot) => void;
}

const PITCH_TYPES: PitchType[] = [
  '5s Football',
  '7s Football',
  '11s Football',
  'Box Cricket',
];

export const STATUS_STYLES: Record<
  SlotStatus,
  {
    bg: string;
    border: string;
    badgeBg: string;
    badgeText: string;
    label: string;
    hex: string;
  }
> = {
  AVAILABLE: {
    bg: 'bg-[#0F291E]',
    border: 'border-[#22C55E]',
    badgeBg: 'bg-[#22C55E]',
    badgeText: 'text-black',
    label: 'AVAILABLE',
    hex: '#22C55E',
  },
  HELD: {
    bg: 'bg-[#2E2008]',
    border: 'border-[#F59E0B]',
    badgeBg: 'bg-[#F59E0B]',
    badgeText: 'text-black',
    label: 'HELD (5M LOCK)',
    hex: '#F59E0B',
  },
  BOOKED: {
    bg: 'bg-[#0B2620]',
    border: 'border-[#10B981]',
    badgeBg: 'bg-[#10B981]',
    badgeText: 'text-black',
    label: 'BOOKED • ADVANCE PAID',
    hex: '#10B981',
  },
  IN_PLAY: {
    bg: 'bg-[#0F1E3A]',
    border: 'border-[#3B82F6]',
    badgeBg: 'bg-[#3B82F6]',
    badgeText: 'text-white',
    label: 'IN PLAY • ON GROUND',
    hex: '#3B82F6',
  },
  LATE_OVERDUE: {
    bg: 'bg-[#311115]',
    border: 'border-[#EF4444]',
    badgeBg: 'bg-[#EF4444]',
    badgeText: 'text-white',
    label: 'LATE OVERDUE (SOS)',
    hex: '#EF4444',
  },
  COMPLETED: {
    bg: 'bg-[#181B20]',
    border: 'border-[#6B7280]',
    badgeBg: 'bg-[#6B7280]',
    badgeText: 'text-white',
    label: 'COMPLETED & SETTLED',
    hex: '#6B7280',
  },
  CANCELLED_CREDITED: {
    bg: 'bg-[#181B20]',
    border: 'border-[#6B7280]',
    badgeBg: 'bg-[#6B7280]',
    badgeText: 'text-white',
    label: 'CANCELLED (CREDITED)',
    hex: '#6B7280',
  },
  CANCELLED_PARTIAL: {
    bg: 'bg-[#181B20]',
    border: 'border-[#6B7280]',
    badgeBg: 'bg-[#6B7280]',
    badgeText: 'text-white',
    label: 'CANCELLED (50% VOUCHER)',
    hex: '#6B7280',
  },
  FORFEITED: {
    bg: 'bg-[#281418]',
    border: 'border-[#EF4444]',
    badgeBg: 'bg-[#EF4444]',
    badgeText: 'text-white',
    label: 'FORFEITED ADVANCE',
    hex: '#EF4444',
  },
  NO_SHOW_RELEASED: {
    bg: 'bg-[#281418]',
    border: 'border-[#EF4444]',
    badgeBg: 'bg-[#EF4444]',
    badgeText: 'text-white',
    label: 'NO-SHOW RELEASED',
    hex: '#EF4444',
  },
  BLOCKED: {
    bg: 'bg-[#1C1D24]',
    border: 'border-[#4B5563]',
    badgeBg: 'bg-[#4B5563]',
    badgeText: 'text-white',
    label: 'BLOCKED / MAINTENANCE',
    hex: '#4B5563',
  },
};

function formatTimeRange(startIso: string, endIso: string): string {
  const start = new Date(startIso);
  const end = new Date(endIso);
  const fmt = (d: Date) =>
    d.toLocaleTimeString('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    });
  return `${fmt(start)} – ${fmt(end)}`;
}

export const SlotGrid: React.FC<SlotGridProps> = ({
  slots,
  selectedPitch,
  onSelectPitch,
  isOnline,
  onWalkInPing,
  onCheckIn,
  onOpenSettleModal,
}) => {
  const [nowMs, setNowMs] = useState<number>(Date.now());
  const [pingingSlotId, setPingingSlotId] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  const filteredSlots = slots.filter((s) => s.pitch_type === selectedPitch);

  const handleWalkInClick = async (slot: TurfSlot, mode: 'UPI_SOUNDBOX' | 'CASH') => {
    if (!isOnline) return;
    setPingingSlotId(slot.slot_id);
    try {
      await onWalkInPing(slot, mode);
    } finally {
      setPingingSlotId(null);
    }
  };

  return (
    <section aria-label="Caretaker Slot Calendar" className="space-y-4">
      {/* Pitch Selector Tabs */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {PITCH_TYPES.map((pitch) => {
          const isSelected = pitch === selectedPitch;
          return (
            <button
              key={pitch}
              type="button"
              onClick={() => onSelectPitch(pitch)}
              className={`py-3 px-3 rounded-xl font-black text-sm tracking-wide uppercase transition-all border-2 ${
                isSelected
                  ? 'bg-emerald-500 text-black border-white shadow-lg'
                  : 'bg-[#141C2B] text-gray-200 border-gray-700 hover:border-gray-500'
              }`}
            >
              {pitch}
            </button>
          );
        })}
      </div>

      {/* Offline Hold Guardrail Notice */}
      {!isOnline && (
        <div
          role="status"
          className="flex items-center gap-3 p-3 rounded-xl bg-amber-950 border-2 border-amber-500 text-amber-100 font-bold text-sm"
        >
          <WifiOff className="w-5 h-5 text-amber-400 shrink-0" />
          <span>
            OFFLINE MODE: Walk-in holds & new locks are disabled. Post-match balance settlements will queue locally.
          </span>
        </div>
      )}

      {/* High-Contrast Outdoor Cards */}
      <div className="space-y-3">
        {filteredSlots.map((slot) => {
          const style = STATUS_STYLES[slot.status] || STATUS_STYLES.AVAILABLE;

          let holdRemainingSec = 0;
          if (slot.status === 'HELD' && slot.hold_expires_at) {
            holdRemainingSec = Math.max(
              0,
              Math.floor((new Date(slot.hold_expires_at).getTime() - nowMs) / 1000)
            );
          }

          let inPlayElapsedMin = 0;
          if (slot.status === 'IN_PLAY' && slot.booking?.checked_in_at) {
            inPlayElapsedMin = Math.max(
              0,
              Math.floor((nowMs - new Date(slot.booking.checked_in_at).getTime()) / 60000)
            );
          }

          const isOvertime = inPlayElapsedMin > 60;

          return (
            <div
              key={slot.slot_id}
              data-testid={`slot-card-${slot.slot_id}`}
              data-status={slot.status}
              className={`rounded-2xl p-4 high-contrast-border outdoor-shadow transition-all ${style.bg} ${style.border}`}
            >
              {/* Top Row: Time & Status Badge */}
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div className="flex items-center gap-2">
                  <Clock className="w-5 h-5 text-white shrink-0" />
                  <span className="text-lg sm:text-xl font-black tracking-tight text-white">
                    {formatTimeRange(slot.start_time, slot.end_time)}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  {slot.status === 'HELD' && (
                    <span
                      data-testid={`hold-timer-${slot.slot_id}`}
                      className="px-2.5 py-1 rounded-lg bg-black/80 text-amber-400 font-mono font-extrabold text-sm border border-amber-400"
                    >
                      ⏳ {Math.floor(holdRemainingSec / 60)}:
                      {String(holdRemainingSec % 60).padStart(2, '0')}
                    </span>
                  )}

                  {slot.status === 'IN_PLAY' && (
                    <span
                      className={`px-2.5 py-1 rounded-lg font-mono font-extrabold text-sm border ${
                        isOvertime
                          ? 'bg-red-600 text-white border-white animate-pulse'
                          : 'bg-black/80 text-blue-300 border-blue-400'
                      }`}
                    >
                      ⏱️ {inPlayElapsedMin}m {isOvertime ? 'OVERTIME!' : 'ELAPSED'}
                    </span>
                  )}

                  <span
                    className={`px-3 py-1 rounded-lg font-black text-xs uppercase tracking-wider ${style.badgeBg} ${style.badgeText}`}
                  >
                    {style.label}
                  </span>
                </div>
              </div>

              {/* Middle Row: Pricing & Captain Info */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-4 bg-black/40 p-3 rounded-xl border border-white/10">
                <div>
                  <p className="text-xs uppercase font-bold text-gray-400">Pitch & Rate</p>
                  <p className="text-base font-extrabold text-white flex items-center gap-1">
                    {slot.pitch_type} • ₹{slot.hourly_rate}/hr
                  </p>
                  {slot.booking && (
                    <p className="text-xs font-bold text-emerald-300 mt-0.5">
                      Ref: #{slot.booking.booking_ref} • {slot.booking.captain_name}
                    </p>
                  )}
                </div>

                {slot.booking ? (
                  <div className="sm:text-right">
                    <p className="text-xs uppercase font-bold text-gray-400">
                      Advance: ₹{slot.booking.advance_paid}
                    </p>
                    <p className="text-lg font-black text-amber-300">
                      Balance Due: ₹{slot.booking.balance_due}
                    </p>
                  </div>
                ) : (
                  <div className="sm:text-right">
                    <p className="text-xs uppercase font-bold text-gray-400">Walk-in Advance</p>
                    <p className="text-base font-black text-emerald-400">
                      Linear ₹100/hr Lock
                    </p>
                  </div>
                )}
              </div>

              {/* Action Controls by Slot State */}
              {slot.status === 'AVAILABLE' && (
                <div className="space-y-2">
                  <p className="text-xs font-extrabold uppercase tracking-wider text-emerald-300 flex items-center gap-1">
                    <Zap className="w-4 h-4" /> Dual-Pill Live Switch (1-Tap Walk-in Lock)
                  </p>
                  <div className="grid grid-cols-2 gap-3">
                    <button
                      type="button"
                      disabled={!isOnline || pingingSlotId === slot.slot_id}
                      onClick={() => handleWalkInClick(slot, 'UPI_SOUNDBOX')}
                      data-testid={`walkin-upi-${slot.slot_id}`}
                      className="flex items-center justify-center gap-2 py-3.5 px-4 rounded-xl font-black text-sm uppercase bg-emerald-500 text-black hover:bg-emerald-400 disabled:opacity-40 disabled:cursor-not-allowed border-2 border-white shadow-md"
                    >
                      <Lock className="w-4 h-4" />
                      🔊 UPI / Soundbox
                    </button>
                    <button
                      type="button"
                      disabled={!isOnline || pingingSlotId === slot.slot_id}
                      onClick={() => handleWalkInClick(slot, 'CASH')}
                      data-testid={`walkin-cash-${slot.slot_id}`}
                      className="flex items-center justify-center gap-2 py-3.5 px-4 rounded-xl font-black text-sm uppercase bg-amber-400 text-black hover:bg-amber-300 disabled:opacity-40 disabled:cursor-not-allowed border-2 border-white shadow-md"
                    >
                      <IndianRupee className="w-4 h-4" />
                      💵 Cash Walk-In
                    </button>
                  </div>
                </div>
              )}

              {slot.status === 'BOOKED' && slot.booking && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <button
                    type="button"
                    onClick={() => onCheckIn(slot)}
                    data-testid={`checkin-btn-${slot.slot_id}`}
                    className="flex items-center justify-center gap-2 py-3.5 px-4 rounded-xl font-black text-base uppercase bg-blue-500 text-white hover:bg-blue-400 border-2 border-white shadow-md"
                  >
                    <Play className="w-5 h-5 fill-current" />
                    ⚽ On Ground (Check-In)
                  </button>
                  <a
                    href={`tel:${slot.booking.captain_phone}`}
                    className="flex items-center justify-center gap-2 py-3.5 px-4 rounded-xl font-black text-base uppercase bg-gray-800 text-white hover:bg-gray-700 border-2 border-gray-400"
                  >
                    <Phone className="w-5 h-5" />
                    📞 Call Captain
                  </a>
                </div>
              )}

              {slot.status === 'IN_PLAY' && slot.booking && (
                <div className="flex flex-col sm:flex-row gap-3">
                  <button
                    type="button"
                    onClick={() => onOpenSettleModal(slot)}
                    data-testid={`open-settle-btn-${slot.slot_id}`}
                    className="flex-1 flex items-center justify-center gap-2 py-4 px-5 rounded-xl font-black text-base uppercase bg-emerald-400 text-black hover:bg-emerald-300 border-2 border-white shadow-lg"
                  >
                    <CheckCircle2 className="w-5 h-5" />
                    Collect Balance ₹{slot.booking.balance_due} & Settle
                  </button>
                </div>
              )}

              {slot.status === 'LATE_OVERDUE' && slot.booking && (
                <div className="flex items-center justify-between gap-2 p-3 rounded-xl bg-red-950/90 border border-red-400 text-red-100">
                  <div className="flex items-center gap-2 font-bold text-sm">
                    <AlertTriangle className="w-5 h-5 text-red-400 shrink-0" />
                    <span>Kickoff +5m Passed! Check SOS Banner above.</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => onCheckIn(slot)}
                    className="px-3 py-2 rounded-lg bg-blue-600 text-white font-black text-xs uppercase border border-white shrink-0"
                  >
                    ⚽ Arrived Now
                  </button>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
};
