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
      className="bg-[#090D16] border border-[#1E2D40] rounded-2xl p-2"
    >
      <div className="flex items-center justify-between px-1 pb-2">
        <span className="text-[11px] font-black uppercase tracking-widest text-[#06B6D4] flex items-center gap-1.5">
          <Calendar className="w-3.5 h-3.5 text-[#10B981]" />
          7-Day Logical Match Window
        </span>
        <span className="text-[10px] font-mono font-bold text-gray-400">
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
                  ? 'bg-[#10B981] text-black font-black shadow-[0_0_16px_rgba(16,185,129,0.35)] border border-[#10B981]'
                  : 'bg-[#0F1927] text-gray-300 border border-[#1E2D40] hover:border-[#06B6D4]/60 font-bold'
              }`}
            >
              <span className="text-[10px] sm:text-xs leading-tight truncate w-full">
                {day.display_label}
              </span>
              <span className="text-[9px] font-mono opacity-80 hidden sm:inline mt-0.5">
                {day.date.slice(5)}
              </span>
              <span
                data-testid={`day-available-badge-${day.date}`}
                className={`mt-1 px-1.5 py-0.5 rounded-md text-[10px] font-mono font-extrabold leading-none ${
                  isSelected
                    ? 'bg-black/80 text-[#10B981]'
                    : availableCount > 0
                    ? 'bg-[#0B2620] text-[#10B981] border border-[#10B981]/40'
                    : 'bg-[#181B20] text-gray-400'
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
