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

interface DateRibbonItem {
  date: string;
  dayShort: string;
  dayNum: string;
  isToday?: boolean;
}

const DATE_RIBBON: DateRibbonItem[] = [
  { date: '2026-10-25', dayShort: 'SUN', dayNum: '25' },
  { date: '2026-10-26', dayShort: 'MON', dayNum: '26' },
  { date: '2026-10-27', dayShort: 'TUE', dayNum: '27', isToday: true },
  { date: '2026-10-28', dayShort: 'WED', dayNum: '28' },
  { date: '2026-10-29', dayShort: 'THU', dayNum: '29' },
  { date: '2026-10-30', dayShort: 'FRI', dayNum: '30' },
  { date: '2026-10-31', dayShort: 'SAT', dayNum: '31' },
  { date: '2026-11-01', dayShort: 'SUN', dayNum: '01' },
];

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
  const ground = groundConfigs.find(
    (g) => g.code.toUpperCase() === groundCode.toUpperCase()
  ) || groundConfigs[0] || DEFAULT_GROUNDS[0];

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

  // Merge live bookings supporting multi-hour spans
  return generatedSlots.map((slot) => {
    const slotStartMins = parseTimeToMinutes(slot.start_time);
    const matchedBooking = bookings.find((b) => {
      if (b.ground_id.toUpperCase() !== ground.code.toUpperCase()) return false;
      if (b.date !== selectedDate) return false;
      if (b.status === 'Cancelled') return false;

      // Check direct label match
      if (b.start_time === slot.start_time || b.slot_label.startsWith(slot.start_time)) {
        return true;
      }

      // Check multi-hour interval containment
      const bStartStr = b.start_time || b.slot_label.split('-')[0].trim();
      const bStartMins = parseTimeToMinutes(bStartStr);
      const bDurationHours = b.duration_hours || 1;
      const bEndMins = bStartMins + Math.round(bDurationHours * 60);

      return slotStartMins >= bStartMins && slotStartMins < bEndMins;
    });

    if (matchedBooking) {
      return {
        ...slot,
        status: matchedBooking.status === 'Held' ? 'Held' : 'Booked',
        customer_name: matchedBooking.customer_name,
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

  const activeGrounds = grounds.filter((g) => g.is_active);
  const slots = buildSlotsForGround(selectedGround, selectedDate, bookings, activeGrounds);

  const renderDayPartSection = (
    dayPart: DayPart,
    title: string,
    icon: React.ReactNode
  ) => {
    const partSlots = slots.filter((s) => s.day_part === dayPart);

    return (
      <section
        key={dayPart}
        data-testid={`daypart-section-${dayPart.toLowerCase()}`}
        className="space-y-3"
      >
        <div className="flex items-center justify-between border-b border-slate-200 pb-2">
          <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-slate-800">
            {icon}
            <span>{title}</span>
          </div>
          <span className="text-[11px] font-mono font-semibold text-slate-500">
            {partSlots.filter((s) => s.status === 'Available').length} Available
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
                onClick={() => {
                  setSelectedSlotId(slot.slot_id);
                  onSelectSlotForBooking(slot);
                }}
                className={`text-left p-3.5 rounded-2xl border transition-all flex flex-col justify-between gap-2.5 shadow-sm ${
                  isSelected
                    ? 'bg-teal-50 border-teal-600 ring-2 ring-teal-500/30'
                    : isAvailable
                    ? 'bg-white border-slate-200 hover:border-teal-600 hover:shadow'
                    : isBooked
                    ? 'bg-rose-50/70 border-rose-200 opacity-90'
                    : 'bg-amber-50/70 border-amber-200 opacity-90'
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="text-xs font-extrabold text-slate-900">
                    {slot.time_range}
                  </span>
                  {dayPart === 'Evening' ? (
                    <Moon className="w-3.5 h-3.5 text-indigo-600 shrink-0" />
                  ) : (
                    <Sun className="w-3.5 h-3.5 text-amber-500 shrink-0" />
                  )}
                </div>

                {slot.customer_name && (
                  <div className="text-[11px] font-bold text-slate-600 truncate">
                    👤 {slot.customer_name}
                  </div>
                )}

                <div className="flex items-center justify-between pt-1">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`w-2 h-2 rounded-full ${
                        isAvailable
                          ? 'bg-emerald-500'
                          : isBooked
                          ? 'bg-rose-500'
                          : 'bg-amber-500'
                      }`}
                    />
                    <span
                      className={`text-[11px] font-bold ${
                        isAvailable
                          ? 'text-emerald-700'
                          : isBooked
                          ? 'text-rose-700'
                          : 'text-amber-700'
                      }`}
                    >
                      {slot.status}
                    </span>
                  </div>

                  <span className="font-mono text-xs font-extrabold text-teal-700">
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
      <div className="rounded-2xl bg-gradient-to-r from-teal-600 via-emerald-600 to-indigo-700 p-5 border border-teal-500/30 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <span className="inline-block px-2.5 py-0.5 rounded-full bg-white/20 text-white font-mono text-[10px] font-extrabold uppercase tracking-widest mb-1.5">
            BOOKINGS
          </span>
          <h2 className="text-2xl font-extrabold text-white tracking-tight">
            Booking Calendar
          </h2>
          <p className="text-xs font-medium text-teal-50 mt-0.5">
            Click any slot to auto-populate the New Booking panel
          </p>
          {selectedDate !== getTodayDateString() && (
            <button
              type="button"
              data-testid="calendar-jump-today-btn"
              onClick={() => onSelectDate(getTodayDateString())}
              className="mt-2.5 inline-flex items-center gap-1.5 px-3 py-1 rounded-xl bg-white/20 hover:bg-white/30 text-white text-xs font-bold transition-all shadow-xs"
            >
              <Calendar className="w-3.5 h-3.5" />
              <span>Jump to Today ({formatDisplayDate(getTodayDateString())})</span>
            </button>
          )}
        </div>

        {/* Dynamic Ground Selector Tabs */}
        <div
          role="tablist"
          aria-label="Ground Selector"
          className="flex flex-wrap items-center gap-2 bg-slate-900/30 backdrop-blur p-1.5 rounded-2xl border border-white/20"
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
                onClick={() => onSelectGround(tab.code as GroundTab)}
                className={`px-3.5 py-2 rounded-xl text-xs font-extrabold transition-all text-left ${
                  active
                    ? 'bg-white text-teal-800 shadow-sm'
                    : 'text-white/90 hover:text-white hover:bg-white/10'
                }`}
              >
                <div className="flex items-center gap-1.5">
                  <span>{sportEmoji}</span>
                  <span>{tab.code}</span>
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-black/10 text-emerald-800">
                    ₹{tab.day_rate}/₹{tab.prime_rate}
                  </span>
                </div>
                <div className="text-[10px] font-medium opacity-80 truncate max-w-[140px]">
                  {tab.format_label || tab.name}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Horizontal Date Scroller Ribbon */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {dateRibbon.map((item) => {
          const isSelected = selectedDate === item.date;
          return (
            <button
              key={item.date}
              type="button"
              data-testid={`date-ribbon-${item.date}`}
              onClick={() => onSelectDate(item.date)}
              className={`min-w-[74px] py-2.5 px-3 rounded-2xl border text-center transition-all shrink-0 shadow-sm ${
                isSelected
                  ? 'bg-gradient-to-b from-teal-600 to-emerald-600 border-teal-600 text-white shadow'
                  : 'bg-white border-slate-200 text-slate-700 hover:border-teal-500'
              }`}
            >
              <div className="text-[10px] font-extrabold uppercase tracking-wider opacity-80">
                {item.dayShort}
              </div>
              <div className="text-lg font-mono font-extrabold leading-tight">
                {item.dayNum}
              </div>
              {item.isToday && (
                <div
                  className={`text-[9px] font-extrabold uppercase mt-0.5 ${
                    isSelected ? 'text-emerald-100' : 'text-teal-600'
                  }`}
                >
                  Today
                </div>
              )}
            </button>
          );
        })}
      </div>

      {/* Day-Part Sections */}
      <div className="space-y-6">
        {renderDayPartSection(
          'Morning',
          '🌅 Morning (6am – 12pm)',
          <Sun className="w-4 h-4 text-amber-500" />
        )}
        {renderDayPartSection(
          'Afternoon',
          '☀️ Afternoon (12pm – 6pm)',
          <Sunset className="w-4 h-4 text-orange-500" />
        )}
        {renderDayPartSection(
          'Evening',
          '🌙 Evening / Prime (6pm – 12am+)',
          <Moon className="w-4 h-4 text-indigo-600" />
        )}
      </div>
    </div>
  );
};
