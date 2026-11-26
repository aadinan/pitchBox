import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, beforeEach } from 'vitest';
import { App } from '../App';

describe('PitchBox 3-Role Computer & Mobile Command Center Suite', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it('switches seamlessly between Caretaker POS, Manager Console, and Owner HQ views', () => {
    render(<App />);

    // Default role is Caretaker POS
    expect(screen.getByTestId('pos-shortcut-bar')).toBeInTheDocument();

    // Switch to Manager Console
    fireEvent.click(screen.getByTestId('role-tab-manager'));
    expect(screen.getByTestId('manager-console-view')).toBeInTheDocument();

    // Switch to Owner HQ
    fireEvent.click(screen.getByTestId('role-tab-owner'));
    expect(screen.getByTestId('owner-dashboard-view')).toBeInTheDocument();
  });

  it('supports keyboard shortcuts (N, C, S, Esc) in Caretaker Reception POS', async () => {
    render(<App />);

    // Press 'N' to trigger 1-Tap Walk-In Lock on an available slot
    fireEvent.keyDown(window, { key: 'n' });
    await waitFor(() => {
      expect(screen.getByTestId('status-banner')).toHaveTextContent(
        /Slot locked for 5 mins/i
      );
    });

    // Press 'C' to check in a booked/overdue match
    fireEvent.keyDown(window, { key: 'c' });
    await waitFor(() => {
      expect(screen.getByTestId('status-banner')).toHaveTextContent(
        /checked in • Slot is IN PLAY/i
      );
    });

    // Press 'S' to open Soundbox Settle Modal for active match
    fireEvent.keyDown(window, { key: 's' });
    await waitFor(() => {
      expect(screen.getByTestId('soundbox-modal')).toBeInTheDocument();
    });

    // Press 'Escape' to close open Soundbox Settle Modal
    fireEvent.keyDown(window, { key: 'Escape' });
    await waitFor(() => {
      expect(screen.queryByTestId('soundbox-modal')).not.toBeInTheDocument();
    });
  });

  it('executes Bulk Slot Block, Flash-Fill discount broadcast, and Voucher search in Manager Console', () => {
    render(<App />);
    fireEvent.click(screen.getByTestId('role-tab-manager'));

    // 1. Trigger Flash-Fill discount on open slot-7s-2100
    const discountInput = screen.getByTestId('flash-discount-input');
    fireEvent.change(discountInput, { target: { value: '550' } });

    const flashBtn = screen.getByTestId('flash-fill-btn-slot-7s-2100');
    fireEvent.click(flashBtn);
    expect(screen.getByTestId('manager-action-banner')).toHaveTextContent(
      /Broadcasted Flash-Fill ₹550\/hr/i
    );

    // 2. Execute Bulk Block for Tournament
    fireEvent.click(screen.getByTestId('submit-bulk-block-btn'));
    expect(screen.getByTestId('manager-action-banner')).toHaveTextContent(
      /Blocked open slots on 7s Football/i
    );

    // 3. Filter 90-day Golden Match Pass vouchers by customer phone
    const searchInput = screen.getByTestId('voucher-phone-search');
    fireEvent.change(searchInput, { target: { value: '9876543210' } });
    expect(screen.getByText('VCH-GOLD-901')).toBeInTheDocument();
  });

  it('flags caretaker cash shortfall in red and triggers CSV export in Owner HQ', () => {
    render(<App />);
    fireEvent.click(screen.getByTestId('role-tab-owner'));

    // Verify KPI cards render uncapped ₹20/hr platform fee
    expect(screen.getByTestId('kpi-today-revenue')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-fee-cap')).toHaveTextContent(
      /₹2,480 \(₹20\/hr\)/i
    );
    expect(screen.getByTestId('kpi-fee-cap')).not.toHaveTextContent(/2,?999/i);

    // Enter lower actual counted cash to trigger shortfall alert
    const expectedInput = screen.getByTestId('shift-expected-cash');
    const actualInput = screen.getByTestId('shift-actual-cash');

    fireEvent.change(expectedInput, { target: { value: '4000' } });
    fireEvent.change(actualInput, { target: { value: '3400' } });

    expect(screen.getByTestId('shift-variance-box')).toHaveTextContent(
      /CASH SHORTFALL DETECTED/i
    );
    expect(screen.getByTestId('shift-variance-amount')).toHaveTextContent('-₹600');

    // Submit shift close handover
    fireEvent.click(screen.getByTestId('close-shift-submit-btn'));
    expect(screen.getByTestId('shift-history-item')).toHaveTextContent(/SHORTFALL/i);

    // Trigger 1-Click CSV export
    fireEvent.click(screen.getByTestId('export-csv-btn'));
    expect(screen.getByTestId('csv-export-banner')).toHaveTextContent(
      /Exported boxmypitch-ledger-export.csv successfully/i
    );
  });
});
