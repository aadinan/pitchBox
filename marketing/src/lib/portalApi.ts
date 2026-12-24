import { SITE_CONFIG } from './config';

export const API_BASE_URL = SITE_CONFIG.apiBaseUrl;

export interface PublicVenue {
  id: string;
  slug: string;
  name: string;
  city: string;
  area: string;
  thumbnail_url: string | null;
  maps_url: string;
  starting_rate: number;
  prime_rate: number;
  advance_per_hour: number;
  active_sports: string[];
  pitch_count: number;
  phone: string;
  rules_markdown?: string | null;
}

export interface PitchSummary {
  id: string;
  name: string;
  sport: string;
  pitch_type: string;
  base_rate: number;
  prime_rate: number;
}

export interface HourlySlot {
  slot_id: string;
  start_time: string;
  end_time: string;
  label: string;
  start_iso: string;
  end_iso: string;
  day_part: 'Morning' | 'Afternoon' | 'Evening' | 'Late Night' | string;
  status: 'AVAILABLE' | 'LOCKED' | 'BOOKED';
  price: number;
  is_peak: boolean;
  is_cross_midnight: boolean;
  is_past: boolean;
  hold_expires_at: string | null;
}

export interface VenueSlotsResponse {
  venue: PublicVenue & {
    hourly_rate_standard: number;
    hourly_rate_prime: number;
  };
  date: string;
  server_time_ist: string;
  selected_court_id: string;
  pitches: PitchSummary[];
  slots: HourlySlot[];
}

export interface CouponPreviewResponse {
  valid: boolean;
  code: string;
  voucher_amount: number;
  discount_amount: number;
  payable_amount: number;
  balance_due: number;
  expires_at: string | null;
  message: string;
}

export interface SlotLockResponse {
  lock_id: string;
  status: string;
  expires_at: string;
  hold_seconds: number;
  court_id: string;
  pitch_name: string;
  venue_id: string;
  venue_slug: string;
  venue_name: string;
  date: string;
  start_times: string[];
  hours: number;
  payment_mode: 'ADVANCE' | 'FULL';
  total_tariff: number;
  advance_per_hour: number;
  platform_fee: number;
  discount_amount: number;
  applied_voucher_code: string | null;
  payable_amount: number;
  balance_due: number;
  cashfree_order_id: string | null;
  payment_session_id: string | null;
  payment_link: string | null;
  cashfree_env: 'sandbox' | 'production';
}

export interface MatchPassPayload {
  booking_id: string;
  booking_ref: string;
  booking_channel: string;
  status: string;
  checkin_status: string;
  venue: {
    id: string;
    slug: string;
    name: string;
    city: string;
    area: string;
    phone: string;
    maps_url: string;
    thumbnail_url: string | null;
  };
  pitch: {
    id: string;
    name: string;
    sport: string;
    pitch_type: string;
  };
  player: {
    name: string;
    phone_masked: string;
  };
  schedule: {
    date: string;
    date_display: string;
    start_time: string;
    end_time: string;
    time_range_ist: string;
    hours: number;
    duration_minutes: number;
  };
  payment: {
    mode: string;
    total_tariff: number;
    discount: number;
    paid_online: number;
    balance_due: number;
    platform_fee: number;
    platform_fee_note: string;
    txn_ref: string | null;
    coupon_code: string | null;
  };
  qr_data_url: string;
  whatsapp_share_url: string;
  confirmed_at: string;
}

export class PortalApiError extends Error {
  status: number;
  isOffline: boolean;
  isTimeout: boolean;

  constructor(
    message: string,
    options: { status?: number; isOffline?: boolean; isTimeout?: boolean } = {}
  ) {
    super(message);
    this.name = 'PortalApiError';
    this.status = options.status ?? 0;
    this.isOffline = options.isOffline ?? false;
    this.isTimeout = options.isTimeout ?? false;
  }
}

async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs = 12000
): Promise<T> {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    throw new PortalApiError(
      'You are offline. Reconnect to the internet to check live slots or lock a pitch.',
      { isOffline: true }
    );
  }

  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...(init.headers || {}),
      },
    });

    const contentType = res.headers.get('content-type') || '';
    const data = contentType.includes('application/json') ? await res.json() : null;

    if (!res.ok) {
      let detail = `Request failed (${res.status}).`;
      if (data && typeof data.detail === 'string') {
        detail = data.detail;
      } else if (data && Array.isArray(data.detail) && data.detail.length > 0) {
        detail = data.detail.map((d: { msg?: string }) => d.msg || '').filter(Boolean).join(' ') || detail;
      }
      throw new PortalApiError(detail, { status: res.status });
    }

    return data as T;
  } catch (err) {
    if (err instanceof PortalApiError) throw err;
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new PortalApiError(
        'The server took longer than expected to respond. No money was deducted — please retry or keep waiting.',
        { isTimeout: true }
      );
    }
    throw new PortalApiError(
      'Could not reach BoxMyPitch servers right now. Check your connection and retry.',
      { isOffline: typeof navigator !== 'undefined' && !navigator.onLine }
    );
  } finally {
    window.clearTimeout(timer);
  }
}

