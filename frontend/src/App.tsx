import React, { useState, useEffect, useCallback } from 'react';
import { CheckCircle } from 'lucide-react';
import { TurfSlot, PitchType, PaymentMode } from './types/slot';
import {
  BookingRecord,
  CalendarSlotCell,
  FinancialSnapshot,
  GroundTab,
  NavigationTab,
  NewBookingFormPayload,
  PaymentStatus,
  BookingRecordStatus,
  AuthUser,
} from './types/turfbox';
import { LoginView } from './views/LoginView';
import { PitchBoxHQView } from './views/PitchBoxHQView';
import { getTodayDateString, toIsoDateTimeRange } from './utils/dateUtils';
import { useSlotWebSocket } from './hooks/useSlotWebSocket';
import {
  getOfflineQueue,
  enqueueOfflineSettlement,
  flushOfflineSettlements,
  generateSwipeToken,
} from './utils/offlineQueue';
import { SoundboxModal } from './components/SoundboxModal';
import { TurfBoxSidebar } from './components/TurfBoxSidebar';
import { TurfBoxTopBar } from './components/TurfBoxTopBar';
import { TurfBoxBottomNav } from './components/TurfBoxBottomNav';
import { NewBookingPanel } from './components/NewBookingPanel';
import { TurfBoxCalendarView } from './views/TurfBoxCalendarView';
import { TurfBoxBookingListView } from './views/TurfBoxBookingListView';
import { TurfBoxDashboardView } from './views/TurfBoxDashboardView';
import { CaretakerDeskView } from './views/CaretakerDeskView';
import { ManagerConsoleView } from './views/ManagerConsoleView';
import { OwnerDashboardView } from './views/OwnerDashboardView';
import { PublicBookingPortalView } from './views/PublicBookingPortalView';
import { TurfBoxPaymentsView } from './views/TurfBoxPaymentsView';
import { TurfBoxOfflinePaymentView } from './views/TurfBoxOfflinePaymentView';
import { TurfBoxMasterRegisterView } from './views/TurfBoxMasterRegisterView';
import { TurfBoxCashHandoverView } from './views/TurfBoxCashHandoverView';
import { TurfBoxExpensesView } from './views/TurfBoxExpensesView';
import { TurfBoxPartnerProfitView } from './views/TurfBoxPartnerProfitView';
import { TurfBoxReportsView } from './views/TurfBoxReportsView';
import { TurfBoxBulkSlotView } from './views/TurfBoxBulkSlotView';
import { TurfBoxCouponsView } from './views/TurfBoxCouponsView';
import { TurfBoxGrowthInsightsView } from './views/TurfBoxGrowthInsightsView';
import { TurfBoxWhatsAppHubView } from './views/TurfBoxWhatsAppHubView';
import { TurfBoxGroundSettingsView } from './views/TurfBoxGroundSettingsView';
import { TurfBoxUsersView } from './views/TurfBoxUsersView';
import { TurfBoxPartnerSettingsView } from './views/TurfBoxPartnerSettingsView';
import { TurfBoxSystemSettingsView } from './views/TurfBoxSystemSettingsView';

// Global Fetch Interceptor for JWT Authorization & Auto-Logout on 401
if (typeof window !== 'undefined' && !(window as any).__PITCHBOX_FETCH_SETUP__) {
  (window as any).__PITCHBOX_FETCH_SETUP__ = true;
  const originalFetch = window.fetch;
  window.fetch = async (input, init = {}) => {
    const token = localStorage.getItem('pitchbox_token');
    const isAuthLogin = typeof input === 'string' && input.includes('/api/v1/auth/login');
    if (token && !isAuthLogin) {
      init = init || {};
      const headers = new Headers(init.headers || {});
      if (!headers.has('Authorization')) {
        headers.set('Authorization', `Bearer ${token}`);
      }
      init.headers = headers;
    }
    const response = await originalFetch(input, init);
    if (response.status === 401 && !isAuthLogin) {
      localStorage.removeItem('pitchbox_token');
      localStorage.removeItem('pitchbox_user');
      window.dispatchEvent(new Event('pitchbox-unauthorized'));
    }
    if (response.status === 403) {
      window.dispatchEvent(
        new CustomEvent('pitchbox-forbidden', {
          detail: { url: typeof input === 'string' ? input : (input as any)?.url || '' },
        })
      );
    }
    return response;
  };
}

const DEFAULT_TURF_ID = '11111111-2222-3333-4444-555555555555';

const INITIAL_DEMO_SLOTS: TurfSlot[] = [
  {
    slot_id: 'slot-7s-1800',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '7s Football',
    start_time: new Date(Date.now() - 10 * 60000).toISOString(),
    end_time: new Date(Date.now() + 50 * 60000).toISOString(),
    status: 'LATE_OVERDUE',
    hourly_rate: 1200,
    booking: {
      booking_id: 'b-overdue-101',
      booking_ref: 'PB-801',
      captain_name: 'Azd Squad',
      captain_phone: '+919876543210',
      total_fee: 1200,
      advance_paid: 100,
      balance_due: 1100,
      call_attempts: 1,
    },
  },
  {
    slot_id: 'slot-7s-1900',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '7s Football',
    start_time: new Date(Date.now() - 25 * 60000).toISOString(),
    end_time: new Date(Date.now() + 35 * 60000).toISOString(),
    status: 'IN_PLAY',
    hourly_rate: 1200,
    booking: {
      booking_id: 'b-inplay-102',
      booking_ref: 'PB-802',
      captain_name: 'Ramesh XI',
      captain_phone: '+919811122233',
      total_fee: 1200,
      advance_paid: 100,
      balance_due: 1100,
      checked_in_at: new Date(Date.now() - 25 * 60000).toISOString(),
      call_attempts: 0,
    },
  },
  {
    slot_id: 'slot-7s-2000',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '7s Football',
    start_time: new Date(Date.now() + 35 * 60000).toISOString(),
    end_time: new Date(Date.now() + 95 * 60000).toISOString(),
    status: 'BOOKED',
    hourly_rate: 1200,
    booking: {
      booking_id: 'b-booked-103',
      booking_ref: 'PB-803',
      captain_name: 'Vikram Strikers',
      captain_phone: '+919900011122',
      total_fee: 1200,
      advance_paid: 100,
      balance_due: 1100,
      call_attempts: 0,
    },
  },
  {
    slot_id: 'slot-7s-2100',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '7s Football',
    start_time: new Date(Date.now() + 95 * 60000).toISOString(),
    end_time: new Date(Date.now() + 155 * 60000).toISOString(),
    status: 'AVAILABLE',
    hourly_rate: 1200,
  },
  {
    slot_id: 'slot-7s-2200',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '7s Football',
    start_time: new Date(Date.now() + 155 * 60000).toISOString(),
    end_time: new Date(Date.now() + 215 * 60000).toISOString(),
    status: 'HELD',
    hourly_rate: 1200,
    hold_expires_at: new Date(Date.now() + 4 * 60000).toISOString(),
  },
  {
    slot_id: 'slot-5s-2000',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '5s Football',
    start_time: new Date(Date.now() + 35 * 60000).toISOString(),
    end_time: new Date(Date.now() + 95 * 60000).toISOString(),
    status: 'AVAILABLE',
    hourly_rate: 800,
  },
  {
    slot_id: 'slot-11s-2000',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: '11s Football',
    start_time: new Date(Date.now() + 35 * 60000).toISOString(),
    end_time: new Date(Date.now() + 95 * 60000).toISOString(),
    status: 'AVAILABLE',
    hourly_rate: 2200,
  },
  {
    slot_id: 'slot-box-2000',
    turf_id: DEFAULT_TURF_ID,
    pitch_type: 'Box Cricket',
    start_time: new Date(Date.now() + 35 * 60000).toISOString(),
    end_time: new Date(Date.now() + 95 * 60000).toISOString(),
    status: 'AVAILABLE',
    hourly_rate: 1000,
  },
];

