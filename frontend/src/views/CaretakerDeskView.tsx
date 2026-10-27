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
      {/* Desktop Reception Shortcut Bar */}
      <div
        data-testid="pos-shortcut-bar"
        className="flex flex-wrap items-center justify-between gap-3 bg-[#090D16] border-2 border-[#1E2D40] rounded-2xl px-4 py-2.5"
      >
        <div className="flex items-center gap-2 text-xs font-black uppercase tracking-wider text-gray-300">
          <Keyboard className="w-4 h-4 text-[#10B981]" />
          <span>Reception Desk Hotkeys:</span>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs font-bold font-mono">
          <span className="px-2.5 py-1 rounded-lg bg-[#0F1927] border border-[#1E2D40] text-[#10B981]">
            <kbd className="font-black text-white">[N]</kbd> / <kbd className="font-black text-white">[F1]</kbd> 1-Tap Walk-In Lock
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-[#0F1927] border border-[#1E2D40] text-[#F59E0B]">
            <kbd className="font-black text-white">[C]</kbd> Check-In Match
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-[#0F1927] border border-[#1E2D40] text-[#06B6D4]">
            <kbd className="font-black text-white">[S]</kbd> Soundbox Settle
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-[#0F1927] border border-[#1E2D40] text-gray-300">
            <kbd className="font-black text-white">[Esc]</kbd> Close Modal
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
                className="bg-[#090D16] border-2 border-[#1E2D40] rounded-2xl p-3 flex flex-col gap-3"
              >
                <div className="border-b border-[#1E2D40] pb-2 flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-black uppercase tracking-wider text-white">
                      {pitch}
                    </h3>
                    <p className="text-[11px] font-bold text-gray-400 font-mono">
                      06:00 AM – 01:00 AM
                    </p>
                  </div>
                  <span className="px-2 py-0.5 rounded-full text-[11px] font-black font-mono bg-[#0F1927] text-[#10B981]">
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
                          isFocused ? 'ring-2 ring-[#06B6D4] ' : ''
                        }${
                          slot.status === 'AVAILABLE'
                            ? 'bg-[#0F291E] border-[#10B981]'
                            : slot.status === 'IN_PLAY'
                            ? 'bg-[#0F1E3A] border-[#06B6D4]'
                            : slot.status === 'BOOKED'
                            ? 'bg-[#0B2620] border-[#10B981]'
                            : slot.status === 'HELD'
                            ? 'bg-[#2E2008] border-[#F59E0B]'
                            : slot.status === 'LATE_OVERDUE'
                            ? 'bg-[#311115] border-[#F43F5E]'
                            : slot.status === 'BLOCKED'
                            ? 'bg-[#1C1D24] border-gray-600 opacity-75'
                            : 'bg-[#181B20] border-gray-700'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-1 mb-1">
                          <span className="text-xs font-black font-mono text-white">
                            {formatShortTime(slot.start_time)}
                          </span>
                          <span className="text-[10px] font-black uppercase px-1.5 py-0.5 rounded bg-black/50 text-white">
                            {slot.status}
                          </span>
                        </div>

                        <div className="flex items-center justify-between text-xs font-bold font-mono text-gray-200 mb-2">
                          <span>₹{slot.hourly_rate}/hr</span>
                          {slot.flash_discount_active && (
                            <span className="inline-flex items-center gap-0.5 text-[10px] font-black text-[#F59E0B]">
                              <Sparkles className="w-3 h-3" /> FLASH
                            </span>
                          )}
                        </div>

                        {slot.booking && (
                          <div className="bg-black/40 rounded-lg p-2 mb-2 text-xs font-mono">
                            <p className="font-black text-white truncate">
                              {slot.booking.captain_name} (#{slot.booking.booking_ref})
                            </p>
                            <p className="text-[#F59E0B] font-bold">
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
                              className="py-1.5 px-2 rounded-lg bg-[#10B981] text-black font-black text-[11px] uppercase flex items-center justify-center gap-1 disabled:opacity-40"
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
                              className="py-1.5 px-2 rounded-lg bg-[#F59E0B] text-black font-black text-[11px] uppercase flex items-center justify-center gap-1 disabled:opacity-40"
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
                              className="py-1.5 px-2 rounded-lg bg-[#06B6D4] text-black font-black text-[11px] uppercase flex items-center justify-center gap-1"
                            >
                              <Play className="w-3 h-3" /> Check-In
                            </button>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                onOpenSettleModal(slot);
                              }}
                              className="py-1.5 px-2 rounded-lg bg-[#10B981] text-black font-black text-[11px] uppercase"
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
                            className="w-full py-2 rounded-lg bg-[#F59E0B] text-black font-black text-xs uppercase"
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
          <div className="bg-[#311115] border-2 border-[#F43F5E] rounded-2xl p-3.5">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-black uppercase tracking-wider text-rose-200 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-[#F43F5E]" />
                SOS Overdue (+5m)
              </span>
              <span className="px-2 py-0.5 rounded-full text-xs font-black font-mono bg-[#F43F5E] text-black">
                {overdueSlots.length}
              </span>
            </div>
            {overdueSlots.length === 0 ? (
              <p className="text-xs text-rose-200/70 font-bold">
                Zero overdue check-ins.
              </p>
            ) : (
              <div className="space-y-2">
                {overdueSlots.map((s) => (
                  <div
                    key={s.slot_id}
                    className="bg-black/50 border border-[#F43F5E]/50 rounded-xl p-2.5 text-xs space-y-2"
                  >
                    <div className="flex justify-between font-black text-white font-mono">
                      <span>{s.booking?.captain_name}</span>
                      <span>#{s.booking?.booking_ref}</span>
                    </div>
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        onClick={() => onCallCaptain(s)}
                        className="flex-1 py-1.5 rounded-lg bg-[#06B6D4] text-black font-black flex items-center justify-center gap-1"
                      >
                        <PhoneCall className="w-3 h-3" /> Call ({s.booking?.call_attempts ?? 0})
                      </button>
                      <button
                        type="button"
                        onClick={() => onReleaseNoShow(s)}
                        className="py-1.5 px-2 rounded-lg bg-[#F43F5E] text-black font-black"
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
          <div className="bg-[#090D16] border-2 border-[#06B6D4]/80 rounded-2xl p-3.5">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-black uppercase tracking-wider text-[#06B6D4] flex items-center gap-1.5">
                <Clock className="w-4 h-4 text-[#06B6D4]" />
                Active In-Play Matches
              </span>
              <span className="px-2 py-0.5 rounded-full text-xs font-black font-mono bg-[#06B6D4] text-black">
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
                    className="bg-[#0F1E3A] border border-[#06B6D4]/50 rounded-xl p-2.5 text-xs space-y-2"
                  >
                    <div className="flex justify-between font-black text-white font-mono">
                      <span>{s.pitch_type}</span>
                      <span className="text-[#F59E0B]">Due ₹{s.booking?.balance_due}</span>
                    </div>
                    <p className="text-gray-300 font-bold font-mono">
                      {s.booking?.captain_name} • #{s.booking?.booking_ref}
                    </p>
                    <button
                      type="button"
                      onClick={() => onOpenSettleModal(s)}
                      className="w-full py-1.5 rounded-lg bg-[#F59E0B] text-black font-black uppercase"
                    >
                      Settle Balance [S]
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* HELD Pending Payment Countdown Dock */}
          <div className="bg-[#090D16] border-2 border-[#F59E0B]/80 rounded-2xl p-3.5">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-black uppercase tracking-wider text-[#F59E0B] flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-[#F59E0B]" />
                Pending Holds (5m Lock)
              </span>
              <span className="px-2 py-0.5 rounded-full text-xs font-black font-mono bg-[#F59E0B] text-black">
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
                    className="bg-[#2E2008] border border-[#F59E0B]/40 rounded-xl p-2.5 text-xs"
                  >
                    <p className="font-black text-white">{s.pitch_type}</p>
                    <p className="text-[#F59E0B] font-bold font-mono">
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
