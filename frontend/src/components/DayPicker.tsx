import React from 'react';
import { Calendar } from 'lucide-react';
import { CalendarDay } from '../types/slot';

export interface DayPickerProps {
  days: CalendarDay[];
  selectedDate: string;
  onSelect: (date: string) => void;
}

export const DayPicker: React.FC<DayPickerProps> = ({
  days,
  selectedDate,
  onSelect,
}) => {
  return (
    <nav
      aria-label="7-Day Schedule Strip"
      data-testid="day-picker"
      className="bg-white border border-slate-200 rounded-2xl p-2.5 shadow-2xs"
    >
      <div className="flex items-center justify-between px-1 pb-2">
        <span className="text-[11px] font-black uppercase tracking-widest text-teal-700 flex items-center gap-1.5">
          <Calendar className="w-3.5 h-3.5 text-teal-600" />
          7-Day Logical Match Window
        </span>
        <span className="text-[10px] font-mono font-bold text-slate-400">
          Cross-Midnight Grouped
        </span>
      </div>

      <div className="grid grid-cols-7 gap-1 sm:gap-2 min-w-0">
        {days.slice(0, 7).map((day) => {
          const isSelected = day.date === selectedDate;
          const availableCount = day.slots.filter(
            (s) => s.status === 'AVAILABLE'
          ).length;

          return (
            <button
              key={day.date}
              type="button"
              onClick={() => onSelect(day.date)}
              data-testid={`day-pill-${day.date}`}
              aria-pressed={isSelected}
              className={`min-w-0 flex flex-col items-center justify-between py-2 px-1 rounded-xl transition-all text-center ${
                isSelected
                  ? 'bg-gradient-to-r from-teal-600 to-emerald-600 text-white font-extrabold shadow-sm border border-teal-600'
                  : 'bg-slate-50 text-slate-700 border border-slate-200 hover:border-teal-400 font-bold'
              }`}
            >
              <span className="text-[10px] sm:text-xs leading-tight truncate w-full">
                {day.display_label}
              </span>
              <span className={`text-[9px] font-mono mt-0.5 hidden sm:inline ${isSelected ? 'text-teal-100' : 'text-slate-400'}`}>
                {day.date.slice(5)}
              </span>
              <span
                data-testid={`day-available-badge-${day.date}`}
                className={`mt-1 px-1.5 py-0.5 rounded-md text-[10px] font-mono font-extrabold leading-none ${
                  isSelected
                    ? 'bg-white/20 text-white'
                    : availableCount > 0
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : 'bg-slate-100 text-slate-400'
                }`}
              >
                {availableCount} open
              </span>
            </button>
          );
        })}
      </div>
    </nav>
  );
};