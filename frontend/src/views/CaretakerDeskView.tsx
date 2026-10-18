import React, { useState, useEffect } from 'react';
import {
  Keyboard,
  Clock,
  PhoneCall,
  Play,
  Volume2,
  Banknote,
  Lock,
  CheckCircle2,
  AlertTriangle,
  Sparkles,
} from 'lucide-react';
import { TurfSlot, PitchType } from '../types/slot';
import { SlotGrid } from '../components/SlotGrid';
import { SosAlert } from '../components/SosAlert';

const ALL_PITCHES: PitchType[] = [
  '5s Football',
  '7s Football',
  '11s Football',
  'Box Cricket',
];

interface CaretakerDeskViewProps {
  slots: TurfSlot[];
  selectedPitch: PitchType;
  onSelectPitch: (pitch: PitchType) => void;
  isOnline: boolean;
  onWalkInPing: (slot: TurfSlot, mode: 'UPI_SOUNDBOX' | 'CASH') => Promise<void>;
  onCheckIn: (slot: TurfSlot) => Promise<void>;
  onOpenSettleModal: (slot: TurfSlot) => void;
  onCallCaptain: (slot: TurfSlot) => void;
  onMarkInTransit: (slot: TurfSlot) => void;
  onReleaseNoShow: (slot: TurfSlot) => void;
  onCloseModals: () => void;
}

function formatShortTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