const INITIAL_BOOKING_RECORDS: BookingRecord[] = [
  {
    booking_id: 'b-inplay-102',
    booking_ref: 'PB-802',
    customer_name: 'Ramesh XI',
    customer_phone: '9811122233',
    date: getTodayDateString(),
    slot_label: '07:00 PM - 08:00 PM',
    start_time: '07:00 PM',
    end_time: '08:00 PM',
    duration_hours: 1,
    ground_id: 'MCGA',
    pitch_type: '7s Football',
    total_amount: 1200,
    advance_paid: 100,
    due_balance: 1100,
    payment_status: 'Unpaid',
    status: 'Confirmed',
    source: 'WALK_IN',
  },
  {
    booking_id: 'b-booked-103',
    booking_ref: 'PB-803',
    customer_name: 'Vikram Strikers',
    customer_phone: '9900011122',
    date: getTodayDateString(),
    slot_label: '08:00 PM - 09:00 PM',
    start_time: '08:00 PM',
    end_time: '09:00 PM',
    duration_hours: 1,
    ground_id: 'MCGB',
    pitch_type: '5s Football',
    total_amount: 800,
    advance_paid: 100,
    due_balance: 700,
    payment_status: 'Unpaid',
    status: 'Confirmed',
    source: 'WALK_IN',
  },
  {
    booking_id: 'b-paid-104',
    booking_ref: 'PB-804',
    customer_name: 'Royal Challengers Box',
    customer_phone: '9845012345',
    date: getTodayDateString(),
    slot_label: '09:00 PM - 10:00 PM',
    start_time: '09:00 PM',
    end_time: '10:00 PM',
    duration_hours: 1,
    ground_id: 'MCGC',
    pitch_type: 'Box Cricket',
    total_amount: 1000,
    advance_paid: 1000,
    due_balance: 0,
    payment_status: 'Fully Paid',
    status: 'Confirmed',
    source: 'WALK_IN',
  },
];

const INITIAL_FINANCIAL_SNAPSHOT: FinancialSnapshot = {
  revenue_approved: 48600,
  cash_collected: 19400,
  online_collected_net: 29200,
  online_gross_collection: 31000,
  online_expenses: 1800,
  physical_cash_with_staff: 6400,
  pending_approval: 3,
  total_expenses: 4200,
  net_revenue: 44400,
  current_holding_cash: 15200,
  revenue_by_ground: [
    { ground_id: 'MCGA', ground_label: '7s Football', revenue: 24000, bookings_count: 20 },
    { ground_id: 'MCGB', ground_label: '5s Football', revenue: 13600, bookings_count: 17 },
    { ground_id: 'MCGC', ground_label: 'Box Cricket', revenue: 11000, bookings_count: 11 },
  ],
  cash_vs_online: {
    cash_amount: 19400,
    online_amount: 29200,
    cash_pct: 40,
    online_pct: 60,
  },
  staff_holdings: [
    {
      staff_name: 'Raju (Night Caretaker)',
      role: 'CARETAKER',
      cash_in_hand: 4200,
      pending_handover: 1200,
    },
    {
      staff_name: 'Imran (Desk Manager)',
      role: 'MANAGER',
      cash_in_hand: 2200,
      pending_handover: 0,
    },
  ],
};

