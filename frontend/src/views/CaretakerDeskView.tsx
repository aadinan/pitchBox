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
import { MultiGroundCalendar } from '../components/MultiGroundCalendar';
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
  const activeTurfId = slots[0]?.turf_id || 'turf-arena-01';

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
          void onWalkInPing(candidate, 'CASH');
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
          void onCheckIn(candidate);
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
      {/* Desktop Reception Shortcut Bar (Light Theme) */}
      <div
        data-testid="pos-shortcut-bar"
        className="flex flex-wrap items-center justify-between gap-3 bg-slate-100 border border-slate-200 rounded-2xl px-4 py-2.5 shadow-2xs"
      >
        <div className="flex items-center gap-2 text-xs font-black uppercase tracking-wider text-slate-800">
          <Keyboard className="w-4 h-4 text-teal-600" />
          <span>Reception Desk Hotkeys:</span>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs font-bold font-mono">
          <span className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-teal-800 shadow-2xs">
            <kbd className="font-black text-slate-900 bg-slate-100 px-1 py-0.5 rounded">[N]</kbd> / <kbd className="font-black text-slate-900 bg-slate-100 px-1 py-0.5 rounded">[F1]</kbd> 1-Tap Walk-In Lock
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-amber-800 shadow-2xs">
            <kbd className="font-black text-slate-900 bg-slate-100 px-1 py-0.5 rounded">[C]</kbd> Check-In Match
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-sky-800 shadow-2xs">
            <kbd className="font-black text-slate-900 bg-slate-100 px-1 py-0.5 rounded">[S]</kbd> Soundbox Settle
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-slate-600 shadow-2xs">
            <kbd className="font-black text-slate-900 bg-slate-100 px-1 py-0.5 rounded">[Esc]</kbd> Close Modal
          </span>
        </div>
      </div>

      {/* Mobile / Tablet Multi-Ground Calendar View (< 1024px) */}
      <div className="lg:hidden">
        <SosAlert
          overdueSlots={overdueSlots}
          onCallCaptain={onCallCaptain}
          onMarkInTransit={onMarkInTransit}
          onReleaseNoShow={onReleaseNoShow}
        />
        <MultiGroundCalendar
          turf_id={activeTurfId}
          isOnline={isOnline}
          onWalkInPing={onWalkInPing}
          onCheckIn={onCheckIn}
          onOpenSettleModal={onOpenSettleModal}
          initialSlots={slots}
          selectedPitch={selectedPitch}
          onSelectPitch={onSelectPitch}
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
                className="bg-white border border-slate-200 shadow-xs rounded-2xl p-3 flex flex-col gap-3"
              >
                <div className="border-b border-slate-200 pb-2 flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-black uppercase tracking-wider text-slate-900">
                      {pitch}
                    </h3>
                    <p className="text-[11px] font-bold text-slate-500 font-mono">
                      06:00 AM – 01:00 AM
                    </p>
                  </div>
                  <span className="px-2 py-0.5 rounded-full text-[11px] font-black font-mono bg-slate-100 text-teal-800 border border-slate-200">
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
                        className={`rounded-xl p-3 border-2 transition cursor-pointer shadow-2xs ${
                          isFocused ? 'ring-2 ring-teal-500 ' : ''
                        }${
                          slot.status === 'AVAILABLE'
                            ? 'bg-emerald-50/70 border-emerald-300'
                            : slot.status === 'IN_PLAY'
                            ? 'bg-amber-50/70 border-amber-300'
                            : slot.status === 'BOOKED'
                            ? 'bg-sky-50/70 border-sky-300'
                            : slot.status === 'HELD'
                            ? 'bg-amber-50/70 border-amber-300'
                            : slot.status === 'LATE_OVERDUE'
                            ? 'bg-rose-50/70 border-rose-300'
                            : slot.status === 'BLOCKED'
                            ? 'bg-slate-100 border-slate-200 opacity-75'
                            : 'bg-slate-50 border-slate-200'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-1 mb-1">
                          <span className="text-xs font-black font-mono text-slate-900">
                            {formatShortTime(slot.start_time)}
                          </span>
                          <span
                            className={`text-[10px] font-black uppercase px-1.5 py-0.5 rounded font-mono ${
                              slot.status === 'AVAILABLE'
                                ? 'bg-emerald-100 text-emerald-800'
                                : slot.status === 'IN_PLAY' || slot.status === 'HELD'
                                ? 'bg-amber-100 text-amber-800'
                                : slot.status === 'BOOKED'
                                ? 'bg-sky-100 text-sky-800'
                                : slot.status === 'LATE_OVERDUE'
                                ? 'bg-rose-100 text-rose-800'
                                : 'bg-slate-200 text-slate-700'
                            }`}
                          >
                            {slot.status}
                          </span>
                        </div>

                        <div className="flex items-center justify-between text-xs font-bold font-mono text-slate-700 mb-2">
                          <span>₹{slot.hourly_rate}/hr</span>
                          {slot.flash_discount_active && (
                            <span className="inline-flex items-center gap-0.5 text-[10px] font-black text-amber-700">
                              <Sparkles className="w-3 h-3" /> FLASH
                            </span>
                          )}
                        </div>

                        {slot.booking && (
                          <div className="bg-white/90 border border-slate-200 rounded-lg p-2 mb-2 text-xs font-mono shadow-2xs">
                            <p className="font-black text-slate-900 truncate">
                              {slot.booking.captain_name} (#{slot.booking.booking_ref})
                            </p>
                            <p className="text-amber-700 font-bold">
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
                                void onWalkInPing(slot, 'UPI_SOUNDBOX');
                              }}
                              className="py-1.5 px-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-extrabold text-[11px] uppercase flex items-center justify-center gap-1 disabled:opacity-40 shadow-2xs transition"
                            >
                              {!isOnline ? <Lock className="w-3 h-3" /> : <Volume2 className="w-3 h-3" />}
                              UPI
                            </button>
                            <button
                              type="button"
                              disabled={!isOnline}
                              onClick={(e) => {
                                e.stopPropagation();
                                void onWalkInPing(slot, 'CASH');
                              }}
                              className="py-1.5 px-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white font-extrabold text-[11px] uppercase flex items-center justify-center gap-1 disabled:opacity-40 shadow-2xs transition"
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
                                void onCheckIn(slot);
                              }}
                              className="py-1.5 px-2 rounded-lg bg-sky-600 hover:bg-sky-700 text-white font-extrabold text-[11px] uppercase flex items-center justify-center gap-1 shadow-2xs transition"
                            >
                              <Play className="w-3 h-3" /> Check-In
                            </button>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                onOpenSettleModal(slot);
                              }}
                              className="py-1.5 px-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-extrabold text-[11px] uppercase shadow-2xs transition"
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
                            className="w-full py-2 rounded-lg bg-amber-500 hover:bg-amber-600 text-white font-extrabold text-xs uppercase shadow-sm transition"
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
          <div className="bg-rose-50 border border-rose-200 rounded-2xl p-3.5 shadow-xs">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-black uppercase tracking-wider text-rose-800 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-rose-600" />
                SOS Overdue (+5m)
              </span>
              <span className="px-2 py-0.5 rounded-full text-xs font-black font-mono bg-rose-600 text-white">
                {overdueSlots.length}
              </span>
            </div>
            {overdueSlots.length === 0 ? (
              <p className="text-xs text-rose-700/80 font-bold">
                Zero overdue check-ins.
              </p>
            ) : (
              <div className="space-y-2">
                {overdueSlots.map((s) => (
                  <div
                    key={s.slot_id}
                    className="bg-white border border-rose-200 rounded-xl p-2.5 text-xs space-y-2 shadow-2xs"
                  >
                    <div className="flex justify-between font-black text-slate-900 font-mono">
                      <span>{s.booking?.captain_name}</span>
                      <span className="text-rose-700">#{s.booking?.booking_ref}</span>
                    </div>
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        onClick={() => onCallCaptain(s)}
                        className="flex-1 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-700 text-white font-bold flex items-center justify-center gap-1 text-[11px]"
                      >
                        <PhoneCall className="w-3 h-3" /> Call ({s.booking?.call_attempts ?? 0})
                      </button>
                      <button
                        type="button"
                        onClick={() => onReleaseNoShow(s)}
                        className="py-1.5 px-2 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-bold text-[11px]"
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
          <div className="bg-sky-50 border border-sky-200 rounded-2xl p-3.5 shadow-xs">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-black uppercase tracking-wider text-sky-800 flex items-center gap-1.5">
                <Clock className="w-4 h-4 text-sky-600" />
                Active In-Play Matches
              </span>
              <span className="px-2 py-0.5 rounded-full text-xs font-black font-mono bg-sky-600 text-white">
                {inPlaySlots.length}
              </span>
            </div>
            {inPlaySlots.length === 0 ? (
              <p className="text-xs text-sky-700/80 font-bold">
                No active matches on turf right now.
              </p>
            ) : (
              <div className="space-y-2">
                {inPlaySlots.map((s) => (
                  <div
                    key={s.slot_id}
                    className="bg-white border border-sky-200 rounded-xl p-2.5 text-xs space-y-2 shadow-2xs"
                  >
                    <div className="flex justify-between font-black text-slate-900 font-mono">
                      <span>{s.pitch_type}</span>
                      <span className="text-amber-600">Due ₹{s.booking?.balance_due}</span>
                    </div>
                    <p className="text-slate-600 font-bold font-mono">
                      {s.booking?.captain_name} • #{s.booking?.booking_ref}
                    </p>
                    <button
                      type="button"
                      onClick={() => onOpenSettleModal(s)}
                      className="w-full py-1.5 rounded-lg bg-amber-500 hover:bg-amber-600 text-white font-extrabold text-xs uppercase shadow-2xs"
                    >
                      Settle Balance [S]
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* HELD Pending Payment Countdown Dock */}
          <div className="bg-amber-50 border border-amber-200 rounded-2xl p-3.5 shadow-xs">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-black uppercase tracking-wider text-amber-800 flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-amber-600" />
                Pending Holds (5m Lock)
              </span>
              <span className="px-2 py-0.5 rounded-full text-xs font-black font-mono bg-amber-500 text-white">
                {heldSlots.length}
              </span>
            </div>
            {heldSlots.length === 0 ? (
              <p className="text-xs text-amber-700/80 font-bold">
                No active WhatsApp or walk-in holds.
              </p>
            ) : (
              <div className="space-y-2">
                {heldSlots.map((s) => (
                  <div
                    key={s.slot_id}
                    className="bg-white border border-amber-200 rounded-xl p-2.5 text-xs shadow-2xs"
                  >
                    <p className="font-black text-slate-900">{s.pitch_type}</p>
                    <p className="text-amber-700 font-bold font-mono">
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