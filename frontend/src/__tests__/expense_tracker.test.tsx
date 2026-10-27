import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { ExpenseTrackerPanel } from '../components/ExpenseTrackerPanel';
import { PartnerProfitPanel } from '../components/PartnerProfitPanel';

const TEST_TURF_ID = '11111111-2222-3333-4444-555555555555';

describe('Slice 3: ExpenseTrackerPanel & PartnerProfitPanel', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('ExpenseTrackerPanel renders form fields and empty state', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify([]), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    render(<ExpenseTrackerPanel turf_id={TEST_TURF_ID} />);

    expect(screen.getByText(/💸 Expense Tracker/i)).toBeInTheDocument();
    expect(screen.getByTestId('expense-category-select')).toBeInTheDocument();
    expect(screen.getByTestId('expense-amount-input')).toBeInTheDocument();
    expect(screen.getByTestId('expense-description-input')).toBeInTheDocument();
    expect(screen.getByTestId('expense-date-input')).toBeInTheDocument();
    expect(screen.getByTestId('submit-expense-btn')).toBeInTheDocument();

    await waitFor(() => {
      expect(
        screen.getByText(/No expenses logged yet\. Tap ➕ to add\./i)
      ).toBeInTheDocument();
    });
  });

  it('Form submission calls POST /api/v1/admin/expenses and renders logged item', async () => {
    const fetchMock = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(
        new Response(JSON.stringify([]), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            expense_id: 'EXP_998877',
            turf_id: TEST_TURF_ID,
            category: 'ELECTRICITY',
            amount: 4500,
            description: 'May Floodlight Bill',
            expense_date: '2025-05-15',
            recorded_by: 'Venue Manager',
            created_at: '2025-05-15T10:00:00Z',
          }),
          {
            status: 201,
            headers: { 'Content-Type': 'application/json' },
          }
        )
      );

    render(<ExpenseTrackerPanel turf_id={TEST_TURF_ID} />);

    fireEvent.change(screen.getByTestId('expense-category-select'), {
      target: { value: 'ELECTRICITY' },
    });
    fireEvent.change(screen.getByTestId('expense-amount-input'), {
      target: { value: '4500' },
    });
    fireEvent.change(screen.getByTestId('expense-description-input'), {
      target: { value: 'May Floodlight Bill' },
    });

    fireEvent.click(screen.getByTestId('submit-expense-btn'));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/v1/admin/expenses',
        expect.objectContaining({
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
        })
      );
    });

    await waitFor(() => {
      expect(screen.getByText(/May Floodlight Bill/i)).toBeInTheDocument();
    });
  });

  it('PartnerProfitPanel renders partner cards with shares', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          turf_id: TEST_TURF_ID,
          month: 5,
          year: 2025,
          gross_revenue: 100000,
          total_expenses: 20000,
          net_profit: 80000,
          partners: [
            {
              partner_name: 'Vikram (Managing Partner)',
              ownership_pct: 60,
              profit_share: 48000,
            },
            {
              partner_name: 'Arjun (Investor)',
              ownership_pct: 40,
              profit_share: 32000,
            },
          ],
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      )
    );

    render(<PartnerProfitPanel turf_id={TEST_TURF_ID} />);

    await waitFor(() => {
      expect(
        screen.getByText('Vikram (Managing Partner)')
      ).toBeInTheDocument();
      expect(screen.getByText('Arjun (Investor)')).toBeInTheDocument();
      expect(screen.getByText('60%')).toBeInTheDocument();
      expect(screen.getByText('40%')).toBeInTheDocument();
    });
  });

  it('PartnerProfitPanel shows negative net profit in rose color', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          turf_id: TEST_TURF_ID,
          month: 5,
          year: 2025,
          gross_revenue: 15000,
          total_expenses: 30000,
          net_profit: -15000,
          partners: [
            {
              partner_name: 'Vikram (Primary Owner)',
              ownership_pct: 100,
              profit_share: -15000,
            },
          ],
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      )
    );

    render(<PartnerProfitPanel turf_id={TEST_TURF_ID} />);

    await waitFor(() => {
      const netProfitEl = screen.getByTestId('net-profit-value');
      expect(netProfitEl.className).toMatch(/rose|#F43F5E/i);
    });
  });

  it('Month/year navigation works when clicking prev and next buttons', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({
          turf_id: TEST_TURF_ID,
          month: 5,
          year: 2025,
          gross_revenue: 50000,
          total_expenses: 10000,
          net_profit: 40000,
          partners: [
            {
              partner_name: 'Primary Owner',
              ownership_pct: 100,
              profit_share: 40000,
            },
          ],
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      )
    );

    render(<PartnerProfitPanel turf_id={TEST_TURF_ID} />);

    const initialLabel = screen.getByTestId('current-month-year-label').textContent;

    fireEvent.click(screen.getByTestId('prev-month-btn'));
    const afterPrevLabel = screen.getByTestId('current-month-year-label').textContent;
    expect(afterPrevLabel).not.toBe(initialLabel);

    fireEvent.click(screen.getByTestId('next-month-btn'));
    const afterNextLabel = screen.getByTestId('current-month-year-label').textContent;
    expect(afterNextLabel).toBe(initialLabel);
  });
});
