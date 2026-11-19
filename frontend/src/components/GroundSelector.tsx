import React from 'react';
import { Layers, MapPin } from 'lucide-react';
import { Ground } from '../types/slot';

export interface GroundSelectorProps {
  grounds: Ground[];
  selectedGroundId: string | null;
  onSelect: (id: string | null) => void;
}

export const GroundSelector: React.FC<GroundSelectorProps> = ({
  grounds,
  selectedGroundId,
  onSelect,
}) => {
  const isAllGroundsSelected = selectedGroundId === null;

  return (
    <div
      role="tablist"
      aria-label="Ground Selector"
      data-testid="ground-selector"
      className="flex flex-wrap items-center gap-2 bg-white border border-slate-200 rounded-2xl p-2 shadow-2xs"
    >
      <button
        type="button"
        role="tab"
        aria-selected={isAllGroundsSelected}
        data-testid="ground-tab-all"
        onClick={() => onSelect(null)}
        className={`flex items-center gap-2 py-2 px-3 rounded-xl text-xs sm:text-sm font-extrabold uppercase tracking-wider transition-all border ${
          isAllGroundsSelected
            ? 'bg-gradient-to-r from-teal-600 to-emerald-600 text-white border-teal-600 shadow-sm'
            : 'bg-slate-50 text-slate-700 border-slate-200 hover:border-teal-400'
        }`}
      >
        <Layers className="w-4 h-4 text-teal-200 shrink-0" />
        <span>All Grounds</span>
      </button>

      {grounds.map((ground) => {
        const isSelected = selectedGroundId === ground.ground_id;
        return (
          <button
            key={ground.ground_id}
            type="button"
            role="tab"
            aria-selected={isSelected}
            data-testid={`ground-tab-${ground.ground_id}`}
            onClick={() => onSelect(ground.ground_id)}
            className={`flex items-center gap-2 py-2 px-3 rounded-xl text-xs sm:text-sm font-extrabold uppercase tracking-wider transition-all border min-w-0 ${
              isSelected
                ? 'bg-gradient-to-r from-teal-600 to-emerald-600 text-white border-teal-600 shadow-sm'
                : 'bg-slate-50 text-slate-700 border-slate-200 hover:border-teal-400'
            }`}
          >
            <MapPin className="w-4 h-4 text-teal-600 shrink-0" />
            <span className="truncate">{ground.name}</span>
            <span className={`hidden sm:inline-block text-[10px] font-mono px-1.5 py-0.5 rounded font-bold ${isSelected ? 'bg-white/20 text-white' : 'bg-slate-200 text-slate-700'}`}>
              {ground.pitch_types.length}P
            </span>
          </button>
        );
      })}
    </div>
  );
};