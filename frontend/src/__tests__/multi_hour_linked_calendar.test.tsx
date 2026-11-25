import { describe, it, expect } from 'vitest';
import { buildSlotsForGround, parseTimeToMinutes } from '../views/TurfBoxCalendarView';
import { BookingRecord } from '../types/turfbox';

describe('Multi-Hour & FULL_7S <-> MCGA/MCGB Linked Calendar Sync', () => {
  it('parses ISO UTC timestamps in local time and marks both hours of 2h FULL_7S booking across FULL_7S, MCGA, and MCGB', () => {
    const bookings: BookingRecord[] = [
      {
        booking_id: 'b-2h-full7s',
        booking_ref: 'PB-19A20F',
        customer_name: 'WhatsApp Squad (5089)',
        customer_phone: '918921075089',
        date: '2026-11-25',
        slot_label: '8:00 PM - 10:00 PM',
        start_time: '2026-11-25T14:30:00+00:00',
        end_time: '2026-11-25T16:30:00+00:00',
        duration_hours: 2,
        ground_id: 'FULL_7S' as BookingRecord['ground_id'],
        pitch_type: '7s Football',
        total_amount: 2800,
        advance_paid: 200,
        due_balance: 2600,
        payment_status: 'Unpaid',
        status: 'Held',
        source: 'WHATSAPP',
      },
    ];

    for (const groundCode of ['FULL_7S', 'MCGA', 'MCGB'] as const) {
      const slots = buildSlotsForGround(groundCode, '2026-11-25', bookings);
      const hr1 = slots.find((s) => s.start_time === '8:00 PM');
      const hr2 = slots.find((s) => s.start_time === '9:00 PM');
      const hr3 = slots.find((s) => s.start_time === '10:00 PM');

      expect(hr1?.status).toBe('Held');
      expect(hr2?.status).toBe('Held');
      expect(hr3?.status).toBe('Available');

      if (groundCode !== 'FULL_7S') {
        expect(hr1?.customer_name).toContain('via Full 7s');
        expect(hr2?.customer_name).toContain('via Full 7s');
      }
    }
  });

  it('marks FULL_7S as Booked for both hours when MCGA has a 2-hour booking', () => {
    const bookings: BookingRecord[] = [
      {
        booking_id: 'b-2h-mcga',
        booking_ref: 'PB-MCGA2H',
        customer_name: 'Arjun FC',
        customer_phone: '919811112222',
        date: '2026-11-25',
        slot_label: '10:00 PM - 12:00 AM',
        start_time: '10:00 PM',
        end_time: '12:00 AM',
        duration_hours: 2,
        ground_id: 'MCGA',
        pitch_type: '7s Football',
        total_amount: 2000,
        advance_paid: 200,
        due_balance: 1800,
        payment_status: 'Partially Paid',
        status: 'Confirmed',
        source: 'WALK_IN',
      },
    ];

    const fullSlots = buildSlotsForGround('FULL_7S', '2026-11-25', bookings);
    expect(fullSlots.find((s) => s.start_time === '10:00 PM')?.status).toBe('Booked');
    expect(fullSlots.find((s) => s.start_time === '11:00 PM')?.status).toBe('Booked');
    expect(parseTimeToMinutes('10:00 PM')).toBe(22 * 60);
  });
});
