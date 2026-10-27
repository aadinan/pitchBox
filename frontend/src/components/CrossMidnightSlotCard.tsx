import React, { useState, useEffect } from 'react';
import {
  Phone,
  Lock,
  Play,
  CheckCircle2,
  Clock,
  AlertTriangle,
  IndianRupee,
  Zap,
  Moon,
} from 'lucide-react';
import { TurfSlot } from '../types/slot';
import { STATUS_STYLES } from './SlotGrid';

export interface CrossMidnightSlotCardProps {
  slot: TurfSlot;
  isOnline: boolean;
  onWalkInPing: (slot: TurfSlot, mode: 'UPI_SOUNDBOX' | 'CASH') => Promise<void>;
  onCheckIn: (slot: TurfSlot) => Promise<void>;
  onOpenSettleModal: (slot: TurfSlot) => void;
}

function formatCrossMidnightTime(startIso: string, endIso: string): string {
  const start = new Date(startIso);
  const end = new Date(endIso);
  const fmt = (d: Date) =>
    d
      .toLocaleTimeString('en-IN', {
        hour: '2-digit',
        minute: '2-digit',
        hour12: true,
      })
      .toUpperCase();
  return `${fmt(start)} → ${fmt(end)}`;
}

export const CrossMidnightSlotCard: React.FC<CrossMidnightSlotCardProps> = ({
  slot,
  isOnline,
  onWalkInPing,
  onCheckIn,
  onOpenSettleModal,
}) => {
  const [nowMs, setNowMs] = useState<number>(Date.now());
  const [pinging, setPinging] = useState<boolean>(false);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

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
      Math.floor(
        (nowMs - new Date(slot.booking.checked_in_at).getTime()) / 60000
      )
    );
  }

  const isOvertime = inPlayElapsedMin > 60;

  const handleWalkIn = async (mode: 'UPI_SOUNDBOX' | 'CASH') => {
    if (!isOnline) return;
    setPinging(true);
    try {
      await onWalkInPing(slot, mode);
    } finally {
      setPinging(false);
    }
  };

  return (
    <div
      data-testid={`slot-card-${slot.slot_id}`}
      data-status={slot.status}
      data-cross-midnight="true"
      className={`rounded-2xl p-4 border-2 transition-all ${style.bg} border-[#F59E0B] shadow-[0_0_20px_rgba(245,158,11,0.15)]`}
    >
      {/* Cross-Midnight Warning Banner */}
      <div
        data-testid={`cross-midnight-badge-${slot.slot_id}`}
        className="flex flex-wrap items-center justify-between gap-2 mb-3 px-3 py-1.5 rounded-xl bg-[#2E2008] border border-[#F59E0B] text-[#F59E0B] text-xs font-black tracking-wide"
      >
        <span className="flex items-center gap-1.5">
          <Moon className="w-3.5 h-3.5 shrink-0" />
          ⚠️ CROSSES MIDNIGHT — Ends next day
        </span>
        {slot.cross_midnight_end_date && (
          <span className="font-mono text-[11px] bg-black/60 px-2 py-0.5 rounded text-amber-300">
            Ends {slot.cross_midnight_end_date}
          </span>
        )}
      </div>

      {/* Top Row: Time & Status Badge */}
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex flex-wrap items-center gap-2">
          <Clock className="w-5 h-5 text-[#F59E0B] shrink-0" />
          <span className="text-lg sm:text-xl font-black tracking-tight text-white font-mono">
            {formatCrossMidnightTime(slot.start_time, slot.end_time)}
          </span>
          <span
            data-testid={`next-day-pill-${slot.slot_id}`}
            className="px-2 py-0.5 rounded-md bg-[#F59E0B] text-black font-mono font-black text-xs"
          >
            (+1)
          </span>
        </div>

        <div className="flex items-center gap-2">
          {slot.status === 'HELD' && (
            <span
              data-testid={`hold-timer-${slot.slot_id}`}
              className="px-2.5 py-1 rounded-lg bg-black/80 text-[#F59E0B] font-mono font-extrabold text-sm border border-[#F59E0B]"
            >
              ⏳ {Math.floor(holdRemainingSec / 60)}:
              {String(holdRemainingSec % 60).padStart(2, '0')}
            </span>
          )}

          {slot.status === 'IN_PLAY' && (
            <span
              className={`px-2.5 py-1 rounded-lg font-mono font-extrabold text-sm border ${
                isOvertime
                  ? 'bg-[#F43F5E] text-white border-white animate-pulse'
                  : 'bg-black/80 text-[#06B6D4] border-[#06B6D4]'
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
          <p className="text-xs uppercase font-bold text-gray-400">
            {slot.ground_name ? `${slot.ground_name} • ` : ''}Pitch & Rate
          </p>
          <p className="text-base font-extrabold text-white flex items-center gap-1 font-mono">
            {slot.pitch_type} • ₹{slot.hourly_rate}/hr
          </p>
          {slot.booking && (
            <p className="text-xs font-bold text-[#10B981] mt-0.5 font-mono">
              Ref: #{slot.booking.booking_ref} • {slot.booking.captain_name}
            </p>
          )}
        </div>

        {slot.booking ? (
          <div className="sm:text-right font-mono">
            <p className="text-xs uppercase font-bold text-gray-400">
              Advance: ₹{slot.booking.advance_paid}
            </p>
            <p className="text-lg font-black text-[#F59E0B]">
              Balance Due: ₹{slot.booking.balance_due}
            </p>
          </div>
        ) : (
          <div className="sm:text-right">
            <p className="text-xs uppercase font-bold text-gray-400">
              Walk-in Advance
            </p>
            <p className="text-base font-black text-[#10B981] font-mono">
              Linear ₹100/hr Lock
            </p>
          </div>
        )}
      </div>

      {/* Action Controls by Slot State */}
      {slot.status === 'AVAILABLE' && (
        <div className="space-y-2">
          <p className="text-xs font-extrabold uppercase tracking-wider text-[#10B981] flex items-center gap-1">
            <Zap className="w-4 h-4" /> Dual-Pill Live Switch (1-Tap Walk-in Lock)
          </p>
          <div className="grid grid-cols-2 gap-3">
            <button
              type="button"
              disabled={!isOnline || pinging}
              onClick={() => handleWalkIn('UPI_SOUNDBOX')}
              data-testid={`walkin-upi-${slot.slot_id}`}
              className="flex items-center justify-center gap-2 py-3.5 px-4 rounded-xl font-black text-sm uppercase bg-[#10B981] text-black hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed border-2 border-[#06B6D4] shadow-md"
            >
              <Lock className="w-4 h-4" />
              🔊 UPI / Soundbox
            </button>
            <button
              type="button"
              disabled={!isOnline || pinging}
              onClick={() => handleWalkIn('CASH')}
              data-testid={`walkin-cash-${slot.slot_id}`}
              className="flex items-center justify-center gap-2 py-3.5 px-4 rounded-xl font-black text-sm uppercase bg-[#F59E0B] text-black hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed border-2 border-[#F59E0B] shadow-md"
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
            className="flex items-center justify-center gap-2 py-3.5 px-4 rounded-xl font-black text-base uppercase bg-[#06B6D4] text-black hover:opacity-90 border-2 border-[#06B6D4] shadow-md"
          >
            <Play className="w-5 h-5 fill-current" />
            ⚽ On Ground (Check-In)
          </button>
          <a
            href={`tel:${slot.booking.captain_phone}`}
            className="flex items-center justify-center gap-2 py-3.5 px-4 rounded-xl font-black text-base uppercase bg-[#0F1927] text-white hover:border-[#06B6D4] border-2 border-[#1E2D40]"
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
            className="flex-1 flex items-center justify-center gap-2 py-4 px-5 rounded-xl font-black text-base uppercase bg-[#10B981] text-black hover:opacity-90 border-2 border-[#06B6D4] shadow-lg"
          >
            <CheckCircle2 className="w-5 h-5" />
            Collect Balance ₹{slot.booking.balance_due} & Settle
          </button>
        </div>
      )}

      {slot.status === 'LATE_OVERDUE' && slot.booking && (
        <div className="flex items-center justify-between gap-2 p-3 rounded-xl bg-[#311115] border border-[#F43F5E] text-rose-100">
          <div className="flex items-center gap-2 font-bold text-sm">
            <AlertTriangle className="w-5 h-5 text-[#F43F5E] shrink-0" />
            <span>Kickoff +5m Passed! Check SOS Banner above.</span>
          </div>
          <button
            type="button"
            onClick={() => onCheckIn(slot)}
            className="px-3 py-2 rounded-lg bg-[#06B6D4] text-black font-black text-xs uppercase shrink-0"
          >
            ⚽ Arrived Now
          </button>
        </div>
      )}
    </div>
  );
};
