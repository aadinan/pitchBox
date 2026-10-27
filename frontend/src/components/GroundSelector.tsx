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
      className="flex flex-wrap items-center gap-2 bg-[#090D16] border border-[#1E2D40] rounded-2xl p-2"
    >
      <button
        type="button"
        role="tab"
        aria-selected={isAllGroundsSelected}
        data-testid="ground-tab-all"
        onClick={() => onSelect(null)}
        className={`flex items-center gap-2 py-2.5 px-3.5 rounded-xl text-xs sm:text-sm font-black uppercase tracking-wider transition-all border-2 ${
          isAllGroundsSelected
            ? 'bg-[#0B2620] text-[#10B981] border-[#10B981] shadow-[0_0_14px_rgba(16,185,129,0.25)]'
            : 'bg-[#0F1927] text-gray-300 border-[#1E2D40] hover:border-[#06B6D4]'
        }`}
      >
        <Layers className="w-4 h-4 text-[#06B6D4] shrink-0" />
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
            className={`flex items-center gap-2 py-2.5 px-3.5 rounded-xl text-xs sm:text-sm font-black uppercase tracking-wider transition-all border-2 min-w-0 ${
              isSelected
                ? 'bg-[#0B2620] text-[#10B981] border-[#10B981] shadow-[0_0_14px_rgba(16,185,129,0.25)]'
                : 'bg-[#0F1927] text-gray-300 border-[#1E2D40] hover:border-[#06B6D4]'
            }`}
          >
            <MapPin className="w-4 h-4 text-[#10B981] shrink-0" />
            <span className="truncate">{ground.name}</span>
            <span className="hidden sm:inline-block text-[10px] font-mono text-[#06B6D4] bg-black/50 px-1.5 py-0.5 rounded">
              {ground.pitch_types.length}P
            </span>
          </button>
        );
      })}
    </div>
  );
};
