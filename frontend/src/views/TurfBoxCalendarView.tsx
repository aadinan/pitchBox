import React, { useState, useEffect, useMemo } from 'react';
import { Sun, Sunset, Moon, Calendar } from 'lucide-react';
import { BookingRecord, CalendarSlotCell, DayPart, GroundTab } from '../types/turfbox';
import { getTodayDateString, generateDateRibbon, formatDisplayDate } from '../utils/dateUtils';

export interface GroundConfig {
  id: string;
  code: string;
  name: string;
  sport_type: string;
  format_label: string;
  open_time: string;
  close_time: string;
  slot_duration_minutes: number;
  day_rate: number;
  prime_rate: number;
  linked_ground_codes?: string[];
  is_active: boolean;
}

interface TurfBoxCalendarViewProps {
  selectedGround: GroundTab | string;
  onSelectGround: (ground: GroundTab) => void;
  selectedDate: string;
  onSelectDate: (date: string) => void;
  onSelectSlotForBooking: (slot: CalendarSlotCell) => void;
  bookings?: BookingRecord[];
  groundsOverride?: GroundConfig[];
}

export const DEFAULT_GROUNDS: GroundConfig[] = [
  {
    id: 'grd-mcga',
    code: 'MCGA',
    name: 'MCGA - 7s Football',
    sport_type: 'Football',
    format_label: '5s Football - Pitch A',
    open_time: '06:00',
    close_time: '02:00',
    slot_duration_minutes: 60,
    day_rate: 600,
    prime_rate: 1200,
    is_active: true,
  },
  {
    id: 'grd-mcgb',
    code: 'MCGB',
    name: 'MCGB - 5s Football',
    sport_type: 'Football',
    format_label: '5s Football - Pitch B',
    open_time: '06:00',
    close_time: '02:00',
    slot_duration_minutes: 60,
    day_rate: 500,
    prime_rate: 1000,
    is_active: true,
  },
  {
    id: 'grd-mcgc',
    code: 'MCGC',
    name: 'MCGC - Box Cricket',
    sport_type: 'Cricket',
    format_label: 'Box Cricket Arena',
    open_time: '06:00',
    close_time: '02:00',
    slot_duration_minutes: 60,
    day_rate: 500,
    prime_rate: 800,
    is_active: true,
  },
];

function triggerHaptic(): void {
  if (typeof window !== 'undefined' && 'vibrate' in navigator) {
    try {
      navigator.vibrate(10);
    } catch (_) {
      // Ignore vibration errors on unsupported or restricted devices
    }
  }
}

export function formatTime12(h: number, m: number): string {
  const normH = ((h % 24) + 24) % 24;
  const period = normH < 12 ? 'AM' : 'PM';
  const h12 = normH % 12 === 0 ? 12 : normH % 12;
  const mStr = String(m).padStart(2, '0');
  return `${h12}:${mStr} ${period}`;
}

export function parseTimeToMinutes(tStr: string): number {
  if (!tStr) return 0;
  if (tStr.includes('T')) {
    const dt = new Date(tStr);
    if (!Number.isNaN(dt.getTime())) {
      return dt.getHours() * 60 + dt.getMinutes();
    }
    const timePart = tStr.split('T')[1];
    const [hh, mm] = timePart.split(':').map(Number);
    return hh * 60 + (mm || 0);
  }
  const upper = tStr.trim().toUpperCase();
  const isPM = upper.includes('PM');
  const isAM = upper.includes('AM');
  const clean = upper.replace('AM', '').replace('PM', '').trim();
  const [hhStr, mmStr] = clean.split(':');
  let hh = parseInt(hhStr, 10) || 0;
  const mm = parseInt(mmStr, 10) || 0;
  if (isPM && hh < 12) hh += 12;
  if (isAM && hh === 12) hh = 0;
  return hh * 60 + mm;
}