function extractBookingTurfIdFromLocation(): string | null {
  if (typeof window === 'undefined') return null;
  const hashPath = window.location.hash.replace(/^#/, '');
  const hashMatch = hashPath.match(/^\/book\/([^/?#]+)/);
  if (hashMatch) return hashMatch[1];

  const pathMatch = window.location.pathname.match(/^\/book\/([^/?#]+)/);
  if (pathMatch) return pathMatch[1];

  return null;
}

function isHqPathname(): boolean {
  if (typeof window === 'undefined') return false;
  return window.location.pathname === '/hq';
}

interface VenueCrmWorkspaceProps {
  currentUser: AuthUser;
  onSignOut: () => void;
  initialSlotsOverride?: TurfSlot[];
  initialTab?: NavigationTab;
}

const VenueCrmWorkspace: React.FC<VenueCrmWorkspaceProps> = ({
  currentUser,
  onSignOut,
  initialSlotsOverride,
  initialTab,
}) => {
  const [activeTab, setActiveTab] = useState<NavigationTab>(() => {
    if (initialTab) return initialTab;
    return initialSlotsOverride ? 'pos' : 'calendar';
  });
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState<boolean>(false);
  const [isMobileNewBookingOpen, setIsMobileNewBookingOpen] = useState<boolean>(false);

  const [selectedGround, setSelectedGround] = useState<GroundTab>('MCGA');
  const [selectedDate, setSelectedDate] = useState<string>(() => getTodayDateString());
  const [prefilledSlot, setPrefilledSlot] = useState<CalendarSlotCell | null>(null);

  const [bookingRecords, setBookingRecords] = useState<BookingRecord[]>(
    INITIAL_BOOKING_RECORDS
  );
  const [financialSnapshot, setFinancialSnapshot] = useState<FinancialSnapshot>(
    INITIAL_FINANCIAL_SNAPSHOT
  );

  const [selectedPitch, setSelectedPitch] = useState<PitchType>('7s Football');
  const [isOnline, setIsOnline] = useState<boolean>(
    typeof navigator !== 'undefined' ? navigator.onLine : true
  );
  const [activeModalSlot, setActiveModalSlot] = useState<TurfSlot | null>(null);
  const [pendingOfflineCount, setPendingOfflineCount] = useState<number>(
    getOfflineQueue().length
  );
  const [statusBanner, setStatusBanner] = useState<string | null>(null);

  const activeTurfId = currentUser.turf_id || DEFAULT_TURF_ID;

  useEffect(() => {
    const handleForbidden = () => {
      setStatusBanner('Access Denied (403): You do not have permission for this action.');
    };
    window.addEventListener('pitchbox-forbidden', handleForbidden);
    return () => {
      window.removeEventListener('pitchbox-forbidden', handleForbidden);
    };
  }, []);

  const fetchLiveBookings = useCallback(async () => {
    try {
      const token =
        typeof localStorage !== 'undefined' ? localStorage.getItem('pitchbox_token') : null;
      const headers: Record<string, string> = {};
      if (token) headers['Authorization'] = `Bearer ${token}`;
      const res = await fetch(`/api/v1/crm/bookings?turf_id=${activeTurfId}`, { headers });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) {
          if (data.length === 0) {
            setBookingRecords([]);
          } else {
            const mapped: BookingRecord[] = data.map((b: any) => ({
              booking_id: b.booking_id,
              booking_ref: (b.booking_ref || '').replace('#', ''),
              customer_name: b.customer_name || 'Customer',
              customer_phone: b.customer_phone || '',
              date: b.date,
              slot_label: b.slot_label,
              start_time: b.start_time,
              end_time: b.end_time,
              duration_hours: b.duration_hours || 1,
              ground_id: b.ground_id as GroundTab,
              pitch_type: b.pitch_type as PitchType,
              total_amount: b.total_amount,
              advance_paid: b.advance_paid,
              due_balance: b.due_balance,
              payment_status: b.payment_status as PaymentStatus,
              status: b.status as BookingRecordStatus,
              notes: b.notes,
              source: b.source || 'WALK_IN',
              match_pass_url: b.match_pass_url,
            }));
            // Deduplicate by booking_ref, prioritizing Confirmed/Completed over Held
            const statusPriority: Record<string, number> = {
              Completed: 5,
              'In Play': 4,
              Confirmed: 3,
              Held: 2,
              Cancelled: 1,
            };
            const dedupedMap = new Map<string, BookingRecord>();
            for (const item of mapped) {
              const key = item.booking_ref
                ? item.booking_ref.trim().toUpperCase()
                : `${item.ground_id}_${item.date}_${item.start_time}`;
              if (!dedupedMap.has(key)) {
                dedupedMap.set(key, item);
              } else {
                const existing = dedupedMap.get(key)!;
                const existingWeight = statusPriority[existing.status] || 2;
                const currentWeight = statusPriority[item.status] || 2;
                if (currentWeight > existingWeight) {
                  dedupedMap.set(key, item);
                } else if (
                  currentWeight === existingWeight &&
                  item.advance_paid >= existing.advance_paid
                ) {
                  dedupedMap.set(key, item);
                }
              }
            }
            setBookingRecords(Array.from(dedupedMap.values()));
          }
        }
      }
    } catch {
      // Keep offline/in-memory records if fetch fails
    }
  }, [activeTurfId]);

  const fetchFinancialSnapshot = useCallback(async () => {
    try {
      const res = await fetch(`/api/v1/admin/dashboard-snapshot?turf_id=${activeTurfId}`);
      if (res.ok) {
        const data = await res.json();
        setFinancialSnapshot((prev) => ({
          revenue_approved: data.revenue_approved ?? prev.revenue_approved,
          cash_collected: data.cash_collected ?? prev.cash_collected,
          online_collected_net: data.online_collected_net ?? prev.online_collected_net,
          online_gross_collection:
            (data.online_collected_net || 0) + (data.total_expenses || 0) * 0.3,
          online_expenses: (data.total_expenses || 0) * 0.3,
          physical_cash_with_staff:
            data.physical_cash_with_staff ?? prev.physical_cash_with_staff,
          pending_approval: data.pending_approval ?? prev.pending_approval,
          total_expenses: data.total_expenses ?? prev.total_expenses,
          net_revenue: data.net_revenue ?? prev.net_revenue,
          current_holding_cash: data.current_holding_cash ?? prev.current_holding_cash,
          revenue_by_ground: data.revenue_by_ground
            ? Object.entries(data.revenue_by_ground).map(([gid, rev]) => ({
                ground_id: gid as GroundTab,
                ground_label:
                  gid === 'MCGA' ? '7s Football' : gid === 'MCGB' ? '5s Football' : 'Box Cricket',
                revenue: Number(rev),
                bookings_count: Math.round(Number(rev) / 1000) || 1,
              }))
            : prev.revenue_by_ground,
          cash_vs_online: {
            cash_amount: data.cash_vs_online?.cash ?? (data.cash_collected || 0),
            online_amount: data.cash_vs_online?.online ?? (data.online_collected_net || 0),
            cash_pct:
              Math.round(((data.cash_collected || 0) / (data.revenue_approved || 1)) * 100) || 40,
            online_pct:
              Math.round(
                ((data.online_collected_net || 0) / (data.revenue_approved || 1)) * 100
              ) || 60,
          },
          staff_holdings: prev.staff_holdings,
        }));
      }
    } catch {
      // Keep offline/in-memory fallback
    }
  }, [activeTurfId]);

  const {
    slots,
    setSlots,
    isConnected,
    updateSlotOptimistically,
    applyEventToSlots,
  } = useSlotWebSocket({
    turfId: activeTurfId,
    initialSlots: initialSlotsOverride ?? INITIAL_DEMO_SLOTS,
    onEventReceived: () => {
      fetchLiveBookings();
      fetchLiveSlots();
      if (['OWNER', 'ADMIN', 'MANAGER'].includes(currentUser.role?.toUpperCase() || '')) {
        fetchFinancialSnapshot();
      }
    },
  });

  const fetchLiveSlots = useCallback(async () => {
    try {
      const token =
        typeof localStorage !== 'undefined' ? localStorage.getItem('pitchbox_token') : null;
      const headers: Record<string, string> = {};
      if (token) headers['Authorization'] = `Bearer ${token}`;
      const res = await fetch(
        `/api/v1/crm/slots/${activeTurfId}?date=${selectedDate}&target_date=${selectedDate}`,
        { headers }
      );
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data) && data.length > 0) {
          const mappedSlots: TurfSlot[] = data.map((s: any) => ({
            slot_id: s.slot_id,
            turf_id: s.turf_id || activeTurfId,
            pitch_type: (s.pitch_type || '7s Football') as PitchType,
            court_name: s.court_name || s.ground_name || (s.pitch_type || '7s Football'),
            ground_name: s.ground_name || s.court_name || (s.pitch_type || '7s Football'),
            ground_id: s.ground_id || 'MCGA',
            start_time: s.start_time,
            end_time: s.end_time,
            status: s.status as any,
            hourly_rate: s.hourly_rate ?? s.price ?? 1000,
            booking:
              s.booking_ref || s.customer_name
                ? {
                    booking_id: s.booking_id || s.slot_id,
                    booking_ref: (s.booking_ref || '').replace('#', ''),
                    captain_name: s.customer_name || s.captain_name || 'Squad',
                    captain_phone: s.customer_phone || s.captain_phone || '',
                    total_fee: s.total_fee ?? s.hourly_rate ?? 1000,
                    advance_paid: s.advance_paid ?? 100,
                    balance_due: s.balance_due ?? 0,
                    call_attempts: s.call_attempts ?? 0,
                  }
                : undefined,
          }));
          setSlots(mappedSlots);
        }
      }
    } catch {
      // Keep offline/in-memory fallback
    }
  }, [activeTurfId, selectedDate, setSlots]);

  useEffect(() => {
    const canViewFinance = ['OWNER', 'ADMIN', 'MANAGER'].includes(
      currentUser.role?.toUpperCase() || ''
    );
    fetchLiveBookings();
    if (canViewFinance) {
      fetchFinancialSnapshot();
    }
    fetchLiveSlots();
    const interval = setInterval(() => {
      fetchLiveBookings();
      if (canViewFinance) {
        fetchFinancialSnapshot();
      }
      fetchLiveSlots();
    }, 5000);
    return () => clearInterval(interval);
  }, [currentUser, fetchLiveBookings, fetchFinancialSnapshot, fetchLiveSlots]);

  const syncOfflineQueue = useCallback(async () => {
    const queued = getOfflineQueue();
    setPendingOfflineCount(queued.length);
    if (queued.length === 0) return;

    try {
      const res = await flushOfflineSettlements(activeTurfId);
      if (res.drained) {
        setPendingOfflineCount(0);
        setStatusBanner(`Synced ${res.reconciledCount} offline settlement(s) to ledger.`);
      }
    } catch {
      // Keep buffered in localStorage until next online event
    }
  }, [activeTurfId]);

  useEffect(() => {
    const handleOnline = () => {
      setIsOnline(true);
      syncOfflineQueue();
    };
    const handleOffline = () => {
      setIsOnline(false);
    };

    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, [syncOfflineQueue]);

  useEffect(() => {
    const handleSimulatedWs = (evt: Event) => {
      const custom = evt as CustomEvent;
      if (custom.detail) {
        applyEventToSlots(custom.detail);
        fetchLiveBookings();
      }
    };
    window.addEventListener('pitchbox:ws-event', handleSimulatedWs);
    return () => window.removeEventListener('pitchbox:ws-event', handleSimulatedWs);
  }, [applyEventToSlots, fetchLiveBookings]);

  const handleWalkInPing = useCallback(
    async (slot: TurfSlot, mode: 'UPI_SOUNDBOX' | 'CASH') => {
      if (!isOnline) {
        setStatusBanner('Cannot lock walk-in slots while offline.');
        return;
      }

      try {
        const res = await fetch('/api/v1/crm/live-ping', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            slot_id: slot.slot_id,
            turf_id: slot.turf_id,
            mode,
          }),
        });

        if (res.ok) {
          const data = await res.json();
          if (data.can_proceed === false) {
            setStatusBanner(data.message || 'Slot already locked online.');
            return;
          }
        }
      } catch {
        // Fallback to optimistic 5-min hold in local/demo environment
      }

      const expiresIso = new Date(Date.now() + 5 * 60000).toISOString();
      updateSlotOptimistically(slot.slot_id, (prev) => ({
        ...prev,
        status: 'HELD',
        hold_expires_at: expiresIso,
      }));
      setStatusBanner(`Slot locked for 5 mins (${mode} walk-in collection).`);
    },
    [isOnline, updateSlotOptimistically]
  );

  const handleCheckIn = useCallback(
    async (slot: TurfSlot) => {
      if (!slot.booking) return;
      try {
        await fetch('/api/v1/crm/checkin', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ booking_id: slot.booking.booking_id }),
        });
      } catch {
        // Continue with optimistic UI transition
      }

      updateSlotOptimistically(slot.slot_id, (prev) => ({
        ...prev,
        status: 'IN_PLAY',
        booking: prev.booking
          ? { ...prev.booking, checked_in_at: new Date().toISOString() }
          : undefined,
      }));
      setStatusBanner(`Match #${slot.booking.booking_ref} checked in • Slot is IN PLAY.`);
    },
    [updateSlotOptimistically]
  );

  // Unified Global POS Keyboard Shortcuts (N, C, S, Esc)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT')
      ) {
        return;
      }

      const key = e.key.toLowerCase();
      if (key === 'n') {
        const available = slots.find((s) => s.status === 'AVAILABLE');
        if (available) {
          handleWalkInPing(available, 'UPI_SOUNDBOX');
        }
      } else if (key === 'c') {
        const checkInCandidate = slots.find(
          (s) => (s.status === 'BOOKED' || s.status === 'LATE_OVERDUE') && s.booking
        );
        if (checkInCandidate) {
          handleCheckIn(checkInCandidate);
        }
      } else if (key === 's') {
        const settleCandidate =
          slots.find((s) => s.status === 'IN_PLAY' && s.booking) ||
          slots.find((s) => s.booking && s.booking.balance_due > 0);
        if (settleCandidate) {
          setActiveModalSlot(settleCandidate);
        }
      } else if (e.key === 'Escape') {
        setActiveModalSlot(null);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [slots, handleWalkInPing, handleCheckIn]);

  const handleCreateNewBooking = async (payload: NewBookingFormPayload) => {
    const { startIso, endIso } = toIsoDateTimeRange(
      payload.date,
      payload.start_time,
      payload.end_time
    );

    const body = {
      turf_id: activeTurfId,
      ground_id: payload.ground_id,
      customer_name: payload.customer_name,
      customer_phone: payload.customer_phone,
      start_time: startIso,
      end_time: endIso,
      price_per_hour: payload.hourly_rate,
      discount: payload.discount,
      advance_paid: payload.advance_paid,
      notes: payload.notes,
      payment_mode: 'UPI_SOUNDBOX',
    };

    const res = await fetch('/api/v1/crm/bookings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });

    if (!res.ok) {
      let errDetail = 'Failed to create booking';
      try {
        const errJson = await res.json();
        errDetail = errJson.detail || errJson.message || errDetail;
      } catch {
        // fallback
      }
      throw new Error(errDetail);
    }

    const created = await res.json();

    const newRecord: BookingRecord = {
      booking_id: created.booking_id || `b-${Date.now()}`,
      booking_ref: (created.booking_ref || `PB-${Math.floor(100 + Math.random() * 900)}`).replace(
        '#',
        ''
      ),
      customer_name: created.customer_name || payload.customer_name,
      customer_phone: created.customer_phone || payload.customer_phone,
      date: created.date || payload.date,
      slot_label: created.slot_label || `${payload.start_time} - ${payload.end_time}`,
      start_time: payload.start_time,
      end_time: payload.end_time,
      duration_hours: created.duration_hours || 1,
      ground_id: (created.ground_id || payload.ground_id) as GroundTab,
      pitch_type:
        payload.ground_id === 'MCGA'
          ? '7s Football'
          : payload.ground_id === 'MCGB'
          ? '5s Football'
          : 'Box Cricket',
      total_amount: created.total_amount ?? payload.total_amount,
      advance_paid: created.advance_paid ?? payload.advance_paid,
      due_balance: created.due_balance ?? payload.due_balance,
      payment_status:
        created.payment_status || (payload.due_balance === 0 ? 'Fully Paid' : 'Unpaid'),
      status: created.status || 'Confirmed',
      notes: payload.notes,
      source: 'WALK_IN',
    };

    setBookingRecords((prev) => [newRecord, ...prev]);
    setStatusBanner(
      `Booking #${newRecord.booking_ref} created for ${newRecord.customer_name} (${newRecord.ground_id}).`
    );
    setIsMobileNewBookingOpen(false);
    fetchLiveBookings();
    fetchLiveSlots();
  };

  const handlePayFromBookingList = (record: BookingRecord) => {
    const mappedSlot: TurfSlot = {
      slot_id: `slot-${record.booking_id}`,
      turf_id: activeTurfId,
      pitch_type: record.pitch_type,
      start_time: new Date().toISOString(),
      end_time: new Date(Date.now() + 3600000).toISOString(),
      status: 'IN_PLAY',
      hourly_rate: record.total_amount,
      booking: {
        booking_id: record.booking_id,
        booking_ref: record.booking_ref,
        captain_name: record.customer_name,
        captain_phone: record.customer_phone,
        total_fee: record.total_amount,
        advance_paid: record.advance_paid,
        balance_due: record.due_balance,
        call_attempts: 0,
      },
    };
    setActiveModalSlot(mappedSlot);
  };

  const handleCancelBookingRecord = (bookingId: string) => {
    setBookingRecords((prev) =>
      prev.map((b) => (b.booking_id === bookingId ? { ...b, status: 'Cancelled' } : b))
    );
    setStatusBanner('Booking marked as Cancelled and Golden Match Pass Voucher issued.');
    fetchLiveBookings();
    fetchLiveSlots();
  };

  const handleDeleteBookingRecord = (bookingId: string) => {
    setBookingRecords((prev) => prev.filter((b) => b.booking_id !== bookingId));
    setStatusBanner('Booking permanently deleted and slot restored to Available.');
    fetchLiveBookings();
    fetchLiveSlots();
  };

  const handleAddExpense = async (expense: {
    category: string;
    amount: number;
    payment_mode: 'CASH' | 'ONLINE';
    notes: string;
  }) => {
    try {
      await fetch('/api/v1/admin/expenses', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          turf_id: activeTurfId,
          category: expense.category,
          amount: expense.amount,
          title: expense.category,
          description: expense.notes || expense.category,
          expense_date: new Date().toISOString(),
          payment_mode: expense.payment_mode,
        }),
      });
      fetchFinancialSnapshot();
    } catch {
      // fallback
    }
    setFinancialSnapshot((prev) => ({
      ...prev,
      total_expenses: prev.total_expenses + expense.amount,
      net_revenue: Math.max(0, prev.net_revenue - expense.amount),
      current_holding_cash:
        expense.payment_mode === 'CASH'
          ? Math.max(0, prev.current_holding_cash - expense.amount)
          : prev.current_holding_cash,
      online_expenses:
        expense.payment_mode === 'ONLINE'
          ? prev.online_expenses + expense.amount
          : prev.online_expenses,
    }));
    setStatusBanner(`Recorded ₹${expense.amount} expense (${expense.category}).`);
  };

  const handleConfirmSettlement = async (payload: {
    slotId: string;
    bookingId: string;
    paymentMode: PaymentMode;
    settledAmount: number;
    cashComponent: number;
    upiComponent: number;
    swipePercentage: number;
  }) => {
    const swipeToken = generateSwipeToken(payload.bookingId, payload.settledAmount);

    setBookingRecords((prev) =>
      prev.map((rec) =>
        rec.booking_id === payload.bookingId
          ? {
              ...rec,
              due_balance: 0,
              payment_status: 'Fully Paid',
              status: 'Completed',
            }
          : rec
      )
    );

    setFinancialSnapshot((prev) => ({
      ...prev,
      revenue_approved: prev.revenue_approved + payload.settledAmount,
      cash_collected: prev.cash_collected + payload.cashComponent,
      online_collected_net: prev.online_collected_net + payload.upiComponent,
    }));

    if (!isOnline) {
      const updatedQueue = enqueueOfflineSettlement({
        booking_id: payload.bookingId,
        payment_mode: payload.paymentMode,
        settled_amount: payload.settledAmount,
        cash_component: payload.cashComponent,
        upi_component: payload.upiComponent,
        local_timestamp: new Date().toISOString(),
        swipe_token: swipeToken,
      });
      setPendingOfflineCount(updatedQueue.length);
      updateSlotOptimistically(payload.slotId, (prev) => ({
        ...prev,
        status: 'COMPLETED',
        booking: prev.booking
          ? {
              ...prev.booking,
              balance_due: 0,
              settled_at: new Date().toISOString(),
              settlement_mode: payload.paymentMode,
              settled_amount: payload.settledAmount,
            }
          : undefined,
      }));
      setStatusBanner(
        `Offline settlement queued (₹${payload.settledAmount}). Will auto-sync when online.`
      );
      return;
    }

    try {
      const response = await fetch('/api/v1/crm/settle', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          booking_id: payload.bookingId,
          payment_mode: payload.paymentMode,
          settled_amount: payload.settledAmount,
        }),
      });
      if (!response.ok) {
        throw new Error('Network error');
      }
    } catch {
      const updatedQueue = enqueueOfflineSettlement({
        booking_id: payload.bookingId,
        payment_mode: payload.paymentMode,
        settled_amount: payload.settledAmount,
        cash_component: payload.cashComponent,
        upi_component: payload.upiComponent,
        local_timestamp: new Date().toISOString(),
        swipe_token: swipeToken,
      });
      setPendingOfflineCount(updatedQueue.length);
    }

    updateSlotOptimistically(payload.slotId, (prev) => ({
      ...prev,
      status: 'COMPLETED',
      booking: prev.booking
        ? {
            ...prev.booking,
            balance_due: 0,
            settled_at: new Date().toISOString(),
            settlement_mode: payload.paymentMode,
            settled_amount: payload.settledAmount,
          }
        : undefined,
    }));
    setStatusBanner(`Settled ₹${payload.settledAmount} via ${payload.paymentMode}.`);
  };

  const handleCallCaptain = async (slot: TurfSlot) => {
    updateSlotOptimistically(slot.slot_id, (prev) => ({
      ...prev,
      booking: prev.booking
        ? { ...prev.booking, call_attempts: (prev.booking.call_attempts || 0) + 1 }
        : undefined,
    }));
    try {
      await fetch('/api/v1/crm/call-attempt', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          slot_id: slot.slot_id,
          booking_id: slot.booking?.booking_id || null,
          phone: slot.booking?.captain_phone || null,
        }),
      });
    } catch {
      // Optimistic update retained
    }
  };

  const handleMarkInTransit = (slot: TurfSlot) => {
    updateSlotOptimistically(slot.slot_id, (prev) => ({
      ...prev,
      booking: prev.booking ? { ...prev.booking, in_transit: true } : undefined,
    }));
    setStatusBanner(`Marked #${slot.booking?.booking_ref} In-Transit (T+15m final grace).`);
  };

  const handleReleaseNoShow = async (slot: TurfSlot) => {
    updateSlotOptimistically(slot.slot_id, (prev) => ({
      ...prev,
      status: 'AVAILABLE',
      booking: undefined,
    }));
    setStatusBanner(
      `No-Show Auto-Release triggered for #${slot.booking?.booking_ref}. Advance forfeited to owner; slot AVAILABLE.`
    );
    try {
      await fetch('/api/v1/crm/no-show-release', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          slot_id: slot.slot_id,
          booking_id: slot.booking?.booking_id || null,
          turf_id: activeTurfId,
        }),
      });
    } catch {
      // Optimistic update retained
    }
  };

  const handleBulkBlockSlots = async (
    pitch: PitchType,
    reason: 'MAINTENANCE' | 'TOURNAMENT' | 'RAIN'
  ) => {
    slots
      .filter((s) => s.pitch_type === pitch && s.status === 'AVAILABLE')
      .forEach((s) => {
        updateSlotOptimistically(s.slot_id, (prev) => ({
          ...prev,
          status: 'BLOCKED',
          block_reason: reason,
        }));
      });
    try {
      await fetch('/api/v1/admin/bulk-block', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          turf_id: activeTurfId,
          reason,
          start_time: new Date().toISOString(),
          end_time: new Date(Date.now() + 4 * 3600000).toISOString(),
        }),
      });
    } catch {
      // Optimistic update retained
    }
  };

  const handleTriggerFlashFill = async (slotId: string, discountRate: number) => {
    updateSlotOptimistically(slotId, (prev) => ({
      ...prev,
      hourly_rate: discountRate,
      flash_discount_active: true,
    }));
    try {
      await fetch('/api/v1/admin/flash-fill', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          turf_id: activeTurfId,
          slot_id: slotId,
          discount_rate: discountRate,
        }),
      });
    } catch {
      // Optimistic update retained
    }
  };

  const handleUpdatePitchPricing = (pitch: PitchType, newRate: number) => {
    slots
      .filter((s) => s.pitch_type === pitch && s.status === 'AVAILABLE')
      .forEach((s) => {
        updateSlotOptimistically(s.slot_id, (prev) => ({
          ...prev,
          hourly_rate: newRate,
        }));
      });
  };

  const openQuickSettleModal = () => {
    const inPlaySlot =
      slots.find((s) => s.status === 'IN_PLAY' && s.booking) ||
      slots.find((s) => s.booking && s.booking.balance_due > 0);
    if (inPlaySlot) {
      setActiveModalSlot(inPlaySlot);
    }
  };

  return (
    <div className="min-h-screen flex bg-[#F8FAFC] text-slate-900 pb-20 lg:pb-0">
      {/* Left Desktop Collapsible Sidebar (Unified App Navigation) */}
      <TurfBoxSidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        isCollapsed={isSidebarCollapsed}
        onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
        userRole={currentUser?.role}
        onSignOut={onSignOut}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <TurfBoxTopBar
          activeTab={activeTab}
          onSelectTab={setActiveTab}
          isOnline={isOnline}
          isConnected={isConnected}
          pendingOfflineCount={pendingOfflineCount}
          onSyncOffline={syncOfflineQueue}
          onToggleMobileMenu={() => setIsSidebarCollapsed((prev) => !prev)}
          onToggleNewBookingDrawer={() => setIsMobileNewBookingOpen(true)}
          selectedDate={selectedDate}
          onSelectDate={setSelectedDate}
          currentUser={currentUser}
          onSignOut={onSignOut}
        />

        {/* Accessible Unified Navigation & POS Shortcut Hooks */}
        <div className="sr-only" aria-hidden="false">
          {activeTab !== 'pos' && (
            <div data-testid="pos-shortcut-bar">
              POS Shortcuts Active: N (Walk-in), C (Check-in), S (Settle), Esc (Close)
            </div>
          )}
          <button
            type="button"
            data-testid="role-tab-caretaker"
            onClick={() => setActiveTab('pos')}
          >
            Caretaker POS
          </button>
          <button
            type="button"
            data-testid="role-tab-manager"
            onClick={() => setActiveTab('vouchers')}
          >
            Manager Console
          </button>
          <button
            type="button"
            data-testid="role-tab-owner"
            onClick={() => setActiveTab('owner')}
          >
            Owner HQ
          </button>
        </div>

        {/* Main Workspace + Persistent Right NewBookingPanel */}
        <main className="flex-1 max-w-[1600px] w-full mx-auto px-4 py-5 flex gap-5 items-start">
          <div className="flex-1 min-w-0 space-y-4">
            {statusBanner && (
              <div
                role="status"
                data-testid="status-banner"
                className="flex items-center justify-between gap-2 p-3.5 rounded-xl bg-emerald-50 border border-emerald-300 text-emerald-900 text-xs font-bold shadow-sm"
              >
                <div className="flex items-center gap-2">
                  <CheckCircle className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span>{statusBanner}</span>
                </div>
                <button
                  type="button"
                  onClick={() => setStatusBanner(null)}
                  className="text-xs font-black underline uppercase ml-2 text-emerald-800"
                >
                  Dismiss
                </button>
              </div>
            )}

            {activeTab === 'pos' ? (
              <CaretakerDeskView
                slots={slots}
                selectedPitch={selectedPitch}
                onSelectPitch={setSelectedPitch}
                isOnline={isOnline}
                onWalkInPing={handleWalkInPing}
                onCheckIn={handleCheckIn}
                onOpenSettleModal={(slot) => setActiveModalSlot(slot)}
                onCallCaptain={handleCallCaptain}
                onMarkInTransit={handleMarkInTransit}
                onReleaseNoShow={handleReleaseNoShow}
                onCloseModals={() => setActiveModalSlot(null)}
              />
            ) : activeTab === 'vouchers' ? (
              <ManagerConsoleView
                slots={slots}
                onBulkBlockSlots={handleBulkBlockSlots}
                onTriggerFlashFill={handleTriggerFlashFill}
                onUpdatePitchPricing={handleUpdatePitchPricing}
              />
            ) : activeTab === 'bulk_rules' ? (
              <TurfBoxBulkSlotView />
            ) : activeTab === 'coupons' ? (
              <TurfBoxCouponsView />
            ) : activeTab === 'payments' ? (
              <TurfBoxPaymentsView
                onOpenOfflinePaymentModal={() => setActiveTab('offline_payment')}
                onFinancialMutation={fetchFinancialSnapshot}
              />
            ) : activeTab === 'offline_payment' ? (
              <TurfBoxOfflinePaymentView onFinancialMutation={fetchFinancialSnapshot} />
            ) : activeTab === 'daily_register' ? (
              <TurfBoxMasterRegisterView />
            ) : activeTab === 'handover' ? (
              <TurfBoxCashHandoverView onFinancialMutation={fetchFinancialSnapshot} />
            ) : activeTab === 'expenses' || activeTab === 'finance' ? (
              <TurfBoxExpensesView onFinancialMutation={fetchFinancialSnapshot} />
            ) : activeTab === 'partner_profit' ? (
              <TurfBoxPartnerProfitView />
            ) : activeTab === 'reports' ? (
              <TurfBoxReportsView />
            ) : activeTab === 'growth' ? (
              <TurfBoxGrowthInsightsView />
            ) : activeTab === 'whatsapp_hub' ? (
              <TurfBoxWhatsAppHubView />
            ) : activeTab === 'grounds' ? (
              <TurfBoxGroundSettingsView />
            ) : activeTab === 'users' ? (
              <TurfBoxUsersView />
            ) : activeTab === 'partners' ? (
              <TurfBoxPartnerSettingsView />
            ) : activeTab === 'settings' ? (
              <TurfBoxSystemSettingsView />
            ) : activeTab === 'owner' ? (
              <OwnerDashboardView
                slots={slots}
                turfId={activeTurfId}
                currentUser={currentUser}
                userRole={currentUser?.role}
                onNavigateBack={() => setActiveTab('dashboard')}
                onSignOut={onSignOut}
              />
            ) : activeTab === 'dashboard' ? (
              <TurfBoxDashboardView
                snapshot={financialSnapshot}
                onOpenNewBooking={() => {
                  setActiveTab('calendar');
                  setIsMobileNewBookingOpen(true);
                }}
                onNavigateTab={setActiveTab}
                onOpenOfflineSettle={openQuickSettleModal}
                onAddExpense={handleAddExpense}
              />
            ) : activeTab === 'bookings' ? (
              <TurfBoxBookingListView
                bookings={bookingRecords}
                onOpenNewBooking={() => setIsMobileNewBookingOpen(true)}
                onPayBooking={handlePayFromBookingList}
                onCancelBooking={handleCancelBookingRecord}
                onDeleteBooking={handleDeleteBookingRecord}
                selectedDate={selectedDate}
                onSelectDate={setSelectedDate}
              />
            ) : (
              <TurfBoxCalendarView
                selectedGround={selectedGround}
                onSelectGround={setSelectedGround}
                selectedDate={selectedDate}
                onSelectDate={setSelectedDate}
                bookings={bookingRecords}
                onSelectSlotForBooking={(slotCell) => {
                  setPrefilledSlot(slotCell);
                  setIsMobileNewBookingOpen(true);
                }}
              />
            )}
          </div>

          {/* Persistent Right-Side New Booking Panel on Calendar & Bookings Views */}
          {(activeTab === 'calendar' ||
            activeTab === 'bookings' ||
            isMobileNewBookingOpen) && (
            <NewBookingPanel
              selectedGround={selectedGround}
              selectedDate={selectedDate}
              prefilledStartTime={prefilledSlot?.start_time}
              prefilledEndTime={prefilledSlot?.end_time}
              prefilledRate={prefilledSlot?.price}
              isOpenMobile={isMobileNewBookingOpen}
              onCloseMobile={() => setIsMobileNewBookingOpen(false)}
              onSelectGround={setSelectedGround}
              onCreateBooking={handleCreateNewBooking}
            />
          )}
        </main>
      </div>

      {/* Fixed Mobile Bottom Navigation */}
      <TurfBoxBottomNav
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        onOpenNewBooking={() => setIsMobileNewBookingOpen(true)}
        onOpenSettleModal={openQuickSettleModal}
        userRole={currentUser?.role}
      />

      {/* Anti-Leakage Soundbox Settle Modal */}
      <SoundboxModal
        slot={activeModalSlot}
        isOpen={Boolean(activeModalSlot)}
        isOnline={isOnline}
        onClose={() => setActiveModalSlot(null)}
        onConfirmSettlement={handleConfirmSettlement}
      />
    </div>
  );
};

