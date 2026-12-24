import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  Building2,
  Calendar,
  Download,
  RefreshCw,
  Search,
  ShieldAlert,
  SlidersHorizontal,
  TrendingUp,
  IndianRupee,
  MessageCircle,
  Globe,
  Store,
  CheckCircle2,
  AlertTriangle,
  WifiOff,
  Clock,
  X,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  Ban,
  PlayCircle,
  Ticket,
  FileSpreadsheet,
  Lock,
  Check,
  ChevronRight,
  Layers,
} from 'lucide-react';
import { TurfSlot } from '../types/slot';
import { AuthUser } from '../types/turfbox';

// ============================================================================
// Types
// ============================================================================

type DatePreset = 'today' | '7d' | 'month' | '30d' | 'custom';
type SortKey =
  | 'whatsapp_bookings'
  | 'whatsapp_adoption_pct'
  | 'gross_revenue'
  | 'total_booked_hours'
  | 'platform_fee_total'
  | 'name';
type SortDir = 'asc' | 'desc';

interface DateRangeInfo {
  preset: string;
  start_date: string;
  end_date: string;
  start_utc: string;
  end_utc: string;
}

interface ChannelMetrics {
  bookings: number;
  hours: number;
  pct_bookings: number;
  pct_hours: number;
  gmv: number;
  online_advances: number;
  platform_fee_base: number;
  platform_fee_gst: number;
  platform_fee_total: number;
}

interface HQGlobalKPIs {
  active_venues: number;
  trial_venues: number;
  suspended_venues: number;
  paused_venues: number;
  total_venues: number;
  total_confirmed_bookings: number;
  total_booked_hours: number;
  total_gmv: number;
  total_online_advances: number;
  platform_fee_base: number;
  platform_fee_gst: number;
  platform_fee_total: number;
  total_net_partner_payout: number;
  total_net_venue_earnings: number;
  channels: Record<string, ChannelMetrics>;
  walk_in_pos_crm: ChannelMetrics;
}

interface VenueAnalyticsRow {
  turf_id: string;
  customer_id: string;
  name: string;
  city?: string | null;
  area?: string | null;
  status: string;
  is_active: boolean;
  is_demo: boolean;
  advance_per_hour: number;
  hourly_rate_standard: number;
  hourly_rate_prime: number;
  active_pitches_count: number;
  last_whatsapp_booking_at?: string | null;
  whatsapp_bookings: number;
  whatsapp_hours: number;
  whatsapp_revenue: number;
  whatsapp_adoption_pct: number;
  web_portal_bookings: number;
  web_portal_hours: number;
  web_portal_revenue: number;
  walk_in_bookings: number;
  walk_in_hours: number;
  walk_in_revenue: number;
  crm_bookings: number;
  crm_hours: number;
  crm_revenue: number;
  walk_in_crm_bookings: number;
  walk_in_crm_hours: number;
  walk_in_crm_revenue: number;
  total_bookings: number;
  total_booked_hours: number;
  gross_revenue: number;
  online_advance_collected: number;
  platform_fee_base: number;
  platform_fee_gst: number;
  platform_fee_total: number;
  net_partner_payout: number;
  net_venue_earnings: number;
  easy_split_status: string;
  whatsapp_phone_number_id?: string | null;
  waba_token_configured: boolean;
  cashfree_vendor_id?: string | null;
}

interface HQAnalyticsOverviewResponse {
  date_range: DateRangeInfo;
  include_demo: boolean;
  fee_config: {
    platform_fee_per_hour: number;
    gst_rate_pct: number;
  };
  kpis: HQGlobalKPIs;
  venues: VenueAnalyticsRow[];
}

interface PitchBreakdownItem {
  pitch_id: string;
  name: string;
  sport: string;
  pitch_type: string;
  total_bookings: number;
  booked_hours: number;
  gross_revenue: number;
  whatsapp_bookings: number;
  web_portal_bookings: number;
  walk_in_bookings: number;
  crm_bookings: number;
}

interface RecentBookingItem {
  booking_id: string;
  booking_ref: string;
  customer_name: string;
  customer_phone_masked: string;
  pitch_name: string;
  booking_channel: string;
  duration_hours: number;
  total_amount: number;
  advance_paid: number;
  balance_due: number;
  checkin_status: string;
  slot_start_time?: string | null;
  created_at: string;
}

interface VenueDrilldownResponse {
  date_range: DateRangeInfo;
  venue: VenueAnalyticsRow;
  pitches: PitchBreakdownItem[];
  channel_split: Record<string, ChannelMetrics>;
  recent_bookings: RecentBookingItem[];
  active_vouchers_count: number;
  active_vouchers_value: number;
  config: {
    turf_id: string;
    advance_per_hour: number;
    hourly_rate_standard: number;
    hourly_rate_prime: number;
    platform_fee_per_hour: number;
    gst_rate_pct: number;
  };
}

export interface OwnerDashboardViewProps {
  slots?: TurfSlot[];
  turfId?: string;
  currentUser?: AuthUser | null;
  userRole?: string;
  onNavigateBack?: () => void;
  onSignOut?: () => void;
}

// ============================================================================
// Constants & Helpers
// ============================================================================

const CACHE_KEY = 'boxmypitch_hq_analytics_cache_v1';

const DATE_PRESETS: Array<{ id: DatePreset; label: string }> = [
  { id: 'today', label: 'Today' },
  { id: '7d', label: 'Last 7 Days' },
  { id: 'month', label: 'This Month' },
  { id: '30d', label: 'Last 30 Days' },
  { id: 'custom', label: 'Custom Range' },
];

const EMPTY_CHANNEL: ChannelMetrics = {
  bookings: 0,
  hours: 0,
  pct_bookings: 0,
  pct_hours: 0,
  gmv: 0,
  online_advances: 0,
  platform_fee_base: 0,
  platform_fee_gst: 0,
  platform_fee_total: 0,
};

function readStoredUserRole(): string {
  try {
    const raw =
      typeof localStorage !== 'undefined'
        ? localStorage.getItem('pitchbox_user')
        : null;
    if (!raw) return '';
    const parsed = JSON.parse(raw);
    return typeof parsed?.role === 'string' ? parsed.role : '';
  } catch {
    return '';
  }
}

function buildAuthHeaders(json = false): Record<string, string> {
  const token =
    typeof localStorage !== 'undefined'
      ? localStorage.getItem('pitchbox_token')
      : null;
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (json) headers['Content-Type'] = 'application/json';
  return headers;
}

function fmtINR(amount: number | null | undefined, showDecimals = false): string {
  const val = Number(amount ?? 0);
  if (!Number.isFinite(val)) return '₹0';
  const sign = val < 0 ? '-' : '';
  const abs = Math.abs(val);
  return `${sign}₹${abs.toLocaleString('en-IN', {
    minimumFractionDigits: showDecimals ? 2 : 0,
    maximumFractionDigits: showDecimals ? 2 : 2,
  })}`;
}

function fmtHrs(hours: number | null | undefined): string {
  const val = Number(hours ?? 0);
  if (!Number.isFinite(val)) return '0h';
  return `${Number.isInteger(val) ? val : val.toFixed(1)}h`;
}

function fmtIstTimestamp(iso?: string | null): string {
  if (!iso) return 'No bookings yet';
  try {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return 'No bookings yet';
    return `${dt.toLocaleString('en-IN', {
      timeZone: 'Asia/Kolkata',
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    })} IST`;
  } catch {
    return 'No bookings yet';
  }
}

function getTodayIstDateString(): string {
  try {
    return new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Kolkata',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).format(new Date());
  } catch {
    return new Date().toISOString().slice(0, 10);
  }
}

function getCurrentIstYearMonth(): { year: number; month: number } {
  const d = getTodayIstDateString();
  const [y, m] = d.split('-').map(Number);
  return {
    year: Number.isFinite(y) ? y : new Date().getFullYear(),
    month: Number.isFinite(m) ? m : new Date().getMonth() + 1,
  };
}

