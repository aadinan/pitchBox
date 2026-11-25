import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { PitchBoxHQView } from '../views/PitchBoxHQView';
import { AuthUser } from '../types/turfbox';

const SUPER_ADMIN_USER: AuthUser = {
  id: 'usr-sa-001',
  name: 'Platform HQ Admin',
  mobile: '9000000000',
  role: 'SUPER_ADMIN',
};

describe('PitchBox HQ Trace & Funnel Tab', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('pitchbox_token', 'sa.jwt.token');
  });

  it('loads funnel + 24h error feed and opens 1-click booking trace', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith('/api/v1/hq/tenants')) {
        return {
          ok: true,
          json: async () => [],
        } as Response;
      }
      if (url.startsWith('/api/v1/hq/revenue-summary')) {
        return {
          ok: true,
          json: async () => ({
            total_gmv: 0,
            total_platform_fees: 0,
            total_booked_hours: 0,
            total_owner_payout: 0,
            venues: [],
          }),
        } as Response;
      }
      if (url.startsWith('/api/v1/hq/events/funnel')) {
        return {
          ok: true,
          json: async () => ({
            days: 30,
            include_demo: false,
            totals: {
              turf_id: 'ALL',
              turf_name: 'All Live Venues',
              is_demo: false,
              slot_held: 10,
              payment_link_created: 8,
              booking_confirmed: 6,
              checked_in: 5,
              settled: 5,
              hold_expired: 2,
              hold_to_link_pct: 80,
              link_to_paid_pct: 75,
              hold_to_paid_pct: 60,
              paid_to_checkin_pct: 83.3,
              checkin_to_settled_pct: 100,
              hold_dropoff_pct: 20,
            },
            venues: [
              {
                turf_id: '11111111-2222-3333-4444-555555555555',
                turf_name: 'Apex Arena',
                is_demo: false,
                slot_held: 10,
                payment_link_created: 8,
                booking_confirmed: 6,
                checked_in: 5,
                settled: 5,
                hold_expired: 2,
                hold_to_link_pct: 80,
                link_to_paid_pct: 75,
                hold_to_paid_pct: 60,
                paid_to_checkin_pct: 83.3,
                checkin_to_settled_pct: 100,
                hold_dropoff_pct: 20,
              },
            ],
          }),
        } as Response;
      }
      if (url.startsWith('/api/v1/hq/events/errors')) {
        return {
          ok: true,
          json: async () => ({
            hours: 24,
            include_demo: false,
            total_count: 1,
            errors: [
              {
                id: 99,
                turf_name: 'Apex Arena',
                is_demo: false,
                booking_ref: 'PB-42AFB4',
                channel: 'WHATSAPP',
                stage: 'PAYMENT_LINK_CREATED',
                status: 'FAILED',
                error_code: 'CASHFREE_403',
                latency_ms: 185,
                payload_json: { amount: 100 },
                created_at: new Date().toISOString(),
              },
            ],
          }),
        } as Response;
      }
      if (url.startsWith('/api/v1/hq/events/trace/PB-42AFB4')) {
        return {
          ok: true,
          json: async () => ({
            booking_ref: 'PB-42AFB4',
            events: [
              {
                id: 98,
                is_demo: false,
                booking_ref: 'PB-42AFB4',
                channel: 'WHATSAPP',
                stage: 'SLOT_HELD',
                status: 'OK',
                latency_ms: 18,
                payload_json: { ground_id: 'MCGA' },
                created_at: new Date().toISOString(),
              },
              {
                id: 99,
                is_demo: false,
                booking_ref: 'PB-42AFB4',
                channel: 'WHATSAPP',
                stage: 'PAYMENT_LINK_CREATED',
                status: 'FAILED',
                error_code: 'CASHFREE_403',
                latency_ms: 185,
                payload_json: { amount: 100 },
                created_at: new Date().toISOString(),
              },
            ],
          }),
        } as Response;
      }
      return { ok: true, json: async () => ({}) } as Response;
    });

    globalThis.fetch = fetchMock as typeof fetch;

    render(<PitchBoxHQView currentUser={SUPER_ADMIN_USER} onSignOut={vi.fn()} />);

    fireEvent.click(screen.getByTestId('hq-tab-observability'));

    await waitFor(() => {
      expect(screen.getAllByText('Apex Arena').length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText('60%')).toBeInTheDocument();
      expect(screen.getByTestId('hq-error-ref-PB-42AFB4')).toBeInTheDocument();
    });

    // Click the failed booking ref in the 24h alert feed -> loads 1-Click Trace
    fireEvent.click(screen.getByTestId('hq-error-ref-PB-42AFB4'));

    await waitFor(() => {
      expect(screen.getByText('SLOT_HELD')).toBeInTheDocument();
      expect(screen.getByText('18ms')).toBeInTheDocument();
      expect(screen.getByText('185ms')).toBeInTheDocument();
    });

    // Expand payload_json
    const inspectBtns = screen.getAllByText('Inspect payload');
    fireEvent.click(inspectBtns[0]);
    expect(screen.getByText(/"ground_id": "MCGA"/)).toBeInTheDocument();
  });
});
