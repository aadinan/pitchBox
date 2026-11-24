import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { ShiftHandoverPanel } from '../components/ShiftHandoverPanel';
import { RevenueCrossCheckPanel } from '../components/RevenueCrossCheckPanel';
import { LedgerSummary, ShiftCloseRecord } from '../types/admin';

const TEST_TURF_ID = '11111111-2222-3333-4444-555555555555';

const buildLedgerSummary = (
  overrides: Partial<LedgerSummary> = {}
): LedgerSummary => ({
  turf_id: TEST_TURF_ID,
  advances_count: 8,
  advances_total: 800,
  owner_net_share: 640,
  platform_fee_total: 160,
  monthly_platform_fee: 1600,
  monthly_fee_cap: null,
  soundbox_upi_total: 4400,
  cash_total: 3300,
  split_total: 0,
  auto_offset_balance: 40,
  today_total_revenue: 8500,
  completed_matches_count: 8,
  ...overrides,
});

describe('Slice 2 — Cash Handover & Revenue Cross-Check', () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('ShiftHandoverPanel shows SHORTFALL variance badge when actual < expected', async () => {
    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () => buildLedgerSummary({ cash_total: 3300 }),
    });

    render(<ShiftHandoverPanel turf_id={TEST_TURF_ID} onSuccess={vi.fn()} />);

    const expectedInput = (await screen.findByTestId(
      'handover-expected-cash'
    )) as HTMLInputElement;
    await waitFor(() => {
      expect(Number(expectedInput.value)).toBe(3300);
    });

    const actualInput = screen.getByTestId('handover-actual-cash');
    fireEvent.change(actualInput, { target: { value: '2900' } });

    const varianceBadge = screen.getByTestId('handover-variance-badge');
    expect(varianceBadge.textContent).toContain('⚠️ SHORTFALL ₹400');
  });

  it('ShiftHandoverPanel shows BALANCED badge when actual === expected', async () => {
    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () => buildLedgerSummary({ cash_total: 3300 }),
    });

    render(<ShiftHandoverPanel turf_id={TEST_TURF_ID} onSuccess={vi.fn()} />);

    await waitFor(() => {
      const expectedInput = screen.getByTestId(
        'handover-expected-cash'
      ) as HTMLInputElement;
      expect(Number(expectedInput.value)).toBe(3300);
    });

    const varianceBadge = screen.getByTestId('handover-variance-badge');
    expect(varianceBadge.textContent).toContain('✅ BALANCED');
  });

  it('RevenueCrossCheckPanel renders metric cards with correct labels and values', async () => {
    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () =>
        buildLedgerSummary({
          soundbox_upi_total: 4400,
          cash_total: 3300,
          today_total_revenue: 8500,
        }),
    });

    render(<RevenueCrossCheckPanel turf_id={TEST_TURF_ID} />);

    expect(screen.getByText('UPI / Soundbox')).toBeTruthy();
    expect(screen.getByText('Cash Collected')).toBeTruthy();
    expect(screen.getByText('Total Today')).toBeTruthy();

    await waitFor(() => {
      expect(screen.getByTestId('metric-upi-soundbox').textContent).toContain(
        '4,400'
      );
      expect(screen.getByTestId('metric-cash-collected').textContent).toContain(
        '3,300'
      );
      expect(screen.getByTestId('metric-total-today').textContent).toContain(
        '8,500'
      );
    });
  });

  it('RevenueCrossCheckPanel displays uncapped ₹20/hr platform fee without ₹2,999 cap badge', async () => {
    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () =>
        buildLedgerSummary({
          monthly_platform_fee: 4200,
          platform_fee_total: 240,
          monthly_fee_cap: null,
        }),
    });

    render(<RevenueCrossCheckPanel turf_id={TEST_TURF_ID} />);

    await waitFor(() => {
      const feeEl = screen.getByTestId('crosscheck-platform-fee');
      expect(feeEl.textContent).toContain('4,200');
      expect(feeEl.textContent).toContain('₹20/hr uncapped');
    });

    expect(screen.queryByTestId('cap-reached-badge')).toBeNull();
    expect(screen.queryByText(/2,999/)).toBeNull();
  });

  it('ShiftHandoverPanel form submission calls POST /api/v1/admin/shift-close with correct payload', async () => {
    const onSuccessMock = vi.fn();
    const mockShiftCloseResponse: ShiftCloseRecord = {
      handover_id: 'SHF_ABCD1234',
      turf_id: TEST_TURF_ID,
      caretaker_name: 'Ramesh',
      shift_start: '2025-05-10T08:00:00.000Z',
      shift_end: '2025-05-10T16:00:00.000Z',
      expected_cash: 3300,
      actual_cash_counted: 3100,
      variance: -200,
      variance_status: 'SHORTFALL',
      shortfall_alert: true,
      closed_at: '2025-05-10T16:05:00.000Z',
      notes: 'Rain refund change',
    };

    fetchMock
      .mockResolvedValueOnce({
        ok: true,
        json: async () => buildLedgerSummary({ cash_total: 3300 }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => mockShiftCloseResponse,
      });

    render(
      <ShiftHandoverPanel turf_id={TEST_TURF_ID} onSuccess={onSuccessMock} />
    );

    await waitFor(() => {
      const expectedInput = screen.getByTestId(
        'handover-expected-cash'
      ) as HTMLInputElement;
      expect(Number(expectedInput.value)).toBe(3300);
    });

    fireEvent.change(screen.getByTestId('handover-caretaker-input'), {
      target: { value: 'Ramesh' },
    });
    fireEvent.change(screen.getByTestId('handover-actual-cash'), {
      target: { value: '3100' },
    });

    fireEvent.click(screen.getByTestId('handover-submit-btn'));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledTimes(2);
    });

    const [postUrl, postInit] = fetchMock.mock.calls[1] as [string, RequestInit];
    expect(postUrl).toBe('/api/v1/admin/shift-close');
    expect(postInit.method).toBe('POST');

    const sentBody = JSON.parse(postInit.body as string);
    expect(sentBody.turf_id).toBe(TEST_TURF_ID);
    expect(sentBody.caretaker_name).toBe('Ramesh');
    expect(sentBody.expected_cash).toBe(3300);
    expect(sentBody.actual_cash_counted).toBe(3100);

    await waitFor(() => {
      expect(onSuccessMock).toHaveBeenCalledWith('SHF_ABCD1234');
      expect(screen.getByTestId('receipt-handover-id').textContent).toBe(
        'SHF_ABCD1234'
      );
    });
  });
});