export async function fetchPublicVenues(params: {
  city?: string;
  sport?: string;
  date?: string;
}): Promise<{ venues: PublicVenue[]; total: number; date: string }> {
  const qs = new URLSearchParams();
  if (params.city?.trim()) qs.set('city', params.city.trim());
  if (params.sport && params.sport !== 'All') qs.set('sport', params.sport);
  if (params.date) qs.set('date', params.date);
  const query = qs.toString();
  return apiRequest(`/api/v1/venues${query ? `?${query}` : ''}`);
}

export async function fetchVenueSlots(
  venueIdOrSlug: string,
  params: { courtId?: string; date?: string } = {}
): Promise<VenueSlotsResponse> {
  const qs = new URLSearchParams();
  if (params.courtId) qs.set('court_id', params.courtId);
  if (params.date) qs.set('date', params.date);
  const query = qs.toString();
  return apiRequest(`/api/v1/venues/${encodeURIComponent(venueIdOrSlug)}/slots${query ? `?${query}` : ''}`);
}

export async function previewPortalCoupon(payload: {
  court_id: string;
  date: string;
  start_times: string[];
  payment_mode: 'ADVANCE' | 'FULL';
  coupon_code: string;
  customer_phone?: string;
}): Promise<CouponPreviewResponse> {
  return apiRequest('/api/v1/slots/coupon-preview', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function lockPortalSlots(payload: {
  court_id: string;
  date: string;
  start_times: string[];
  customer_name: string;
  customer_phone: string;
  payment_mode: 'ADVANCE' | 'FULL';
  coupon_code?: string;
}): Promise<SlotLockResponse> {
  return apiRequest('/api/v1/slots/lock', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function releasePortalLock(lockId: string): Promise<void> {
  await apiRequest(`/api/v1/slots/lock/${encodeURIComponent(lockId)}`, {
    method: 'DELETE',
  });
}

export async function verifyPortalBooking(payload: {
  lock_id: string;
  cashfree_order_id?: string | null;
  payment_id?: string | null;
}): Promise<MatchPassPayload> {
  return apiRequest('/api/v1/bookings/verify', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function fetchMatchPass(bookingIdOrRef: string): Promise<MatchPassPayload> {
  return apiRequest(`/api/v1/bookings/${encodeURIComponent(bookingIdOrRef)}`);
}

// ---------------------------------------------------------------------------
// IST Date, Currency & Validation Helpers
// ---------------------------------------------------------------------------

export function getTodayIST(): string {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date());
  const y = parts.find((p) => p.type === 'year')?.value ?? '2026';
  const m = parts.find((p) => p.type === 'month')?.value ?? '01';
  const d = parts.find((p) => p.type === 'day')?.value ?? '01';
  return `${y}-${m}-${d}`;
}

export function addDaysISO(dateStr: string, offset: number): string {
  const [y, m, d] = dateStr.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + offset));
  const yy = dt.getUTCFullYear();
  const mm = String(dt.getUTCMonth() + 1).padStart(2, '0');
  const dd = String(dt.getUTCDate()).padStart(2, '0');
  return `${yy}-${mm}-${dd}`;
}

export function formatShortDateChip(dateStr: string, todayStr: string): {
  top: string;
  day: string;
  month: string;
} {
  const [y, m, d] = dateStr.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d, 12, 0, 0));
  const month = new Intl.DateTimeFormat('en-IN', { month: 'short', timeZone: 'UTC' }).format(dt);
  const weekday = new Intl.DateTimeFormat('en-IN', { weekday: 'short', timeZone: 'UTC' }).format(dt);
  let top = weekday;
  if (dateStr === todayStr) top = 'Today';
  else if (dateStr === addDaysISO(todayStr, 1)) top = 'Tmrw';
  return { top, day: String(d), month };
}

export function formatINR(amount: number): string {
  return `₹${Math.round(amount).toLocaleString('en-IN')}`;
}

export function formatTimeISTNow(): string {
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  }).format(new Date());
}

export function formatCountdown(totalSeconds: number): string {
  const clamped = Math.max(0, Math.floor(totalSeconds));
  const m = Math.floor(clamped / 60);
  const s = clamped % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export function normalizeIndianMobile(raw: string): string {
  const digits = raw.replace(/\D/g, '');
  if (digits.length === 12 && digits.startsWith('91')) return digits.slice(2);
  if (digits.length === 11 && digits.startsWith('0')) return digits.slice(1);
  return digits;
}

export function isValidIndianMobile(raw: string): boolean {
  return /^[6-9]\d{9}$/.test(normalizeIndianMobile(raw));
}
