import React, { useState, useEffect, useCallback, useMemo } from 'react';
import {
  Building2,
  LogOut,
  Search,
  RefreshCw,
  Plus,
  Sliders,
  TrendingUp,
  IndianRupee,
  CheckCircle2,
  PauseCircle,
  Ban,
  Copy,
  Check,
  Download,
  X,
  AlertTriangle,
  KeyRound,
  Sparkles,
  Wifi,
  Activity,
  Clock,
  ChevronDown,
  ChevronRight,
} from 'lucide-react';
import { AuthUser } from '../types/turfbox';
import { formatINR } from '../utils/formatters';
import { OwnerDashboardView } from './OwnerDashboardView';

interface PitchBoxHQViewProps {
  currentUser: AuthUser;
  onSignOut: () => void;
}

type HQTab = 'analytics' | 'directory' | 'onboard' | 'revenue' | 'integrations' | 'observability';

interface BookingEventItem {
  id: number;
  customer_id?: string | null;
  turf_id?: string | null;
  turf_name?: string | null;
  is_demo: boolean;
  booking_ref: string;
  booking_id?: string | null;
  channel: string;
  stage: string;
  status: string;
  error_code?: string | null;
  latency_ms?: number | null;
  payload_json?: Record<string, unknown> | null;
  created_at: string;
}

interface FunnelVenueMetrics {
  turf_id: string;
  turf_name: string;
  customer_id?: string | null;
  is_demo: boolean;
  slot_held: number;
  payment_link_created: number;
  booking_confirmed: number;
  checked_in: number;
  settled: number;
  hold_expired: number;
  hold_to_link_pct: number;
  link_to_paid_pct: number;
  hold_to_paid_pct: number;
  paid_to_checkin_pct: number;
  checkin_to_settled_pct: number;
  hold_dropoff_pct: number;
}

interface FunnelAnalyticsData {
  days: number;
  include_demo: boolean;
  totals: FunnelVenueMetrics;
  venues: FunnelVenueMetrics[];
}

interface ErrorFeedData {
  hours: number;
  include_demo: boolean;
  total_count: number;
  errors: BookingEventItem[];
}

interface TurfSummary {
  id: string;
  name: string;
  phone: string;
  whatsapp_phone_number_id?: string | null;
  waba_token_configured: boolean;
  is_demo: boolean;
}

interface TenantSummary {
  customer_id: string;
  name: string;
  subscription_status: string;
  is_demo: boolean;
  is_active: boolean;
  cashfree_vendor_id?: string | null;
  whatsapp_phone_number_id?: string | null;
  waba_token_configured: boolean;
  turfs: TurfSummary[];
}

interface TenantOnboardResult {
  customer_id: string;
  turf_id: string;
  owner_user_id: string;
  one_time_password: string;
  must_reset_password: boolean;
  is_demo: boolean;
  venue_name: string;
  owner_name: string;
  owner_mobile: string;
}

interface VenueRevenueRow {
  turf_id: string;
  customer_id: string;
  name: string;
  is_demo: boolean;
  booked_hours: number;
  gross_gmv: number;
  platform_fee_earned: number;
  owner_payout_total: number;
  easy_split_status: 'ACTIVE' | 'NOT_CONFIGURED' | string;
}

interface HQRevenueSummary {
  total_gmv: number;
  total_platform_fees: number;
  total_booked_hours: number;
  total_owner_payout: number;
  venues: VenueRevenueRow[];
}

const EMPTY_REVENUE: HQRevenueSummary = {
  total_gmv: 0,
  total_platform_fees: 0,
  total_booked_hours: 0,
  total_owner_payout: 0,
  venues: [],
};

function buildHqHeaders(includeJson = false): Record<string, string> {
  const token =
    typeof localStorage !== 'undefined'
      ? localStorage.getItem('pitchbox_token')
      : null;
  const headers: Record<string, string> = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  if (includeJson) {
    headers['Content-Type'] = 'application/json';
  }
  return headers;
}

