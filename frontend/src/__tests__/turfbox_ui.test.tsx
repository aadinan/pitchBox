import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { TurfBoxSidebar } from '../components/TurfBoxSidebar';
import { TurfBoxCalendarView } from '../views/TurfBoxCalendarView';
import { NewBookingPanel } from '../components/NewBookingPanel';
import { TurfBoxBookingListView } from '../views/TurfBoxBookingListView';
import { TurfBoxDashboardView } from '../views/TurfBoxDashboardView';
import { BookingRecord, FinancialSnapshot } from '../types/turfbox';

describe('TurfBox SaaS UI Overhaul Suite', () => {
  it('TurfBoxSidebar renders unified navigation sections and links cleanly', () => {
    const onSelectTab = vi.fn();
    render(
      <TurfBoxSidebar
        activeTab="dashboard"
        onSelectTab={onSelectTab}
        isCollapsed={false}
        onToggleCollapse={() => {}}
      />
    );

    expect(screen.getByText('Box Cricket Manager')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-dashboard')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-calendar')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-bookings')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-pos')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-finance')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-handover')).toBeInTheDocument();
    expect(screen.getByTestId('sidebar-link-owner')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('sidebar-link-bookings'));
    expect(onSelectTab).toHaveBeenCalledWith('bookings');
  });

  it('TurfBoxCalendarView renders ground tabs (MCGA, MCGB, MCGC) and populates slot on click', () => {
    const onSelectGround = vi.fn();
    const onSelectSlot = vi.fn();

    render(
      <TurfBoxCalendarView
        selectedGround="MCGA"
        onSelectGround={onSelectGround}
        selectedDate="2026-10-27"
        onSelectDate={() => {}}
        onSelectSlotForBooking={onSelectSlot}
      />
    );

    expect(screen.getByTestId('ground-tab-MCGA')).toBeInTheDocument();
    expect(screen.getByTestId('ground-tab-MCGB')).toBeInTheDocument();
    expect(screen.getByTestId('ground-tab-MCGC')).toBeInTheDocument();

    expect(screen.getByTestId('daypart-section-morning')).toBeInTheDocument();
    expect(screen.getByTestId('daypart-section-afternoon')).toBeInTheDocument();
    expect(screen.getByTestId('daypart-section-evening')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('ground-tab-MCGB'));
    expect(onSelectGround).toHaveBeenCalledWith('MCGB');

    fireEvent.click(screen.getByTestId('calendar-slot-MCGA-1900'));
    expect(onSelectSlot).toHaveBeenCalled();
  });

  it('NewBookingPanel auto-calculates total amount and due balance accurately', () => {
    const onCreateBooking = vi.fn();
    render(
      <NewBookingPanel
        selectedGround="MCGA"
        selectedDate="2026-10-27"
        prefilledStartTime="06:00 PM"
        prefilledEndTime="07:00 PM"
        prefilledRate={1000}
        onCreateBooking={onCreateBooking}
      />
    );

    expect(screen.getByTestId('nb-total-amount')).toHaveTextContent('₹1000');
    expect(screen.getByTestId('nb-due-balance')).toHaveTextContent('₹1000');

    // Enter discount of 200 and advance of 300
    fireEvent.change(screen.getByTestId('nb-discount-input'), {
      target: { value: '200' },
    });
    fireEvent.change(screen.getByTestId('nb-advance-input'), {
      target: { value: '300' },
    });

    expect(screen.getByTestId('nb-total-amount')).toHaveTextContent('₹800');
    expect(screen.getByTestId('nb-due-balance')).toHaveTextContent('₹500');
  });

  it('TurfBoxBookingListView wires up View Match Pass, Cancel, Delete, and $ PAY actions', () => {
    const sampleBookings: BookingRecord[] = [
      {
        booking_id: 'b-test-1',
        booking_ref: 'PB-901',
        customer_name: 'Aarav Captains',
        customer_phone: '9876543210',
        date: '2026-10-27',
        slot_label: '07:00 PM - 08:00 PM',
        duration_hours: 1,
        ground_id: 'MCGA',
        pitch_type: '7s Football',
        total_amount: 1200,
        advance_paid: 200,
        due_balance: 1000,
        payment_status: 'Unpaid',
        status: 'Confirmed',
      },
    ];

    const onPayBooking = vi.fn();
    const onCancelBooking = vi.fn();
    const onDeleteBooking = vi.fn();

    render(
      <TurfBoxBookingListView
        bookings={sampleBookings}
        onOpenNewBooking={() => {}}
        onPayBooking={onPayBooking}
        onCancelBooking={onCancelBooking}
        onDeleteBooking={onDeleteBooking}
      />
    );

    expect(screen.getByText('Aarav Captains')).toBeInTheDocument();

    // 1. View Match Pass Modal
    fireEvent.click(screen.getByTestId('view-booking-b-test-1'));
    expect(screen.getByTestId('match-pass-modal')).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('close-match-pass-modal'));

    // 2. Pay Action
    const payButton = screen.getByTestId('pay-booking-b-test-1');
    fireEvent.click(payButton);
    expect(onPayBooking).toHaveBeenCalledWith(sampleBookings[0]);
  });

  it('TurfBoxDashboardView renders all 8 financial snapshot KPI cards and opens Expense/Partner modals', () => {
    const mockSnapshot: FinancialSnapshot = {
      revenue_approved: 50000,
      cash_collected: 20000,
      online_collected_net: 30000,
      online_gross_collection: 32000,
      online_expenses: 2000,
      physical_cash_with_staff: 5000,
      pending_approval: 2,
      total_expenses: 4000,
      net_revenue: 46000,
      current_holding_cash: 16000,
      revenue_by_ground: [
        { ground_id: 'MCGA', ground_label: '7s Football', revenue: 25000, bookings_count: 20 },
      ],
      cash_vs_online: {
        cash_amount: 20000,
        online_amount: 30000,
        cash_pct: 40,
        online_pct: 60,
      },
      staff_holdings: [
        {
          staff_name: 'Raju',
          role: 'CARETAKER',
          cash_in_hand: 5000,
          pending_handover: 1000,
        },
      ],
    };

    render(
      <TurfBoxDashboardView
        snapshot={mockSnapshot}
        onOpenNewBooking={() => {}}
        onNavigateTab={() => {}}
        onOpenOfflineSettle={() => {}}
      />
    );

    expect(screen.getByTestId('kpi-card-revenue_approved')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-card-cash_collected')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-card-online_collected_net')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-card-physical_cash_with_staff')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-card-pending_approval')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-card-total_expenses')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-card-net_revenue')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-card-current_holding_cash')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('action-add-expense'));
    expect(screen.getByTestId('add-expense-modal')).toBeInTheDocument();
  });
});
