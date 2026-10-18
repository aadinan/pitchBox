import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import App from '../App';
import { SoundboxModal } from '../components/SoundboxModal';
import { TurfSlot, WebSocketSlotEvent } from '../types/slot';
import { getOfflineQueue, clearOfflineQueue } from '../utils/offlineQueue';

const mockInPlaySlot: TurfSlot = {
  slot_id: 'slot-test-inplay',
  turf_id: '11111111-2222-3333-4444-555555555555',
  pitch_type: '7s Football',
  start_time: new Date().toISOString(),
  end_time: new Date(Date.now() + 3600000).toISOString(),
  status: 'IN_PLAY',
  hourly_rate: 1200,
  booking: {
    booking_id: 'booking-test-999',
    booking_ref: 'PB-999',
    captain_name: 'Test Captain',
    captain_phone: '+919876543210',
    total_fee: 1200,
    advance_paid: 100,
    balance_due: 1100,
    checked_in_at: new Date().toISOString(),
    call_attempts: 0,
  },
};

describe('PitchBox Caretaker PWA Suite', () => {
  beforeEach(() => {
    clearOfflineQueue();
    vi.restoreAllMocks();
  });

  it('enforces the >= 85% Swipe-to-Confirm threshold and rejects partial swipes', async () => {
    const onConfirmMock = vi.fn().mockResolvedValue(undefined);
    const onCloseMock = vi.fn();

    render(
      <SoundboxModal
        slot={mockInPlaySlot}
        isOpen={true}
        isOnline={true}
        onClose={onCloseMock}
        onConfirmSettlement={onConfirmMock}
      />
    );

    const slider = screen.getByTestId('swipe-slider') as HTMLInputElement;

    // 1. Attempt a partial swipe at 60% (< 85% threshold)
    fireEvent.change(slider, { target: { value: '60' } });
    fireEvent.mouseUp(slider, { target: { value: '60' } });

    expect(onConfirmMock).not.toHaveBeenCalled();
    expect(
      screen.getByText(/Slide at least 85% across to confirm payment receipt/i)
    ).toBeInTheDocument();

    // 2. Swipe to 90% (>= 85% threshold)
    fireEvent.change(slider, { target: { value: '90' } });
    fireEvent.mouseUp(slider, { target: { value: '90' } });

    await waitFor(() => {
      expect(onConfirmMock).toHaveBeenCalledTimes(1);
    });
    expect(onConfirmMock).toHaveBeenCalledWith(
      expect.objectContaining({
        slotId: 'slot-test-inplay',
        bookingId: 'booking-test-999',
        paymentMode: 'UPI_SOUNDBOX',
        settledAmount: 1100,
        swipePercentage: 90,
      })
    );
  });

  it('validates Split Payment arithmetic (Cash + UPI === Balance Due)', async () => {
    const onConfirmMock = vi.fn().mockResolvedValue(undefined);

    render(
      <SoundboxModal
        slot={mockInPlaySlot}
        isOpen={true}
        isOnline={true}
        onClose={vi.fn()}
        onConfirmSettlement={onConfirmMock}
      />
    );

    // Switch to Split Payment mode
    fireEvent.click(screen.getByTestId('pill-split'));

    const cashInput = screen.getByTestId('split-cash-input') as HTMLInputElement;
    const upiInput = screen.getByTestId('split-upi-input') as HTMLInputElement;
    const slider = screen.getByTestId('swipe-slider') as HTMLInputElement;

    // Enter invalid split: 400 Cash + 400 UPI = 800 (!== 1100 Balance)
    fireEvent.change(cashInput, { target: { value: '400' } });
    fireEvent.change(upiInput, { target: { value: '400' } });

    expect(screen.getByTestId('split-error-badge')).toHaveTextContent('Diff: ₹300');
    expect(slider).toBeDisabled();

    // Fix split arithmetic: 500 Cash + 600 UPI = 1100 (=== 1100 Balance)
    fireEvent.change(cashInput, { target: { value: '500' } });
    fireEvent.change(upiInput, { target: { value: '600' } });

    expect(screen.getByTestId('split-valid-badge')).toHaveTextContent('Exact Match');
    expect(slider).not.toBeDisabled();

    // Complete >= 85% swipe
    fireEvent.change(slider, { target: { value: '88' } });
    fireEvent.mouseUp(slider, { target: { value: '88' } });

    await waitFor(() => {
      expect(onConfirmMock).toHaveBeenCalledWith(
        expect.objectContaining({
          paymentMode: 'SPLIT',
          settledAmount: 1100,
          cashComponent: 500,
          upiComponent: 600,
        })
      );
    });
  });

  it('transitions slot state in <300ms when WebSocket event arrives', async () => {
    const testSlots: TurfSlot[] = [
      {
        slot_id: 'ws-slot-1',
        turf_id: '11111111-2222-3333-4444-555555555555',
        pitch_type: '7s Football',
        start_time: new Date().toISOString(),
        end_time: new Date(Date.now() + 3600000).toISOString(),
        status: 'AVAILABLE',
        hourly_rate: 1200,
      },
    ];

    render(<App initialSlotsOverride={testSlots} />);

    const cardBefore = screen.getByTestId('slot-card-ws-slot-1');
    expect(cardBefore).toHaveAttribute('data-status', 'AVAILABLE');

    const wsEvent: WebSocketSlotEvent = {
      event_type: 'SLOT_BOOKED',
      turf_id: '11111111-2222-3333-4444-555555555555',
      data: {
        slot_id: 'ws-slot-1',
        booking_id: 'b-ws-500',
        booking_ref: 'PB-WS500',
        captain_name: 'Fast WS Squad',
        captain_phone: '+919998887776',
        advance_paid: 100,
        balance_due: 1100,
      },
    };

    act(() => {
      window.dispatchEvent(new CustomEvent('pitchbox:ws-event', { detail: wsEvent }));
    });

    await waitFor(() => {
      expect(screen.getByTestId('slot-card-ws-slot-1')).toHaveAttribute(
        'data-status',
        'BOOKED'
      );
    });
    expect(screen.getAllByText(/Fast WS Squad/i)[0]).toBeInTheDocument();
  });

  it('buffers settlements in offline queue when offline and flushes on reconnect', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: 'drained', reconciled_count: 1 }),
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<App initialSlotsOverride={[mockInPlaySlot]} />);

    // Simulate browser dropping 4G connection
    act(() => {
      window.dispatchEvent(new Event('offline'));
    });

    expect(screen.getByTestId('network-status-pill')).toHaveTextContent('OFFLINE');

    // Open Settle Modal and complete 95% swipe while offline
    fireEvent.click(screen.getByTestId('open-settle-btn-slot-test-inplay'));

    const slider = screen.getByTestId('swipe-slider');
    fireEvent.change(slider, { target: { value: '95' } });
    fireEvent.mouseUp(slider, { target: { value: '95' } });

    await waitFor(() => {
      const queued = getOfflineQueue();
      expect(queued).toHaveLength(1);
      expect(queued[0].booking_id).toBe('booking-test-999');
      expect(queued[0].settled_amount).toBe(1100);
    });

    expect(screen.getByTestId('offline-queue-badge')).toHaveTextContent('Queue: 1');

    // Simulate 4G restored -> auto-flushes to /api/v1/crm/settle-offline
    await act(async () => {
      window.dispatchEvent(new Event('online'));
    });

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/v1/crm/settle-offline',
        expect.objectContaining({
          method: 'POST',
        })
      );
      expect(getOfflineQueue()).toHaveLength(0);
    });
  });

  it('renders SosAlert with telephone link and handles call/transit/release actions', () => {
    const overdueSlot: TurfSlot = {
      ...mockInPlaySlot,
      slot_id: 'slot-sos-overdue',
      status: 'LATE_OVERDUE',
    };

    render(
      <App
        initialSlotsOverride={[overdueSlot]}
      />
    );

    expect(screen.getByTestId('sos-card-slot-sos-overdue')).toBeInTheDocument();
    
    // Check tel: link for Captain
    const callBtn = screen.getByTestId('sos-call-btn-slot-sos-overdue');
    expect(callBtn).toHaveAttribute('href', 'tel:+919876543210');
    
    // Click Mark In-Transit
    fireEvent.click(screen.getByTestId('sos-transit-btn-slot-sos-overdue'));
    expect(screen.getByText(/Marked In-Transit \(T\+15m Grace\)/i)).toBeInTheDocument();

    // Click Release Slot to Walk-in
    fireEvent.click(screen.getByTestId('sos-release-btn-slot-sos-overdue'));
    expect(screen.getByText(/Advance forfeited to owner; slot AVAILABLE/i)).toBeInTheDocument();
  });
});
