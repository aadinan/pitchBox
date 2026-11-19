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
    bg: 'bg-emerald-50/70',
    border: 'border-emerald-300',
    badgeBg: 'bg-emerald-100',
    badgeText: 'text-emerald-800',
    label: 'AVAILABLE',
    hex: '#22C55E',
  },
  HELD: {
    bg: 'bg-amber-50/70',
    border: 'border-amber-300',
    badgeBg: 'bg-amber-100',
    badgeText: 'text-amber-800',
    label: 'HELD (5M LOCK)',
    hex: '#F59E0B',
  },
  BOOKED: {
    bg: 'bg-sky-50/70',
    border: 'border-sky-300',
    badgeBg: 'bg-sky-100',
    badgeText: 'text-sky-800',
    label: 'BOOKED • ADVANCE PAID',
    hex: '#10B981',
  },
  IN_PLAY: {
    bg: 'bg-amber-50/70',
    border: 'border-amber-300',
    badgeBg: 'bg-amber-100',
    badgeText: 'text-amber-800',
    label: 'IN PLAY • ON GROUND',
    hex: '#3B82F6',
  },
  LATE_OVERDUE: {
    bg: 'bg-rose-50/70',
    border: 'border-rose-300',
    badgeBg: 'bg-rose-100',
    badgeText: 'text-rose-800',
    label: 'LATE OVERDUE (SOS)',
    hex: '#EF4444',
  },
  COMPLETED: {
    bg: 'bg-slate-50',
    border: 'border-slate-200',
    badgeBg: 'bg-slate-100',
    badgeText: 'text-slate-700',
    label: 'COMPLETED & SETTLED',
    hex: '#6B7280',
  },
  CANCELLED_CREDITED: {
    bg: 'bg-slate-50',
    border: 'border-slate-200',
    badgeBg: 'bg-slate-100',
    badgeText: 'text-slate-700',
    label: 'CANCELLED (CREDITED)',
    hex: '#6B7280',
  },
  CANCELLED_PARTIAL: {
    bg: 'bg-slate-50',
    border: 'border-slate-200',
    badgeBg: 'bg-slate-100',
    badgeText: 'text-slate-700',
    label: 'CANCELLED (50% VOUCHER)',
    hex: '#6B7280',
  },
  FORFEITED: {
    bg: 'bg-rose-50/60',
    border: 'border-rose-200',
    badgeBg: 'bg-rose-100',
    badgeText: 'text-rose-800',
    label: 'FORFEITED ADVANCE',
    hex: '#EF4444',
  },
  NO_SHOW_RELEASED: {
    bg: 'bg-rose-50/60',
    border: 'border-rose-200',
    badgeBg: 'bg-rose-100',
    badgeText: 'text-rose-800',
    label: 'NO-SHOW RELEASED',
    hex: '#EF4444',
  },
  BLOCKED: {
    bg: 'bg-slate-100',
    border: 'border-slate-200',
    badgeBg: 'bg-slate-200',
    badgeText: 'text-slate-600',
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
              className={`py-2.5 px-3 rounded-xl font-extrabold text-xs sm:text-sm tracking-wide uppercase transition-all border ${
                isSelected
                  ? 'bg-gradient-to-r from-teal-600 to-emerald-600 text-white border-teal-600 shadow-sm'
                  : 'bg-white text-slate-700 border-slate-200 hover:border-teal-400 shadow-2xs'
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
          className="flex items-center gap-3 p-3 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 font-bold text-sm"
        >
          <WifiOff className="w-5 h-5 text-amber-600 shrink-0" />
          <span>
            OFFLINE MODE: Walk-in holds & new locks are disabled. Post-match balance settlements will queue locally.
          </span>
        </div>
      )}

      {/* High-Contrast Light Theme Outdoor Cards */}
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
              className={`rounded-2xl p-4 border-2 transition-all shadow-xs ${style.bg} ${style.border}`}
            >
              {/* Top Row: Time & Status Badge */}
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div className="flex items-center gap-2">
                  <Clock className="w-5 h-5 text-slate-700 shrink-0" />
                  <span className="text-lg sm:text-xl font-extrabold tracking-tight text-slate-900">
                    {formatTimeRange(slot.start_time, slot.end_time)}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  {slot.status === 'HELD' && (
                    <span
                      data-testid={`hold-timer-${slot.slot_id}`}
                      className="px-2.5 py-1 rounded-lg bg-amber-100 text-amber-800 font-mono font-extrabold text-sm border border-amber-300"
                    >
                      ⏳ {Math.floor(holdRemainingSec / 60)}:
                      {String(holdRemainingSec % 60).padStart(2, '0')}
                    </span>
                  )}

                  {slot.status === 'IN_PLAY' && (
                    <span
                      className={`px-2.5 py-1 rounded-lg font-mono font-extrabold text-sm border ${
                        isOvertime
                          ? 'bg-rose-600 text-white border-rose-700 animate-pulse'
                          : 'bg-amber-100 text-amber-800 border-amber-300'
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
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-4 bg-white/90 p-3 rounded-xl border border-slate-200 shadow-2xs">
                <div>
                  <p className="text-xs uppercase font-bold text-slate-500">Pitch & Rate</p>
                  <p className="text-base font-extrabold text-slate-900 flex items-center gap-1">
                    {slot.pitch_type} • ₹{slot.hourly_rate}/hr
                  </p>
                  {slot.booking && (
                    <p className="text-xs font-bold text-teal-700 mt-0.5">
                      Ref: #{slot.booking.booking_ref} • {slot.booking.captain_name}
                    </p>
                  )}
                </div>

                {slot.booking ? (
                  <div className="sm:text-right">
                    <p className="text-xs uppercase font-bold text-slate-500">
                      Advance: ₹{slot.booking.advance_paid}
                    </p>
                    <p className="text-lg font-black text-amber-700">
                      Balance Due: ₹{slot.booking.balance_due}
                    </p>
                  </div>
                ) : (
                  <div className="sm:text-right">
                    <p className="text-xs uppercase font-bold text-slate-500">Walk-in Advance</p>
                    <p className="text-base font-black text-emerald-700">
                      Linear ₹100/hr Lock
                    </p>
                  </div>
                )}
              </div>

              {/* Action Controls by Slot State */}
              {slot.status === 'AVAILABLE' && (
                <div className="space-y-2">
                  <p className="text-xs font-extrabold uppercase tracking-wider text-emerald-800 flex items-center gap-1">
                    <Zap className="w-4 h-4 text-emerald-600" /> Dual-Pill Live Switch (1-Tap Walk-in Lock)
                  </p>
                  <div className="grid grid-cols-2 gap-3">
                    <button
                      type="button"
                      disabled={!isOnline || pingingSlotId === slot.slot_id}
                      onClick={() => handleWalkInClick(slot, 'UPI_SOUNDBOX')}
                      data-testid={`walkin-upi-${slot.slot_id}`}
                      className="flex items-center justify-center gap-2 py-3 px-4 rounded-xl font-extrabold text-sm uppercase bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-40 disabled:cursor-not-allowed shadow-sm transition"
                    >
                      <Lock className="w-4 h-4" />
                      🔊 UPI / Soundbox
                    </button>
                    <button
                      type="button"
                      disabled={!isOnline || pingingSlotId === slot.slot_id}
                      onClick={() => handleWalkInClick(slot, 'CASH')}
                      data-testid={`walkin-cash-${slot.slot_id}`}
                      className="flex items-center justify-center gap-2 py-3 px-4 rounded-xl font-extrabold text-sm uppercase bg-teal-600 hover:bg-teal-700 text-white disabled:opacity-40 disabled:cursor-not-allowed shadow-sm transition"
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
                    className="flex items-center justify-center gap-2 py-3 px-4 rounded-xl font-extrabold text-sm uppercase bg-sky-600 hover:bg-sky-700 text-white shadow-sm transition"
                  >
                    <Play className="w-4 h-4 fill-current" />
                    ⚽ On Ground (Check-In)
                  </button>
                  <a
                    href={`tel:${slot.booking.captain_phone}`}
                    className="flex items-center justify-center gap-2 py-3 px-4 rounded-xl font-extrabold text-sm uppercase bg-slate-100 hover:bg-slate-200 text-slate-800 border border-slate-200 shadow-2xs transition"
                  >
                    <Phone className="w-4 h-4 text-slate-600" />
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
                    className="flex-1 flex items-center justify-center gap-2 py-3.5 px-5 rounded-xl font-extrabold text-sm uppercase bg-amber-500 hover:bg-amber-600 text-white shadow-sm transition"
                  >
                    <CheckCircle2 className="w-5 h-5" />
                    Collect Balance ₹{slot.booking.balance_due} & Settle
                  </button>
                </div>
              )}

              {slot.status === 'LATE_OVERDUE' && slot.booking && (
                <div className="flex items-center justify-between gap-2 p-3 rounded-xl bg-rose-100/90 border border-rose-300 text-rose-900">
                  <div className="flex items-center gap-2 font-bold text-sm">
                    <AlertTriangle className="w-5 h-5 text-rose-600 shrink-0" />
                    <span>Kickoff +5m Passed! Check SOS Banner above.</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => onCheckIn(slot)}
                    className="px-3 py-2 rounded-lg bg-sky-600 hover:bg-sky-700 text-white font-extrabold text-xs uppercase shadow-sm shrink-0"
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