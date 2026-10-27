import { render, screen, within } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { PublicBookingPortalView } from '../views/PublicBookingPortalView';
import { PublicSlot } from '../types/public';

const TEST_DATE = '2025-05-15';

const MOCK_PUBLIC_SLOTS: PublicSlot[] = [
  {
    slot_id: 'slot-avail-1800',
    pitch_type: '7s Football',
    date: TEST_DATE,
    start_time: '18:00',
    end_time: '19:00',
    status: 'AVAILABLE',
    hourly_rate: 1200,
    is_cross_midnight: false,
  },
  {
    slot_id: 'slot-booked-1900',
    pitch_type: '7s Football',
    date: TEST_DATE,
    start_time: '19:00',
    end_time: '20:00',
    status: 'BOOKED',
    hourly_rate: 1200,
    is_cross_midnight: false,
  },
  {
    slot_id: 'slot-blocked-2000',
    pitch_type: '7s Football',
    date: TEST_DATE,
    start_time: '20:00',
    end_time: '21:00',
    status: 'BLOCKED',
    hourly_rate: 1200,
    is_cross_midnight: false,
  },
];

describe('PublicBookingPortalView', () => {
  beforeEach(() => {
    vi.stubEnv('VITE_WHATSAPP_NUMBER', '919988776655');
  });

  it('renders pitch type tabs', () => {
    render(
      <PublicBookingPortalView
        turf_id="turf-123"
        turf_name="Neon Floodlight Turf"
        turf_city="Bengaluru"
        whatsapp_number="919988776655"
        initialSlots={MOCK_PUBLIC_SLOTS}
      />
    );

    expect(screen.getByTestId('pitch-tab-7s Football')).toBeInTheDocument();
    expect(screen.getByTestId('pitch-tab-5s Football')).toBeInTheDocument();
    expect(screen.getByTestId('pitch-tab-11s Football')).toBeInTheDocument();
    expect(screen.getByTestId('pitch-tab-Box Cricket')).toBeInTheDocument();
  });

  it('AVAILABLE slots show "WhatsApp to Book" button', () => {
    render(
      <PublicBookingPortalView
        turf_id="turf-123"
        turf_name="Neon Floodlight Turf"
        turf_city="Bengaluru"
        whatsapp_number="919988776655"
        initialSlots={MOCK_PUBLIC_SLOTS}
      />
    );

    const availCard = screen.getByTestId('public-slot-slot-avail-1800');
    const waButton = within(availCard).getByRole('link', { name: /WhatsApp to Book/i });
    expect(waButton).toBeInTheDocument();
  });

  it('BOOKED slots show "Taken" label without action button', () => {
    render(
      <PublicBookingPortalView
        turf_id="turf-123"
        turf_name="Neon Floodlight Turf"
        turf_city="Bengaluru"
        whatsapp_number="919988776655"
        initialSlots={MOCK_PUBLIC_SLOTS}
      />
    );

    const bookedCard = screen.getByTestId('public-slot-slot-booked-1900');
    expect(within(bookedCard).getAllByText(/Taken/i).length).toBeGreaterThan(0);
    expect(within(bookedCard).queryByRole('link', { name: /WhatsApp to Book/i })).toBeNull();
    expect(within(bookedCard).queryByRole('button')).toBeNull();
  });

  it('WhatsApp button href contains correct wa.me URL with prefilled message', () => {
    render(
      <PublicBookingPortalView
        turf_id="turf-123"
        turf_name="Neon Floodlight Turf"
        turf_city="Bengaluru"
        whatsapp_number="919988776655"
        initialSlots={MOCK_PUBLIC_SLOTS}
      />
    );

    const waButton = screen.getByTestId('wa-book-btn-slot-avail-1800');
    expect(waButton).toHaveAttribute(
      'href',
      `https://wa.me/919988776655?text=Book+7s+Football+on+${TEST_DATE}+at+18:00`
    );
  });

  it('does NOT render any captain name, phone number, or booking reference', () => {
    const { container } = render(
      <PublicBookingPortalView
        turf_id="turf-123"
        turf_name="Neon Floodlight Turf"
        turf_city="Bengaluru"
        whatsapp_number="919988776655"
        initialSlots={MOCK_PUBLIC_SLOTS}
      />
    );

    const text = container.textContent || '';
    expect(text).not.toContain('Azd Squad');
    expect(text).not.toContain('Ramesh XI');
    expect(text).not.toContain('Vikram Strikers');
    expect(text).not.toContain('+919876543210');
    expect(text).not.toContain('PB-801');
  });
});