export const PitchBoxHQView: React.FC<PitchBoxHQViewProps> = ({
  currentUser,
  onSignOut,
}) => {
  const [activeTab, setActiveTab] = useState<HQTab>('directory');
  const [showDemo, setShowDemo] = useState<boolean>(false);

  const [tenants, setTenants] = useState<TenantSummary[]>([]);
  const [revenueSummary, setRevenueSummary] =
    useState<HQRevenueSummary>(EMPTY_REVENUE);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  // Directory filters
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [updatingTenantId, setUpdatingTenantId] = useState<string | null>(null);
  const [pendingSuspendTenant, setPendingSuspendTenant] =
    useState<TenantSummary | null>(null);

  // Onboarding wizard form state
  const [onboardVenueName, setOnboardVenueName] = useState<string>('');
  const [onboardOwnerName, setOnboardOwnerName] = useState<string>('');
  const [onboardOwnerMobile, setOnboardOwnerMobile] = useState<string>('');
  const [onboardStandardRate, setOnboardStandardRate] = useState<string>('800');
  const [onboardPrimeRate, setOnboardPrimeRate] = useState<string>('1200');
  const [onboardWaPhoneId, setOnboardWaPhoneId] = useState<string>('');
  const [onboardCashfreeVendorId, setOnboardCashfreeVendorId] =
    useState<string>('');
  const [isOnboarding, setIsOnboarding] = useState<boolean>(false);
  const [onboardResult, setOnboardResult] =
    useState<TenantOnboardResult | null>(null);
  const [copiedCreds, setCopiedCreds] = useState<boolean>(false);

  // Integration Settings Drawer / Tab state
  const [integrationTenant, setIntegrationTenant] =
    useState<TenantSummary | null>(null);
  const [isIntegrationDrawerOpen, setIsIntegrationDrawerOpen] =
    useState<boolean>(false);
  const [editWaPhoneId, setEditWaPhoneId] = useState<string>('');
  const [editCashfreeVendorId, setEditCashfreeVendorId] = useState<string>('');
  const [editWabaAccessToken, setEditWabaAccessToken] = useState<string>('');
  const [isSavingIntegrations, setIsSavingIntegrations] =
    useState<boolean>(false);

  // Trace & Funnel observability state
  const [traceQuery, setTraceQuery] = useState<string>('');
  const [traceResult, setTraceResult] = useState<{
    booking_ref: string;
    events: BookingEventItem[];
  } | null>(null);
  const [isLoadingTrace, setIsLoadingTrace] = useState<boolean>(false);
  const [expandedEventIds, setExpandedEventIds] = useState<Record<number, boolean>>({});
  const [funnelDays, setFunnelDays] = useState<number>(30);
  const [funnelData, setFunnelData] = useState<FunnelAnalyticsData | null>(null);
  const [errorFeed, setErrorFeed] = useState<ErrorFeedData | null>(null);
  const [isLoadingObservability, setIsLoadingObservability] = useState<boolean>(false);

  const fetchTenants = useCallback(async (includeDemoFlag: boolean) => {
    const res = await fetch(
      `/api/v1/hq/tenants?include_demo=${includeDemoFlag ? 'true' : 'false'}`,
      {
        headers: buildHqHeaders(false),
      }
    );
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Failed to load tenant directory');
    }
    const data: TenantSummary[] = await res.json();
    setTenants(Array.isArray(data) ? data : []);
  }, []);

  const fetchRevenueSummary = useCallback(async (includeDemoFlag: boolean) => {
    const res = await fetch(
      `/api/v1/hq/revenue-summary?include_demo=${
        includeDemoFlag ? 'true' : 'false'
      }`,
      {
        headers: buildHqHeaders(false),
      }
    );
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Failed to load platform revenue summary');
    }
    const data: HQRevenueSummary = await res.json();
    setRevenueSummary(data || EMPTY_REVENUE);
  }, []);

  const refreshAllData = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      await Promise.all([fetchTenants(showDemo), fetchRevenueSummary(showDemo)]);
    } catch (err: any) {
      setErrorMessage(err?.message || 'Unable to load BoxMyPitch HQ data');
    } finally {
      setIsLoading(false);
    }
  }, [fetchTenants, fetchRevenueSummary, showDemo]);

  useEffect(() => {
    refreshAllData();
  }, [refreshAllData]);

  const fetchObservabilityData = useCallback(
    async (includeDemoFlag: boolean, daysVal: number) => {
      setIsLoadingObservability(true);
      try {
        const [funnelRes, errorsRes] = await Promise.all([
          fetch(
            `/api/v1/hq/events/funnel?days=${daysVal}&include_demo=${
              includeDemoFlag ? 'true' : 'false'
            }`,
            { headers: buildHqHeaders(false) }
          ),
          fetch(
            `/api/v1/hq/events/errors?hours=24&include_demo=${
              includeDemoFlag ? 'true' : 'false'
            }`,
            { headers: buildHqHeaders(false) }
          ),
        ]);
        if (funnelRes.ok) {
          const fData: FunnelAnalyticsData = await funnelRes.json();
          setFunnelData(fData);
        }
        if (errorsRes.ok) {
          const eData: ErrorFeedData = await errorsRes.json();
          setErrorFeed(eData);
        }
      } catch (err) {
        setErrorMessage(
          err instanceof Error ? err.message : 'Failed to load observability feed'
        );
      } finally {
        setIsLoadingObservability(false);
      }
    },
    []
  );

  useEffect(() => {
    if (activeTab === 'observability') {
      fetchObservabilityData(showDemo, funnelDays);
    }
  }, [activeTab, showDemo, funnelDays, fetchObservabilityData]);

  const loadBookingTrace = useCallback(async (rawRef: string) => {
    const cleaned = rawRef.trim().replace(/^#/, '').toUpperCase();
    if (!cleaned) return;
    setTraceQuery(cleaned);
    setIsLoadingTrace(true);
    try {
      const res = await fetch(
        `/api/v1/hq/events/trace/${encodeURIComponent(cleaned)}`,
        { headers: buildHqHeaders(false) }
      );
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to load booking trace');
      }
      const data = await res.json();
      setTraceResult(data);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : 'Failed to load booking trace'
      );
    } finally {
      setIsLoadingTrace(false);
    }
  }, []);

  // Keep selected integration tenant synced with latest tenant list
  useEffect(() => {
    if (tenants.length === 0) return;
    if (!integrationTenant) {
      setIntegrationTenant(tenants[0]);
      setEditWaPhoneId(tenants[0].whatsapp_phone_number_id || '');
      setEditCashfreeVendorId(tenants[0].cashfree_vendor_id || '');
      setEditWabaAccessToken('');
    } else {
      const updated = tenants.find(
        (t) => t.customer_id === integrationTenant.customer_id
      );
      if (updated) {
        setIntegrationTenant(updated);
      }
    }
  }, [tenants, integrationTenant]);

  const openIntegrationEditor = (
    tenant: TenantSummary,
    openAsDrawer: boolean
  ) => {
    setIntegrationTenant(tenant);
    setEditWaPhoneId(tenant.whatsapp_phone_number_id || '');
    setEditCashfreeVendorId(tenant.cashfree_vendor_id || '');
    setEditWabaAccessToken('');
    if (openAsDrawer) {
      setIsIntegrationDrawerOpen(true);
    }
  };

  const filteredTenants = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return tenants.filter((t) => {
      if (
        statusFilter !== 'ALL' &&
        t.subscription_status.toUpperCase() !== statusFilter
      ) {
        return false;
      }
      if (!q) return true;
      const primaryPhone = t.turfs?.[0]?.phone || '';
      return (
        t.name.toLowerCase().includes(q) ||
        t.customer_id.toLowerCase().includes(q) ||
        primaryPhone.toLowerCase().includes(q) ||
        (t.whatsapp_phone_number_id || '').toLowerCase().includes(q) ||
        (t.cashfree_vendor_id || '').toLowerCase().includes(q)
      );
    });
  }, [tenants, searchQuery, statusFilter]);

  const kpiStats = useMemo(() => {
    const liveVenues = tenants.filter((t) => !t.is_demo && t.is_active).length;
    const wabaCount = tenants.filter(
      (t) => Boolean(t.whatsapp_phone_number_id) || t.waba_token_configured
    ).length;
    const splitCount = tenants.filter((t) =>
      Boolean(t.cashfree_vendor_id && t.cashfree_vendor_id.trim())
    ).length;
    const activeIntegrations = tenants.filter(
      (t) =>
        Boolean(t.whatsapp_phone_number_id) ||
        t.waba_token_configured ||
        Boolean(t.cashfree_vendor_id && t.cashfree_vendor_id.trim())
    ).length;

    return {
      liveVenues,
      wabaCount,
      splitCount,
      activeIntegrations,
    };
  }, [tenants]);

  const handleUpdateTenantStatus = async (
    tenant: TenantSummary,
    nextStatus: 'ACTIVE' | 'PAUSED' | 'SUSPENDED',
    nextActive: boolean
  ) => {
    setUpdatingTenantId(tenant.customer_id);
    setErrorMessage(null);
    try {
      const res = await fetch(
        `/api/v1/hq/tenants/${encodeURIComponent(tenant.customer_id)}/status`,
        {
          method: 'PATCH',
          headers: buildHqHeaders(true),
          body: JSON.stringify({
            subscription_status: nextStatus,
            is_active: nextActive,
          }),
        }
      );
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to update tenant status');
      }
      const updated = await res.json();
      setTenants((prev) =>
        prev.map((item) =>
          item.customer_id === tenant.customer_id
            ? {
                ...item,
                subscription_status: updated.subscription_status,
                is_active: updated.is_active,
              }
            : item
        )
      );
      setToastMessage(
        `${tenant.name} status updated to ${updated.subscription_status}.`
      );
    } catch (err: any) {
      setErrorMessage(err?.message || 'Status update failed');
    } finally {
      setUpdatingTenantId(null);
      setPendingSuspendTenant(null);
    }
  };

  const handleOnboardSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!onboardVenueName.trim() || !onboardOwnerMobile.trim()) {
      setErrorMessage('Venue Name and Owner Mobile are required.');
      return;
    }

    setIsOnboarding(true);
    setErrorMessage(null);

    const payload = {
      name: onboardVenueName.trim(),
      turf_name: onboardVenueName.trim(),
      owner_name: onboardOwnerName.trim() || undefined,
      owner_mobile: onboardOwnerMobile.trim(),
      hourly_rate_standard: Number(onboardStandardRate) || 800,
      hourly_rate_prime: Number(onboardPrimeRate) || 1200,
      whatsapp_phone_number_id: onboardWaPhoneId.trim() || null,
      cashfree_vendor_id: onboardCashfreeVendorId.trim() || null,
    };

    try {
      let res = await fetch('/api/v1/hq/tenants/onboard', {
        method: 'POST',
        headers: buildHqHeaders(true),
        body: JSON.stringify(payload),
      });

      // Fallback cleanly to POST /api/v1/hq/tenants if /onboard alias is not mounted
      if (res.status === 404 || res.status === 405) {
        res = await fetch('/api/v1/hq/tenants', {
          method: 'POST',
          headers: buildHqHeaders(true),
          body: JSON.stringify(payload),
        });
      }

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Tenant onboarding failed');
      }

      setOnboardResult({
        customer_id: data.customer_id,
        turf_id: data.turf_id,
        owner_user_id: data.owner_user_id,
        one_time_password: data.one_time_password,
        must_reset_password: Boolean(data.must_reset_password ?? true),
        is_demo: Boolean(data.is_demo ?? false),
        venue_name: onboardVenueName.trim(),
        owner_name: onboardOwnerName.trim() || `${onboardVenueName.trim()} Owner`,
        owner_mobile: onboardOwnerMobile.trim(),
      });
      setCopiedCreds(false);
      setToastMessage(`Onboarded "${onboardVenueName.trim()}" successfully.`);
      await refreshAllData();
    } catch (err: any) {
      setErrorMessage(err?.message || 'Unable to onboard tenant');
    } finally {
      setIsOnboarding(false);
    }
  };

  const handleCopyCredentials = async () => {
    if (!onboardResult) return;
    const text = [
      `BoxMyPitch Venue Onboarding Credentials`,
      `Venue: ${onboardResult.venue_name}`,
      `Customer ID: ${onboardResult.customer_id}`,
      `Turf ID: ${onboardResult.turf_id}`,
      `Owner Name: ${onboardResult.owner_name}`,
      `Login Mobile: ${onboardResult.owner_mobile}`,
      `One-Time Password: ${onboardResult.one_time_password}`,
      `Note: Password reset required on first login.`,
    ].join('\n');

    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
      }
      setCopiedCreds(true);
      setToastMessage('One-time credentials copied to clipboard.');
    } catch {
      setToastMessage('Copy failed — please select and copy credentials manually.');
    }
  };

  const handleSaveIntegrations = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!integrationTenant) return;

    setIsSavingIntegrations(true);
    setErrorMessage(null);

    const payload: Record<string, string | null> = {
      whatsapp_phone_number_id: editWaPhoneId.trim(),
      cashfree_vendor_id: editCashfreeVendorId.trim(),
    };
    // Write-only WABA access token: only send when operator explicitly supplies a new token
    if (editWabaAccessToken.trim()) {
      payload.waba_access_token = editWabaAccessToken.trim();
    }

    try {
      const res = await fetch(
        `/api/v1/hq/tenants/${encodeURIComponent(
          integrationTenant.customer_id
        )}/integrations`,
        {
          method: 'PATCH',
          headers: buildHqHeaders(true),
          body: JSON.stringify(payload),
        }
      );

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Failed to save tenant integrations');
      }

      setTenants((prev) =>
        prev.map((item) =>
          item.customer_id === integrationTenant.customer_id
            ? {
                ...item,
                whatsapp_phone_number_id: data.whatsapp_phone_number_id,
                cashfree_vendor_id: data.cashfree_vendor_id,
                waba_token_configured: Boolean(data.waba_token_configured),
              }
            : item
        )
      );
      setEditWabaAccessToken('');
      setToastMessage(
        `Saved integrations for ${integrationTenant.name}.`
      );
      setIsIntegrationDrawerOpen(false);
      await fetchRevenueSummary(showDemo);
    } catch (err: any) {
      setErrorMessage(err?.message || 'Unable to save integrations');
    } finally {
      setIsSavingIntegrations(false);
    }
  };

  const handleExportRevenueCsv = () => {
    const headers = [
      'Venue,CustomerID,IsDemo,BookedHours,GrossGMV,PitchBoxFeeEarned,OwnerPayoutTotal,EasySplitStatus',
    ];
    const rows = revenueSummary.venues.map((v) =>
      [
        `"${v.name.replace(/"/g, '""')}"`,
        v.customer_id,
        v.is_demo ? 'DEMO' : 'LIVE',
        v.booked_hours,
        v.gross_gmv,
        v.platform_fee_earned,
        v.owner_payout_total,
        v.easy_split_status,
      ].join(',')
    );
    const csvContent = headers.concat(rows).join('\n');

    if (
      typeof window !== 'undefined' &&
      typeof URL.createObjectURL === 'function'
    ) {
      try {
        const blob = new Blob([csvContent], {
          type: 'text/csv;charset=utf-8;',
        });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.setAttribute('download', 'boxmypitch-hq-revenue-summary.csv');
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(url);
      } catch {
        // Fallback for non-browser test environments
      }
    }
    setToastMessage('Exported boxmypitch-hq-revenue-summary.csv.');
  };

  const renderStatusBadge = (statusVal: string) => {
    const upper = (statusVal || '').toUpperCase();
    if (upper === 'ACTIVE') {
      return (
        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
          ACTIVE
        </span>
      );
    }
    if (upper === 'TRIAL') {
      return (
        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-indigo-50 text-indigo-700 border border-indigo-200">
          TRIAL
        </span>
      );
    }
    if (upper === 'PAUSED') {
      return (
        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-50 text-amber-700 border border-amber-200">
          PAUSED
        </span>
      );
    }
    return (
      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-rose-50 text-rose-700 border border-rose-200">
        {upper || 'SUSPENDED'}
      </span>
    );
  };

  const renderEasySplitBadge = (isConfigured: boolean) =>
    isConfigured ? (
      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-teal-50 text-teal-700 border border-teal-200">
        <CheckCircle2 className="w-3 h-3" />
        ACTIVE
      </span>
    ) : (
      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-slate-100 text-slate-600 border border-slate-200">
        NOT_CONFIGURED
      </span>
    );

  const renderIntegrationForm = (inDrawer: boolean) => {
    if (!integrationTenant) {
      return (
        <div className="p-6 text-center text-sm text-slate-500">
          Select a tenant from the directory to configure WhatsApp Cloud API and
          Cashfree Easy Split credentials.
        </div>
      );
    }

    return (
      <form onSubmit={handleSaveIntegrations} className="space-y-5">
        <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between gap-2">
          <div>
            <p className="text-sm font-bold text-slate-900 flex items-center gap-2">
              {integrationTenant.name}
              {integrationTenant.is_demo && (
                <span className="px-2 py-0.5 rounded-full text-[10px] font-extrabold uppercase bg-amber-100 text-amber-800 border border-amber-300">
                  DEMO
                </span>
              )}
            </p>
            <p className="text-xs font-mono text-slate-500 mt-0.5">
              {integrationTenant.customer_id}
            </p>
          </div>
          <span
            data-testid="waba-token-status-pill"
            className={`px-2.5 py-1 rounded-full text-[11px] font-bold border ${
              integrationTenant.waba_token_configured
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-slate-100 text-slate-600 border-slate-200'
            }`}
          >
            {integrationTenant.waba_token_configured
              ? 'WABA Token Configured'
              : 'WABA Token Not Set'}
          </span>
        </div>

        <div>
          <label
            htmlFor={inDrawer ? 'drawer-wa-phone-id' : 'tab-wa-phone-id'}
            className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1.5"
          >
            WhatsApp Phone Number ID
          </label>
          <input
            id={inDrawer ? 'drawer-wa-phone-id' : 'tab-wa-phone-id'}
            data-testid="integration-wa-phone-id"
            type="text"
            value={editWaPhoneId}
            onChange={(e) => setEditWaPhoneId(e.target.value)}
            placeholder="e.g. 109283746501928"
            className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-slate-300 text-sm font-mono text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
          />
        </div>

        <div>
          <label
            htmlFor={inDrawer ? 'drawer-cashfree-vendor' : 'tab-cashfree-vendor'}
            className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1.5"
          >
            Cashfree Easy Split Vendor ID
          </label>
          <input
            id={inDrawer ? 'drawer-cashfree-vendor' : 'tab-cashfree-vendor'}
            data-testid="integration-cashfree-vendor-id"
            type="text"
            value={editCashfreeVendorId}
            onChange={(e) => setEditCashfreeVendorId(e.target.value)}
            placeholder="e.g. VENDOR_ARENA_001"
            className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-slate-300 text-sm font-mono text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
          />
        </div>

        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label
              htmlFor={inDrawer ? 'drawer-waba-token' : 'tab-waba-token'}
              className="block text-xs font-bold uppercase tracking-wider text-slate-700"
            >
              WABA Access Token (Write-Only)
            </label>
            <span className="text-[11px] font-semibold text-indigo-600">
              Encrypted at rest
            </span>
          </div>
          <input
            id={inDrawer ? 'drawer-waba-token' : 'tab-waba-token'}
            data-testid="integration-waba-access-token"
            type="password"
            autoComplete="new-password"
            value={editWabaAccessToken}
            onChange={(e) => setEditWabaAccessToken(e.target.value)}
            placeholder="Paste new Meta Permanent Token (leave blank to keep existing)"
            className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-slate-300 text-sm font-mono text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
          />
          <p className="text-[11px] text-slate-500 mt-1.5">
            Existing tokens are never displayed. Enter a new token only to
            rotate or configure credentials.
          </p>
        </div>

        <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-slate-200">
          {inDrawer && (
            <button
              type="button"
              onClick={() => setIsIntegrationDrawerOpen(false)}
              className="px-4 py-2 rounded-xl border border-slate-300 bg-white text-slate-700 text-xs font-bold hover:bg-slate-50 transition"
            >
              Cancel
            </button>
          )}
          <button
            type="submit"
            data-testid="save-integrations-btn"
            disabled={isSavingIntegrations}
            className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold shadow-sm transition disabled:opacity-60 cursor-pointer"
          >
            {isSavingIntegrations ? 'Saving...' : 'Save Integration Settings'}
          </button>
        </div>
      </form>
    );
  };

  return (
    <div
      data-testid="pitchbox-hq-view"
      className="min-h-screen bg-brand-chalk text-brand-obsidian font-sans"
    >
      {/* Top SaaS Header */}
      <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-surface-border">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div className="flex items-center gap-3">
            <img
              src="/boxmypitch-wordmark.png"
              alt="BoxMyPitch"
              className="h-9 w-auto min-w-[152px] object-contain shrink-0"
            />
            <div className="border-l border-surface-border pl-3">
              <div className="flex items-center gap-2">
                <h1 className="text-sm font-bold tracking-tight text-brand-obsidian">
                  BoxMyPitch HQ
                </h1>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-extrabold uppercase tracking-wider bg-brand-frost text-brand-brunswick border border-brand-forest/20">
                  SUPER ADMIN
                </span>
              </div>
              <p className="text-xs text-slate-500">
                Multi-Tenant SaaS Control Plane &amp; Easy Split Revenue Monitor
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* Show Demo Tenant Toggle */}
            <label
              htmlFor="hq-show-demo-toggle"
              className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-50 border border-slate-200 cursor-pointer select-none"
            >
              <input
                id="hq-show-demo-toggle"
                data-testid="hq-show-demo-toggle"
                type="checkbox"
                checked={showDemo}
                onChange={(e) => setShowDemo(e.target.checked)}
                className="w-4 h-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
              <span className="text-xs font-bold text-slate-700">
                Show Demo Tenant
              </span>
            </label>

            <button
              type="button"
              onClick={refreshAllData}
              disabled={isLoading}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-slate-200 hover:border-slate-300 text-xs font-bold text-slate-700 transition cursor-pointer"
            >
              <RefreshCw
                className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`}
              />
              <span>Refresh</span>
            </button>

            <div className="hidden md:flex items-center gap-2 pl-3 border-l border-slate-200">
              <div className="text-right">
                <p className="text-xs font-bold text-slate-900 leading-tight">
                  {currentUser.name}
                </p>
                <p className="text-[11px] font-mono text-slate-500">
                  {currentUser.mobile}
                </p>
              </div>
            </div>

            <button
              type="button"
              data-testid="hq-signout-btn"
              onClick={onSignOut}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold transition cursor-pointer"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Sign Out</span>
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
        {/* Notifications */}
        {errorMessage && (
          <div
            role="alert"
            data-testid="hq-error-banner"
            className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold flex items-center justify-between gap-2"
          >
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
              <span>{errorMessage}</span>
            </div>
            <button
              type="button"
              onClick={() => setErrorMessage(null)}
              className="text-rose-700 font-bold underline"
            >
              Dismiss
            </button>
          </div>
        )}

        {toastMessage && (
          <div
            role="status"
            data-testid="hq-toast-banner"
            className="p-3.5 rounded-xl bg-teal-50 border border-teal-200 text-teal-900 text-xs font-semibold flex items-center justify-between gap-2"
          >
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-teal-600 shrink-0" />
              <span>{toastMessage}</span>
            </div>
            <button
              type="button"
              onClick={() => setToastMessage(null)}
              className="text-teal-800 font-bold underline"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Top KPI Strip (4 Cards) */}
        <section
          aria-label="Platform KPIs"
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
        >
          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                Total Live Venues
              </span>
              <Building2 className="w-4 h-4 text-indigo-600" />
            </div>
            <p
              data-testid="hq-kpi-live-venues"
              className="text-2xl font-extrabold text-slate-900 mt-2"
            >
              {kpiStats.liveVenues}
            </p>
            <p className="text-xs text-slate-500 mt-1">
              {showDemo
                ? `${tenants.length} total tenants shown (incl. demo)`
                : 'Active production venues (demo excluded)'}
            </p>
          </div>

          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                Total Platform GMV
              </span>
              <TrendingUp className="w-4 h-4 text-teal-600" />
            </div>
            <p
              data-testid="hq-kpi-gmv"
              className="text-2xl font-extrabold text-slate-900 mt-2"
            >
              {formatINR(revenueSummary.total_gmv)}
            </p>
            <p className="text-xs text-slate-500 mt-1">
              {revenueSummary.total_booked_hours.toLocaleString('en-IN')} booked
              hours processed
            </p>
          </div>

          <div className="bg-white border border-indigo-200 rounded-2xl p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase tracking-wider text-indigo-700">
                Total BoxMyPitch Fee Earned
              </span>
              <IndianRupee className="w-4 h-4 text-indigo-600" />
            </div>
            <p
              data-testid="hq-kpi-platform-fees"
              className="text-2xl font-extrabold text-indigo-700 mt-2"
            >
              {formatINR(revenueSummary.total_platform_fees)}
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Flat ₹20/hr uncapped • {showDemo ? 'Demo included' : 'Live only'}
            </p>
          </div>

          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                Active Integrations
              </span>
              <Wifi className="w-4 h-4 text-teal-600" />
            </div>
            <p
              data-testid="hq-kpi-integrations"
              className="text-2xl font-extrabold text-slate-900 mt-2"
            >
              {kpiStats.activeIntegrations}
            </p>
            <p className="text-xs text-slate-500 mt-1">
              {kpiStats.wabaCount} WhatsApp Cloud • {kpiStats.splitCount} Easy
              Split
            </p>
          </div>
        </section>

        {/* Navigation Tabs */}
        <div className="bg-white border border-slate-200 rounded-2xl p-1.5 shadow-sm overflow-x-auto">
          <nav className="flex items-center gap-1 min-w-max">
            <button
              type="button"
              data-testid="hq-tab-analytics"
              onClick={() => setActiveTab('analytics')}
              className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2 transition cursor-pointer ${
                activeTab === 'analytics'
                  ? 'bg-action-primary text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <TrendingUp className="w-3.5 h-3.5" />
              <span>Channel &amp; Venue Analytics</span>
            </button>

            <button
              type="button"
              data-testid="hq-tab-directory"
              onClick={() => setActiveTab('directory')}
              className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2 transition cursor-pointer ${
                activeTab === 'directory'
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <Building2 className="w-3.5 h-3.5" />
              <span>Tenant Directory &amp; Kill Switch</span>
            </button>

            <button
              type="button"
              data-testid="hq-tab-onboard"
              onClick={() => setActiveTab('onboard')}
              className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2 transition cursor-pointer ${
                activeTab === 'onboard'
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <Plus className="w-3.5 h-3.5" />
              <span>1-Click Onboarding Wizard</span>
            </button>

            <button
              type="button"
              data-testid="hq-tab-revenue"
              onClick={() => setActiveTab('revenue')}
              className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2 transition cursor-pointer ${
                activeTab === 'revenue'
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <TrendingUp className="w-3.5 h-3.5" />
              <span>Platform Revenue &amp; Easy Split</span>
            </button>

            <button
              type="button"
              data-testid="hq-tab-integrations"
              onClick={() => setActiveTab('integrations')}
              className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2 transition cursor-pointer ${
                activeTab === 'integrations'
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <Sliders className="w-3.5 h-3.5" />
              <span>Integration Settings</span>
            </button>

            <button
              type="button"
              data-testid="hq-tab-observability"
              onClick={() => setActiveTab('observability')}
              className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2 transition cursor-pointer ${
                activeTab === 'observability'
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <Activity className="w-3.5 h-3.5" />
              <span>Trace &amp; Funnel</span>
            </button>
          </nav>
        </div>

        {/* TAB: Channel & Venue Analytics (Upgraded OwnerDashboardView) */}
        {activeTab === 'analytics' && (
          <OwnerDashboardView
            currentUser={currentUser}
            userRole={currentUser.role}
            onSignOut={onSignOut}
          />
        )}

        {/* TAB (a): Tenant Directory & Kill Switch */}
        {activeTab === 'directory' && (
          <section className="bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden">
            <div className="p-4 sm:p-5 border-b border-slate-200 flex flex-col md:flex-row md:items-center md:justify-between gap-3">
              <div>
                <h2 className="text-base font-extrabold text-slate-900">
                  Tenant Directory &amp; Subscription Kill Switch
                </h2>
                <p className="text-xs text-slate-500">
                  Control venue access, WhatsApp routing, and Cashfree Easy
                  Split status in real time.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2.5">
                <div className="relative">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    data-testid="hq-directory-search"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search venue, customer ID, mobile..."
                    className="pl-9 pr-3 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs font-medium text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500 w-60"
                  />
                </div>

                <select
                  aria-label="Filter by subscription status"
                  data-testid="hq-directory-status-filter"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs font-bold text-slate-700 focus:outline-none focus:ring-2 focus:ring-indigo-500/30"
                >
                  <option value="ALL">All Statuses</option>
                  <option value="ACTIVE">ACTIVE</option>
                  <option value="TRIAL">TRIAL</option>
                  <option value="PAUSED">PAUSED</option>
                  <option value="SUSPENDED">SUSPENDED</option>
                </select>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead className="bg-slate-50 text-slate-500 text-[10px] font-bold uppercase tracking-wider border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Venue Name</th>
                    <th className="px-4 py-3">Customer ID</th>
                    <th className="px-4 py-3">City / Mobile</th>
                    <th className="px-4 py-3">Subscription</th>
                    <th className="px-4 py-3">WABA Phone Number ID</th>
                    <th className="px-4 py-3">Easy Split</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 text-xs">
                  {filteredTenants.length === 0 ? (
                    <tr>
                      <td
                        colSpan={7}
                        className="px-4 py-10 text-center text-slate-500 font-medium"
                      >
                        No tenants match the current filter.
                        {!showDemo && (
                          <span>
                            {' '}
                            Enable &ldquo;Show Demo Tenant&rdquo; above to
                            inspect demo records.
                          </span>
                        )}
                      </td>
                    </tr>
                  ) : (
                    filteredTenants.map((tenant) => {
                      const primaryTurf = tenant.turfs?.[0];
                      const hasEasySplit = Boolean(
                        tenant.cashfree_vendor_id &&
                          tenant.cashfree_vendor_id.trim()
                      );
                      const isBusy = updatingTenantId === tenant.customer_id;

                      return (
                        <tr
                          key={tenant.customer_id}
                          data-testid={`tenant-row-${tenant.customer_id}`}
                          className="hover:bg-slate-50/70 transition"
                        >
                          <td className="px-4 py-3.5">
                            <div className="flex items-center gap-2 flex-wrap">
                              <span className="font-bold text-slate-900">
                                {tenant.name}
                              </span>
                              {tenant.is_demo && (
                                <span
                                  data-testid="demo-badge"
                                  className="px-2 py-0.5 rounded-full text-[10px] font-extrabold uppercase bg-amber-100 text-amber-800 border border-amber-300"
                                >
                                  DEMO BADGE
                                </span>
                              )}
                            </div>
                            {primaryTurf && primaryTurf.name !== tenant.name && (
                              <p className="text-[11px] text-slate-500 mt-0.5">
                                Turf: {primaryTurf.name}
                              </p>
                            )}
                          </td>
                          <td className="px-4 py-3.5 font-mono text-slate-600">
                            {tenant.customer_id}
                          </td>
                          <td className="px-4 py-3.5 text-slate-700 font-medium">
                            {primaryTurf?.phone || '—'}
                          </td>
                          <td className="px-4 py-3.5">
                            {renderStatusBadge(tenant.subscription_status)}
                          </td>
                          <td className="px-4 py-3.5">
                            <div className="space-y-1">
                              <span className="font-mono text-slate-700 block">
                                {tenant.whatsapp_phone_number_id || '—'}
                              </span>
                              {tenant.waba_token_configured && (
                                <span className="inline-flex items-center gap-1 text-[10px] font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 rounded">
                                  <KeyRound className="w-2.5 h-2.5" />
                                  Token Configured
                                </span>
                              )}
                            </div>
                          </td>
                          <td className="px-4 py-3.5">
                            {renderEasySplitBadge(hasEasySplit)}
                          </td>
                          <td className="px-4 py-3.5">
                            <div className="flex items-center justify-end gap-1.5 flex-wrap">
                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() =>
                                  handleUpdateTenantStatus(
                                    tenant,
                                    'ACTIVE',
                                    true
                                  )
                                }
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-200 font-bold text-[11px] transition disabled:opacity-50 cursor-pointer"
                              >
                                <CheckCircle2 className="w-3 h-3" />
                                Activate
                              </button>

                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() =>
                                  handleUpdateTenantStatus(
                                    tenant,
                                    'PAUSED',
                                    true
                                  )
                                }
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-50 hover:bg-amber-100 text-amber-700 border border-amber-200 font-bold text-[11px] transition disabled:opacity-50 cursor-pointer"
                              >
                                <PauseCircle className="w-3 h-3" />
                                Pause
                              </button>

                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() => setPendingSuspendTenant(tenant)}
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 font-bold text-[11px] transition disabled:opacity-50 cursor-pointer"
                              >
                                <Ban className="w-3 h-3" />
                                Suspend
                              </button>

                              <button
                                type="button"
                                onClick={() =>
                                  openIntegrationEditor(tenant, true)
                                }
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 font-bold text-[11px] transition cursor-pointer"
                              >
                                <Sliders className="w-3 h-3" />
                                Configure Integrations
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {/* TAB (b): 1-Click Onboarding Wizard */}
        {activeTab === 'onboard' && (
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-7 bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
              <div className="mb-5">
                <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-teal-50 text-teal-700 border border-teal-200 text-[11px] font-bold mb-2">
                  <Sparkles className="w-3.5 h-3.5" />
                  Atomic Tenant Provisioning
                </div>
                <h2 className="text-lg font-extrabold text-slate-900">
                  1-Click Venue Onboarding Wizard
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Creates Customer, Default Turf, 3 Pitches, Escrow Balance, and
                  Owner Staff Account with a one-time password.
                </p>
              </div>

              <form onSubmit={handleOnboardSubmit} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label
                      htmlFor="onboard-venue-name"
                      className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1"
                    >
                      Venue Name *
                    </label>
                    <input
                      id="onboard-venue-name"
                      data-testid="onboard-venue-name"
                      type="text"
                      required
                      value={onboardVenueName}
                      onChange={(e) => setOnboardVenueName(e.target.value)}
                      placeholder="e.g. KickOff Arena Indiranagar"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="onboard-owner-name"
                      className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1"
                    >
                      Owner Name
                    </label>
                    <input
                      id="onboard-owner-name"
                      data-testid="onboard-owner-name"
                      type="text"
                      value={onboardOwnerName}
                      onChange={(e) => setOnboardOwnerName(e.target.value)}
                      placeholder="e.g. Karthik Shetty"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <label
                      htmlFor="onboard-owner-mobile"
                      className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1"
                    >
                      Owner Mobile *
                    </label>
                    <input
                      id="onboard-owner-mobile"
                      data-testid="onboard-owner-mobile"
                      type="tel"
                      required
                      value={onboardOwnerMobile}
                      onChange={(e) => setOnboardOwnerMobile(e.target.value)}
                      placeholder="e.g. 9876501234"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-sm font-mono text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="onboard-standard-rate"
                      className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1"
                    >
                      Standard Rate (₹/hr)
                    </label>
                    <input
                      id="onboard-standard-rate"
                      data-testid="onboard-standard-rate"
                      type="number"
                      min={100}
                      value={onboardStandardRate}
                      onChange={(e) => setOnboardStandardRate(e.target.value)}
                      className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-sm font-mono text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="onboard-prime-rate"
                      className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1"
                    >
                      Prime Rate (₹/hr)
                    </label>
                    <input
                      id="onboard-prime-rate"
                      data-testid="onboard-prime-rate"
                      type="number"
                      min={100}
                      value={onboardPrimeRate}
                      onChange={(e) => setOnboardPrimeRate(e.target.value)}
                      className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-sm font-mono text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-slate-100">
                  <div>
                    <label
                      htmlFor="onboard-wa-id"
                      className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1"
                    >
                      WhatsApp Phone Number ID (Optional)
                    </label>
                    <input
                      id="onboard-wa-id"
                      data-testid="onboard-wa-phone-id"
                      type="text"
                      value={onboardWaPhoneId}
                      onChange={(e) => setOnboardWaPhoneId(e.target.value)}
                      placeholder="Meta WABA Phone Number ID"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-sm font-mono text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="onboard-cashfree-vendor"
                      className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1"
                    >
                      Cashfree Vendor ID (Optional)
                    </label>
                    <input
                      id="onboard-cashfree-vendor"
                      data-testid="onboard-cashfree-vendor-id"
                      type="text"
                      value={onboardCashfreeVendorId}
                      onChange={(e) =>
                        setOnboardCashfreeVendorId(e.target.value)
                      }
                      placeholder="Easy Split Vendor ID"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-sm font-mono text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
                    />
                  </div>
                </div>

                <div className="pt-2">
                  <button
                    type="submit"
                    data-testid="onboard-submit-btn"
                    disabled={isOnboarding}
                    className="w-full sm:w-auto px-6 py-3 rounded-xl bg-gradient-to-r from-indigo-600 to-teal-600 hover:from-indigo-700 hover:to-teal-700 text-white text-xs font-bold shadow-sm transition disabled:opacity-60 cursor-pointer"
                  >
                    {isOnboarding
                      ? 'Provisioning Venue...'
                      : 'Provision Venue & Generate Credentials'}
                  </button>
                </div>
              </form>
            </div>

            {/* One-Time Credentials & Setup Summary Card */}
            <div className="lg:col-span-5">
              {onboardResult ? (
                <div
                  data-testid="onboard-credentials-card"
                  className="bg-white border-2 border-teal-500 rounded-2xl p-6 shadow-sm space-y-4"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-extrabold uppercase bg-teal-50 text-teal-700 border border-teal-200">
                        <CheckCircle2 className="w-3 h-3" />
                        Venue Ready
                      </span>
                      <h3 className="text-base font-extrabold text-slate-900 mt-1.5">
                        One-Time Credentials &amp; Setup Summary
                      </h3>
                    </div>
                  </div>

                  <div className="space-y-2.5 text-xs bg-slate-50 border border-slate-200 rounded-xl p-4">
                    <div className="flex justify-between gap-2">
                      <span className="text-slate-500 font-semibold">Venue</span>
                      <span className="font-bold text-slate-900">
                        {onboardResult.venue_name}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-slate-500 font-semibold">
                        Customer ID
                      </span>
                      <span className="font-mono font-bold text-slate-900">
                        {onboardResult.customer_id}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-slate-500 font-semibold">
                        Turf ID
                      </span>
                      <span className="font-mono font-bold text-slate-900 truncate max-w-[200px]">
                        {onboardResult.turf_id}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-slate-500 font-semibold">
                        Owner Login Mobile
                      </span>
                      <span className="font-mono font-bold text-slate-900">
                        {onboardResult.owner_mobile}
                      </span>
                    </div>
                    <div className="pt-2 mt-2 border-t border-slate-200 flex items-center justify-between gap-2">
                      <span className="text-slate-700 font-bold">
                        One-Time Password
                      </span>
                      <span
                        data-testid="onboard-otp-value"
                        className="px-2.5 py-1 rounded-lg bg-indigo-50 border border-indigo-200 font-mono text-sm font-extrabold text-indigo-700 select-all"
                      >
                        {onboardResult.one_time_password}
                      </span>
                    </div>
                  </div>

                  <p className="text-[11px] text-amber-700 bg-amber-50 border border-amber-200 rounded-xl p-3 font-medium">
                    Share this one-time password securely with the venue owner.
                    They will be prompted to set a permanent password on first
                    sign-in.
                  </p>

                  <div className="flex flex-wrap items-center gap-2.5">
                    <button
                      type="button"
                      data-testid="copy-credentials-btn"
                      onClick={handleCopyCredentials}
                      className="flex-1 inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold transition cursor-pointer"
                    >
                      {copiedCreds ? (
                        <>
                          <Check className="w-3.5 h-3.5" />
                          <span>Copied!</span>
                        </>
                      ) : (
                        <>
                          <Copy className="w-3.5 h-3.5" />
                          <span>Copy Credentials</span>
                        </>
                      )}
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        setOnboardResult(null);
                        setOnboardVenueName('');
                        setOnboardOwnerName('');
                        setOnboardOwnerMobile('');
                        setOnboardWaPhoneId('');
                        setOnboardCashfreeVendorId('');
                      }}
                      className="px-4 py-2.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-bold transition cursor-pointer"
                    >
                      Onboard Another
                    </button>
                  </div>
                </div>
              ) : (
                <div className="bg-white border border-dashed border-slate-300 rounded-2xl p-6 text-center space-y-2">
                  <KeyRound className="w-8 h-8 text-indigo-400 mx-auto" />
                  <h3 className="text-sm font-bold text-slate-800">
                    Credentials Summary Card
                  </h3>
                  <p className="text-xs text-slate-500">
                    Complete the wizard to provision a live tenant. The
                    one-time password and tenant identifiers will appear here
                    immediately after provisioning.
                  </p>
                </div>
              )}
            </div>
          </section>
        )}

        {/* TAB (c): Platform Revenue & Easy Split Payouts */}
        {activeTab === 'revenue' && (
          <section className="bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden">
            <div className="p-4 sm:p-5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div>
                <h2 className="text-base font-extrabold text-slate-900">
                  Platform Revenue &amp; Easy Split Payouts
                </h2>
                <p className="text-xs text-slate-500">
                  Uncapped ₹20/hr platform fee reconciliation across{' '}
                  {showDemo ? 'all venues (including demo)' : 'live venues only'}.
                </p>
              </div>

              <button
                type="button"
                data-testid="hq-export-revenue-csv-btn"
                onClick={handleExportRevenueCsv}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold shadow-sm transition cursor-pointer self-start sm:self-auto"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Export CSV</span>
              </button>
            </div>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 p-4 bg-slate-50 border-b border-slate-200">
              <div className="bg-white border border-slate-200 rounded-xl p-3">
                <p className="text-[10px] font-bold uppercase text-slate-500">
                  Total Booked Hours
                </p>
                <p className="text-lg font-extrabold text-slate-900 mt-0.5">
                  {revenueSummary.total_booked_hours.toLocaleString('en-IN')} hrs
                </p>
              </div>
              <div className="bg-white border border-slate-200 rounded-xl p-3">
                <p className="text-[10px] font-bold uppercase text-slate-500">
                  Gross GMV
                </p>
                <p className="text-lg font-extrabold text-slate-900 mt-0.5">
                  {formatINR(revenueSummary.total_gmv)}
                </p>
              </div>
              <div className="bg-white border border-indigo-200 rounded-xl p-3">
                <p className="text-[10px] font-bold uppercase text-indigo-700">
                  BoxMyPitch Fee (₹20/hr Uncapped)
                </p>
                <p className="text-lg font-extrabold text-indigo-700 mt-0.5">
                  {formatINR(revenueSummary.total_platform_fees)}
                </p>
              </div>
              <div className="bg-white border border-teal-200 rounded-xl p-3">
                <p className="text-[10px] font-bold uppercase text-teal-700">
                  Owner Payout Total
                </p>
                <p className="text-lg font-extrabold text-teal-700 mt-0.5">
                  {formatINR(revenueSummary.total_owner_payout)}
                </p>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead className="bg-slate-50 text-slate-500 text-[10px] font-bold uppercase tracking-wider border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Venue</th>
                    <th className="px-4 py-3">Booked Hours</th>
                    <th className="px-4 py-3">Gross GMV</th>
                    <th className="px-4 py-3">
                      BoxMyPitch Fee Earned (₹20/hr Uncapped)
                    </th>
                    <th className="px-4 py-3">Owner Payout Total</th>
                    <th className="px-4 py-3">Easy Split Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 text-xs">
                  {revenueSummary.venues.length === 0 ? (
                    <tr>
                      <td
                        colSpan={6}
                        className="px-4 py-10 text-center text-slate-500 font-medium"
                      >
                        No venue revenue data available for the current filter.
                      </td>
                    </tr>
                  ) : (
                    revenueSummary.venues.map((venue) => (
                      <tr key={venue.turf_id} className="hover:bg-slate-50/70">
                        <td className="px-4 py-3.5 font-bold text-slate-900">
                          <div className="flex items-center gap-2">
                            <span>{venue.name}</span>
                            {venue.is_demo && (
                              <span className="px-2 py-0.5 rounded-full text-[10px] font-extrabold uppercase bg-amber-100 text-amber-800 border border-amber-300">
                                DEMO
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-4 py-3.5 font-mono text-slate-700">
                          {venue.booked_hours} hrs
                        </td>
                        <td className="px-4 py-3.5 font-semibold text-slate-900">
                          {formatINR(venue.gross_gmv)}
                        </td>
                        <td className="px-4 py-3.5 font-extrabold text-indigo-700">
                          {formatINR(venue.platform_fee_earned)}
                        </td>
                        <td className="px-4 py-3.5 font-bold text-teal-700">
                          {formatINR(venue.owner_payout_total)}
                        </td>
                        <td className="px-4 py-3.5">
                          {renderEasySplitBadge(
                            venue.easy_split_status === 'ACTIVE'
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {/* TAB (d): Integration Settings */}
        {activeTab === 'integrations' && (
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-4 bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden">
              <div className="p-4 border-b border-slate-200">
                <h2 className="text-sm font-extrabold text-slate-900">
                  Select Tenant
                </h2>
                <p className="text-xs text-slate-500">
                  Choose a venue to manage WhatsApp Cloud API &amp; Cashfree
                  Easy Split.
                </p>
              </div>
              <div className="divide-y divide-slate-100 max-h-[420px] overflow-y-auto">
                {tenants.length === 0 ? (
                  <p className="p-4 text-xs text-slate-500">
                    No tenants available.
                  </p>
                ) : (
                  tenants.map((t) => {
                    const isSelected =
                      integrationTenant?.customer_id === t.customer_id;
                    return (
                      <button
                        key={t.customer_id}
                        type="button"
                        onClick={() => openIntegrationEditor(t, false)}
                        className={`w-full text-left px-4 py-3 transition flex items-center justify-between gap-2 cursor-pointer ${
                          isSelected
                            ? 'bg-indigo-50/80 border-l-4 border-indigo-600'
                            : 'hover:bg-slate-50'
                        }`}
                      >
                        <div className="min-w-0">
                          <p className="text-xs font-bold text-slate-900 truncate flex items-center gap-1.5">
                            <span>{t.name}</span>
                            {t.is_demo && (
                              <span className="px-1.5 py-0.2 rounded text-[9px] font-extrabold bg-amber-100 text-amber-800">
                                DEMO
                              </span>
                            )}
                          </p>
                          <p className="text-[11px] font-mono text-slate-500 truncate">
                            {t.customer_id}
                          </p>
                        </div>
                        <span
                          className={`w-2.5 h-2.5 rounded-full shrink-0 ${
                            t.waba_token_configured && t.cashfree_vendor_id
                              ? 'bg-emerald-500'
                              : 'bg-slate-300'
                          }`}
                        />
                      </button>
                    );
                  })
                )}
              </div>
            </div>

            <div className="lg:col-span-8 bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
              <div className="mb-4">
                <h2 className="text-base font-extrabold text-slate-900">
                  Tenant Integration Credentials
                </h2>
                <p className="text-xs text-slate-500">
                  Configure per-tenant Meta WhatsApp Cloud API credentials and
                  Cashfree Easy Split vendor routing.
                </p>
              </div>
              {renderIntegrationForm(false)}
            </div>
          </section>
        )}

        {/* TAB (e): Trace & Funnel Observability */}
        {activeTab === 'observability' && (
          <section className="space-y-6" data-testid="hq-observability-panel">
            {/* 1-Click Booking Trace */}
            <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-4">
                <div>
                  <h2 className="text-base font-extrabold text-slate-900">
                    1-Click Booking Trace
                  </h2>
                  <p className="text-xs text-slate-500">
                    Inspect chronological pipeline events, latency, and payloads by{' '}
                    <code className="font-mono text-indigo-600">booking_ref</code>.
                  </p>
                </div>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    loadBookingTrace(traceQuery);
                  }}
                  className="flex items-center gap-2"
                >
                  <div className="relative">
                    <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      value={traceQuery}
                      onChange={(e) => setTraceQuery(e.target.value)}
                      placeholder="e.g. PB-42AFB4"
                      data-testid="hq-trace-search-input"
                      className="pl-9 pr-3 py-2 text-xs font-mono border border-slate-200 rounded-xl bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500 w-48 sm:w-56"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={isLoadingTrace || !traceQuery.trim()}
                    data-testid="hq-trace-search-btn"
                    className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white text-xs font-bold transition cursor-pointer"
                  >
                    {isLoadingTrace ? 'Tracing...' : 'Trace'}
                  </button>
                </form>
              </div>

              {traceResult ? (
                traceResult.events.length === 0 ? (
                  <div className="py-8 text-center text-xs text-slate-500 border border-dashed border-slate-200 rounded-xl">
                    No events recorded for{' '}
                    <span className="font-mono font-bold text-slate-700">
                      #{traceResult.booking_ref}
                    </span>
                    .
                  </div>
                ) : (
                  <div className="relative pl-6 border-l-2 border-slate-200 space-y-4 mt-4">
                    {traceResult.events.map((ev) => {
                      const isExpanded = Boolean(expandedEventIds[ev.id]);
                      const statusStyle =
                        ev.status === 'OK'
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          : ev.status === 'FAILED'
                            ? 'bg-rose-50 text-rose-700 border-rose-200'
                            : ev.status === 'EXPIRED'
                              ? 'bg-amber-50 text-amber-700 border-amber-200'
                              : 'bg-slate-100 text-slate-700 border-slate-200';
                      const dotColor =
                        ev.status === 'OK'
                          ? 'bg-emerald-500'
                          : ev.status === 'FAILED'
                            ? 'bg-rose-500'
                            : ev.status === 'EXPIRED'
                              ? 'bg-amber-500'
                              : 'bg-slate-400';

                      return (
                        <div
                          key={ev.id}
                          className="relative bg-slate-50 border border-slate-200 rounded-xl p-3.5"
                        >
                          <span
                            className={`absolute -left-[31px] top-4 w-3 h-3 rounded-full border-2 border-white shadow-sm ${dotColor}`}
                          />
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="text-xs font-extrabold text-slate-900 font-mono">
                                {ev.stage}
                              </span>
                              <span
                                className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${statusStyle}`}
                              >
                                {ev.status}
                              </span>
                              <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200">
                                {ev.channel}
                              </span>
                              {ev.error_code && (
                                <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-rose-100 text-rose-800">
                                  {ev.error_code}
                                </span>
                              )}
                            </div>
                            <div className="flex items-center gap-3 text-[11px] text-slate-500">
                              {ev.latency_ms != null && (
                                <span className="inline-flex items-center gap-1 font-mono text-slate-600">
                                  <Clock className="w-3 h-3" />
                                  {ev.latency_ms}ms
                                </span>
                              )}
                              <span>
                                {ev.created_at
                                  ? new Date(ev.created_at).toLocaleString()
                                  : ''}
                              </span>
                            </div>
                          </div>

                          {ev.payload_json && (
                            <div className="mt-2">
                              <button
                                type="button"
                                onClick={() =>
                                  setExpandedEventIds((prev) => ({
                                    ...prev,
                                    [ev.id]: !prev[ev.id],
                                  }))
                                }
                                className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-600 hover:text-indigo-800 cursor-pointer"
                              >
                                {isExpanded ? (
                                  <ChevronDown className="w-3.5 h-3.5" />
                                ) : (
                                  <ChevronRight className="w-3.5 h-3.5" />
                                )}
                                <span>
                                  {isExpanded ? 'Hide payload' : 'Inspect payload'}
                                </span>
                              </button>
                              {isExpanded && (
                                <pre className="mt-2 p-2.5 rounded-lg bg-slate-900 text-slate-100 text-[11px] font-mono overflow-x-auto">
                                  {JSON.stringify(ev.payload_json, null, 2)}
                                </pre>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )
              ) : (
                <div className="py-6 text-center text-xs text-slate-500 border border-dashed border-slate-200 rounded-xl">
                  Enter a booking reference above or click any failed event below to
                  open its trace.
                </div>
              )}
            </div>

            {/* Per-Turf Conversion Funnel + 24-Hour Error Alert Feed */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <div className="lg:col-span-7 bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                  <div>
                    <h2 className="text-base font-extrabold text-slate-900">
                      Per-Turf Conversion Funnel
                    </h2>
                    <p className="text-xs text-slate-500">
                      Hold → Payment Link → Paid → Check-in → Settled (last{' '}
                      {funnelDays} days)
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <select
                      value={funnelDays}
                      onChange={(e) => setFunnelDays(Number(e.target.value))}
                      aria-label="Funnel window days"
                      className="text-xs font-semibold border border-slate-200 rounded-xl px-3 py-1.5 bg-slate-50 text-slate-700"
                    >
                      <option value={7}>Last 7 days</option>
                      <option value={30}>Last 30 days</option>
                      <option value={90}>Last 90 days</option>
                    </select>
                    <button
                      type="button"
                      onClick={() => fetchObservabilityData(showDemo, funnelDays)}
                      className="p-1.5 rounded-xl border border-slate-200 text-slate-500 hover:text-slate-800 hover:bg-slate-50 cursor-pointer"
                      title="Refresh funnel & error feed"
                    >
                      <RefreshCw
                        className={`w-4 h-4 ${
                          isLoadingObservability ? 'animate-spin' : ''
                        }`}
                      />
                    </button>
                  </div>
                </div>

                {funnelData && (
                  <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 mb-4">
                    {[
                      { label: 'Held', val: funnelData.totals.slot_held, cls: 'text-slate-900' },
                      {
                        label: 'Link',
                        val: funnelData.totals.payment_link_created,
                        cls: 'text-indigo-700',
                      },
                      {
                        label: 'Paid',
                        val: funnelData.totals.booking_confirmed,
                        cls: 'text-emerald-700',
                      },
                      {
                        label: 'Check-in',
                        val: funnelData.totals.checked_in,
                        cls: 'text-sky-700',
                      },
                      {
                        label: 'Settled',
                        val: funnelData.totals.settled,
                        cls: 'text-teal-700',
                      },
                      {
                        label: 'Expired',
                        val: funnelData.totals.hold_expired,
                        cls: 'text-amber-700',
                      },
                    ].map((stat) => (
                      <div
                        key={stat.label}
                        className="bg-slate-50 border border-slate-200 rounded-xl p-2.5 text-center"
                      >
                        <div className="text-[10px] font-bold uppercase text-slate-500">
                          {stat.label}
                        </div>
                        <div className={`text-base font-extrabold ${stat.cls}`}>
                          {stat.val}
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-[11px] uppercase text-slate-500">
                        <th className="py-2 pr-3 font-bold">Venue</th>
                        <th className="py-2 px-2 font-bold text-right">Held</th>
                        <th className="py-2 px-2 font-bold text-right">Paid</th>
                        <th className="py-2 px-2 font-bold text-right">Check-in</th>
                        <th className="py-2 px-2 font-bold text-right">Hold→Paid</th>
                        <th className="py-2 pl-2 font-bold text-right">Drop-off</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {!funnelData || funnelData.venues.length === 0 ? (
                        <tr>
                          <td
                            colSpan={6}
                            className="py-6 text-center text-slate-500"
                          >
                            No funnel events in this window.
                          </td>
                        </tr>
                      ) : (
                        funnelData.venues.map((v) => (
                          <tr key={v.turf_id} className="hover:bg-slate-50/70">
                            <td className="py-2.5 pr-3">
                              <div className="font-bold text-slate-900 flex items-center gap-1.5">
                                <span>{v.turf_name}</span>
                                {v.is_demo && (
                                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-bold">
                                    DEMO
                                  </span>
                                )}
                              </div>
                              <div className="w-full h-1.5 bg-slate-100 rounded-full mt-1 overflow-hidden">
                                <div
                                  className="h-full bg-emerald-500 rounded-full"
                                  style={{ width: `${v.hold_to_paid_pct}%` }}
                                />
                              </div>
                            </td>
                            <td className="py-2.5 px-2 text-right font-semibold text-slate-700">
                              {v.slot_held}
                            </td>
                            <td className="py-2.5 px-2 text-right font-semibold text-emerald-700">
                              {v.booking_confirmed}
                            </td>
                            <td className="py-2.5 px-2 text-right font-semibold text-sky-700">
                              {v.checked_in}
                            </td>
                            <td className="py-2.5 px-2 text-right font-bold text-slate-900">
                              {v.hold_to_paid_pct}%
                            </td>
                            <td className="py-2.5 pl-2 text-right font-semibold text-amber-700">
                              {v.hold_dropoff_pct}%
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="lg:col-span-5 bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h2 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4 text-rose-600" />
                      <span>24-Hour Error Alert Feed</span>
                    </h2>
                    <p className="text-xs text-slate-500">
                      Click any booking ref to inspect its full trace.
                    </p>
                  </div>
                  <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-rose-50 text-rose-700 border border-rose-200">
                    {errorFeed?.total_count ?? 0} failed
                  </span>
                </div>

                <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
                  {!errorFeed || errorFeed.errors.length === 0 ? (
                    <div className="py-8 text-center text-xs text-slate-500 border border-dashed border-slate-200 rounded-xl">
                      No failed events in the last 24 hours.
                    </div>
                  ) : (
                    errorFeed.errors.map((errEv) => (
                      <div
                        key={errEv.id}
                        className="p-3 rounded-xl border border-rose-200 bg-rose-50/40 hover:bg-rose-50 transition"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <button
                            type="button"
                            onClick={() => loadBookingTrace(errEv.booking_ref)}
                            data-testid={`hq-error-ref-${errEv.booking_ref}`}
                            className="font-mono text-xs font-extrabold text-indigo-700 hover:underline cursor-pointer"
                          >
                            #{errEv.booking_ref}
                          </button>
                          <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-rose-100 text-rose-800">
                            {errEv.error_code || 'FAILED'}
                          </span>
                        </div>
                        <div className="mt-1 flex items-center justify-between text-[11px] text-slate-600">
                          <span className="font-semibold">
                            {errEv.stage} · {errEv.channel}
                          </span>
                          <span>
                            {errEv.created_at
                              ? new Date(errEv.created_at).toLocaleTimeString()
                              : ''}
                          </span>
                        </div>
                        {errEv.turf_name && (
                          <div className="mt-0.5 text-[11px] text-slate-500">
                            {errEv.turf_name}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </section>
        )}
      </main>

      {/* Slide-Over Drawer for Configure Integrations */}
      {isIntegrationDrawerOpen && integrationTenant && (
        <div
          role="dialog"
          aria-modal="true"
          data-testid="hq-integrations-drawer"
          className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[1px]"
        >
          <div className="w-full max-w-md bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col">
            <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h2 className="text-base font-extrabold text-slate-900">
                  Configure Integrations
                </h2>
                <p className="text-xs text-slate-500">
                  WhatsApp Cloud API &amp; Cashfree Easy Split
                </p>
              </div>
              <button
                type="button"
                aria-label="Close integrations drawer"
                onClick={() => setIsIntegrationDrawerOpen(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-5 overflow-y-auto flex-1">
              {renderIntegrationForm(true)}
            </div>
          </div>
        </div>
      )}

      {/* Confirmation Modal for SUSPEND Kill Switch */}
      {pendingSuspendTenant && (
        <div
          role="dialog"
          aria-modal="true"
          data-testid="hq-suspend-confirm-modal"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-[1px]"
        >
          <div className="max-w-md w-full bg-white border border-slate-200 rounded-2xl shadow-xl p-6 space-y-4">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-rose-100 text-rose-600 flex items-center justify-center shrink-0">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-extrabold text-slate-900">
                  Suspend Tenant Access?
                </h3>
                <p className="text-xs text-slate-600 mt-1">
                  Suspending{' '}
                  <span className="font-bold text-slate-900">
                    {pendingSuspendTenant.name}
                  </span>{' '}
                  ({pendingSuspendTenant.customer_id}) will immediately disable
                  the subscription and block all staff logins for this venue.
                </p>
              </div>
            </div>

            <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setPendingSuspendTenant(null)}
                className="px-4 py-2 rounded-xl border border-slate-300 bg-white text-slate-700 text-xs font-bold hover:bg-slate-50 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                data-testid="confirm-suspend-btn"
                onClick={() =>
                  handleUpdateTenantStatus(
                    pendingSuspendTenant,
                    'SUSPENDED',
                    false
                  )
                }
                className="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold shadow-sm cursor-pointer"
              >
                Confirm Suspend
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default PitchBoxHQView;
