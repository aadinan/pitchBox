import React, { useState } from 'react';
import { Sun, Sunset, Moon } from 'lucide-react';
import { CalendarSlotCell, DayPart, GroundTab } from '../types/turfbox';

interface TurfBoxCalendarViewProps {
  selectedGround: GroundTab;
  onSelectGround: (ground: GroundTab) => void;
  selectedDate: string;
  onSelectDate: (date: string) => void;
  onSelectSlotForBooking: (slot: CalendarSlotCell) => void;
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

const GROUND_TABS: { id: GroundTab; label: string; subtitle: string }[] = [
  { id: 'MCGA', label: 'MCGA', subtitle: '7s Football' },
  { id: 'MCGB', label: 'MCGB', subtitle: '5s Football' },
  { id: 'MCGC', label: 'MCGC', subtitle: 'Box Cricket' },
];

function buildSlotsForGround(ground: GroundTab): CalendarSlotCell[] {
  const baseMorningPrice = ground === 'MCGA' ? 600 : ground === 'MCGB' ? 500 : 500;
  const baseEveningPrice = ground === 'MCGA' ? 1200 : ground === 'MCGB' ? 800 : 1000;

  return [
    // Morning (6am - 12pm)
    {
      slot_id: `${ground}-0600`,
      time_range: '6:00 AM - 6:30 AM',
      start_time: '06:00 AM',
      end_time: '06:30 AM',
      day_part: 'Morning',
      ground_id: ground,
      status: 'Available',
      price: baseMorningPrice,
    },
    {
      slot_id: `${ground}-0630`,
      time_range: '6:30 AM - 7:00 AM',
      start_time: '06:30 AM',
      end_time: '07:00 AM',
      day_part: 'Morning',
      ground_id: ground,
      status: 'Available',
      price: baseMorningPrice,
    },
    {
      slot_id: `${ground}-0700`,
      time_range: '7:00 AM - 8:00 AM',
      start_time: '07:00 AM',
      end_time: '08:00 AM',
      day_part: 'Morning',
      ground_id: ground,
      status: 'Booked',
      price: baseMorningPrice,
      customer_name: 'Kiran XI',
    },
    {
      slot_id: `${ground}-0800`,
      time_range: '8:00 AM - 9:00 AM',
      start_time: '08:00 AM',
      end_time: '09:00 AM',
      day_part: 'Morning',
      ground_id: ground,
      status: 'Available',
      price: baseMorningPrice,
    },
    // Afternoon (12pm - 6pm)
    {
      slot_id: `${ground}-1200`,
      time_range: '12:00 PM - 1:00 PM',
      start_time: '12:00 PM',
      end_time: '01:00 PM',
      day_part: 'Afternoon',
      ground_id: ground,
      status: 'Available',
      price: baseMorningPrice,
    },
    {
      slot_id: `${ground}-1400`,
      time_range: '2:00 PM - 3:00 PM',
      start_time: '02:00 PM',
      end_time: '03:00 PM',
      day_part: 'Afternoon',
      ground_id: ground,
      status: 'Available',
      price: baseMorningPrice,
    },
    {
      slot_id: `${ground}-1600`,
      time_range: '4:00 PM - 5:00 PM',
      start_time: '04:00 PM',
      end_time: '05:00 PM',
      day_part: 'Afternoon',
      ground_id: ground,
      status: 'Held',
      price: baseMorningPrice,
    },
    {
      slot_id: `${ground}-1700`,
      time_range: '5:00 PM - 6:00 PM',
      start_time: '05:00 PM',
      end_time: '06:00 PM',
      day_part: 'Afternoon',
      ground_id: ground,
      status: 'Available',
      price: baseMorningPrice,
    },
    // Evening / Prime (6pm - 12am)
    {
      slot_id: `${ground}-1800`,
      time_range: '6:00 PM - 7:00 PM',
      start_time: '06:00 PM',
      end_time: '07:00 PM',
      day_part: 'Evening',
      ground_id: ground,
      status: 'Booked',
      price: baseEveningPrice,
      customer_name: 'Ramesh XI',
    },
    {
      slot_id: `${ground}-1900`,
      time_range: '7:00 PM - 8:00 PM',
      start_time: '07:00 PM',
      end_time: '08:00 PM',
      day_part: 'Evening',
      ground_id: ground,
      status: 'Available',
      price: baseEveningPrice,
    },
    {
      slot_id: `${ground}-2000`,
      time_range: '8:00 PM - 9:00 PM',
      start_time: '08:00 PM',
      end_time: '09:00 PM',
      day_part: 'Evening',
      ground_id: ground,
      status: 'Available',
      price: baseEveningPrice,
    },
    {
      slot_id: `${ground}-2100`,
      time_range: '9:00 PM - 10:00 PM',
      start_time: '09:00 PM',
      end_time: '10:00 PM',
      day_part: 'Evening',
      ground_id: ground,
      status: 'Held',
      price: baseEveningPrice,
    },
  ];
}

export const TurfBoxCalendarView: React.FC<TurfBoxCalendarViewProps> = ({
  selectedGround,
  onSelectGround,
  selectedDate,
  onSelectDate,
  onSelectSlotForBooking,
}) => {
  const [selectedSlotId, setSelectedSlotId] = useState<string | null>(null);
  const slots = buildSlotsForGround(selectedGround);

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
        <div className="flex items-center justify-between border-b border-[#1E293B] pb-2">
          <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-slate-200">
            {icon}
            <span>{title}</span>
          </div>
          <span className="text-[11px] font-mono text-slate-400">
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
                  if (isAvailable) {
                    setSelectedSlotId(slot.slot_id);
                    onSelectSlotForBooking(slot);
                  }
                }}
                className={`text-left p-3.5 rounded-2xl border transition-all flex flex-col justify-between gap-2.5 ${
                  isSelected
                    ? 'bg-[#0D9488]/20 border-[#14B8A6] ring-2 ring-[#14B8A6]/40'
                    : isAvailable
                    ? 'bg-[#0B1120] border-[#1E293B] hover:border-[#0D9488]'
                    : isBooked
                    ? 'bg-rose-950/20 border-rose-500/30 opacity-80 cursor-not-allowed'
                    : 'bg-amber-950/20 border-amber-500/30 opacity-85 cursor-not-allowed'
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="text-xs font-extrabold text-white">
                    {slot.time_range}
                  </span>
                  {dayPart === 'Evening' ? (
                    <Moon className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                  ) : (
                    <Sun className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                  )}
                </div>

                <div className="flex items-center justify-between pt-1">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`w-2 h-2 rounded-full ${
                        isAvailable
                          ? 'bg-[#10B981]'
                          : isBooked
                          ? 'bg-[#F43F5E]'
                          : 'bg-[#F59E0B]'
                      }`}
                    />
                    <span
                      className={`text-[11px] font-bold ${
                        isAvailable
                          ? 'text-emerald-400'
                          : isBooked
                          ? 'text-rose-400'
                          : 'text-amber-400'
                      }`}
                    >
                      {slot.status}
                    </span>
                  </div>

                  <span className="font-mono text-xs font-extrabold text-[#14B8A6]">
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
      {/* Green/Teal Header Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-[#0F766E] via-[#0D9488] to-[#0B1120] p-5 border border-[#14B8A6]/30 shadow-lg flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <span className="inline-block px-2.5 py-0.5 rounded-full bg-black/30 text-[#14B8A6] font-mono text-[10px] font-extrabold uppercase tracking-widest mb-1.5">
            BOOKINGS
          </span>
          <h2 className="text-2xl font-extrabold text-white tracking-tight">
            Booking Calendar
          </h2>
          <p className="text-xs font-medium text-teal-100 mt-0.5">
            Create a new booking
          </p>
        </div>

        {/* Ground Selector Tabs: MCGA, MCGB, MCGC */}
        <div
          role="tablist"
          aria-label="Ground Selector"
          className="flex items-center gap-2 bg-[#090D16]/70 p-1.5 rounded-2xl border border-[#1E293B]"
        >
          {GROUND_TABS.map((tab) => {
            const active = selectedGround === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                data-testid={`ground-tab-${tab.id}`}
                onClick={() => onSelectGround(tab.id)}
                className={`px-4 py-2 rounded-xl text-xs font-extrabold transition-all ${
                  active
                    ? 'bg-[#0D9488] text-white shadow-md'
                    : 'text-slate-300 hover:text-white hover:bg-[#1E293B]'
                }`}
              >
                <div>{tab.label}</div>
                <div className="text-[10px] font-medium opacity-80">{tab.subtitle}</div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Horizontal Date Scroller Ribbon */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {DATE_RIBBON.map((item) => {
          const isSelected = selectedDate === item.date;
          return (
            <button
              key={item.date}
              type="button"
              data-testid={`date-ribbon-${item.date}`}
              onClick={() => onSelectDate(item.date)}
              className={`min-w-[74px] py-2.5 px-3 rounded-2xl border text-center transition-all shrink-0 ${
                isSelected
                  ? 'bg-[#0D9488] border-[#14B8A6] text-white shadow-md'
                  : 'bg-[#0B1120] border-[#1E293B] text-slate-300 hover:border-slate-600'
              }`}
            >
              <div className="text-[10px] font-extrabold uppercase tracking-wider opacity-80">
                {item.dayShort}
              </div>
              <div className="text-lg font-mono font-extrabold leading-tight">
                {item.dayNum}
              </div>
              {item.isToday && (
                <div className="text-[9px] font-extrabold uppercase text-emerald-200 mt-0.5">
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
          <Sun className="w-4 h-4 text-amber-400" />
        )}
        {renderDayPartSection(
          'Afternoon',
          '☀️ Afternoon (12pm – 6pm)',
          <Sunset className="w-4 h-4 text-orange-400" />
        )}
        {renderDayPartSection(
          'Evening',
          '🌙 Evening / Prime (6pm – 12am)',
          <Moon className="w-4 h-4 text-cyan-400" />
        )}
      </div>
    </div>
  );
};
