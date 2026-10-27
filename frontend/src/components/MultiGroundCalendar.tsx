import React, { useState, useMemo } from 'react';
import { ShieldAlert, PlusCircle } from 'lucide-react';
import { TurfSlot, PitchType, Ground } from '../types/slot';
import { useMultiGroundSlots } from '../hooks/useMultiGroundSlots';
import { DayPicker } from './DayPicker';
import { GroundSelector } from './GroundSelector';
import { SlotGrid } from './SlotGrid';
import { CrossMidnightSlotCard } from './CrossMidnightSlotCard';

export interface MultiGroundCalendarProps {
  turf_id: string;
  isOnline: boolean;
  onWalkInPing: (slot: TurfSlot, mode: 'UPI_SOUNDBOX' | 'CASH') => Promise<void>;
  onCheckIn: (slot: TurfSlot) => Promise<void>;
  onOpenSettleModal: (slot: TurfSlot) => void;
  initialSlots?: TurfSlot[];
  selectedPitch?: PitchType;
  onSelectPitch?: (pitch: PitchType) => void;
  groundIds?: string[];
  onBlockSlotsClick?: () => void;
}

const DEFAULT_GROUND_IDS = ['ground-a', 'ground-b'];

export const MultiGroundCalendar: React.FC<MultiGroundCalendarProps> = ({
  turf_id,
  isOnline,
  onWalkInPing,
  onCheckIn,
  onOpenSettleModal,
  initialSlots,
  selectedPitch: controlledPitch,
  onSelectPitch: onControlledSelectPitch,
  groundIds = DEFAULT_GROUND_IDS,
  onBlockSlotsClick,
}) => {
  const [internalPitch, setInternalPitch] = useState<PitchType>('7s Football');
  const activePitch = controlledPitch ?? internalPitch;
  const handleSelectPitch = onControlledSelectPitch ?? setInternalPitch;

  const {
    days,
    grounds,
    selectedGroundId,
    setSelectedGroundId,
    selectedDate,
    setSelectedDate,
  } = useMultiGroundSlots(turf_id, groundIds, initialSlots);

  // Merge live updated initialSlots when parent passes reactive state (e.g. optimistic updates in App)
  const effectiveDays = useMemo(() => {
    if (!initialSlots || initialSlots.length === 0) {
      return days;
    }
    const todayDate = days[0]?.date;
    return days.map((day, idx) => {
      const matchingFromProps = initialSlots
        .map((s, sIdx) => {
          const assignedGround =
            grounds[sIdx % grounds.length] || grounds[0];
          const startHour = new Date(s.start_time).getHours();
          const isCross =
            typeof s.is_cross_midnight === 'boolean'
              ? s.is_cross_midnight
              : startHour >= 22;
          return {
            ...s,
            date: s.date || todayDate,
            is_cross_midnight: isCross,
            ground_id: s.ground_id || assignedGround?.ground_id || 'ground-a',
            ground_name: s.ground_name || assignedGround?.name || 'Ground A',
          };
        })
        .filter((s) => (s.date ? s.date === day.date : idx === 0));

      if (matchingFromProps.length > 0) {
        return {
          ...day,
          slots: matchingFromProps,
        };
      }
      return day;
    });
  }, [days, initialSlots, grounds]);

  const activeDay =
    effectiveDays.find((d) => d.date === selectedDate) || effectiveDays[0];
  const daySlots = activeDay ? activeDay.slots : [];

  const filteredSlots = useMemo(() => {
    return daySlots.filter((slot) => {
      if (selectedGroundId !== null && slot.ground_id !== selectedGroundId) {
        return false;
      }
      return true;
    });
  }, [daySlots, selectedGroundId]);

  const renderGroundSection = (ground: Ground, groundSlots: TurfSlot[]) => {
    const standardSlots = groundSlots.filter((s) => !s.is_cross_midnight);
    const crossMidnightSlots = groundSlots.filter(
      (s) => s.is_cross_midnight && s.pitch_type === activePitch
    );

    return (
      <section
        key={ground.ground_id}
        aria-label={ground.name}
        data-testid={`ground-section-${ground.ground_id}`}
        className="bg-[#090D16] border-2 border-[#1E2D40] rounded-2xl p-3.5 space-y-4"
      >
        <div className="flex items-center justify-between border-b border-[#1E2D40] pb-2.5">
          <div>
            <h3 className="text-sm sm:text-base font-black uppercase tracking-wider text-[#10B981]">
              {ground.name}
            </h3>
            <p className="text-xs font-mono text-gray-400">
              {ground.pitch_types.join(' • ')}
            </p>
          </div>
          <span className="px-2.5 py-1 rounded-lg bg-[#0B2620] border border-[#10B981]/50 text-[#10B981] font-mono font-extrabold text-xs">
            {groundSlots.length} Slots
          </span>
        </div>

        {groundSlots.length === 0 ? (
          <div
            data-testid={`empty-ground-${ground.ground_id}`}
            className="rounded-2xl border-2 border-dashed border-[#06B6D4]/40 bg-[#0F1927]/60 p-6 text-center space-y-3"
          >
            <ShieldAlert className="w-7 h-7 text-[#06B6D4] mx-auto" />
            <p className="text-sm font-black uppercase tracking-wide text-gray-200">
              No slots scheduled
            </p>
            <button
              type="button"
              onClick={onBlockSlotsClick}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#0B2620] border border-[#10B981] text-[#10B981] font-black text-xs uppercase"
            >
              <PlusCircle className="w-3.5 h-3.5" />
              [+ Block Slots]
            </button>
          </div>
        ) : (
          <div className="space-y-4">
            <SlotGrid
              slots={standardSlots}
              selectedPitch={activePitch}
              onSelectPitch={handleSelectPitch}
              isOnline={isOnline}
              onWalkInPing={onWalkInPing}
              onCheckIn={onCheckIn}
              onOpenSettleModal={onOpenSettleModal}
            />

            {crossMidnightSlots.length > 0 && (
              <div
                data-testid={`cross-midnight-list-${ground.ground_id}`}
                className="space-y-3 pt-2"
              >
                {crossMidnightSlots.map((slot) => (
                  <CrossMidnightSlotCard
                    key={slot.slot_id}
                    slot={slot}
                    isOnline={isOnline}
                    onWalkInPing={onWalkInPing}
                    onCheckIn={onCheckIn}
                    onOpenSettleModal={onOpenSettleModal}
                  />
                ))}
              </div>
            )}
          </div>
        )}
      </section>
    );
  };

  const singleGroundStandardSlots = filteredSlots.filter(
    (s) => !s.is_cross_midnight
  );
  const singleGroundCrossMidnightSlots = filteredSlots.filter(
    (s) => s.is_cross_midnight && s.pitch_type === activePitch
  );

  return (
    <div
      data-testid="multi-ground-calendar"
      className="space-y-4 bg-[#090D16] text-white"
    >
      {/* 1. 7-Day Horizontal Date Pill Strip */}
      <DayPicker
        days={effectiveDays}
        selectedDate={selectedDate}
        onSelect={setSelectedDate}
      />

      {/* 2. Ground Selector Row */}
      <GroundSelector
        grounds={grounds}
        selectedGroundId={selectedGroundId}
        onSelect={setSelectedGroundId}
      />

      {/* 3. Filtered Calendar Content */}
      {filteredSlots.length === 0 ? (
        <div
          data-testid="empty-slots-wireframe"
          className="rounded-2xl border-2 border-dashed border-[#06B6D4]/50 bg-[#0F1927]/80 p-8 text-center space-y-3"
        >
          <ShieldAlert className="w-10 h-10 text-[#06B6D4] mx-auto" />
          <h3 className="text-base sm:text-lg font-black uppercase tracking-wider text-white">
            No slots scheduled
          </h3>
          <p className="text-xs font-mono text-gray-400 max-w-md mx-auto">
            Zero active match slots found for {selectedDate}. You can open slots
            or create a maintenance block.
          </p>
          <button
            type="button"
            onClick={onBlockSlotsClick}
            data-testid="empty-block-slots-btn"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#0B2620] border-2 border-[#10B981] text-[#10B981] font-black text-xs uppercase tracking-wider hover:bg-[#10B981] hover:text-black transition-all"
          >
            <PlusCircle className="w-4 h-4" />
            [+ Block Slots]
          </button>
        </div>
      ) : selectedGroundId === null ? (
        <div
          data-testid="all-grounds-grid"
          className="grid grid-cols-1 md:grid-cols-2 gap-4"
        >
          {grounds.map((ground) => {
            const gSlots = daySlots.filter(
              (s) => s.ground_id === ground.ground_id
            );
            return renderGroundSection(ground, gSlots);
          })}
        </div>
      ) : (
        <div className="space-y-4">
          <SlotGrid
            slots={singleGroundStandardSlots}
            selectedPitch={activePitch}
            onSelectPitch={handleSelectPitch}
            isOnline={isOnline}
            onWalkInPing={onWalkInPing}
            onCheckIn={onCheckIn}
            onOpenSettleModal={onOpenSettleModal}
          />

          {singleGroundCrossMidnightSlots.length > 0 && (
            <div data-testid="cross-midnight-slot-section" className="space-y-3">
              {singleGroundCrossMidnightSlots.map((slot) => (
                <CrossMidnightSlotCard
                  key={slot.slot_id}
                  slot={slot}
                  isOnline={isOnline}
                  onWalkInPing={onWalkInPing}
                  onCheckIn={onCheckIn}
                  onOpenSettleModal={onOpenSettleModal}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