export function buildSlotsForGround(
  groundCode: string,
  selectedDate: string,
  bookings: BookingRecord[] = [],
  groundConfigs: GroundConfig[] = DEFAULT_GROUNDS
): CalendarSlotCell[] {
  const ground =
    groundConfigs.find((g) => g.code.toUpperCase() === groundCode.toUpperCase()) ||
    groundConfigs[0] ||
    DEFAULT_GROUNDS[0];

  const [openH, openM] = (ground.open_time || '06:00').split(':').map(Number);
  const [closeH, closeM] = (ground.close_time || '02:00').split(':').map(Number);
  const durationMins = ground.slot_duration_minutes || 60;

  // Total operating minutes calculation with cross-midnight support
  let totalOpenMinutes = openH * 60 + openM;
  let totalCloseMinutes = closeH * 60 + closeM;
  if (totalCloseMinutes <= totalOpenMinutes) {
    totalCloseMinutes += 24 * 60; // cross-midnight next day (e.g. 06:00 to 02:00 = 20 operating hours)
  }

  const generatedSlots: CalendarSlotCell[] = [];
  let currentMinutes = totalOpenMinutes;

  while (currentMinutes + durationMins <= totalCloseMinutes) {
    const nextMinutes = currentMinutes + durationMins;

    const startH = Math.floor(currentMinutes / 60);
    const startM = currentMinutes % 60;
    const endH = Math.floor(nextMinutes / 60);
    const endM = nextMinutes % 60;

    const startTime12 = formatTime12(startH, startM);
    const endTime12 = formatTime12(endH, endM);
    const timeRange = `${startTime12} - ${endTime12}`;

    const slotStartHour = startH % 24;
    const slotId = `${ground.code}-${String(slotStartHour).padStart(2, '0')}${String(startM).padStart(2, '0')}`;

    // Day-part categorization:
    // Morning: 06:00 to 12:00 (first day)
    // Afternoon: 12:00 to 18:00 (first day)
    // Evening: 18:00 onwards + cross-midnight hours (00:00 - 02:00 next day)
    let dayPart: DayPart = 'Evening';
    if (startH < 12) {
      dayPart = 'Morning';
    } else if (startH < 18) {
      dayPart = 'Afternoon';
    } else {
      dayPart = 'Evening';
    }

    // Pricing rule: before 18:00 uses day_rate; from 18:00 onwards (including cross-midnight) uses prime_rate
    const isPrime = startH >= 18;
    const price = isPrime ? ground.prime_rate : ground.day_rate;

    generatedSlots.push({
      slot_id: slotId,
      time_range: timeRange,
      start_time: startTime12,
      end_time: endTime12,
      day_part: dayPart,
      ground_id: ground.code as GroundTab,
      status: 'Available',
      price: price,
    });

    currentMinutes = nextMinutes;
  }

  // Merge live bookings supporting multi-hour spans & FULL_7S <-> MCGA/MCGB linked grounds
  return generatedSlots.map((slot) => {
    const rawSlotStartMins = parseTimeToMinutes(slot.start_time);
    const slotStartMins = rawSlotStartMins < 6 * 60 ? rawSlotStartMins + 24 * 60 : rawSlotStartMins;
    const targetGround = ground.code.toUpperCase();

    const matchedBooking = bookings.find((b) => {
      const bGround = (b.ground_id || '').toUpperCase();
      const isDirectMatch = bGround === targetGround;
      const isFull7sBlockingUnit =
        bGround === 'FULL_7S' && (targetGround === 'MCGA' || targetGround === 'MCGB');
      const isUnitBlockingFull7s =
        targetGround === 'FULL_7S' && (bGround === 'MCGA' || bGround === 'MCGB');
      if (!isDirectMatch && !isFull7sBlockingUnit && !isUnitBlockingFull7s) return false;
      if (b.date !== selectedDate) return false;
      if (b.status === 'Cancelled') return false;

      // Prefer slot_label start ("8:00 PM - 10:00 PM") when available so venue IST clock is exact
      const labelStart = b.slot_label ? b.slot_label.split('-')[0].trim() : '';
      const bStartStr = labelStart || b.start_time || '';
      let bStartMins = parseTimeToMinutes(bStartStr);
      if (bStartMins < 6 * 60) bStartMins += 24 * 60;
      const bDurationHours = b.duration_hours || 1;
      const bEndMins = bStartMins + Math.round(bDurationHours * 60);

      return slotStartMins >= bStartMins && slotStartMins < bEndMins;
    });

    if (matchedBooking) {
      const isFull7sOnUnit =
        (matchedBooking.ground_id || '').toUpperCase() === 'FULL_7S' &&
        (targetGround === 'MCGA' || targetGround === 'MCGB');
      return {
        ...slot,
        status: matchedBooking.status === 'Held' ? 'Held' : 'Booked',
        customer_name: isFull7sOnUnit
          ? `${matchedBooking.customer_name || 'Squad'} (via Full 7s)`
          : matchedBooking.customer_name,
        booking_ref: matchedBooking.booking_ref,
      };
    }
    return slot;
  });
}

