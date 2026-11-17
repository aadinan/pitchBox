import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { DayPicker } from '../components/DayPicker';
import { GroundSelector } from '../components/GroundSelector';
import { CrossMidnightSlotCard } from '../components/CrossMidnightSlotCard';
import { MultiGroundCalendar } from '../components/MultiGroundCalendar';
import { TurfBoxCalendarView, buildSlotsForGround, GroundConfig } from '../views/TurfBoxCalendarView';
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

  it('TurfBoxCalendarView dynamically loads active grounds from /api/v1/admin/grounds and renders ground tabs with rates', async () => {
    const mockApiGrounds: GroundConfig[] = [
      {
        id: 'grd-mcga',
        code: 'MCGA',
        name: 'MCGA - 7s Football',
        sport_type: 'Football',
        format_label: '7s/9s Football',
        open_time: '06:00',
        close_time: '02:00',
        slot_duration_minutes: 60,
        day_rate: 650,
        prime_rate: 1250,
        is_active: true,
      },
      {
        id: 'grd-mcgd',
        code: 'MCGD',
        name: 'MCGD - Multi-Sport Cage',
        sport_type: 'Multi-Sport',
        format_label: 'Cage Arena',
        open_time: '06:00',
        close_time: '02:00',
        slot_duration_minutes: 60,
        day_rate: 750,
        prime_rate: 1150,
        is_active: true,
      },
    ];

    const originalFetch = global.fetch;
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => mockApiGrounds,
    } as any);

    try {
      render(
        <TurfBoxCalendarView
          selectedGround="MCGA"
          onSelectGround={vi.fn()}
          selectedDate="2026-10-27"
          onSelectDate={vi.fn()}
          onSelectSlotForBooking={vi.fn()}
        />
      );

      await waitFor(() => {
        expect(screen.getByTestId('ground-tab-MCGD')).toBeTruthy();
      });

      const mcgdTab = screen.getByTestId('ground-tab-MCGD');
      expect(mcgdTab.textContent).toContain('MCGD');
      expect(mcgdTab.textContent).toContain('Cage Arena');
      expect(mcgdTab.textContent).toContain('₹750/₹1150');
    } finally {
      global.fetch = originalFetch;
    }
  });

  it('TurfBoxCalendarView generates and renders all 20 consecutive hourly slots across full operating window (06:00 AM - 02:00 AM) without gaps', () => {
    // 1. Direct generator verification
    const slots = buildSlotsForGround('MCGA', '2026-10-27');
    expect(slots).toHaveLength(20);

    // Morning: exactly 6 slots from 06:00 AM to 12:00 PM
    const morningSlots = slots.filter((s) => s.day_part === 'Morning');
    expect(morningSlots).toHaveLength(6);
    expect(morningSlots[0].start_time).toBe('6:00 AM');
    expect(morningSlots[0].end_time).toBe('7:00 AM');
    expect(morningSlots[5].start_time).toBe('11:00 AM');
    expect(morningSlots[5].end_time).toBe('12:00 PM');
    morningSlots.forEach((s) => expect(s.price).toBe(600));

    // Afternoon: exactly 6 slots from 12:00 PM to 06:00 PM
    const afternoonSlots = slots.filter((s) => s.day_part === 'Afternoon');
    expect(afternoonSlots).toHaveLength(6);
    expect(afternoonSlots[0].start_time).toBe('12:00 PM');
    expect(afternoonSlots[0].end_time).toBe('1:00 PM');
    expect(afternoonSlots[5].start_time).toBe('5:00 PM');
    expect(afternoonSlots[5].end_time).toBe('6:00 PM');
    afternoonSlots.forEach((s) => expect(s.price).toBe(600));

    // Evening: exactly 8 slots from 06:00 PM to 02:00 AM (cross-midnight)
    const eveningSlots = slots.filter((s) => s.day_part === 'Evening');
    expect(eveningSlots).toHaveLength(8);
    expect(eveningSlots[0].start_time).toBe('6:00 PM');
    expect(eveningSlots[0].end_time).toBe('7:00 PM');
    expect(eveningSlots[6].start_time).toBe('12:00 AM');
    expect(eveningSlots[6].end_time).toBe('1:00 AM');
    expect(eveningSlots[7].start_time).toBe('1:00 AM');
    expect(eveningSlots[7].end_time).toBe('2:00 AM');
    eveningSlots.forEach((s) => expect(s.price).toBe(1200));

    // 2. Render view and check DOM sections
    render(
      <TurfBoxCalendarView
        selectedGround="MCGA"
        onSelectGround={vi.fn()}
        selectedDate="2026-10-27"
        onSelectDate={vi.fn()}
        onSelectSlotForBooking={vi.fn()}
      />
    );

    const morningSection = screen.getByTestId('daypart-section-morning');
    expect(morningSection.textContent).toContain('6 Available');

    const afternoonSection = screen.getByTestId('daypart-section-afternoon');
    expect(afternoonSection.textContent).toContain('6 Available');

    const eveningSection = screen.getByTestId('daypart-section-evening');
    expect(eveningSection.textContent).toContain('8 Available');

    // Verify cross-midnight slot cards render correctly in DOM
    expect(screen.getByTestId('calendar-slot-MCGA-0000')).toBeTruthy();
    expect(screen.getByTestId('calendar-slot-MCGA-0100')).toBeTruthy();
  });

  it('buildSlotsForGround accurately matches multi-hour bookings across all consecutive slots', () => {
    const today = now.toISOString().split('T')[0];
    const multiHourBooking: any = {
      booking_id: 'b-wa-multi',
      booking_ref: '896D40',
      customer_name: 'WhatsApp Champions',
      customer_phone: '919876543210',
      date: today,
      slot_label: '09:00 PM - 12:00 AM (3h)',
      start_time: '09:00 PM',
      duration_hours: 3,
      ground_id: 'MCGC',
      pitch_type: 'Box Cricket',
      total_amount: 3000,
      advance_paid: 300,
      due_balance: 2700,
      payment_status: 'Partially Paid',
      status: 'Confirmed',
      source: 'WHATSAPP',
    };

    const slots = buildSlotsForGround('MCGC', today, [multiHourBooking]);

    const s21 = slots.find((s) => s.start_time === '9:00 PM');
    const s22 = slots.find((s) => s.start_time === '10:00 PM');
    const s23 = slots.find((s) => s.start_time === '11:00 PM');
    const s20 = slots.find((s) => s.start_time === '8:00 PM');

    expect(s21).toBeDefined();
    expect(s22).toBeDefined();
    expect(s23).toBeDefined();
    expect(s20).toBeDefined();

    expect(s21?.status).toBe('Booked');
    expect(s21?.customer_name).toBe('WhatsApp Champions');
    expect(s21?.booking_ref).toBe('896D40');

    expect(s22?.status).toBe('Booked');
    expect(s22?.customer_name).toBe('WhatsApp Champions');

    expect(s23?.status).toBe('Booked');
    expect(s23?.customer_name).toBe('WhatsApp Champions');

    expect(s20?.status).toBe('Available');
  });
});