function csvSafe(val: unknown): string {
  const str = val === null || val === undefined ? '' : String(val);
  const neutralized = /^[=+\-@\t\r]/.test(str) ? `'${str}` : str;
  if (/[",\n\r]/.test(neutralized)) {
    return `"${neutralized.replace(/"/g, '""')}"`;
  }
  return neutralized;
}

function getStatusPillStyle(statusVal: string): {
  bg: string;
  text: string;
  dot: string;
  label: string;
} {
  const upper = (statusVal || 'TRIAL').toUpperCase();
  if (upper === 'ACTIVE') {
    return {
      bg: 'bg-[#DCFCE7]',
      text: 'text-[#15803D]',
      dot: 'bg-[#22C55E]',
      label: 'Active',
    };
  }
  if (upper === 'TRIAL') {
    return {
      bg: 'bg-[#FEF3C7]',
      text: 'text-[#B45309]',
      dot: 'bg-[#F59E0B]',
      label: 'Trial',
    };
  }
  if (upper === 'PAUSED') {
    return {
      bg: 'bg-[#FEF3C7]',
      text: 'text-[#92400E]',
      dot: 'bg-[#D97706]',
      label: 'Paused',
    };
  }
  return {
    bg: 'bg-[#FEE2E2]',
    text: 'text-[#B91C1C]',
    dot: 'bg-[#EF4444]',
    label: 'Suspended',
  };
}

function getChannelBadge(channel: string): {
  label: string;
  cls: string;
} {
  const upper = (channel || '').toUpperCase();
  if (upper === 'WHATSAPP') {
    return {
      label: 'WHATSAPP',
      cls: 'bg-[#DCFCE7] text-[#004D40] border-[#15803D]/25',
    };
  }
  if (upper === 'WEB_PORTAL') {
    return {
      label: 'WEB_PORTAL',
      cls: 'bg-sky-50 text-sky-800 border-sky-200',
    };
  }
  if (upper === 'WALK_IN') {
    return {
      label: 'WALK_IN',
      cls: 'bg-amber-50 text-amber-800 border-amber-200',
    };
  }
  return {
    label: 'CRM',
    cls: 'bg-surface-cardMuted text-[#4B5563] border-surface-border',
  };
}

function readCachedOverview(): HQAnalyticsOverviewResponse | null {
  try {
    if (typeof localStorage === 'undefined') return null;
    const raw = localStorage.getItem(CACHE_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as HQAnalyticsOverviewResponse;
  } catch {
    return null;
  }
}

// ============================================================================
// Component
// ============================================================================

export const OwnerDashboardView: React.FC<OwnerDashboardViewProps> = ({
  currentUser,
  userRole,
  onNavigateBack,
  onSignOut,
}) => {
  // Strict HQ / Super-Admin role gate
  const resolvedRole = (
    userRole ||
    currentUser?.role ||
    readStoredUserRole() ||
    ''
  )
    .trim()
    .toUpperCase();
  const isHqAdmin =
    resolvedRole === 'SUPER_ADMIN' ||
    resolvedRole === 'SUPER ADMIN' ||
    resolvedRole === 'HQ';

  // Network & session state (States #4, #5, #8)
  const [isOnline, setIsOnline] = useState<boolean>(
    typeof navigator !== 'undefined' ? navigator.onLine : true
  );
  const [sessionExpired, setSessionExpired] = useState<boolean>(false);
  const [isSlowNetwork, setIsSlowNetwork] = useState<boolean>(false);
  const [loadStep, setLoadStep] = useState<'fetching' | 'syncing' | 'waiting'>(
    'fetching'
  );
  const slowTimerRef = useRef<number | null>(null);
  const stepTimerRef = useRef<number | null>(null);

  // Filters
  const todayIst = useMemo(() => getTodayIstDateString(), []);
  const [preset, setPreset] = useState<DatePreset>('30d');
  const [customStart, setCustomStart] = useState<string>(todayIst);
  const [customEnd, setCustomEnd] = useState<string>(todayIst);
  const [appliedCustom, setAppliedCustom] = useState<{
    start: string;
    end: string;
  } | null>(null);
  const [includeDemo, setIncludeDemo] = useState<boolean>(false);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [sortKey, setSortKey] = useState<SortKey>('gross_revenue');
  const [sortDir, setSortDir] = useState<SortDir>('desc');

  // Data state
  const [overview, setOverview] = useState<HQAnalyticsOverviewResponse | null>(
    () => (isHqAdmin ? readCachedOverview() : null)
  );
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successBanner, setSuccessBanner] = useState<{
    title: string;
    detail: string;
    timestamp: string;
  } | null>(null);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);

  // Venue Drill-Down Drawer state
  const [selectedVenue, setSelectedVenue] = useState<VenueAnalyticsRow | null>(
    null
  );
  const [drilldown, setDrilldown] = useState<VenueDrilldownResponse | null>(
    null
  );
  const [isLoadingDrilldown, setIsLoadingDrilldown] = useState<boolean>(false);
  const [drilldownError, setDrilldownError] = useState<string | null>(null);

  // Suspend / Activate Confirmation Modal state
  const [pendingStatusAction, setPendingStatusAction] = useState<{
    venue: VenueAnalyticsRow;
    nextStatus: 'ACTIVE' | 'SUSPENDED';
    nextActive: boolean;
  } | null>(null);
  const [isUpdatingStatus, setIsUpdatingStatus] = useState<boolean>(false);

  // Adjust Per-Tenant Advance / Rate Config Modal state
  const [configModalVenue, setConfigModalVenue] =
    useState<VenueAnalyticsRow | null>(null);
  const [cfgAdvance, setCfgAdvance] = useState<string>('100');
  const [cfgStdRate, setCfgStdRate] = useState<string>('800');
  const [cfgPrimeRate, setCfgPrimeRate] = useState<string>('1200');
  const [isSavingConfig, setIsSavingConfig] = useState<boolean>(false);
  const [configSaveError, setConfigSaveError] = useState<string | null>(null);

  // Monthly Billing CSV controls inside drawer
  const defaultYM = useMemo(() => getCurrentIstYearMonth(), []);
  const [billYear, setBillYear] = useState<number>(defaultYM.year);
  const [billMonth, setBillMonth] = useState<number>(defaultYM.month);
  const [isDownloadingBilling, setIsDownloadingBilling] =
    useState<boolean>(false);

  // Clear timers helper
  const clearSlowTimers = useCallback(() => {
    if (slowTimerRef.current !== null) {
      window.clearTimeout(slowTimerRef.current);
      slowTimerRef.current = null;
    }
    if (stepTimerRef.current !== null) {
      window.clearTimeout(stepTimerRef.current);
      stepTimerRef.current = null;
    }
  }, []);

  // Build query string for date range
  const buildDateQuery = useCallback(
    (includeDemoFlag: boolean) => {
      const params = new URLSearchParams();
      params.set('preset', preset);
      params.set('include_demo', includeDemoFlag ? 'true' : 'false');
      if (preset === 'custom' && appliedCustom) {
        params.set('start_date', appliedCustom.start);
        params.set('end_date', appliedCustom.end);
      }
      return params.toString();
    },
    [preset, appliedCustom]
  );

  // Inline validation for Custom Date Range (State #9)
  const customRangeValidation = useMemo(() => {
    const errors: { start?: string; end?: string } = {};
    if (preset !== 'custom') return { errors, valid: true };
    if (!customStart) errors.start = 'Select a start date.';
    if (!customEnd) errors.end = 'Select an end date.';
    if (customStart && customEnd && customStart > customEnd) {
      errors.start = 'Start date must be on or before end date.';
    } else if (customStart && customEnd) {
      const diffMs =
        new Date(customEnd).getTime() - new Date(customStart).getTime();
      const diffDays = diffMs / (1000 * 60 * 60 * 24);
      if (diffDays > 366) {
        errors.end = 'Custom range cannot exceed 366 days.';
      }
    }
    return { errors, valid: Object.keys(errors).length === 0 };
  }, [preset, customStart, customEnd]);

  // Inline validation for Per-Tenant Config Modal (State #9)
  const configValidation = useMemo(() => {
    const errors: {
      advance?: string;
      standard?: string;
      prime?: string;
    } = {};
    const adv = Number(cfgAdvance);
    const std = Number(cfgStdRate);
    const prime = Number(cfgPrimeRate);

    if (cfgAdvance.trim() === '' || !Number.isFinite(adv)) {
      errors.advance = 'Enter a valid advance amount in ₹.';
    } else if (adv < 0 || adv > 50000) {
      errors.advance = 'Must be between ₹0 and ₹50,000 per hour.';
    }

    if (cfgStdRate.trim() === '' || !Number.isFinite(std) || std <= 0) {
      errors.standard = 'Standard hourly rate must be greater than ₹0.';
    } else if (std > 100000) {
      errors.standard = 'Must be ₹1,00,000/hr or lower.';
    }

    if (cfgPrimeRate.trim() === '' || !Number.isFinite(prime) || prime <= 0) {
      errors.prime = 'Prime hourly rate must be greater than ₹0.';
    } else if (prime > 100000) {
      errors.prime = 'Must be ₹1,00,000/hr or lower.';
    }

    return { errors, valid: Object.keys(errors).length === 0 };
  }, [cfgAdvance, cfgStdRate, cfgPrimeRate]);

  // Fetch Overview Analytics
  const fetchOverview = useCallback(async () => {
    if (!isHqAdmin) return;
    if (preset === 'custom' && !appliedCustom) return;

    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      setIsOnline(false);
      return;
    }

    clearSlowTimers();
    setIsLoading(true);
    setErrorMessage(null);
    setIsSlowNetwork(false);
    setLoadStep('fetching');

    stepTimerRef.current = window.setTimeout(() => {
      setLoadStep('syncing');
    }, 3000);
    slowTimerRef.current = window.setTimeout(() => {
      setLoadStep('waiting');
      setIsSlowNetwork(true);
    }, 10000);

    try {
      const qs = buildDateQuery(includeDemo);
      const res = await fetch(`/api/v1/hq/analytics/overview?${qs}`, {
        headers: buildAuthHeaders(false),
      });

      if (res.status === 401) {
        setSessionExpired(true);
        return;
      }
      if (res.status === 403) {
        setErrorMessage(
          'Server rejected access (HTTP 403): Super-Admin privileges are required to view HQ analytics.'
        );
        return;
      }
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(
          errBody.detail || `Analytics request failed (HTTP ${res.status})`
        );
      }

      const data: HQAnalyticsOverviewResponse = await res.json();
      setOverview(data);
      setSessionExpired(false);
      setLastSyncedAt(new Date().toISOString());
      try {
        localStorage.setItem(CACHE_KEY, JSON.stringify(data));
      } catch {
        // Ignore storage quota errors
      }
    } catch (err) {
      if (typeof navigator !== 'undefined' && !navigator.onLine) {
        setIsOnline(false);
      } else {
        setErrorMessage(
          err instanceof Error
            ? err.message
            : 'Unable to load HQ analytics right now.'
        );
      }
    } finally {
      clearSlowTimers();
      setIsLoading(false);
      setIsSlowNetwork(false);
    }
  }, [isHqAdmin, preset, appliedCustom, includeDemo, buildDateQuery, clearSlowTimers]);

  // Fetch Venue Drill-Down Detail
  const fetchVenueDrilldown = useCallback(
    async (venue: VenueAnalyticsRow) => {
      if (!isHqAdmin) return;
      setIsLoadingDrilldown(true);
      setDrilldownError(null);
      try {
        const params = new URLSearchParams();
        params.set('preset', preset);
        if (preset === 'custom' && appliedCustom) {
          params.set('start_date', appliedCustom.start);
          params.set('end_date', appliedCustom.end);
        }
        const res = await fetch(
          `/api/v1/hq/venues/${encodeURIComponent(
            venue.turf_id
          )}/detail?${params.toString()}`,
          { headers: buildAuthHeaders(false) }
        );
        if (res.status === 401) {
          setSessionExpired(true);
          return;
        }
        if (!res.ok) {
          const errBody = await res.json().catch(() => ({}));
          throw new Error(
            errBody.detail || `Could not load venue details (HTTP ${res.status})`
          );
        }
        const data: VenueDrilldownResponse = await res.json();
        setDrilldown(data);
        setSelectedVenue(data.venue);
      } catch (err) {
        setDrilldownError(
          err instanceof Error
            ? err.message
            : 'Failed to load pitch and booking breakdown for this venue.'
        );
      } finally {
        setIsLoadingDrilldown(false);
      }
    },
    [isHqAdmin, preset, appliedCustom]
  );

  // Trigger fetch on mount & filter change
  useEffect(() => {
    if (!isHqAdmin) return;
    fetchOverview();
    return () => clearSlowTimers();
  }, [isHqAdmin, fetchOverview, clearSlowTimers]);

  // Online / Offline listeners + auto-retry when back online
  useEffect(() => {
    if (!isHqAdmin) return;
    const handleOnline = () => {
      setIsOnline(true);
      fetchOverview();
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
  }, [isHqAdmin, fetchOverview]);

  // Escape key closes modals/drawer
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (pendingStatusAction) {
        setPendingStatusAction(null);
      } else if (configModalVenue) {
        setConfigModalVenue(null);
      } else if (selectedVenue) {
        setSelectedVenue(null);
        setDrilldown(null);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [pendingStatusAction, configModalVenue, selectedVenue]);

  // Handlers
  const handleSelectPreset = (nextPreset: DatePreset) => {
    setPreset(nextPreset);
    if (nextPreset === 'custom') {
      if (!appliedCustom) {
        setCustomStart(todayIst);
        setCustomEnd(todayIst);
      }
    }
  };

  const handleApplyCustomRange = (e: React.FormEvent) => {
    e.preventDefault();
    if (!customRangeValidation.valid) return;
    setAppliedCustom({ start: customStart, end: customEnd });
  };

  const handleToggleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortDir((prev) => (prev === 'desc' ? 'asc' : 'desc'));
    } else {
      setSortKey(key);
      setSortDir(key === 'name' ? 'asc' : 'desc');
    }
  };

  const openVenueDrawer = (venue: VenueAnalyticsRow) => {
    setSelectedVenue(venue);
    setDrilldown(null);
    fetchVenueDrilldown(venue);
  };

  const openConfigModal = (venue: VenueAnalyticsRow) => {
    setConfigModalVenue(venue);
    setCfgAdvance(String(venue.advance_per_hour));
    setCfgStdRate(String(venue.hourly_rate_standard));
    setCfgPrimeRate(String(venue.hourly_rate_prime));
    setConfigSaveError(null);
  };

  const handleConfirmVenueStatus = async () => {
    if (!pendingStatusAction) return;
    setIsUpdatingStatus(true);
    const { venue, nextStatus, nextActive } = pendingStatusAction;
    try {
      const res = await fetch(
        `/api/v1/hq/tenants/${encodeURIComponent(venue.customer_id)}/status`,
        {
          method: 'PATCH',
          headers: buildAuthHeaders(true),
          body: JSON.stringify({
            subscription_status: nextStatus,
            is_active: nextActive,
          }),
        }
      );
      if (res.status === 401) {
        setSessionExpired(true);
        return;
      }
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || 'Failed to update venue status.');
      }
      const updated = await res.json();
      setPendingStatusAction(null);
      setSuccessBanner({
        title: `Venue ${updated.is_active ? 'Activated' : 'Suspended'}`,
        detail: `${venue.name} (${venue.customer_id}) is now ${updated.subscription_status}. Staff logins have been synced.`,
        timestamp: fmtIstTimestamp(new Date().toISOString()),
      });
      await fetchOverview();
      if (selectedVenue && selectedVenue.turf_id === venue.turf_id) {
        await fetchVenueDrilldown({
          ...selectedVenue,
          status: updated.subscription_status,
          is_active: updated.is_active,
        });
      }
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : 'Unable to update venue status.'
      );
      setPendingStatusAction(null);
    } finally {
      setIsUpdatingStatus(false);
    }
  };

  const handleSaveVenueConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!configModalVenue || !configValidation.valid) return;
    setIsSavingConfig(true);
    setConfigSaveError(null);
    try {
      const res = await fetch(
        `/api/v1/hq/venues/${encodeURIComponent(
          configModalVenue.turf_id
        )}/config`,
        {
          method: 'PATCH',
          headers: buildAuthHeaders(true),
          body: JSON.stringify({
            advance_per_hour: Number(cfgAdvance),
            hourly_rate_standard: Number(cfgStdRate),
            hourly_rate_prime: Number(cfgPrimeRate),
          }),
        }
      );
      if (res.status === 401) {
        setSessionExpired(true);
        return;
      }
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || 'Failed to save venue config.');
      }
      const updated = await res.json();
      const targetVenue = configModalVenue;
      setConfigModalVenue(null);
      setSuccessBanner({
        title: 'Advance & Rate Config Updated',
        detail: `${targetVenue.name}: Advance token set to ${fmtINR(
          updated.advance_per_hour
        )}/hr · Standard ${fmtINR(updated.hourly_rate_standard)}/hr · Prime ${fmtINR(
          updated.hourly_rate_prime
        )}/hr.`,
        timestamp: fmtIstTimestamp(updated.updated_at),
      });
      await fetchOverview();
      if (selectedVenue && selectedVenue.turf_id === targetVenue.turf_id) {
        await fetchVenueDrilldown(selectedVenue);
      }
    } catch (err) {
      setConfigSaveError(
        err instanceof Error
          ? err.message
          : 'Could not save venue configuration.'
      );
    } finally {
      setIsSavingConfig(false);
    }
  };

  const handleExportTableCsv = () => {
    const headers = [
      'Venue',
      'City',
      'Area',
      'Status',
      'Demo',
      'WhatsAppBookings',
      'WhatsAppHours',
      'WhatsAppRevenueINR',
      'WhatsAppAdoptionPct',
      'WebPortalBookings',
      'WebPortalHours',
      'WalkInBookings',
      'WalkInHours',
      'CRMBookings',
      'CRMHours',
      'TotalBookings',
      'TotalBookedHours',
      'GrossRevenueINR',
      'OnlineAdvanceCollectedINR',
      'PlatformFeeBaseINR',
      'PlatformFeeGSTINR',
      'PlatformFeeTotalINR',
      'NetPartnerPayoutINR',
      'ActivePitches',
      'LastWhatsAppBookingIST',
    ];
    const lines = [headers.join(',')];
    for (const v of filteredAndSortedVenues) {
      lines.push(
        [
          csvSafe(v.name),
          csvSafe(v.city || ''),
          csvSafe(v.area || ''),
          csvSafe(v.status),
          v.is_demo ? 'DEMO' : 'LIVE',
          v.whatsapp_bookings,
          v.whatsapp_hours,
          v.whatsapp_revenue,
          v.whatsapp_adoption_pct,
          v.web_portal_bookings,
          v.web_portal_hours,
          v.walk_in_bookings,
          v.walk_in_hours,
          v.crm_bookings,
          v.crm_hours,
          v.total_bookings,
          v.total_booked_hours,
          v.gross_revenue,
          v.online_advance_collected,
          v.platform_fee_base,
          v.platform_fee_gst,
          v.platform_fee_total,
          v.net_partner_payout,
          v.active_pitches_count,
          csvSafe(fmtIstTimestamp(v.last_whatsapp_booking_at)),
        ].join(',')
      );
    }
    const rangeTag = overview
      ? `${overview.date_range.start_date}_to_${overview.date_range.end_date}`
      : preset;
    const filename = `boxmypitch-hq-performance-${rangeTag}.csv`;
    try {
      const blob = new Blob([lines.join('\n')], {
        type: 'text/csv;charset=utf-8;',
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
    } catch {
      // Test environment fallback
    }
    setSuccessBanner({
      title: 'Performance CSV Exported',
      detail: `Downloaded ${filename} with ${filteredAndSortedVenues.length} venue row(s).`,
      timestamp: fmtIstTimestamp(new Date().toISOString()),
    });
  };

  const handleDownloadMonthlyBillingCsv = async (venue: VenueAnalyticsRow) => {
    setIsDownloadingBilling(true);
    setDrilldownError(null);
    try {
      const res = await fetch(
        `/api/v1/hq/venues/${encodeURIComponent(
          venue.turf_id
        )}/billing-csv?year=${billYear}&month=${billMonth}`,
        { headers: buildAuthHeaders(false) }
      );
      if (res.status === 401) {
        setSessionExpired(true);
        return;
      }
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(
          errBody.detail || `Billing CSV export failed (HTTP ${res.status})`
        );
      }
      const csvText = await res.text();
      const monthPadded = String(billMonth).padStart(2, '0');
      const disp = res.headers.get('Content-Disposition') || '';
      const match = disp.match(/filename="([^"]+)"/);
      const filename =
        match?.[1] ||
        `boxmypitch-billing-${venue.name
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, '-')}-${billYear}-${monthPadded}.csv`;
      const blob = new Blob([csvText], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
      setSuccessBanner({
        title: 'Monthly Billing CSV Downloaded',
        detail: `${filename} for ${venue.name} (${billYear}-${monthPadded}).`,
        timestamp: fmtIstTimestamp(new Date().toISOString()),
      });
    } catch (err) {
      setDrilldownError(
        err instanceof Error
          ? err.message
          : 'Could not download monthly billing CSV.'
      );
    } finally {
      setIsDownloadingBilling(false);
    }
  };

  // Derived filtered + sorted venues
  const filteredAndSortedVenues = useMemo(() => {
    const allVenues = overview?.venues ?? [];
    const q = searchQuery.trim().toLowerCase();
    const filtered = allVenues.filter((v) => {
      if (statusFilter !== 'ALL' && v.status.toUpperCase() !== statusFilter) {
        return false;
      }
      if (!q) return true;
      return (
        v.name.toLowerCase().includes(q) ||
        (v.city || '').toLowerCase().includes(q) ||
        (v.area || '').toLowerCase().includes(q) ||
        v.customer_id.toLowerCase().includes(q)
      );
    });
    return [...filtered].sort((a, b) => {
      const mul = sortDir === 'asc' ? 1 : -1;
      if (sortKey === 'name') {
        return a.name.localeCompare(b.name) * mul;
      }
      return ((a[sortKey] ?? 0) - (b[sortKey] ?? 0)) * mul;
    });
  }, [overview, searchQuery, statusFilter, sortKey, sortDir]);

  const kpis = overview?.kpis;
  const waCh = kpis?.channels?.WHATSAPP ?? EMPTY_CHANNEL;
  const webCh = kpis?.channels?.WEB_PORTAL ?? EMPTY_CHANNEL;
  const walkInCh = kpis?.channels?.WALK_IN ?? EMPTY_CHANNEL;
  const crmCh = kpis?.channels?.CRM ?? EMPTY_CHANNEL;
  const offlinePosCh = kpis?.walk_in_pos_crm ?? EMPTY_CHANNEL;

  const totalVenuesCount = overview?.venues?.length ?? 0;
  const hasActiveFilters =
    searchQuery.trim().length > 0 || statusFilter !== 'ALL';

  const renderSortIcon = (key: SortKey) => {
    if (sortKey !== key) {
      return <ArrowUpDown className="w-3.5 h-3.5 text-[#6B7280] shrink-0" />;
    }
    return sortDir === 'asc' ? (
      <ArrowUp className="w-3.5 h-3.5 text-brand-forest shrink-0" />
    ) : (
      <ArrowDown className="w-3.5 h-3.5 text-brand-forest shrink-0" />
    );
  };

  // ==========================================================================
  // State #7: PERMISSION DENIED (Strict HQ / Super-Admin Gate)
  // ==========================================================================
  if (!isHqAdmin) {
    return (
      <div
        data-testid="owner-dashboard-permission-denied"
        className="min-h-[420px] flex items-center justify-center p-4 bg-surface-canvas font-sans"
      >
        <div className="max-w-lg w-full bg-surface-card border border-surface-border rounded-brand-xl p-6 sm:p-8 shadow-sm text-center space-y-5">
          <div className="w-12 h-12 rounded-full bg-action-dangerSoftBg text-action-danger flex items-center justify-center mx-auto">
            <Lock className="w-6 h-6" />
          </div>
          <div className="space-y-2">
            <h1 className="text-xl font-bold text-brand-obsidian tracking-tight">
              HQ Super-Admin Access Required
            </h1>
            <p className="text-sm text-[#4B5563]">
              This cross-tenant analytics and platform billing console is
              restricted strictly to BoxMyPitch HQ Super-Admin accounts. You are
              currently signed in with role{' '}
              <span className="font-mono font-semibold text-brand-obsidian">
                {resolvedRole || 'UNKNOWN'}
              </span>
              .
            </p>
            <p className="text-xs text-[#6B7280]">
              Your venue bookings, settlements, and customer records remain safe
              and unaffected.
            </p>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-1">
            {onNavigateBack && (
              <button
                type="button"
                onClick={onNavigateBack}
                className="min-h-[44px] px-5 py-2.5 rounded-brand-md bg-action-primary hover:bg-action-primaryHover text-white text-sm font-semibold transition cursor-pointer"
              >
                Return to Venue Dashboard
              </button>
            )}
            {onSignOut && (
              <button
                type="button"
                onClick={onSignOut}
                className="min-h-[44px] px-5 py-2.5 rounded-brand-md bg-surface-card border border-surface-border hover:bg-surface-cardMuted text-brand-obsidian text-sm font-semibold transition cursor-pointer"
              >
                Sign In With HQ Account
              </button>
            )}
          </div>
        </div>
      </div>
    );
  }

  // ==========================================================================
  // State #8: SESSION EXPIRED (Explicit HTTP 401 Only)
  // ==========================================================================
  if (sessionExpired) {
    return (
      <div
        data-testid="owner-dashboard-session-expired"
        className="min-h-[420px] flex items-center justify-center p-4 bg-surface-canvas font-sans"
      >
        <div className="max-w-md w-full bg-surface-card border border-surface-border rounded-brand-xl p-6 shadow-sm text-center space-y-4">
          <div className="w-12 h-12 rounded-full bg-[#FEF3C7] text-[#B45309] flex items-center justify-center mx-auto">
            <ShieldAlert className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-bold text-brand-obsidian">
            Your HQ Session Expired
          </h2>
          <p className="text-sm text-[#4B5563]">
            The server returned HTTP 401 because your login token expired. Your
            selected filters and cached snapshot remain safe locally.
          </p>
          <button
            type="button"
            onClick={() => {
              if (onSignOut) onSignOut();
              else window.location.reload();
            }}
            className="min-h-[44px] w-full px-5 py-2.5 rounded-brand-md bg-action-primary hover:bg-action-primaryHover text-white text-sm font-semibold transition cursor-pointer"
          >
            Sign In &amp; Restore
          </button>
        </div>
      </div>
    );
  }

  return (
    <div
      data-testid="owner-dashboard-view"
      className="space-y-6 font-sans text-brand-obsidian bg-surface-canvas p-1 sm:p-2"
    >
      {/* Top HQ Control Header & Date-Range Filter Bar */}
      <section className="bg-surface-card border border-surface-border rounded-brand-lg p-4 sm:p-5 shadow-sm space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-brand-obsidian">
                HQ Revenue &amp; Channel Command
              </h1>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-brand-frost text-brand-brunswick text-xs font-semibold">
                <span className="w-1.5 h-1.5 rounded-full bg-brand-forest" />
                Super-Admin
              </span>
              {!isOnline && (
                <span
                  data-testid="hq-offline-pill"
                  className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[#FEF3C7] text-[#92400E] text-xs font-semibold"
                >
                  <WifiOff className="w-3.5 h-3.5 text-[#D97706]" />
                  Offline · Cached View
                </span>
              )}
            </div>
            <p className="text-sm text-[#4B5563]">
              Cross-tenant attribution across{' '}
              <span className="font-mono text-xs font-semibold">WHATSAPP</span>,{' '}
              <span className="font-mono text-xs font-semibold">WEB_PORTAL</span>,{' '}
              <span className="font-mono text-xs font-semibold">WALK_IN</span> &amp;{' '}
              <span className="font-mono text-xs font-semibold">CRM</span> ·{' '}
              <span className="tabular-nums">₹20/hr + 18% GST</span> universal fee
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <label
              htmlFor="hq-analytics-demo-toggle"
              className="min-h-[44px] inline-flex items-center gap-2 px-3 rounded-brand-md bg-surface-cardMuted border border-surface-border cursor-pointer select-none"
            >
              <input
                id="hq-analytics-demo-toggle"
                data-testid="hq-analytics-demo-toggle"
                type="checkbox"
                checked={includeDemo}
                onChange={(e) => setIncludeDemo(e.target.checked)}
                className="w-4 h-4 rounded border-surface-border text-brand-forest focus:ring-brand-forest"
              />
              <span className="text-xs font-semibold text-brand-obsidian">
                Include Demo
              </span>
            </label>

            <button
              type="button"
              data-testid="hq-analytics-refresh-btn"
              onClick={fetchOverview}
              disabled={isLoading}
              className="min-h-[44px] inline-flex items-center gap-2 px-3.5 rounded-brand-md bg-surface-card border border-surface-border hover:bg-surface-cardMuted text-xs font-semibold text-brand-obsidian transition cursor-pointer disabled:opacity-60"
            >
              <RefreshCw
                className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`}
              />
              <span>Refresh</span>
            </button>

            <button
              type="button"
              data-testid="export-csv-btn"
              onClick={handleExportTableCsv}
              disabled={filteredAndSortedVenues.length === 0}
              className="min-h-[44px] inline-flex items-center gap-2 px-4 rounded-brand-md bg-action-primary hover:bg-action-primaryHover text-white text-xs font-semibold transition cursor-pointer disabled:opacity-50"
            >
              <Download className="w-4 h-4" />
              <span>Export CSV</span>
            </button>
          </div>
        </div>

        {/* Date-Range Presets */}
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 pt-3 border-t border-surface-border">
          <div
            role="tablist"
            aria-label="Date range presets"
            className="flex flex-wrap items-center gap-1.5"
          >
            <Calendar className="w-4 h-4 text-[#6B7280] mr-1 hidden sm:block" />
            {DATE_PRESETS.map((p) => {
              const active = preset === p.id;
              return (
                <button
                  key={p.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  data-testid={`date-preset-${p.id}`}
                  onClick={() => handleSelectPreset(p.id)}
                  className={`min-h-[44px] sm:min-h-[36px] px-3.5 py-1.5 rounded-brand-md text-xs font-semibold transition cursor-pointer ${
                    active
                      ? 'bg-brand-brunswick text-white shadow-sm'
                      : 'bg-surface-cardMuted text-[#4B5563] hover:text-brand-obsidian hover:bg-[#E5E7EB]'
                  }`}
                >
                  {p.label}
                </button>
              );
            })}
          </div>

          <div className="text-xs text-[#6B7280] tabular-nums">
            {overview?.date_range && (
              <span>
                Window (IST):{' '}
                <strong className="text-brand-obsidian">
                  {overview.date_range.start_date}
                </strong>{' '}
                to{' '}
                <strong className="text-brand-obsidian">
                  {overview.date_range.end_date}
                </strong>
              </span>
            )}
            {lastSyncedAt && (
              <span className="ml-3">
                Updated {fmtIstTimestamp(lastSyncedAt)}
              </span>
            )}
          </div>
        </div>

        {/* Custom Range Form with Inline Field Validation (State #9) */}
        {preset === 'custom' && (
          <form
            onSubmit={handleApplyCustomRange}
            noValidate
            data-testid="custom-date-range-form"
            className="p-4 rounded-brand-md bg-surface-cardMuted border border-surface-border flex flex-col sm:flex-row sm:items-start gap-3"
          >
            <div className="flex-1 min-w-[160px]">
              <label
                htmlFor="hq-custom-start"
                className="block text-xs font-semibold text-brand-obsidian mb-1"
              >
                Start Date (IST)
              </label>
              <input
                id="hq-custom-start"
                type="date"
                value={customStart}
                onChange={(e) => setCustomStart(e.target.value)}
                className={`w-full min-h-[44px] px-3 rounded-brand-md bg-surface-card border text-sm tabular-nums ${
                  customRangeValidation.errors.start
                    ? 'border-action-danger'
                    : 'border-surface-border focus:border-brand-forest'
                }`}
              />
              {customRangeValidation.errors.start ? (
                <p className="mt-1 text-xs text-action-danger font-medium">
                  {customRangeValidation.errors.start}
                </p>
              ) : (
                <p className="mt-1 text-xs text-[#15803D] flex items-center gap-1">
                  <Check className="w-3 h-3" /> Valid start date
                </p>
              )}
            </div>

            <div className="flex-1 min-w-[160px]">
              <label
                htmlFor="hq-custom-end"
                className="block text-xs font-semibold text-brand-obsidian mb-1"
              >
                End Date (IST)
              </label>
              <input
                id="hq-custom-end"
                type="date"
                value={customEnd}
                onChange={(e) => setCustomEnd(e.target.value)}
                className={`w-full min-h-[44px] px-3 rounded-brand-md bg-surface-card border text-sm tabular-nums ${
                  customRangeValidation.errors.end
                    ? 'border-action-danger'
                    : 'border-surface-border focus:border-brand-forest'
                }`}
              />
              {customRangeValidation.errors.end ? (
                <p className="mt-1 text-xs text-action-danger font-medium">
                  {customRangeValidation.errors.end}
                </p>
              ) : (
                <p className="mt-1 text-xs text-[#15803D] flex items-center gap-1">
                  <Check className="w-3 h-3" /> Valid end date
                </p>
              )}
            </div>

            <div className="sm:pt-6">
              <button
                type="submit"
                data-testid="apply-custom-range-btn"
                disabled={!customRangeValidation.valid}
                className="min-h-[44px] w-full sm:w-auto px-5 rounded-brand-md bg-action-primary hover:bg-action-primaryHover text-white text-sm font-semibold transition cursor-pointer disabled:opacity-50"
              >
                Apply Range
              </button>
            </div>
          </form>
        )}
      </section>

      {/* State #10: SUCCESS Confirmation Banner */}
      {successBanner && (
        <div
          role="status"
          data-testid="hq-success-banner"
          className="p-4 rounded-brand-lg bg-brand-frost border border-brand-forest/30 text-brand-brunswick flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2"
        >
          <div className="flex items-start gap-2.5">
            <CheckCircle2 className="w-5 h-5 text-brand-forest shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-bold">{successBanner.title}</p>
              <p className="text-xs mt-0.5 tabular-nums">
                {successBanner.detail} · {successBanner.timestamp}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setSuccessBanner(null)}
            className="text-xs font-semibold underline cursor-pointer self-end sm:self-center"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* State #5: SLOW NETWORK Stepped Progress Notice */}
      {isLoading && isSlowNetwork && (
        <div
          role="status"
          data-testid="hq-slow-network-banner"
          className="p-4 rounded-brand-lg bg-[#FEF3C7] border border-[#F59E0B]/40 text-[#92400E] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
        >
          <div className="flex items-start gap-2.5">
            <Clock className="w-5 h-5 text-[#D97706] shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-bold">
                Still loading HQ analytics ({loadStep === 'waiting' ? 'Confirming totals' : loadStep})
              </p>
              <p className="text-xs mt-0.5">
                Loading → Syncing channel breakdown → Confirming. Your venue
                records remain safe.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setIsSlowNetwork(false)}
              className="min-h-[44px] px-4 rounded-brand-md bg-white/80 border border-[#D97706]/30 text-xs font-semibold text-[#92400E] cursor-pointer"
            >
              Keep Waiting
            </button>
            <button
              type="button"
              onClick={fetchOverview}
              className="min-h-[44px] px-4 rounded-brand-md bg-white border border-[#D97706]/40 text-xs font-semibold text-[#92400E] cursor-pointer"
            >
              Retry Now
            </button>
          </div>
        </div>
      )}

      {/* State #3: ERROR Inline Bordered Alert */}
      {errorMessage && (
        <div
          role="alert"
          data-testid="hq-error-banner"
          className="p-4 rounded-brand-lg bg-action-dangerSoftBg border border-action-danger/30 text-[#991B1B] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
        >
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="w-5 h-5 text-action-danger shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-bold">Could not load HQ analytics</p>
              <p className="text-xs mt-0.5">
                {errorMessage} Your venue data, payments, and ledger balances
                remain safe and unchanged.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={fetchOverview}
              className="min-h-[44px] px-4 rounded-brand-md bg-action-danger text-white text-xs font-semibold cursor-pointer"
            >
              Retry
            </button>
            <button
              type="button"
              onClick={() => handleSelectPreset('7d')}
              className="min-h-[44px] px-4 rounded-brand-md bg-white border border-action-danger/30 text-xs font-semibold text-[#991B1B] cursor-pointer"
            >
              Switch to 7 Days
            </button>
          </div>
        </div>
      )}

      {/* State #2: LOADING Layout-Matching Skeletons */}
      {isLoading && !overview && (
        <div data-testid="hq-loading-skeleton" className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            {[0, 1, 2, 3].map((i) => (
              <div
                key={i}
                className="h-44 rounded-brand-lg bg-surface-card border border-surface-border p-5 animate-pulse space-y-3"
              >
                <div className="h-3 w-28 bg-surface-cardMuted rounded" />
                <div className="h-8 w-36 bg-surface-cardMuted rounded" />
                <div className="h-3 w-full bg-surface-cardMuted rounded" />
                <div className="h-3 w-3/4 bg-surface-cardMuted rounded" />
              </div>
            ))}
          </div>
          <div className="rounded-brand-lg bg-surface-card border border-surface-border p-5 animate-pulse space-y-3">
            <div className="h-10 w-full bg-surface-cardMuted rounded-brand-md" />
            {[0, 1, 2, 3, 4].map((r) => (
              <div key={r} className="h-14 w-full bg-surface-cardMuted rounded" />
            ))}
          </div>
        </div>
      )}

      {/* ==================================================================== */}
      {/* 1. GLOBAL KPI SUMMARY BAR                                            */}
      {/* ==================================================================== */}
      {kpis && (
        <section
          aria-label="Global HQ KPI Summary"
          data-testid="hq-global-kpi-bar"
          className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4"
        >
          {/* Card 1: Active Venues / Total Venues */}
          <div className="bg-surface-card border border-surface-border rounded-brand-lg p-5 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#6B7280]">
                  Active / Total Venues
                </span>
                <div className="w-8 h-8 rounded-brand-md bg-brand-frost text-brand-brunswick flex items-center justify-center">
                  <Building2 className="w-4 h-4" />
                </div>
              </div>
              <p
                data-testid="kpi-active-venues"
                className="text-3xl font-bold text-brand-obsidian mt-3 tabular-nums"
              >
                {kpis.active_venues}
                <span className="text-lg font-medium text-[#6B7280]">
                  {' '}
                  / {kpis.total_venues}
                </span>
              </p>
            </div>
            <div className="mt-4 pt-3 border-t border-surface-border flex flex-wrap items-center gap-2 text-xs font-medium tabular-nums">
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#FEF3C7] text-[#B45309]">
                <span className="w-1.5 h-1.5 rounded-full bg-[#F59E0B]" />
                {kpis.trial_venues} Trial
              </span>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#FEE2E2] text-[#B91C1C]">
                <span className="w-1.5 h-1.5 rounded-full bg-[#EF4444]" />
                {kpis.suspended_venues} Suspended
              </span>
              {kpis.paused_venues > 0 && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-surface-cardMuted text-[#4B5563]">
                  {kpis.paused_venues} Paused
                </span>
              )}
            </div>
          </div>

          {/* Card 2: Total Confirmed Bookings & Booked Hours (Channel Split) */}
          <div className="bg-surface-card border border-surface-border rounded-brand-lg p-5 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#6B7280]">
                  Confirmed Bookings &amp; Hours
                </span>
                <div className="w-8 h-8 rounded-brand-md bg-brand-frost text-brand-brunswick flex items-center justify-center">
                  <Layers className="w-4 h-4" />
                </div>
              </div>
              <p
                data-testid="kpi-total-bookings"
                className="text-3xl font-bold text-brand-obsidian mt-3 tabular-nums"
              >
                {kpis.total_confirmed_bookings.toLocaleString('en-IN')}
                <span className="text-base font-semibold text-[#4B5563] ml-2">
                  · {fmtHrs(kpis.total_booked_hours)}
                </span>
              </p>

              {/* Stacked share bar */}
              <div className="mt-3 h-2 w-full rounded-full bg-surface-cardMuted overflow-hidden flex">
                <div
                  className="bg-brand-forest h-full transition-all"
                  style={{ width: `${waCh.pct_bookings}%` }}
                  title={`WhatsApp Bot ${waCh.pct_bookings}%`}
                />
                <div
                  className="bg-sky-600 h-full transition-all"
                  style={{ width: `${webCh.pct_bookings}%` }}
                  title={`Web Portal ${webCh.pct_bookings}%`}
                />
                <div
                  className="bg-amber-500 h-full transition-all"
                  style={{ width: `${offlinePosCh.pct_bookings}%` }}
                  title={`Walk-In / POS / CRM ${offlinePosCh.pct_bookings}%`}
                />
              </div>
            </div>

            <div className="mt-3 space-y-1.5 text-xs tabular-nums">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-[#4B5563]">
                  <MessageCircle className="w-3.5 h-3.5 text-brand-forest" />
                  WhatsApp Bot
                </span>
                <span className="font-semibold text-brand-obsidian">
                  {waCh.bookings} · {fmtHrs(waCh.hours)} ({waCh.pct_bookings}%)
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-[#4B5563]">
                  <Globe className="w-3.5 h-3.5 text-sky-600" />
                  Web Portal
                </span>
                <span className="font-semibold text-brand-obsidian">
                  {webCh.bookings} · {fmtHrs(webCh.hours)} ({webCh.pct_bookings}%)
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-[#4B5563]">
                  <Store className="w-3.5 h-3.5 text-amber-600" />
                  Walk-In / POS / CRM
                </span>
                <span className="font-semibold text-brand-obsidian">
                  {offlinePosCh.bookings} · {fmtHrs(offlinePosCh.hours)} (
                  {offlinePosCh.pct_bookings}%)
                </span>
              </div>
            </div>
          </div>

          {/* Card 3: Total GMV & Online Advances via Cashfree */}
          <div className="bg-surface-card border border-surface-border rounded-brand-lg p-5 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#6B7280]">
                  Gross Venue Volume (GMV)
                </span>
                <div className="w-8 h-8 rounded-brand-md bg-brand-frost text-brand-brunswick flex items-center justify-center">
                  <TrendingUp className="w-4 h-4" />
                </div>
              </div>
              <p
                data-testid="kpi-total-gmv"
                className="text-3xl font-bold text-brand-obsidian mt-3 tabular-nums"
              >
                {fmtINR(kpis.total_gmv)}
              </p>
            </div>
            <div className="mt-4 pt-3 border-t border-surface-border space-y-1.5 text-xs tabular-nums">
              <div className="flex items-center justify-between">
                <span className="text-[#4B5563]">
                  Online Advances (Cashfree)
                </span>
                <span
                  data-testid="kpi-online-advances"
                  className="font-bold text-brand-forest"
                >
                  {fmtINR(kpis.total_online_advances)}
                </span>
              </div>
              <div className="flex items-center justify-between text-[#6B7280]">
                <span>Net Venue Earnings (after fee)</span>
                <span className="font-semibold text-brand-obsidian">
                  {fmtINR(kpis.total_net_venue_earnings)}
                </span>
              </div>
            </div>
          </div>

          {/* Card 4: Platform Fee Earned (₹20/hr + GST) */}
          <div className="bg-brand-brunswick text-brand-chalk border border-brand-brunswick rounded-brand-lg p-5 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-brand-frost">
                  Platform Fee Earned (₹20/hr + GST)
                </span>
                <div className="w-8 h-8 rounded-brand-md bg-white/10 text-brand-frost flex items-center justify-center">
                  <IndianRupee className="w-4 h-4" />
                </div>
              </div>
              <p
                data-testid="kpi-platform-fee-total"
                className="text-3xl font-bold text-white mt-3 tabular-nums"
              >
                {fmtINR(kpis.platform_fee_total, true)}
              </p>
              <p className="text-xs text-brand-frost/90 mt-1 tabular-nums">
                Base {fmtINR(kpis.platform_fee_base, true)} + 18% GST{' '}
                {fmtINR(kpis.platform_fee_gst, true)}
              </p>
            </div>
            <div className="mt-3 pt-3 border-t border-white/15 grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] tabular-nums text-brand-frost/95">
              <div className="flex justify-between">
                <span>WA</span>
                <span className="font-semibold">
                  {fmtINR(waCh.platform_fee_total, true)}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Web</span>
                <span className="font-semibold">
                  {fmtINR(webCh.platform_fee_total, true)}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Walk-In</span>
                <span className="font-semibold">
                  {fmtINR(walkInCh.platform_fee_total, true)}
                </span>
              </div>
              <div className="flex justify-between">
                <span>CRM</span>
                <span className="font-semibold">
                  {fmtINR(crmCh.platform_fee_total, true)}
                </span>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* ==================================================================== */}
      {/* 2. PER-TURF / PER-VENUE PERFORMANCE TABLE                            */}
      {/* ==================================================================== */}
      {overview && (
        <section className="bg-surface-card border border-surface-border rounded-brand-lg shadow-sm overflow-hidden">
          <div className="p-4 sm:p-5 border-b border-surface-border flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-brand-obsidian">
                Per-Venue Channel Performance
              </h2>
              <p className="text-xs text-[#6B7280] mt-0.5">
                Click any venue row to inspect pitch breakdown, recent 10
                bookings, active vouchers &amp; billing actions.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <div className="relative flex-1 sm:flex-none">
                <Search className="w-4 h-4 text-[#6B7280] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  data-testid="hq-venue-search"
                  aria-label="Search venues by name or city"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search venue or city..."
                  className="min-h-[44px] w-full sm:w-64 pl-9 pr-3 rounded-brand-md bg-surface-cardMuted border border-surface-border text-sm text-brand-obsidian placeholder:text-[#6B7280] focus:bg-surface-card focus:border-brand-forest"
                />
              </div>

              <select
                aria-label="Filter venues by status"
                data-testid="hq-venue-status-filter"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="min-h-[44px] px-3 rounded-brand-md bg-surface-cardMuted border border-surface-border text-xs font-semibold text-brand-obsidian focus:border-brand-forest"
              >
                <option value="ALL">All Statuses</option>
                <option value="ACTIVE">Active</option>
                <option value="TRIAL">Trial</option>
                <option value="SUSPENDED">Suspended</option>
                <option value="PAUSED">Paused</option>
              </select>

              <button
                type="button"
                data-testid="sort-whatsapp-btn"
                onClick={() => handleToggleSort('whatsapp_bookings')}
                className={`min-h-[44px] px-3 rounded-brand-md border text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer ${
                  sortKey === 'whatsapp_bookings'
                    ? 'bg-brand-frost border-brand-forest/30 text-brand-brunswick'
                    : 'bg-surface-card border-surface-border text-[#4B5563]'
                }`}
              >
                <span>Sort: WA</span>
                {renderSortIcon('whatsapp_bookings')}
              </button>

              <button
                type="button"
                data-testid="sort-revenue-btn"
                onClick={() => handleToggleSort('gross_revenue')}
                className={`min-h-[44px] px-3 rounded-brand-md border text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer ${
                  sortKey === 'gross_revenue'
                    ? 'bg-brand-frost border-brand-forest/30 text-brand-brunswick'
                    : 'bg-surface-card border-surface-border text-[#4B5563]'
                }`}
              >
                <span>Sort: Revenue</span>
                {renderSortIcon('gross_revenue')}
              </button>
            </div>
          </div>

          {/* State #1: EMPTY (no venues exist at all) */}
          {totalVenuesCount === 0 ? (
            <div
              data-testid="hq-empty-state"
              className="p-10 text-center space-y-3"
            >
              <div className="w-12 h-12 rounded-full bg-surface-cardMuted text-[#6B7280] flex items-center justify-center mx-auto">
                <Building2 className="w-6 h-6" />
              </div>
              <h3 className="text-base font-bold text-brand-obsidian">
                No live venues found for this filter
              </h3>
              <p className="text-sm text-[#4B5563] max-w-md mx-auto">
                {includeDemo
                  ? 'No venues are currently registered in this BoxMyPitch environment.'
                  : 'Demo venues are currently hidden. Enable "Include Demo" to inspect sandbox turf metrics, or onboard your first live turf.'}
              </p>
              <div className="pt-2">
                {!includeDemo ? (
                  <button
                    type="button"
                    onClick={() => setIncludeDemo(true)}
                    className="min-h-[44px] px-5 rounded-brand-md bg-action-primary hover:bg-action-primaryHover text-white text-sm font-semibold cursor-pointer"
                  >
                    Include Demo Venues
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={fetchOverview}
                    className="min-h-[44px] px-5 rounded-brand-md bg-action-primary hover:bg-action-primaryHover text-white text-sm font-semibold cursor-pointer"
                  >
                    Refresh Venues
                  </button>
                )}
              </div>
            </div>
          ) : filteredAndSortedVenues.length === 0 && hasActiveFilters ? (
            /* State #6: NO RESULTS */
            <div
              data-testid="hq-no-results-state"
              className="p-10 text-center space-y-3"
            >
              <div className="w-12 h-12 rounded-full bg-surface-cardMuted text-[#6B7280] flex items-center justify-center mx-auto">
                <Search className="w-6 h-6" />
              </div>
              <h3 className="text-base font-bold text-brand-obsidian">
                No matching venues found
              </h3>
              <p className="text-sm text-[#4B5563]">
                No venues matched{' '}
                {searchQuery.trim() && (
                  <span className="font-semibold text-brand-obsidian">
                    &ldquo;{searchQuery.trim()}&rdquo;
                  </span>
                )}
                {searchQuery.trim() && statusFilter !== 'ALL' && ' with '}
                {statusFilter !== 'ALL' && (
                  <span className="font-semibold text-brand-obsidian">
                    status {statusFilter}
                  </span>
                )}
                . Try a different city/name or reset your filters.
              </p>
              <button
                type="button"
                data-testid="hq-clear-filters-btn"
                onClick={() => {
                  setSearchQuery('');
                  setStatusFilter('ALL');
                }}
                className="min-h-[44px] px-5 rounded-brand-md bg-action-primary hover:bg-action-primaryHover text-white text-sm font-semibold cursor-pointer"
              >
                Clear Filters
              </button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-surface-cardMuted border-b border-surface-border text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">
                    <th className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => handleToggleSort('name')}
                        className="inline-flex items-center gap-1 cursor-pointer hover:text-brand-obsidian"
                      >
                        Venue &amp; Status {renderSortIcon('name')}
                      </button>
                    </th>
                    <th className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => handleToggleSort('whatsapp_bookings')}
                        className="inline-flex items-center gap-1 cursor-pointer hover:text-brand-obsidian"
                      >
                        WhatsApp Bot {renderSortIcon('whatsapp_bookings')}
                      </button>
                    </th>
                    <th className="px-4 py-3">Web / Walk-In / CRM</th>
                    <th className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleToggleSort('gross_revenue')}
                        className="inline-flex items-center gap-1 cursor-pointer hover:text-brand-obsidian ml-auto"
                      >
                        Total Hrs &amp; GMV {renderSortIcon('gross_revenue')}
                      </button>
                    </th>
                    <th className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleToggleSort('platform_fee_total')}
                        className="inline-flex items-center gap-1 cursor-pointer hover:text-brand-obsidian ml-auto"
                      >
                        Advance / Payout / Fee{' '}
                        {renderSortIcon('platform_fee_total')}
                      </button>
                    </th>
                    <th className="px-4 py-3">Bot &amp; Ops Health</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-surface-border">
                  {filteredAndSortedVenues.map((v) => {
                    const pill = getStatusPillStyle(v.status);
                    const locationLabel = [v.area, v.city]
                      .filter(Boolean)
                      .join(', ');
                    return (
                      <tr
                        key={v.turf_id}
                        data-testid={`venue-row-${v.turf_id}`}
                        onClick={() => openVenueDrawer(v)}
                        className="hover:bg-surface-canvas/80 transition cursor-pointer group"
                      >
                        {/* Venue Name, City & Status */}
                        <td className="px-4 py-3.5 align-top min-w-[200px]">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <div className="flex items-center gap-1.5 flex-wrap">
                                <span className="text-sm font-semibold text-brand-obsidian group-hover:text-brand-forest transition">
                                  {v.name}
                                </span>
                                {v.is_demo && (
                                  <span className="px-1.5 py-0.5 rounded bg-[#FEF3C7] text-[#92400E] text-[10px] font-bold uppercase">
                                    Demo
                                  </span>
                                )}
                              </div>
                              <p className="text-xs text-[#6B7280] mt-0.5">
                                {locationLabel || 'Location not set'}
                              </p>
                              <span
                                className={`mt-1.5 inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-semibold ${pill.bg} ${pill.text}`}
                              >
                                <span
                                  className={`w-1.5 h-1.5 rounded-full ${pill.dot}`}
                                />
                                {pill.label}
                              </span>
                            </div>
                            <ChevronRight className="w-4 h-4 text-[#6B7280] group-hover:text-brand-forest mt-1 shrink-0" />
                          </div>
                        </td>

                        {/* WhatsApp Bookings + Adoption % bar */}
                        <td className="px-4 py-3.5 align-top min-w-[190px] tabular-nums">
                          <div className="flex items-baseline justify-between gap-2">
                            <span className="text-sm font-bold text-brand-obsidian">
                              {v.whatsapp_bookings}{' '}
                              <span className="text-xs font-medium text-[#6B7280]">
                                ({fmtHrs(v.whatsapp_hours)})
                              </span>
                            </span>
                            <span className="text-xs font-semibold text-brand-forest">
                              {fmtINR(v.whatsapp_revenue)}
                            </span>
                          </div>
                          <div className="mt-2">
                            <div className="flex items-center justify-between text-[11px] text-[#4B5563] mb-1">
                              <span>Adoption</span>
                              <span className="font-semibold text-brand-brunswick">
                                {v.whatsapp_adoption_pct.toFixed(1)}%
                              </span>
                            </div>
                            <div className="h-2 w-full rounded-full bg-surface-cardMuted overflow-hidden">
                              <div
                                className="h-full rounded-full bg-brand-forest transition-all"
                                style={{
                                  width: `${Math.min(
                                    100,
                                    Math.max(0, v.whatsapp_adoption_pct)
                                  )}%`,
                                }}
                              />
                            </div>
                          </div>
                        </td>

                        {/* Web Portal & Walk-In / POS / CRM */}
                        <td className="px-4 py-3.5 align-top min-w-[175px] tabular-nums space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <span className="inline-flex items-center gap-1 text-[#4B5563]">
                              <Globe className="w-3.5 h-3.5 text-sky-600" />
                              Web Portal
                            </span>
                            <span className="font-semibold text-brand-obsidian">
                              {v.web_portal_bookings} ·{' '}
                              {fmtHrs(v.web_portal_hours)}
                            </span>
                          </div>
                          <div className="flex items-center justify-between gap-2">
                            <span className="inline-flex items-center gap-1 text-[#4B5563]">
                              <Store className="w-3.5 h-3.5 text-amber-600" />
                              Walk-In/CRM
                            </span>
                            <span className="font-semibold text-brand-obsidian">
                              {v.walk_in_crm_bookings} ·{' '}
                              {fmtHrs(v.walk_in_crm_hours)}
                            </span>
                          </div>
                          <p className="text-[11px] text-[#6B7280]">
                            Walk-In: {v.walk_in_bookings} · CRM: {v.crm_bookings}
                          </p>
                        </td>

                        {/* Total Hours & Gross Revenue */}
                        <td className="px-4 py-3.5 align-top text-right tabular-nums min-w-[140px]">
                          <p className="text-sm font-bold text-brand-obsidian">
                            {fmtINR(v.gross_revenue)}
                          </p>
                          <p className="text-xs text-[#4B5563] mt-0.5">
                            {v.total_bookings} bookings ·{' '}
                            {fmtHrs(v.total_booked_hours)}
                          </p>
                        </td>

                        {/* Online Advance, Net Payout & Platform Fee */}
                        <td className="px-4 py-3.5 align-top text-right tabular-nums min-w-[185px] space-y-1">
                          <div className="flex justify-between gap-2 text-[#4B5563]">
                            <span>Online Adv</span>
                            <span className="font-semibold text-brand-forest">
                              {fmtINR(v.online_advance_collected)}
                            </span>
                          </div>
                          <div className="flex justify-between gap-2 text-[#4B5563]">
                            <span>Net Payout</span>
                            <span
                              className={`font-semibold ${
                                v.net_partner_payout < 0
                                  ? 'text-action-danger'
                                  : 'text-brand-obsidian'
                              }`}
                            >
                              {fmtINR(v.net_partner_payout, true)}
                            </span>
                          </div>
                          <div className="flex justify-between gap-2 pt-1 border-t border-surface-border">
                            <span className="text-[#6B7280]">Fee+GST</span>
                            <span className="font-bold text-brand-brunswick">
                              {fmtINR(v.platform_fee_total, true)}
                            </span>
                          </div>
                        </td>

                        {/* Bot & Ops Health */}
                        <td className="px-4 py-3.5 align-top min-w-[170px] tabular-nums">
                          <div className="flex items-center gap-1.5 text-brand-obsidian font-semibold">
                            <span>{v.active_pitches_count} Pitches</span>
                            <span
                              className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                                v.waba_token_configured
                                  ? 'bg-[#DCFCE7] text-[#15803D]'
                                  : 'bg-surface-cardMuted text-[#6B7280]'
                              }`}
                            >
                              {v.waba_token_configured ? 'WABA ON' : 'WABA OFF'}
                            </span>
                          </div>
                          <p className="text-[11px] text-[#6B7280] mt-1">
                            Last WA: {fmtIstTimestamp(v.last_whatsapp_booking_at)}
                          </p>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {/* ==================================================================== */}
      {/* 3. VENUE DRILL-DOWN DRAWER                                           */}
      {/* ==================================================================== */}
      {selectedVenue && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`Details for ${selectedVenue.name}`}
          data-testid="venue-drilldown-drawer"
          className="fixed inset-0 z-50 flex justify-end bg-brand-obsidian/45 backdrop-blur-[1px]"
          onClick={(e) => {
            if (e.target === e.currentTarget) {
              setSelectedVenue(null);
              setDrilldown(null);
            }
          }}
        >
          <div className="w-full max-w-2xl h-full bg-surface-card border-l border-surface-border shadow-2xl flex flex-col">
            {/* Drawer Header */}
            <div className="px-5 py-4 border-b border-surface-border flex items-start justify-between gap-3 bg-surface-canvas">
              <div className="space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <h2 className="text-lg font-bold text-brand-obsidian">
                    {selectedVenue.name}
                  </h2>
                  {(() => {
                    const pill = getStatusPillStyle(selectedVenue.status);
                    return (
                      <span
                        className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${pill.bg} ${pill.text}`}
                      >
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${pill.dot}`}
                        />
                        {pill.label}
                      </span>
                    );
                  })()}
                </div>
                <p className="text-xs text-[#6B7280] font-mono">
                  {[selectedVenue.area, selectedVenue.city]
                    .filter(Boolean)
                    .join(', ') || 'Location unset'}{' '}
                  · {selectedVenue.customer_id}
                </p>
              </div>
              <button
                type="button"
                aria-label="Close venue drawer"
                data-testid="close-drilldown-btn"
                onClick={() => {
                  setSelectedVenue(null);
                  setDrilldown(null);
                }}
                className="min-h-[44px] min-w-[44px] rounded-brand-md flex items-center justify-center text-[#4B5563] hover:bg-surface-cardMuted cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Quick Admin Actions Bar */}
            <div className="px-5 py-3 border-b border-surface-border bg-surface-card flex flex-wrap items-center gap-2">
              <button
                type="button"
                data-testid="drawer-toggle-status-btn"
                onClick={() => {
                  const isSuspended = selectedVenue.status === 'SUSPENDED';
                  setPendingStatusAction({
                    venue: selectedVenue,
                    nextStatus: isSuspended ? 'ACTIVE' : 'SUSPENDED',
                    nextActive: isSuspended,
                  });
                }}
                className={`min-h-[44px] px-3.5 rounded-brand-md text-xs font-semibold inline-flex items-center gap-1.5 transition cursor-pointer ${
                  selectedVenue.status === 'SUSPENDED'
                    ? 'bg-action-primary hover:bg-action-primaryHover text-white'
                    : 'bg-action-dangerSoftBg hover:bg-[#FECACA] text-action-danger border border-action-danger/25'
                }`}
              >
                {selectedVenue.status === 'SUSPENDED' ? (
                  <>
                    <PlayCircle className="w-4 h-4" />
                    Activate Venue
                  </>
                ) : (
                  <>
                    <Ban className="w-4 h-4" />
                    Suspend Venue
                  </>
                )}
              </button>

              <button
                type="button"
                data-testid="drawer-adjust-config-btn"
                onClick={() => openConfigModal(selectedVenue)}
                className="min-h-[44px] px-3.5 rounded-brand-md bg-surface-card border border-surface-border hover:bg-surface-cardMuted text-xs font-semibold text-brand-obsidian inline-flex items-center gap-1.5 cursor-pointer"
              >
                <SlidersHorizontal className="w-4 h-4 text-brand-forest" />
                Adjust Advance / Rates
              </button>

              <div className="flex items-center gap-1.5 ml-auto">
                <select
                  aria-label="Billing month"
                  value={billMonth}
                  onChange={(e) => setBillMonth(Number(e.target.value))}
                  className="min-h-[44px] px-2 rounded-brand-md border border-surface-border bg-surface-cardMuted text-xs font-semibold tabular-nums"
                >
                  {Array.from({ length: 12 }, (_, idx) => idx + 1).map((m) => (
                    <option key={m} value={m}>
                      {new Date(2026, m - 1, 1).toLocaleString('en-IN', {
                        month: 'short',
                      })}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Billing year"
                  value={billYear}
                  onChange={(e) => setBillYear(Number(e.target.value))}
                  className="min-h-[44px] px-2 rounded-brand-md border border-surface-border bg-surface-cardMuted text-xs font-semibold tabular-nums"
                >
                  {[defaultYM.year - 1, defaultYM.year, defaultYM.year + 1].map(
                    (y) => (
                      <option key={y} value={y}>
                        {y}
                      </option>
                    )
                  )}
                </select>
                <button
                  type="button"
                  data-testid="drawer-download-billing-csv-btn"
                  disabled={isDownloadingBilling}
                  onClick={() => handleDownloadMonthlyBillingCsv(selectedVenue)}
                  className="min-h-[44px] px-3.5 rounded-brand-md bg-brand-brunswick hover:bg-brand-obsidian text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
                >
                  <FileSpreadsheet className="w-4 h-4" />
                  {isDownloadingBilling ? 'Exporting...' : 'Billing CSV'}
                </button>
              </div>
            </div>

            {/* Drawer Body */}
            <div className="flex-1 overflow-y-auto p-5 space-y-6">
              {drilldownError && (
                <div
                  role="alert"
                  className="p-3.5 rounded-brand-md bg-action-dangerSoftBg border border-action-danger/30 text-[#991B1B] text-xs flex items-center justify-between gap-2"
                >
                  <span>{drilldownError}</span>
                  <button
                    type="button"
                    onClick={() => fetchVenueDrilldown(selectedVenue)}
                    className="font-bold underline cursor-pointer shrink-0"
                  >
                    Retry
                  </button>
                </div>
              )}

              {isLoadingDrilldown && !drilldown ? (
                <div className="space-y-4 animate-pulse">
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    {[0, 1, 2, 3].map((i) => (
                      <div
                        key={i}
                        className="h-20 rounded-brand-md bg-surface-cardMuted"
                      />
                    ))}
                  </div>
                  <div className="h-36 rounded-brand-md bg-surface-cardMuted" />
                  <div className="h-52 rounded-brand-md bg-surface-cardMuted" />
                </div>
              ) : (
                <>
                  {/* Config & Voucher Summary */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 tabular-nums">
                    <div className="p-3.5 rounded-brand-md bg-surface-canvas border border-surface-border">
                      <p className="text-[11px] font-semibold uppercase text-[#6B7280]">
                        Advance / Hr
                      </p>
                      <p
                        data-testid="drawer-advance-per-hour"
                        className="text-lg font-bold text-brand-forest mt-1"
                      >
                        {fmtINR(
                          drilldown?.config.advance_per_hour ??
                            selectedVenue.advance_per_hour
                        )}
                      </p>
                    </div>
                    <div className="p-3.5 rounded-brand-md bg-surface-canvas border border-surface-border">
                      <p className="text-[11px] font-semibold uppercase text-[#6B7280]">
                        Std / Prime
                      </p>
                      <p className="text-sm font-bold text-brand-obsidian mt-1.5">
                        {fmtINR(
                          drilldown?.config.hourly_rate_standard ??
                            selectedVenue.hourly_rate_standard
                        )}{' '}
                        /{' '}
                        {fmtINR(
                          drilldown?.config.hourly_rate_prime ??
                            selectedVenue.hourly_rate_prime
                        )}
                      </p>
                    </div>
                    <div className="p-3.5 rounded-brand-md bg-surface-canvas border border-surface-border">
                      <p className="text-[11px] font-semibold uppercase text-[#6B7280]">
                        Platform Fee
                      </p>
                      <p className="text-sm font-bold text-brand-brunswick mt-1.5">
                        ₹20/hr + 18% GST
                      </p>
                    </div>
                    <div className="p-3.5 rounded-brand-md bg-surface-canvas border border-surface-border">
                      <p className="text-[11px] font-semibold uppercase text-[#6B7280] flex items-center gap-1">
                        <Ticket className="w-3.5 h-3.5 text-brand-forest" />
                        Active Vouchers
                      </p>
                      <p
                        data-testid="drawer-active-vouchers"
                        className="text-lg font-bold text-brand-obsidian mt-1"
                      >
                        {drilldown?.active_vouchers_count ?? 0}
                        <span className="text-xs font-medium text-[#6B7280] ml-1.5">
                          ({fmtINR(drilldown?.active_vouchers_value ?? 0)})
                        </span>
                      </p>
                    </div>
                  </div>

                  {/* Channel Split Cards */}
                  {drilldown && (
                    <div className="space-y-2.5">
                      <h3 className="text-sm font-bold text-brand-obsidian">
                        Channel Split ({drilldown.date_range.start_date} to{' '}
                        {drilldown.date_range.end_date})
                      </h3>
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 tabular-nums">
                        {(['WHATSAPP', 'WEB_PORTAL', 'WALK_IN', 'CRM'] as const).map(
                          (ch) => {
                            const m = drilldown.channel_split[ch] ?? EMPTY_CHANNEL;
                            const badge = getChannelBadge(ch);
                            return (
                              <div
                                key={ch}
                                className="p-3 rounded-brand-md border border-surface-border bg-surface-card space-y-1"
                              >
                                <span
                                  className={`inline-block px-1.5 py-0.5 rounded border text-[10px] font-bold ${badge.cls}`}
                                >
                                  {badge.label}
                                </span>
                                <p className="text-base font-bold text-brand-obsidian">
                                  {m.bookings}{' '}
                                  <span className="text-xs font-medium text-[#6B7280]">
                                    ({fmtHrs(m.hours)})
                                  </span>
                                </p>
                                <p className="text-xs text-[#4B5563]">
                                  {fmtINR(m.gmv)} · {m.pct_bookings}%
                                </p>
                              </div>
                            );
                          }
                        )}
                      </div>
                    </div>
                  )}

                  {/* Pitch-Wise Breakdown */}
                  {drilldown && (
                    <div className="space-y-2.5">
                      <h3 className="text-sm font-bold text-brand-obsidian">
                        Pitch-Wise Breakdown ({drilldown.pitches.length})
                      </h3>
                      {drilldown.pitches.length === 0 ? (
                        <div className="p-4 rounded-brand-md border border-dashed border-surface-border text-xs text-[#6B7280] text-center">
                          No pitches configured for this venue yet.
                        </div>
                      ) : (
                        <div className="overflow-x-auto rounded-brand-md border border-surface-border">
                          <table className="w-full text-left border-collapse text-xs tabular-nums">
                            <thead className="bg-surface-cardMuted text-[#6B7280] text-[10px] uppercase font-semibold">
                              <tr>
                                <th className="px-3 py-2">Pitch</th>
                                <th className="px-3 py-2">Bookings</th>
                                <th className="px-3 py-2">Hours</th>
                                <th className="px-3 py-2">WA / Web / Off</th>
                                <th className="px-3 py-2 text-right">GMV</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-surface-border">
                              {drilldown.pitches.map((p) => (
                                <tr key={p.pitch_id}>
                                  <td className="px-3 py-2.5">
                                    <p className="font-semibold text-brand-obsidian">
                                      {p.name}
                                    </p>
                                    <p className="text-[11px] text-[#6B7280]">
                                      {p.sport} · {p.pitch_type}
                                    </p>
                                  </td>
                                  <td className="px-3 py-2.5 font-semibold">
                                    {p.total_bookings}
                                  </td>
                                  <td className="px-3 py-2.5">
                                    {fmtHrs(p.booked_hours)}
                                  </td>
                                  <td className="px-3 py-2.5 text-[#4B5563]">
                                    {p.whatsapp_bookings} /{' '}
                                    {p.web_portal_bookings} /{' '}
                                    {p.walk_in_bookings + p.crm_bookings}
                                  </td>
                                  <td className="px-3 py-2.5 text-right font-semibold text-brand-obsidian">
                                    {fmtINR(p.gross_revenue)}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Recent 10 Bookings */}
                  {drilldown && (
                    <div className="space-y-2.5">
                      <h3 className="text-sm font-bold text-brand-obsidian">
                        Recent 10 Bookings
                      </h3>
                      {drilldown.recent_bookings.length === 0 ? (
                        <div className="p-4 rounded-brand-md border border-dashed border-surface-border text-xs text-[#6B7280] text-center">
                          No bookings recorded for this venue yet.
                        </div>
                      ) : (
                        <div className="space-y-2">
                          {drilldown.recent_bookings.map((b) => {
                            const chBadge = getChannelBadge(b.booking_channel);
                            return (
                              <div
                                key={b.booking_id}
                                className="p-3 rounded-brand-md border border-surface-border bg-surface-canvas flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs tabular-nums"
                              >
                                <div className="space-y-0.5">
                                  <div className="flex items-center gap-2 flex-wrap">
                                    <span className="font-mono font-bold text-brand-obsidian">
                                      #{b.booking_ref}
                                    </span>
                                    <span
                                      className={`px-1.5 py-0.5 rounded border text-[10px] font-bold ${chBadge.cls}`}
                                    >
                                      {chBadge.label}
                                    </span>
                                    <span className="px-1.5 py-0.5 rounded bg-surface-cardMuted text-[#4B5563] text-[10px] font-semibold">
                                      {b.checkin_status}
                                    </span>
                                  </div>
                                  <p className="text-[#4B5563]">
                                    <strong className="text-brand-obsidian">
                                      {b.customer_name}
                                    </strong>{' '}
                                    ({b.customer_phone_masked}) · {b.pitch_name}{' '}
                                    · {fmtHrs(b.duration_hours)}
                                  </p>
                                  <p className="text-[11px] text-[#6B7280]">
                                    Created {fmtIstTimestamp(b.created_at)}
                                  </p>
                                </div>
                                <div className="text-left sm:text-right shrink-0">
                                  <p className="text-sm font-bold text-brand-obsidian">
                                    {fmtINR(b.total_amount)}
                                  </p>
                                  <p className="text-[11px] text-brand-forest font-semibold">
                                    Adv {fmtINR(b.advance_paid)} · Due{' '}
                                    {fmtINR(b.balance_due)}
                                  </p>
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ==================================================================== */}
      {/* CONFIRMATION MODAL: SUSPEND / ACTIVATE VENUE                         */}
      {/* ==================================================================== */}
      {pendingStatusAction && (
        <div
          role="dialog"
          aria-modal="true"
          data-testid="hq-status-confirm-modal"
          className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-brand-obsidian/55 backdrop-blur-[1px]"
        >
          <div className="max-w-md w-full bg-surface-card border border-surface-border rounded-brand-xl p-6 shadow-xl space-y-4">
            <div className="flex items-start gap-3">
              <div
                className={`w-10 h-10 rounded-brand-md flex items-center justify-center shrink-0 ${
                  pendingStatusAction.nextActive
                    ? 'bg-brand-frost text-brand-forest'
                    : 'bg-action-dangerSoftBg text-action-danger'
                }`}
              >
                {pendingStatusAction.nextActive ? (
                  <PlayCircle className="w-5 h-5" />
                ) : (
                  <AlertTriangle className="w-5 h-5" />
                )}
              </div>
              <div>
                <h3 className="text-base font-bold text-brand-obsidian">
                  {pendingStatusAction.nextActive
                    ? 'Activate Venue Account?'
                    : 'Suspend Venue Account?'}
                </h3>
                <p className="text-sm text-[#4B5563] mt-1">
                  {pendingStatusAction.nextActive
                    ? `Reactivating ${pendingStatusAction.venue.name} will restore owner and staff logins immediately.`
                    : `Suspending ${pendingStatusAction.venue.name} will immediately block all owner, manager, and caretaker logins for this tenant.`}
                </p>
              </div>
            </div>
            <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-surface-border">
              <button
                type="button"
                onClick={() => setPendingStatusAction(null)}
                className="min-h-[44px] px-4 rounded-brand-md border border-surface-border bg-surface-card text-brand-obsidian text-xs font-semibold cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                data-testid="confirm-status-action-btn"
                disabled={isUpdatingStatus}
                onClick={handleConfirmVenueStatus}
                className={`min-h-[44px] px-4 rounded-brand-md text-white text-xs font-semibold cursor-pointer disabled:opacity-60 ${
                  pendingStatusAction.nextActive
                    ? 'bg-action-primary hover:bg-action-primaryHover'
                    : 'bg-action-danger hover:bg-[#B91C1C]'
                }`}
              >
                {isUpdatingStatus
                  ? 'Updating...'
                  : pendingStatusAction.nextActive
                  ? 'Confirm Activate'
                  : 'Confirm Suspend'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ==================================================================== */}
      {/* MODAL: ADJUST PER-TENANT ADVANCE / HOURLY RATE CONFIG                */}
      {/* ==================================================================== */}
      {configModalVenue && (
        <div
          role="dialog"
          aria-modal="true"
          data-testid="hq-config-modal"
          className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-brand-obsidian/55 backdrop-blur-[1px]"
        >
          <form
            onSubmit={handleSaveVenueConfig}
            noValidate
            className="max-w-md w-full bg-surface-card border border-surface-border rounded-brand-xl p-6 shadow-xl space-y-4"
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="text-base font-bold text-brand-obsidian">
                  Adjust Advance &amp; Rates
                </h3>
                <p className="text-xs text-[#6B7280] mt-0.5">
                  {configModalVenue.name} · Universal fee remains ₹20/hr + 18%
                  GST
                </p>
              </div>
              <button
                type="button"
                aria-label="Close config modal"
                onClick={() => setConfigModalVenue(null)}
                className="p-1.5 rounded-brand-sm text-[#6B7280] hover:bg-surface-cardMuted cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {configSaveError && (
              <div className="p-3 rounded-brand-md bg-action-dangerSoftBg border border-action-danger/30 text-xs text-[#991B1B]">
                {configSaveError}
              </div>
            )}

            <div className="space-y-3">
              <div>
                <label
                  htmlFor="cfg-advance-per-hour"
                  className="block text-xs font-semibold text-brand-obsidian mb-1"
                >
                  Advance Token per Hour (₹)
                </label>
                <input
                  id="cfg-advance-per-hour"
                  data-testid="cfg-advance-input"
                  type="number"
                  min={0}
                  max={50000}
                  step="10"
                  value={cfgAdvance}
                  onChange={(e) => setCfgAdvance(e.target.value)}
                  className={`w-full min-h-[44px] px-3 rounded-brand-md border text-sm tabular-nums ${
                    configValidation.errors.advance
                      ? 'border-action-danger'
                      : 'border-surface-border focus:border-brand-forest'
                  }`}
                />
                {configValidation.errors.advance ? (
                  <p className="mt-1 text-xs text-action-danger font-medium">
                    {configValidation.errors.advance}
                  </p>
                ) : (
                  <p className="mt-1 text-xs text-[#15803D] flex items-center gap-1">
                    <Check className="w-3 h-3" /> Syncs across WhatsApp, Portal
                    &amp; Match Pass
                  </p>
                )}
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label
                    htmlFor="cfg-std-rate"
                    className="block text-xs font-semibold text-brand-obsidian mb-1"
                  >
                    Standard Rate (₹/hr)
                  </label>
                  <input
                    id="cfg-std-rate"
                    data-testid="cfg-std-rate-input"
                    type="number"
                    min={1}
                    max={100000}
                    value={cfgStdRate}
                    onChange={(e) => setCfgStdRate(e.target.value)}
                    className={`w-full min-h-[44px] px-3 rounded-brand-md border text-sm tabular-nums ${
                      configValidation.errors.standard
                        ? 'border-action-danger'
                        : 'border-surface-border focus:border-brand-forest'
                    }`}
                  />
                  {configValidation.errors.standard && (
                    <p className="mt-1 text-xs text-action-danger font-medium">
                      {configValidation.errors.standard}
                    </p>
                  )}
                </div>

                <div>
                  <label
                    htmlFor="cfg-prime-rate"
                    className="block text-xs font-semibold text-brand-obsidian mb-1"
                  >
                    Prime Rate (₹/hr)
                  </label>
                  <input
                    id="cfg-prime-rate"
                    data-testid="cfg-prime-rate-input"
                    type="number"
                    min={1}
                    max={100000}
                    value={cfgPrimeRate}
                    onChange={(e) => setCfgPrimeRate(e.target.value)}
                    className={`w-full min-h-[44px] px-3 rounded-brand-md border text-sm tabular-nums ${
                      configValidation.errors.prime
                        ? 'border-action-danger'
                        : 'border-surface-border focus:border-brand-forest'
                    }`}
                  />
                  {configValidation.errors.prime && (
                    <p className="mt-1 text-xs text-action-danger font-medium">
                      {configValidation.errors.prime}
                    </p>
                  )}
                </div>
              </div>
            </div>

            <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-surface-border">
              <button
                type="button"
                onClick={() => setConfigModalVenue(null)}
                className="min-h-[44px] px-4 rounded-brand-md border border-surface-border bg-surface-card text-brand-obsidian text-xs font-semibold cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                data-testid="save-venue-config-btn"
                disabled={isSavingConfig || !configValidation.valid}
                className="min-h-[44px] px-5 rounded-brand-md bg-action-primary hover:bg-action-primaryHover text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
              >
                {isSavingConfig ? 'Saving...' : 'Save Configuration'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};

export default OwnerDashboardView;