export const TurfBoxCalendarView: React.FC<TurfBoxCalendarViewProps> = ({
  selectedGround,
  onSelectGround,
  selectedDate,
  onSelectDate,
  onSelectSlotForBooking,
  bookings = [],
  groundsOverride,
}) => {
  const [selectedSlotId, setSelectedSlotId] = useState<string | null>(null);
  const [grounds, setGrounds] = useState<GroundConfig[]>(groundsOverride || DEFAULT_GROUNDS);
  const dateRibbon = useMemo(() => generateDateRibbon(selectedDate), [selectedDate]);
  const todayStr = getTodayDateString();

  useEffect(() => {
    if (groundsOverride) {
      setGrounds(groundsOverride);
      return;
    }
    let isMounted = true;
    fetch('/api/v1/admin/grounds?active_only=true')
      .then((res) => {
        if (!res.ok) throw new Error('Failed to fetch grounds');
        return res.json();
      })
      .then((data: GroundConfig[]) => {
        if (isMounted && Array.isArray(data) && data.length > 0) {
          setGrounds(data.filter((g) => g.is_active));
        }
      })
      .catch(() => {
        // Fallback to DEFAULT_GROUNDS gracefully on network error or offline preview
      });
    return () => {
      isMounted = false;
    };
  }, [groundsOverride]);

  const activeGrounds = useMemo(() => grounds.filter((g) => g.is_active), [grounds]);
  const slots = useMemo(
    () => buildSlotsForGround(selectedGround, selectedDate, bookings, activeGrounds),
    [selectedGround, selectedDate, bookings, activeGrounds]
  );

  const renderDayPartSection = (
    dayPart: DayPart,
    title: string,
    icon: React.ReactNode
  ) => {
    const partSlots = slots.filter((s) => s.day_part === dayPart);
    const availableCount = partSlots.filter((s) => s.status === 'Available').length;

    return (
      <section
        key={dayPart}
        data-testid={`daypart-section-${dayPart.toLowerCase()}`}
        className="space-y-3.5"
      >
        <div className="flex items-center justify-between gap-3 border-b border-slate-200/80 pb-2.5">
          <div className="flex items-center gap-2.5">
            <span className="flex h-7 w-7 items-center justify-center rounded-xl bg-white border border-slate-200/80 shadow-[0_1px_2px_rgba(15,23,42,0.05)]">
              {icon}
            </span>
            <h3 className="text-[13px] font-bold tracking-tight text-slate-900">
              {title}
            </h3>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-2.5 py-1 font-mono text-[11px] font-bold tabular-nums text-slate-700 border border-slate-200/80 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                availableCount > 0 ? 'bg-emerald-500' : 'bg-slate-400'
              }`}
            />
            {availableCount} Available
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
          {partSlots.map((slot) => {
            const isAvailable = slot.status === 'Available';
            const isBooked = slot.status === 'Booked';
            const isSelected = selectedSlotId === slot.slot_id;

            return (
              <button
                key={slot.slot_id}
                type="button"
                data-testid={`calendar-slot-${slot.slot_id}`}
                aria-pressed={isSelected}
                onClick={() => {
                  triggerHaptic();
                  setSelectedSlotId(slot.slot_id);
                  onSelectSlotForBooking(slot);
                }}
                className={`group relative min-h-[96px] text-left p-4 rounded-2xl border flex flex-col justify-between gap-2.5 select-none active:scale-[0.97] motion-reduce:transition-none motion-reduce:transform-none transition-[transform,background-color,border-color,box-shadow,color] duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-50 ${
                  isSelected
                    ? 'bg-emerald-50/90 border-teal-500 ring-2 ring-teal-500/30 shadow-[0_6px_18px_-6px_rgba(13,148,136,0.28)]'
                    : isAvailable
                    ? 'bg-white border-slate-200/80 shadow-[0_1px_2px_rgba(15,23,42,0.04)] hover:border-teal-500/70 hover:bg-emerald-50/25 hover:shadow-[0_6px_16px_-6px_rgba(15,23,42,0.08)]'
                    : isBooked
                    ? 'bg-rose-50/60 border-rose-200/80 shadow-[0_1px_2px_rgba(15,23,42,0.02)] hover:border-rose-300 hover:bg-rose-50/90'
                    : 'bg-amber-50/70 border-amber-200/80 shadow-[0_1px_2px_rgba(15,23,42,0.02)] hover:border-amber-300 hover:bg-amber-50'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="font-mono text-[12px] font-bold tracking-tight tabular-nums text-slate-900 leading-snug">
                    {slot.time_range}
                  </span>
                  {dayPart === 'Evening' ? (
                    <Moon className="w-3.5 h-3.5 text-indigo-500 shrink-0 mt-0.5" />
                  ) : (
                    <Sun className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" />
                  )}
                </div>

                {slot.customer_name && (
                  <div className="text-[11px] font-semibold text-slate-700 truncate">
                    👤 {slot.customer_name}
                  </div>
                )}

                <div className="flex items-center justify-between gap-2 pt-1">
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ring-1 ring-inset ${
                      isAvailable
                        ? 'bg-emerald-50 text-emerald-700 ring-emerald-600/20'
                        : isBooked
                        ? 'bg-rose-100/80 text-rose-700 ring-rose-600/20'
                        : 'bg-amber-100/80 text-amber-800 ring-amber-600/20'
                    }`}
                  >
                    <span
                      className={`w-1.5 h-1.5 rounded-full ${
                        isAvailable
                          ? 'bg-emerald-500'
                          : isBooked
                          ? 'bg-rose-500'
                          : 'bg-amber-500'
                      }`}
                    />
                    {slot.status}
                  </span>

                  <span
                    className={`font-mono text-[13px] font-extrabold tabular-nums tracking-tight ${
                      isSelected
                        ? 'text-emerald-800'
                        : isAvailable
                        ? 'text-emerald-700'
                        : 'text-slate-600'
                    }`}
                  >
                    ₹{slot.price}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </section>
    );
  };

  return (
    <div data-testid="turfbox-calendar-view" className="space-y-5">
      {/* Royal Emerald/Indigo Header Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-teal-600 via-emerald-600 to-indigo-700 p-5 sm:p-6 border border-white/20 shadow-[0_12px_30px_-12px_rgba(13,148,136,0.42),inset_0_1px_0_rgba(255,255,255,0.22)] flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1.5">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-slate-950/25 backdrop-blur-md text-white font-mono text-[10px] font-bold uppercase tracking-wider border border-white/20">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-300" />
            BOOKINGS
          </span>
          <h2 className="text-2xl sm:text-[26px] font-extrabold text-white tracking-tight leading-tight">
            Booking Calendar
          </h2>
          <p className="text-xs font-medium text-teal-50/90">
            Click any slot to auto-populate the New Booking panel
          </p>
          {selectedDate !== todayStr && (
            <button
              type="button"
              data-testid="calendar-jump-today-btn"
              onClick={() => {
                triggerHaptic();
                onSelectDate(todayStr);
              }}
              className="mt-2 inline-flex items-center gap-1.5 min-h-[36px] px-3.5 py-1.5 rounded-xl bg-slate-950/25 hover:bg-slate-950/35 backdrop-blur-md text-white text-xs font-bold border border-white/20 shadow-[0_2px_8px_rgba(15,23,42,0.14)] select-none active:scale-[0.97] motion-reduce:transition-none motion-reduce:transform-none transition-[transform,background-color,border-color,box-shadow,color] duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/70"
            >
              <Calendar className="w-3.5 h-3.5 shrink-0" />
              <span className="font-mono tabular-nums font-bold">
                Jump to Today ({formatDisplayDate(todayStr)})
              </span>
            </button>
          )}
        </div>

        {/* Glassmorphic Ground Selector Tabs */}
        <div
          role="tablist"
          aria-label="Ground Selector"
          className="flex flex-wrap items-center gap-1.5 bg-slate-950/25 backdrop-blur-md p-1.5 rounded-2xl border border-white/20 shadow-[inset_0_1px_2px_rgba(0,0,0,0.18)]"
        >
          {activeGrounds.map((tab) => {
            const active = selectedGround.toUpperCase() === tab.code.toUpperCase();
            const sportEmoji = tab.sport_type?.toLowerCase().includes('foot')
              ? '⚽'
              : tab.sport_type?.toLowerCase().includes('crick')
              ? '🏏'
              : '🏟️';
            return (
              <button
                key={tab.code}
                type="button"
                role="tab"
                aria-selected={active}
                data-testid={`ground-tab-${tab.code}`}
                onClick={() => {
                  triggerHaptic();
                  onSelectGround(tab.code as GroundTab);
                }}
                className={`px-3.5 py-2 min-h-[44px] rounded-xl text-xs font-bold text-left select-none active:scale-[0.96] motion-reduce:transition-none motion-reduce:transform-none transition-[transform,background-color,border-color,box-shadow,color] duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/70 ${
                  active
                    ? 'bg-white text-slate-900 shadow-[0_3px_10px_rgba(15,23,42,0.18)] ring-1 ring-white/80'
                    : 'text-white/90 hover:text-white hover:bg-white/15'
                }`}
              >
                <div className="flex items-center gap-1.5">
                  <span aria-hidden="true">{sportEmoji}</span>
                  <span className="tracking-tight font-extrabold">{tab.code}</span>
                  <span
                    className={`text-[10px] font-mono font-bold tabular-nums px-1.5 py-0.5 rounded-md ${
                      active
                        ? 'bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-600/20'
                        : 'bg-slate-950/30 backdrop-blur-md text-teal-50 border border-white/15'
                    }`}
                  >
                    ₹{tab.day_rate}/₹{tab.prime_rate}
                  </span>
                </div>
                <div
                  className={`text-[10px] font-medium truncate max-w-[152px] mt-0.5 ${
                    active ? 'text-slate-500' : 'text-white/75'
                  }`}
                >
                  {tab.format_label || tab.name}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Horizontal Date Scroller Ribbon */}
      <div className="rounded-2xl bg-slate-50 border border-slate-200/80 p-2 shadow-[inset_0_1px_2px_rgba(15,23,42,0.03)]">
        <div className="flex items-center gap-2 overflow-x-auto pb-0.5 touch-pan-x overscroll-x-contain scrollbar-none">
          {dateRibbon.map((item) => {
            const isSelected = selectedDate === item.date;
            return (
              <button
                key={item.date}
                type="button"
                data-testid={`date-ribbon-${item.date}`}
                aria-pressed={isSelected}
                onClick={() => {
                  triggerHaptic();
                  onSelectDate(item.date);
                }}
                className={`min-w-[72px] min-h-[64px] py-2 px-3 rounded-xl border text-center shrink-0 flex flex-col items-center justify-center select-none active:scale-[0.96] motion-reduce:transition-none motion-reduce:transform-none transition-[transform,background-color,border-color,box-shadow,color] duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:ring-offset-1 ${
                  isSelected
                    ? 'bg-gradient-to-b from-teal-600 to-emerald-600 border-teal-600 text-white shadow-[0_6px_14px_-4px_rgba(13,148,136,0.45),inset_0_1px_0_rgba(255,255,255,0.2)]'
                    : 'bg-white border-slate-200/80 text-slate-700 shadow-[0_1px_2px_rgba(15,23,42,0.04)] hover:border-teal-500/70 hover:bg-emerald-50/40'
                }`}
              >
                <div
                  className={`text-[10px] font-bold uppercase tracking-wider ${
                    isSelected ? 'text-teal-50' : 'text-slate-500'
                  }`}
                >
                  {item.dayShort}
                </div>
                <div className="text-lg font-mono font-extrabold tabular-nums leading-tight mt-0.5">
                  {item.dayNum}
                </div>
                {item.isToday && (
                  <div
                    className={`text-[9px] font-bold uppercase tracking-wider mt-0.5 ${
                      isSelected ? 'text-emerald-100' : 'text-emerald-700'
                    }`}
                  >
                    Today
                  </div>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Day-Part Sections */}
      <div className="rounded-2xl bg-slate-50 border border-slate-200/80 p-4 sm:p-5 space-y-6">
        {renderDayPartSection(
          'Morning',
          '🌅 Morning (6am – 12pm)',
          <Sun className="w-3.5 h-3.5 text-amber-500" />
        )}
        {renderDayPartSection(
          'Afternoon',
          '☀️ Afternoon (12pm – 6pm)',
          <Sunset className="w-3.5 h-3.5 text-orange-500" />
        )}
        {renderDayPartSection(
          'Evening',
          '🌙 Evening / Prime (6pm – 12am+)',
          <Moon className="w-3.5 h-3.5 text-indigo-600" />
        )}
      </div>
    </div>
  );
};