import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { DayPicker } from '../components/DayPicker';
import { GroundSelector } from '../components/GroundSelector';
import { CrossMidnightSlotCard } from '../components/CrossMidnightSlotCard';
import { MultiGroundCalendar } from '../components/MultiGroundCalendar';
import { CalendarDay, Ground, TurfSlot } from '../types/slot';

const mockDays: CalendarDay[] = [
  { date: '2025-10-27', display_label: 'Today', slots: [] },
  { date: '2025-10-28', display_label: 'Tomorrow', slots: [] },
  { date: '2025-10-29', display_label: 'Wed 29 Oct', slots: [] },
  { date: '2025-10-30', display_label: 'Thu 30 Oct', slots: [] },
  { date: '2025-10-31', display_label: 'Fri 31 Oct', slots: [] },
  { date: '2025-11-01', display_label: 'Sat 01 Nov', slots: [] },
  { date: '2025-11-02', display_label: 'Sun 02 Nov', slots: [] },
];

const mockGrounds: Ground[] = [
  {
    ground_id: 'ground-a',
    name: 'Ground A',
    pitch_types: ['5s Football', '7s Football'],
    is_active: true,
  },
  {
    ground_id: 'ground-b',
    name: 'Ground B',
    pitch_types: ['11s Football', 'Box Cricket'],
    is_active: true,
  },
];

const now = new Date();
const todayIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;

const sampleCrossMidnightSlot: TurfSlot = {
  slot_id: 'slot-cross-2300',
  turf_id: 'turf-arena-01',
  pitch_type: '7s Football',
  start_time: `${todayIso}T23:00:00`,
  end_time: `${todayIso}T01:00:00`,
  status: 'AVAILABLE',
  hourly_rate: 1200,
  date: todayIso,
  is_cross_midnight: true,
  cross_midnight_end_date: todayIso,
  ground_id: 'ground-a',
  ground_name: 'Ground A',
};

describe('Slice 1: Multi-Ground Calendar & Cross-Midnight Support', () => {
  it('DayPicker renders 7 days and selects the correct date on click', () => {
    const onSelect = vi.fn();
    render(
      <DayPicker
        days={mockDays}
        selectedDate="2025-10-27"
        onSelect={onSelect}
      />
    );

    const pills = screen.getAllByTestId(/^day-pill-/);
    expect(pills).toHaveLength(7);

    const tomorrowPill = screen.getByTestId('day-pill-2025-10-28');
    fireEvent.click(tomorrowPill);
    expect(onSelect).toHaveBeenCalledWith('2025-10-28');
  });

  it('GroundSelector "All Grounds" toggle works', () => {
    const onSelect = vi.fn();
    render(
      <GroundSelector
        grounds={mockGrounds}
        selectedGroundId="ground-a"
        onSelect={onSelect}
      />
    );

    const allTab = screen.getByTestId('ground-tab-all');
    fireEvent.click(allTab);
    expect(onSelect).toHaveBeenCalledWith(null);

    const groundBTab = screen.getByTestId('ground-tab-ground-b');
    fireEvent.click(groundBTab);
    expect(onSelect).toHaveBeenCalledWith('ground-b');
  });

  it('CrossMidnightSlotCard shows amber badge and (+1) indicator for cross-midnight slots', () => {
    render(
      <CrossMidnightSlotCard
        slot={sampleCrossMidnightSlot}
        isOnline={true}
        onWalkInPing={vi.fn()}
        onCheckIn={vi.fn()}
        onOpenSettleModal={vi.fn()}
      />
    );

    const badge = screen.getByTestId('cross-midnight-badge-slot-cross-2300');
    expect(badge.textContent).toContain('⚠️ CROSSES MIDNIGHT — Ends next day');

    const nextDayPill = screen.getByTestId('next-day-pill-slot-cross-2300');
    expect(nextDayPill.textContent).toContain('(+1)');
  });

  it('MultiGroundCalendar renders side-by-side ground sections when "All Grounds" is selected', () => {
    const slots: TurfSlot[] = [
      {
        ...sampleCrossMidnightSlot,
        slot_id: 'slot-ga-1',
        ground_id: 'ground-a',
        ground_name: 'Ground A',
        is_cross_midnight: false,
        date: todayIso,
        start_time: `${todayIso}T18:00:00`,
        end_time: `${todayIso}T19:00:00`,
      },
      {
        ...sampleCrossMidnightSlot,
        slot_id: 'slot-gb-1',
        ground_id: 'ground-b',
        ground_name: 'Ground B',
        is_cross_midnight: false,
        date: todayIso,
        start_time: `${todayIso}T19:00:00`,
        end_time: `${todayIso}T20:00:00`,
      },
    ];

    render(
      <MultiGroundCalendar
        turf_id="turf-arena-01"
        isOnline={true}
        onWalkInPing={vi.fn()}
        onCheckIn={vi.fn()}
        onOpenSettleModal={vi.fn()}
        initialSlots={slots}
      />
    );

    const allGroundsBtn = screen.getByTestId('ground-tab-all');
    fireEvent.click(allGroundsBtn);

    expect(screen.getByTestId('ground-section-ground-a')).toBeTruthy();
    expect(screen.getByTestId('ground-section-ground-b')).toBeTruthy();
  });

  it('MultiGroundCalendar renders empty state when filteredSlots.length === 0', () => {
    render(
      <MultiGroundCalendar
        turf_id="turf-arena-01"
        isOnline={true}
        onWalkInPing={vi.fn()}
        onCheckIn={vi.fn()}
        onOpenSettleModal={vi.fn()}
        initialSlots={[]}
      />
    );

    const emptyWireframe = screen.getByTestId('empty-slots-wireframe');
    expect(emptyWireframe.textContent).toContain('No slots scheduled');
    expect(screen.getByTestId('empty-block-slots-btn').textContent).toContain(
      '[+ Block Slots]'
    );
  });
});