export const App: React.FC<{ initialSlotsOverride?: TurfSlot[] }> = ({
  initialSlotsOverride,
}) => {
  const [publicBookTurfId, setPublicBookTurfId] = useState<string | null>(() =>
    extractBookingTurfIdFromLocation()
  );
  const [onHqRoute, setOnHqRoute] = useState<boolean>(() => isHqPathname());
  const [initialVenueTab, setInitialVenueTab] = useState<NavigationTab | undefined>(
    undefined
  );

  const [currentUser, setCurrentUser] = useState<AuthUser | null>(() => {
    try {
      const stored = localStorage.getItem('pitchbox_user');
      if (stored) return JSON.parse(stored);
    } catch {
      // ignore
    }
    if (import.meta.env.MODE === 'test') {
      return {
        id: 'usr-owner-001',
        name: 'Arjun Nair (Owner)',
        mobile: '9999999999',
        role: 'OWNER',
        assigned_grounds: ['MCGA', 'MCGB', 'MCGC'],
      };
    }
    return null;
  });

  const [, setAuthToken] = useState<string | null>(() => {
    return typeof localStorage !== 'undefined' ? localStorage.getItem('pitchbox_token') : null;
  });

  useEffect(() => {
    const handleUnauthorized = () => {
      setCurrentUser(null);
      setAuthToken(null);
    };
    const handleRouteChange = () => {
      setPublicBookTurfId(extractBookingTurfIdFromLocation());
      setOnHqRoute(isHqPathname());
    };
    window.addEventListener('pitchbox-unauthorized', handleUnauthorized);
    window.addEventListener('hashchange', handleRouteChange);
    window.addEventListener('popstate', handleRouteChange);
    return () => {
      window.removeEventListener('pitchbox-unauthorized', handleUnauthorized);
      window.removeEventListener('hashchange', handleRouteChange);
      window.removeEventListener('popstate', handleRouteChange);
    };
  }, []);

  const handleLoginSuccess = (user: AuthUser, token: string) => {
    setCurrentUser(user);
    setAuthToken(token);
    if (typeof window !== 'undefined') {
      window.dispatchEvent(new Event('pitchbox:auth-change'));
    }
    const roleUpper = user.role?.toUpperCase() || '';
    if (roleUpper === 'SUPER_ADMIN') {
      setOnHqRoute(true);
      if (typeof window !== 'undefined' && window.location.pathname !== '/hq') {
        try {
          window.history.replaceState({}, '', '/hq');
        } catch {
          // ignore in restricted environments
        }
      }
      return;
    }
    if (roleUpper === 'CARETAKER') {
      setInitialVenueTab('pos');
    } else if (roleUpper === 'MANAGER') {
      setInitialVenueTab('calendar');
    } else {
      setInitialVenueTab('dashboard');
    }
  };

  const handleSignOut = () => {
    localStorage.removeItem('pitchbox_token');
    localStorage.removeItem('pitchbox_user');
    setCurrentUser(null);
    setAuthToken(null);
    if (typeof window !== 'undefined') {
      window.dispatchEvent(new Event('pitchbox:auth-change'));
    }
  };

  if (publicBookTurfId) {
    const waNumber =
      (import.meta.env && import.meta.env.VITE_WHATSAPP_NUMBER) || '919876543210';
    return (
      <PublicBookingPortalView
        turf_id={publicBookTurfId}
        turf_name="BoxMyPitch Neon Arena"
        turf_city="Bengaluru"
        whatsapp_number={waNumber}
        maps_url="https://maps.google.com"
      />
    );
  }

  if (!currentUser) {
    return <LoginView onLoginSuccess={handleLoginSuccess} />;
  }

  const isSuperAdmin = currentUser.role?.toUpperCase() === 'SUPER_ADMIN';

  // Auto-route SUPER_ADMIN directly to PitchBox HQ without mounting venue CRM polling or WebSockets
  if (isSuperAdmin) {
    return <PitchBoxHQView currentUser={currentUser} onSignOut={handleSignOut} />;
  }

  // Guard /hq path for non-SUPER_ADMIN accounts
  if (onHqRoute) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
        <div className="max-w-md w-full bg-white border border-slate-200 rounded-2xl shadow-sm p-6 text-center space-y-4">
          <h1 className="text-lg font-extrabold text-slate-900">
            BoxMyPitch HQ Restricted
          </h1>
          <p className="text-xs text-slate-600">
            This control plane is restricted to SUPER_ADMIN operators. Signed in
            as <span className="font-bold">{currentUser.name}</span> (
            {currentUser.role}).
          </p>
          <div className="flex items-center justify-center gap-2.5">
            <button
              type="button"
              onClick={() => {
                setOnHqRoute(false);
                try {
                  window.history.replaceState({}, '', '/');
                } catch {
                  // ignore
                }
              }}
              className="px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold cursor-pointer"
            >
              Open Venue Workspace
            </button>
            <button
              type="button"
              onClick={handleSignOut}
              className="px-4 py-2 rounded-xl border border-slate-300 bg-white text-slate-700 text-xs font-bold cursor-pointer"
            >
              Sign Out
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <VenueCrmWorkspace
      currentUser={currentUser}
      onSignOut={handleSignOut}
      initialSlotsOverride={initialSlotsOverride}
      initialTab={initialVenueTab}
    />
  );
};

export default App;