export const CaretakerDeskView: React.FC<CaretakerDeskViewProps> = ({
  slots,
  selectedPitch,
  onSelectPitch,
  isOnline,
  onWalkInPing,
  onCheckIn,
  onOpenSettleModal,
  onCallCaptain,
  onMarkInTransit,
  onReleaseNoShow,
  onCloseModals,
}) => {
  const [focusedSlotId, setFocusedSlotId] = useState<string | null>(
    slots[0]?.slot_id ?? null
  );

  const focusedSlot =
    slots.find((s) => s.slot_id === focusedSlotId) || slots[0] || null;

  // Keyboard shortcuts for Desktop Reception POS
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT')
      ) {
        return;
      }

      if (e.key === 'Escape') {
        onCloseModals();
        return;
      }

      if (e.key === 'n' || e.key === 'N' || e.key === 'F1') {
        e.preventDefault();
        const candidate =
          focusedSlot?.status === 'AVAILABLE'
            ? focusedSlot
            : slots.find((s) => s.status === 'AVAILABLE');
        if (candidate) {
          onWalkInPing(candidate, 'CASH');
        }
        return;
      }

      if (e.key === 's' || e.key === 'S') {
        e.preventDefault();
        const candidate =
          focusedSlot &&
          (focusedSlot.status === 'IN_PLAY' || focusedSlot.status === 'BOOKED')
            ? focusedSlot
            : slots.find(
                (s) => s.status === 'IN_PLAY' || s.status === 'BOOKED'
              );
        if (candidate) {
          onOpenSettleModal(candidate);
        }
        return;
      }

      if (e.key === 'c' || e.key === 'C') {
        e.preventDefault();
        const candidate =
          focusedSlot &&
          (focusedSlot.status === 'BOOKED' ||
            focusedSlot.status === 'LATE_OVERDUE')
            ? focusedSlot
            : slots.find(
                (s) => s.status === 'BOOKED' || s.status === 'LATE_OVERDUE'
              );
        if (candidate) {
          onCheckIn(candidate);
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [
    focusedSlot,
    slots,
    onWalkInPing,
    onOpenSettleModal,
    onCheckIn,
    onCloseModals,
  ]);

  const overdueSlots = slots.filter((s) => s.status === 'LATE_OVERDUE');
  const inPlaySlots = slots.filter((s) => s.status === 'IN_PLAY');
  const heldSlots = slots.filter((s) => s.status === 'HELD');

  return (
    <div className="space-y-4">
      {/* Desktop Reception Shortcut Bar */}
      <div
        data-testid="pos-shortcut-bar"
        className="flex flex-wrap items-center justify-between gap-3 bg-[#111827] border-2 border-gray-700 rounded-2xl px-4 py-2.5"
      >
        <div className="flex items-center gap-2 text-xs font-black uppercase tracking-wider text-gray-300">
          <Keyboard className="w-4 h-4 text-emerald-400" />
          <span>Reception Desk Hotkeys:</span>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs font-bold">
          <span className="px-2.5 py-1 rounded-lg bg-gray-900 border border-gray-600 text-emerald-300">
            <kbd className="font-black text-white">[N]</kbd> / <kbd className="font-black text-white">[F1]</kbd> 1-Tap Walk-In Lock
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-gray-900 border border-gray-600 text-amber-300">
            <kbd className="font-black text-white">[C]</kbd> Check-In Match
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-gray-900 border border-gray-600 text-sky-300">
            <kbd className="font-black text-white">[S]</kbd> Soundbox Settle
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-gray-900 border border-gray-600 text-gray-300">
            <kbd className="font-black text-white">[Esc]</kbd> Close Modal
          </span>
        </div>
      </div>

      {/* Mobile / Tablet Single-Column View (< 1024px) */}
      <div className="lg:hidden">
        <SosAlert
          overdueSlots={overdueSlots}
          onCallCaptain={onCallCaptain}
          onMarkInTransit={onMarkInTransit}
          onReleaseNoShow={onReleaseNoShow}
        />
        <SlotGrid
          slots={slots}
          selectedPitch={selectedPitch}
          onSelectPitch={onSelectPitch}
          isOnline={isOnline}
          onWalkInPing={onWalkInPing}
          onCheckIn={onCheckIn}
          onOpenSettleModal={onOpenSettleModal}
        />
      </div>

      {/* Desktop Widescreen Multi-Pitch Matrix + Live Dock (>= 1024px) */}
      <div
        data-testid="desktop-widescreen-matrix"
        className="hidden lg:grid lg:grid-cols-12 gap-5 items-start"
      >
        {/* 4-Pitch Side-by-Side Columns (9 cols) */}
        <div className="col-span-9 grid grid-cols-4 gap-3">
          {ALL_PITCHES.map((pitch) => {
            const pitchSlots = slots.filter((s) => s.pitch_type === pitch);
            return (
              <div
                key={pitch}
                data-testid={`pitch-column-${pitch}`}
                className="bg-[#0E1525] border-2 border-gray-800 rounded-2xl p-3 flex flex-col gap-3"
              >
                <div className="border-b border-gray-800 pb-2 flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-black uppercase tracking-wider text-white">
                      {pitch}
                    </h3>
                    <p className="text-[11px] font-bold text-gray-400">
                      06:00 AM – 01:00 AM
                    </p>
                  </div>
                  <span className="px-2 py-0.5 rounded-full text-[11px] font-black bg-gray-800 text-emerald-400">
                    {pitchSlots.length} Slots
                  </span>
                </div>

                <div className="space-y-2.5">
                  {pitchSlots.map((slot) => {
                    const isFocused = focusedSlot?.slot_id === slot.slot_id;
                    return (
                      <div
                        key={slot.slot_id}
                        onClick={() => setFocusedSlotId(slot.slot_id)}
                        data-testid={`desktop-slot-${slot.slot_id}`}
                        className={`rounded-xl p-3 border-2 transition cursor-pointer ${
                          isFocused ? 'ring-2 ring-white ' : ''
                        }${
                          slot.status === 'AVAILABLE'
                            ? 'bg-emerald-950/60 border-emerald-500'
                            : slot.status === 'IN_PLAY'
                            ? 'bg-sky-950/80 border-sky-400'
                            : slot.status === 'BOOKED'
                            ? 'bg-emerald-900/70 border-emerald-300'
                            : slot.status === 'HELD'
                            ? 'bg-amber-950/75 border-amber-400'
                            : slot.status === 'LATE_OVERDUE'
                            ? 'bg-red-950/90 border-red-500'
                            : slot.status === 'BLOCKED'
                            ? 'bg-gray-900 border-gray-600 opacity-75'
                            : 'bg-gray-900 border-gray-700'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-1 mb-1">
                          <span className="text-xs font-black text-white">
                            {formatShortTime(slot.start_time)}
                          </span>
                          <span className="text-[10px] font-black uppercase px-1.5 py-0.5 rounded bg-black/50 text-white">
                            {slot.status}
                          </span>
                        </div>

                        <div className="flex items-center justify-between text-xs font-bold text-gray-200 mb-2">
                          <span>₹{slot.hourly_rate}/hr</span>
                          {slot.flash_discount_active && (
                            <span className="inline-flex items-center gap-0.5 text-[10px] font-black text-amber-300">
                              <Sparkles className="w-3 h-3" /> FLASH
                            </span>
                          )}
                        </div>

                        {slot.booking && (
                          <div className="bg-black/40 rounded-lg p-2 mb-2 text-xs">
                            <p className="font-black text-white truncate">
                              {slot.booking.captain_name} (#{slot.booking.booking_ref})
                            </p>
                            <p className="text-amber-300 font-bold">
                              Due: ₹{slot.booking.balance_due}
                            </p>
                          </div>
                        )}

                        {slot.status === 'AVAILABLE' && (
                          <div className="grid grid-cols-2 gap-1.5">
                            <button
                              type="button"
                              disabled={!isOnline}
                              onClick={(e) => {
                                e.stopPropagation();
                                onWalkInPing(slot, 'UPI_SOUNDBOX');
                              }}
                              className="py-1.5 px-2 rounded-lg bg-emerald-400 text-black font-black text-[11px] uppercase flex items-center justify-center gap-1 disabled:opacity-40"
                            >
                              {!isOnline ? <Lock className="w-3 h-3" /> : <Volume2 className="w-3 h-3" />}
                              UPI
                            </button>
                            <button
                              type="button"
                              disabled={!isOnline}
                              onClick={(e) => {
                                e.stopPropagation();
                                onWalkInPing(slot, 'CASH');
                              }}
                              className="py-1.5 px-2 rounded-lg bg-amber-400 text-black font-black text-[11px] uppercase flex items-center justify-center gap-1 disabled:opacity-40"
                            >
                              {!isOnline ? <Lock className="w-3 h-3" /> : <Banknote className="w-3 h-3" />}
                              Cash
                            </button>
                          </div>
                        )}

                        {slot.status === 'BOOKED' && (
                          <div className="grid grid-cols-2 gap-1.5">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                onCheckIn(slot);
                              }}
                              className="py-1.5 px-2 rounded-lg bg-sky-400 text-black font-black text-[11px] uppercase flex items-center justify-center gap-1"
                            >
                              <Play className="w-3 h-3" /> Check-In
                            </button>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                onOpenSettleModal(slot);
                              }}
                              className="py-1.5 px-2 rounded-lg bg-emerald-400 text-black font-black text-[11px] uppercase"
                            >
                              ₹ Settle
                            </button>
                          </div>
                        )}

                        {slot.status === 'IN_PLAY' && (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              onOpenSettleModal(slot);
                            }}
                            className="w-full py-2 rounded-lg bg-amber-400 text-black font-black text-xs uppercase"
                          >
                            Collect ₹{slot.booking?.balance_due ?? 0}
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>

        {/* Right-Hand Persistent Live Dock (3 cols) */}
        <aside
          data-testid="caretaker-live-dock"
          className="col-span-3 space-y-4 sticky top-20"
        >
          {/* SOS Overdue Dock Section */}
          <div className="bg-red-950/70 border-2 border-red-500 rounded-2xl p-3.5">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-black uppercase tracking-wider text-red-200 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-red-400" />
                SOS Overdue (+5m)
              </span>
              <span className="px-2 py-0.5 rounded-full text-xs font-black bg-red-500 text-black">
                {overdueSlots.length}
              </span>
            </div>
            {overdueSlots.length === 0 ? (
              <p className="text-xs text-red-200/70 font-bold">
                Zero overdue check-ins.
              </p>
            ) : (
              <div className="space-y-2">
                {overdueSlots.map((s) => (
                  <div
                    key={s.slot_id}
                    className="bg-black/50 border border-red-400/50 rounded-xl p-2.5 text-xs space-y-2"
                  >
                    <div className="flex justify-between font-black text-white">
                      <span>{s.booking?.captain_name}</span>
                      <span>#{s.booking?.booking_ref}</span>
                    </div>
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        onClick={() => onCallCaptain(s)}
                        className="flex-1 py-1.5 rounded-lg bg-white text-black font-black flex items-center justify-center gap-1"
                      >
                        <PhoneCall className="w-3 h-3" /> Call ({s.booking?.call_attempts ?? 0})
                      </button>
                      <button
                        type="button"
                        onClick={() => onReleaseNoShow(s)}
                        className="py-1.5 px-2 rounded-lg bg-red-500 text-black font-black"
                      >
                        Release
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Active IN_PLAY Matches Dock */}
          <div className="bg-[#0E1525] border-2 border-sky-500/80 rounded-2xl p-3.5">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-black uppercase tracking-wider text-sky-300 flex items-center gap-1.5">
                <Clock className="w-4 h-4 text-sky-400" />
                Active In-Play Matches
              </span>
              <span className="px-2 py-0.5 rounded-full text-xs font-black bg-sky-400 text-black">
                {inPlaySlots.length}
              </span>
            </div>
            {inPlaySlots.length === 0 ? (
              <p className="text-xs text-gray-400 font-bold">
                No active matches on turf right now.
              </p>
            ) : (
              <div className="space-y-2">
                {inPlaySlots.map((s) => (
                  <div
                    key={s.slot_id}
                    className="bg-sky-950/60 border border-sky-500/50 rounded-xl p-2.5 text-xs space-y-2"
                  >
                    <div className="flex justify-between font-black text-white">
                      <span>{s.pitch_type}</span>
                      <span className="text-amber-300">Due ₹{s.booking?.balance_due}</span>
                    </div>
                    <p className="text-gray-300 font-bold">
                      {s.booking?.captain_name} • #{s.booking?.booking_ref}
                    </p>
                    <button
                      type="button"
                      onClick={() => onOpenSettleModal(s)}
                      className="w-full py-1.5 rounded-lg bg-amber-400 text-black font-black uppercase"
                    >
                      Settle Balance [S]
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* HELD Pending Payment Countdown Dock */}
          <div className="bg-[#0E1525] border-2 border-amber-500/80 rounded-2xl p-3.5">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-black uppercase tracking-wider text-amber-300 flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-amber-400" />
                Pending Holds (5m Lock)
              </span>
              <span className="px-2 py-0.5 rounded-full text-xs font-black bg-amber-400 text-black">
                {heldSlots.length}
              </span>
            </div>
            {heldSlots.length === 0 ? (
              <p className="text-xs text-gray-400 font-bold">
                No active WhatsApp or walk-in holds.
              </p>
            ) : (
              <div className="space-y-2">
                {heldSlots.map((s) => (
                  <div
                    key={s.slot_id}
                    className="bg-amber-950/40 border border-amber-500/40 rounded-xl p-2.5 text-xs"
                  >
                    <p className="font-black text-white">{s.pitch_type}</p>
                    <p className="text-amber-300 font-bold">
                      {formatShortTime(s.start_time)} • Awaiting UPI QR
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
};
