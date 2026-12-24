import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  Lock,
  ShieldCheck,
  Tag,
  X,
} from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import {
  CouponPreviewResponse,
  HourlySlot,
  PitchSummary,
  PortalApiError,
  PublicVenue,
  SlotLockResponse,
  formatCountdown,
  formatINR,
  isValidIndianMobile,
  lockPortalSlots,
  normalizeIndianMobile,
  previewPortalCoupon,
  releasePortalLock,
  verifyPortalBooking,
} from '../../lib/portalApi';
import {
  FieldValidationHint,
  OfflineStatusPill,
  PortalErrorAlert,
  SlowNetworkBanner,
} from './PortalStates';

interface CheckoutDrawerProps {
  isOpen: boolean;
  venue: PublicVenue;
  pitch: PitchSummary;
  date: string;
  selectedSlots: HourlySlot[];
  onClose: () => void;
  onSlotReleased: () => void;
}

const DRAFT_STORAGE_KEY = 'bmp_portal_checkout_draft_v1';

interface CashfreeCheckoutInstance {
  checkout: (opts: { paymentSessionId: string; redirectTarget?: string }) => Promise<{
    error?: { code?: string; message?: string };
    redirect?: boolean;
    paymentDetails?: { paymentMessage?: string };
  }>;
}

declare global {
  interface Window {
    Cashfree?: (config: { mode: 'sandbox' | 'production' }) => CashfreeCheckoutInstance;
  }
}

const cashfreeInstanceCache: Partial<Record<'sandbox' | 'production', CashfreeCheckoutInstance>> = {};

function loadCashfreeSdk(): Promise<boolean> {
  if (typeof window === 'undefined') return Promise.resolve(false);
  if (window.Cashfree) return Promise.resolve(true);

  return new Promise((resolve) => {
    const existing = document.querySelector('script[data-cashfree-sdk="v3"]');
    if (existing) {
      existing.addEventListener('load', () => resolve(Boolean(window.Cashfree)));
      existing.addEventListener('error', () => resolve(false));
      return;
    }
    const script = document.createElement('script');
    script.src = 'https://sdk.cashfree.com/js/v3/cashfree.js';
    script.async = true;
    script.dataset.cashfreeSdk = 'v3';
    script.onload = () => resolve(Boolean(window.Cashfree));
    script.onerror = () => resolve(false);
    document.head.appendChild(script);
  });
}

function getCashfreeInstance(mode: 'sandbox' | 'production'): CashfreeCheckoutInstance | null {
  if (typeof window === 'undefined' || !window.Cashfree) return null;
  if (!cashfreeInstanceCache[mode]) {
    cashfreeInstanceCache[mode] = window.Cashfree({ mode });
  }
  return cashfreeInstanceCache[mode] ?? null;
}

export function CheckoutDrawer({
  isOpen,
  venue,
  pitch,
  date,
  selectedSlots,
  onClose,
  onSlotReleased,
}: CheckoutDrawerProps) {
  const navigate = useNavigate();

  const [playerName, setPlayerName] = useState('');
  const [playerPhone, setPlayerPhone] = useState('');
  const [acceptedTerms, setAcceptedTerms] = useState(true);
  const [paymentMode, setPaymentMode] = useState<'ADVANCE' | 'FULL'>('ADVANCE');

  const [couponInput, setCouponInput] = useState('');
  const [couponPreview, setCouponPreview] = useState<CouponPreviewResponse | null>(null);
  const [couponError, setCouponError] = useState<string | null>(null);
  const [couponLoading, setCouponLoading] = useState(false);

  const [lockData, setLockData] = useState<SlotLockResponse | null>(null);
  const [remainingSeconds, setRemainingSeconds] = useState<number>(300);
  const [touched, setTouched] = useState<{ name?: boolean; phone?: boolean; terms?: boolean }>({});

  const [submitting, setSubmitting] = useState(false);
  const [slowStage, setSlowStage] = useState<number | null>(null);
  const [slowTimedOut, setSlowTimedOut] = useState(false);
  const [errorState, setErrorState] = useState<{
    title: string;
    reason: string;
    safetyNote: string;
  } | null>(null);
  const [isOffline, setIsOffline] = useState(
    typeof navigator !== 'undefined' ? !navigator.onLine : false
  );
  const [releasing, setReleasing] = useState(false);

  const slowTimerRef = useRef<number | null>(null);
  const timeoutTimerRef = useRef<number | null>(null);

  // Restore saved player draft (without login)
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(DRAFT_STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved) as { name?: string; phone?: string };
        if (parsed.name) setPlayerName(parsed.name);
        if (parsed.phone) setPlayerPhone(parsed.phone);
      }
    } catch {
      // Ignore storage failures
    }
  }, []);

  // Save draft locally
  useEffect(() => {
    try {
      window.localStorage.setItem(
        DRAFT_STORAGE_KEY,
        JSON.stringify({ name: playerName, phone: playerPhone })
      );
    } catch {
      // Ignore storage failures
    }
  }, [playerName, playerPhone]);

  // Monitor online/offline status
  useEffect(() => {
    const onOnline = () => setIsOffline(false);
    const onOffline = () => setIsOffline(true);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, []);

  // Preload Cashfree JS v3 SDK once on mount so checkout opens instantly
  useEffect(() => {
    void loadCashfreeSdk();
  }, []);

  // Reset error & coupon when reopened with fresh slots
  useEffect(() => {
    if (isOpen) {
      setErrorState(null);
      setSlowStage(null);
      setSlowTimedOut(false);
    }
  }, [isOpen]);

  // Synced 5:00 countdown strictly to server expires_at
  useEffect(() => {
    if (!lockData) return;
    const targetMs = new Date(lockData.expires_at).getTime();
    const tick = () => {
      const diff = Math.max(0, Math.floor((targetMs - Date.now()) / 1000));
      setRemainingSeconds(diff);
    };
    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, [lockData]);

  // Clean timers on unmount
  useEffect(() => {
    return () => {
      if (slowTimerRef.current) window.clearTimeout(slowTimerRef.current);
      if (timeoutTimerRef.current) window.clearTimeout(timeoutTimerRef.current);
    };
  }, []);

  const hours = selectedSlots.length;
  const totalTariff = useMemo(
    () => selectedSlots.reduce((sum, s) => sum + s.price, 0),
    [selectedSlots]
  );
  const advanceAmount = useMemo(
    () => Math.min(totalTariff, Math.max(0, venue.advance_per_hour) * hours),
    [totalTariff, venue.advance_per_hour, hours]
  );
  const basePayable = paymentMode === 'FULL' ? totalTariff : advanceAmount;
  const appliedDiscount = lockData
    ? lockData.discount_amount
    : couponPreview
    ? Math.min(couponPreview.voucher_amount, basePayable)
    : 0;
  const payableAmount = lockData
    ? lockData.payable_amount
    : Math.max(0, basePayable - appliedDiscount);
  const balanceDue = lockData
    ? lockData.balance_due
    : Math.max(0, totalTariff - appliedDiscount - payableAmount);
  const platformFee = hours * 20;

  const isExpired = Boolean(lockData && remainingSeconds <= 0);

  const trimmedName = playerName.trim();
  const nameError =
    touched.name && trimmedName.length < 2
      ? 'Enter your full name (at least 2 characters).'
      : null;
  const nameValid = trimmedName.length >= 2 ? 'Looks good' : null;

  const phoneDigits = normalizeIndianMobile(playerPhone);
  const phoneError =
    touched.phone && !isValidIndianMobile(playerPhone)
      ? 'Enter a 10-digit Indian mobile number (e.g., 9876543210).'
      : null;
  const phoneValid = isValidIndianMobile(playerPhone)
    ? 'Valid mobile number'
    : null;

  const termsError =
    touched.terms && !acceptedTerms
      ? 'Accept the 3-tier cancellation & booking terms to continue.'
      : null;

  const clearSlowTimers = () => {
    if (slowTimerRef.current) {
      window.clearTimeout(slowTimerRef.current);
      slowTimerRef.current = null;
    }
    if (timeoutTimerRef.current) {
      window.clearTimeout(timeoutTimerRef.current);
      timeoutTimerRef.current = null;
    }
  };

  const handleApplyCoupon = async () => {
    const code = couponInput.trim().toUpperCase();
    if (!code) {
      setCouponError('Enter a voucher or coupon code first.');
      return;
    }
    setCouponLoading(true);
    setCouponError(null);
    try {
      const res = await previewPortalCoupon({
        court_id: pitch.id,
        date,
        start_times: selectedSlots.map((s) => s.start_time),
        payment_mode: paymentMode,
        coupon_code: code,
        customer_phone: isValidIndianMobile(playerPhone) ? phoneDigits : undefined,
      });
      setCouponPreview(res);
    } catch (err) {
      setCouponPreview(null);
      setCouponError(
        err instanceof PortalApiError
          ? err.message
          : 'Could not validate this code. Your slot selection is unchanged.'
      );
    } finally {
      setCouponLoading(false);
    }
  };

  const handleReleaseAndClose = async () => {
    if (lockData) {
      setReleasing(true);
      try {
        await releasePortalLock(lockData.lock_id);
        onSlotReleased();
      } catch {
        // Still close drawer; server will auto-release on 5:00 expiry
      } finally {
        setReleasing(false);
        setLockData(null);
      }
    }
    setErrorState(null);
    onClose();
  };

  const handleLockSlots = async () => {
    setTouched({ name: true, phone: true, terms: true });
    if (trimmedName.length < 2 || !isValidIndianMobile(playerPhone) || !acceptedTerms) {
      return;
    }

    setSubmitting(true);
    setErrorState(null);
    setSlowTimedOut(false);
    setSlowStage(0);

    slowTimerRef.current = window.setTimeout(() => setSlowStage(1), 2500);
    timeoutTimerRef.current = window.setTimeout(() => {
      setSlowStage(2);
      setSlowTimedOut(true);
    }, 10000);

    try {
      const res = await lockPortalSlots({
        court_id: pitch.id,
        date,
        start_times: selectedSlots.map((s) => s.start_time),
        customer_name: trimmedName,
        customer_phone: phoneDigits,
        payment_mode: paymentMode,
        coupon_code: couponPreview?.code || (couponInput.trim() || undefined),
      });
      setLockData(res);
      setRemainingSeconds(res.hold_seconds || 300);
      setSlowStage(null);
      setSlowTimedOut(false);
      onSlotReleased();
    } catch (err) {
      const msg =
        err instanceof PortalApiError
          ? err.message
          : 'Unable to lock selected slots right now.';
      setErrorState({
        title: err instanceof PortalApiError && err.status === 409 ? 'Slot no longer available' : 'Could not start hold',
        reason: msg,
        safetyNote: 'No money was deducted. Choose another open slot or retry.',
      });
      setSlowStage(null);
      setSlowTimedOut(false);
    } finally {
      clearSlowTimers();
      setSubmitting(false);
    }
  };

  const handleProceedToCashfree = async () => {
    if (!lockData || isExpired) return;
    setSubmitting(true);
    setErrorState(null);
    setSlowTimedOut(false);
    setSlowStage(1);

    timeoutTimerRef.current = window.setTimeout(() => {
      setSlowStage(2);
      setSlowTimedOut(true);
    }, 10000);

    try {
      // Zero payable (fully covered by 90-day voucher) — verify immediately
      if (lockData.payable_amount <= 0) {
        const pass = await verifyPortalBooking({ lock_id: lockData.lock_id });
        navigate(`/bookings/${encodeURIComponent(pass.booking_ref.replace('#', ''))}`, {
          state: { matchPass: pass },
        });
        return;
      }

      const sessionId = lockData.payment_session_id || '';
      const isMockSession = sessionId.startsWith('session_mock_');

      if (!isMockSession && sessionId) {
        const sdkLoaded = await loadCashfreeSdk();
        const mode: 'sandbox' | 'production' =
          lockData.cashfree_env === 'production' ? 'production' : 'sandbox';
        const cf = sdkLoaded ? getCashfreeInstance(mode) : null;
        if (cf) {
          const result = await cf.checkout({
            paymentSessionId: sessionId,
            redirectTarget: '_modal',
          });
          // State 1: Cashfree redirected the window; MatchPassPage verifies on return_url
          if (result.redirect) {
            return;
          }
          // State 2: User closed modal or checkout returned an error code
          if (result.error) {
            const isDismissed =
              result.error.code === 'user_cancelled' ||
              result.error.code === 'payment_aborted';
            setErrorState({
              title: isDismissed
                ? 'Checkout closed before payment'
                : 'Cashfree checkout was interrupted',
              reason: isDismissed
                ? 'You closed the payment window before finishing UPI payment.'
                : result.error.message || 'Payment could not be completed.',
              safetyNote: `No money was confirmed. Your slot is still held for ${formatCountdown(remainingSeconds)}.`,
            });
            return;
          }
          // State 3: Modal finished with paymentDetails — always verify server-side
          if (result.paymentDetails) {
            const pass = await verifyPortalBooking({
              lock_id: lockData.lock_id,
              cashfree_order_id: lockData.cashfree_order_id,
            });
            navigate(`/bookings/${encodeURIComponent(pass.booking_ref.replace('#', ''))}`, {
              state: { matchPass: pass },
            });
            return;
          }
          // Fallback: check backend status rather than assuming failure or success
          const pass = await verifyPortalBooking({
            lock_id: lockData.lock_id,
            cashfree_order_id: lockData.cashfree_order_id,
          });
          navigate(`/bookings/${encodeURIComponent(pass.booking_ref.replace('#', ''))}`, {
            state: { matchPass: pass },
          });
          return;
        }
      }

      // Redirect fallback to hosted Cashfree payment link (never upi://pay)
      if (lockData.payment_link && !isMockSession) {
        window.location.href = lockData.payment_link;
        return;
      }

      // In local/sandbox mock environments, surface explicit verify button/message
      setErrorState({
        title: 'Cashfree sandbox order created',
        reason: `Order ${lockData.cashfree_order_id || lockData.lock_id} is ready in ${lockData.cashfree_env.toUpperCase()} mode. Complete payment in Cashfree or verify once paid.`,
        safetyNote: `Your slot hold is active for ${formatCountdown(remainingSeconds)}. No money has been charged automatically.`,
      });
    } catch (err) {
      setErrorState({
        title: 'Could not reach Cashfree to confirm payment',
        reason:
          err instanceof PortalApiError
            ? err.message
            : 'Connection error while starting checkout.',
        safetyNote: `If money was deducted, our webhook confirms it automatically. Hold remaining: ${formatCountdown(remainingSeconds)}.`,
      });
    } finally {
      clearSlowTimers();
      setSlowStage(null);
      setSlowTimedOut(false);
      setSubmitting(false);
    }
  };

  const handleRetryVerify = async () => {
    if (!lockData) return;
    setSubmitting(true);
    setErrorState(null);
    try {
      const pass = await verifyPortalBooking({
        lock_id: lockData.lock_id,
        cashfree_order_id: lockData.cashfree_order_id,
      });
      navigate(`/bookings/${encodeURIComponent(pass.booking_ref.replace('#', ''))}`, {
        state: { matchPass: pass },
      });
    } catch (err) {
      setErrorState({
        title: 'Payment not confirmed yet',
        reason:
          err instanceof PortalApiError
            ? err.message
            : 'We could not verify payment with Cashfree yet.',
        safetyNote: isExpired
          ? 'Your 5-minute hold expired. If UPI deducted funds, a 90-day Store Credit Voucher is issued automatically.'
          : `No duplicate booking will be created. Hold remaining: ${formatCountdown(remainingSeconds)}.`,
      });
    } finally {
      setSubmitting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-labelledby="checkout-drawer-title"
    >
      <div
        className="animate-backdrop-in fixed inset-0 bg-brand-obsidian/50 backdrop-blur-[2px]"
        onClick={handleReleaseAndClose}
        aria-hidden="true"
      />

      <aside className="animate-panel-in relative z-10 flex h-full w-full max-w-lg flex-col bg-brand-chalk shadow-apple-lg">
        {/* Sticky Drawer Header */}
        <div className="flex items-center justify-between border-b border-surface-border bg-white px-5 py-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={handleReleaseAndClose}
              disabled={releasing}
              className="btn-tactile inline-flex h-11 w-11 items-center justify-center rounded-brand-md border border-surface-border bg-white text-brand-obsidian hover:bg-surface-cardMuted disabled:opacity-60"
              aria-label="Back and release slot hold"
            >
              <ArrowLeft className="h-4.5 w-4.5" aria-hidden="true" />
            </button>
            <div>
              <h2
                id="checkout-drawer-title"
                className="text-base font-bold text-brand-obsidian"
              >
                {lockData ? 'Complete Payment' : 'Lock & Pay Online'}
              </h2>
              <p className="text-xs text-slate-500">
                {venue.name} · {pitch.name}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleReleaseAndClose}
            disabled={releasing}
            className="btn-tactile inline-flex h-11 w-11 items-center justify-center rounded-brand-md text-slate-500 hover:bg-surface-cardMuted hover:text-brand-obsidian"
            aria-label="Close checkout drawer"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 space-y-5 overflow-y-auto px-5 py-5">
          {isOffline && <OfflineStatusPill />}

          {/* Live 5:00 Hold Countdown Banner */}
          {lockData && (
            <div
              className={`rounded-brand-lg border p-4 ${
                isExpired
                  ? 'border-red-200 bg-red-50'
                  : remainingSeconds <= 60
                  ? 'border-amber-300 bg-amber-50'
                  : 'border-emerald-200 bg-brand-frost/70'
              }`}
            >
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  {isExpired ? (
                    <Clock className="h-5 w-5 text-action-danger" aria-hidden="true" />
                  ) : (
                    <Lock className="h-5 w-5 text-brand-forest" aria-hidden="true" />
                  )}
                  <div>
                    <p
                      className={`text-sm font-semibold ${
                        isExpired ? 'text-action-danger' : 'text-brand-brunswick'
                      }`}
                    >
                      {isExpired
                        ? '5-minute hold expired'
                        : 'Slots locked exclusively for you'}
                    </p>
                    <p className="text-xs text-slate-600">
                      {isExpired
                        ? 'Release and pick a fresh time slot to continue.'
                        : 'Pay before the timer hits 00:00 to confirm your Match Pass.'}
                    </p>
                  </div>
                </div>
                <span
                  className={`tabular-nums rounded-brand-md px-3 py-1.5 font-mono text-lg font-bold ${
                    isExpired
                      ? 'bg-red-100 text-action-danger'
                      : remainingSeconds <= 60
                      ? 'bg-amber-100 text-amber-900'
                      : 'bg-white text-brand-brunswick shadow-apple-sm'
                  }`}
                >
                  {formatCountdown(remainingSeconds)}
                </span>
              </div>
            </div>
          )}

          {/* Selected Slots Summary */}
          <div className="rounded-brand-lg border border-surface-border bg-white p-4 shadow-apple-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Selected Schedule (IST)
              </span>
              <span className="tabular-nums rounded-full bg-brand-frost px-2.5 py-0.5 text-xs font-semibold text-brand-brunswick">
                {hours} {hours === 1 ? 'hr' : 'hrs'}
              </span>
            </div>
            <p className="mt-1.5 text-sm font-semibold text-brand-obsidian">{date}</p>
            <div className="mt-2.5 flex flex-wrap gap-2">
              {selectedSlots.map((slot) => (
                <span
                  key={slot.slot_id}
                  className="tabular-nums inline-flex items-center gap-1.5 rounded-brand-sm border border-surface-border bg-surface-cardMuted px-2.5 py-1 text-xs font-medium text-brand-obsidian"
                >
                  {slot.label}
                  <span className="text-slate-500">· {formatINR(slot.price)}</span>
                </span>
              ))}
            </div>
          </div>

          {/* Payment Mode Toggle (Advance vs Full) */}
          <div className="space-y-2.5">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
              Choose Payment Option
            </p>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              <button
                type="button"
                disabled={Boolean(lockData)}
                onClick={() => {
                  setPaymentMode('ADVANCE');
                  setCouponPreview(null);
                }}
                className={`btn-tactile flex min-h-[76px] flex-col items-start justify-between rounded-brand-lg border p-3.5 text-left transition-colors disabled:opacity-70 ${
                  paymentMode === 'ADVANCE'
                    ? 'border-brand-forest bg-brand-frost/60 ring-1 ring-brand-forest'
                    : 'border-surface-border bg-white hover:border-slate-300'
                }`}
              >
                <div className="flex w-full items-center justify-between">
                  <span className="text-sm font-semibold text-brand-obsidian">
                    Advance Token
                  </span>
                  {paymentMode === 'ADVANCE' && (
                    <CheckCircle2 className="h-4 w-4 text-brand-forest" aria-hidden="true" />
                  )}
                </div>
                <span className="tabular-nums mt-1 text-xs text-slate-600">
                  {formatINR(venue.advance_per_hour)}/hr now · Balance at turf
                </span>
              </button>

              <button
                type="button"
                disabled={Boolean(lockData)}
                onClick={() => {
                  setPaymentMode('FULL');
                  setCouponPreview(null);
                }}
                className={`btn-tactile flex min-h-[76px] flex-col items-start justify-between rounded-brand-lg border p-3.5 text-left transition-colors disabled:opacity-70 ${
                  paymentMode === 'FULL'
                    ? 'border-brand-forest bg-brand-frost/60 ring-1 ring-brand-forest'
                    : 'border-surface-border bg-white hover:border-slate-300'
                }`}
              >
                <div className="flex w-full items-center justify-between">
                  <span className="text-sm font-semibold text-brand-obsidian">
                    Pay 100% Online
                  </span>
                  {paymentMode === 'FULL' && (
                    <CheckCircle2 className="h-4 w-4 text-brand-forest" aria-hidden="true" />
                  )}
                </div>
                <span className="tabular-nums mt-1 text-xs text-slate-600">
                  {formatINR(totalTariff)} total · Zero due at venue
                </span>
              </button>
            </div>
          </div>

          {/* Player Details (No login required) */}
          {!lockData && (
            <div className="space-y-4 rounded-brand-lg border border-surface-border bg-white p-4 shadow-apple-sm">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Player Details (No Login Required)
              </p>

              <div>
                <label
                  htmlFor="portal-player-name"
                  className="block text-sm font-medium text-brand-obsidian"
                >
                  Player Name
                </label>
                <input
                  id="portal-player-name"
                  type="text"
                  value={playerName}
                  onChange={(e) => {
                    setPlayerName(e.target.value);
                    setTouched((t) => ({ ...t, name: true }));
                  }}
                  placeholder="e.g., Rahul Nair"
                  autoComplete="name"
                  className="mt-1.5 h-11 w-full rounded-brand-md border border-surface-border bg-white px-3.5 text-sm text-brand-obsidian placeholder:text-slate-400 focus:border-brand-forest focus:outline-none focus:ring-2 focus:ring-brand-forest/20"
                />
                <FieldValidationHint
                  error={nameError}
                  validText={touched.name ? nameValid : null}
                  helperText={!touched.name ? 'Shown on your Match Pass at check-in.' : undefined}
                />
              </div>

              <div>
                <label
                  htmlFor="portal-player-phone"
                  className="block text-sm font-medium text-brand-obsidian"
                >
                  10-Digit Mobile Number
                </label>
                <div className="mt-1.5 flex">
                  <span className="inline-flex h-11 items-center rounded-l-brand-md border border-r-0 border-surface-border bg-surface-cardMuted px-3 text-sm font-medium text-slate-600">
                    +91
                  </span>
                  <input
                    id="portal-player-phone"
                    type="tel"
                    inputMode="numeric"
                    maxLength={12}
                    value={playerPhone}
                    onChange={(e) => {
                      setPlayerPhone(e.target.value);
                      setTouched((t) => ({ ...t, phone: true }));
                    }}
                    placeholder="9876543210"
                    autoComplete="tel-national"
                    className="tabular-nums h-11 w-full rounded-r-brand-md border border-surface-border bg-white px-3.5 text-sm text-brand-obsidian placeholder:text-slate-400 focus:border-brand-forest focus:outline-none focus:ring-2 focus:ring-brand-forest/20"
                  />
                </div>
                <FieldValidationHint
                  error={phoneError}
                  validText={touched.phone ? phoneValid : null}
                  helperText={
                    !touched.phone
                      ? 'Used for your Match Pass & 90-day cancellation voucher.'
                      : undefined
                  }
                />
              </div>

              {/* Coupon / Store Credit Voucher */}
              <div>
                <label
                  htmlFor="portal-coupon-code"
                  className="block text-sm font-medium text-brand-obsidian"
                >
                  Coupon or 90-Day Credit Voucher (Optional)
                </label>
                <div className="mt-1.5 flex gap-2">
                  <div className="relative flex-1">
                    <Tag
                      className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                      aria-hidden="true"
                    />
                    <input
                      id="portal-coupon-code"
                      type="text"
                      value={couponInput}
                      onChange={(e) => {
                        setCouponInput(e.target.value.toUpperCase());
                        setCouponError(null);
                      }}
                      placeholder="e.g., CREDIT80"
                      className="h-11 w-full rounded-brand-md border border-surface-border bg-white pl-9 pr-3 font-mono text-sm uppercase text-brand-obsidian placeholder:font-sans placeholder:normal-case placeholder:text-slate-400 focus:border-brand-forest focus:outline-none focus:ring-2 focus:ring-brand-forest/20"
                    />
                  </div>
                  <button
                    type="button"
                    disabled={couponLoading || !couponInput.trim()}
                    onClick={handleApplyCoupon}
                    className="btn-tactile inline-flex h-11 min-w-[84px] items-center justify-center rounded-brand-md border border-surface-border bg-white px-4 text-sm font-semibold text-brand-forest hover:bg-brand-frost/50 disabled:opacity-50"
                  >
                    {couponLoading ? 'Checking…' : 'Apply'}
                  </button>
                </div>
                <FieldValidationHint
                  error={couponError}
                  validText={couponPreview ? couponPreview.message : null}
                />
              </div>

              {/* Terms Acceptance Notice */}
              <div>
                <label className="flex cursor-pointer items-start gap-2.5 text-xs text-slate-600">
                  <input
                    type="checkbox"
                    checked={acceptedTerms}
                    onChange={(e) => {
                      setAcceptedTerms(e.target.checked);
                      setTouched((t) => ({ ...t, terms: true }));
                    }}
                    className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-forest focus:ring-brand-forest"
                  />
                  <span>
                    I accept the{' '}
                    <Link
                      to="/terms"
                      target="_blank"
                      className="font-medium text-brand-forest underline underline-offset-2"
                    >
                      Terms
                    </Link>
                    ,{' '}
                    <Link
                      to="/refund-policy"
                      target="_blank"
                      className="font-medium text-brand-forest underline underline-offset-2"
                    >
                      3-Tier Cancellation Policy
                    </Link>{' '}
                    (&gt;24h 100% 90-day voucher, 12–24h up to 2 reschedules, &lt;12h forfeited), and{' '}
                    <Link
                      to="/privacy"
                      target="_blank"
                      className="font-medium text-brand-forest underline underline-offset-2"
                    >
                      Privacy Policy
                    </Link>
                    .
                  </span>
                </label>
                <FieldValidationHint error={termsError} />
              </div>
            </div>
          )}

          {/* Price Breakdown */}
          <div className="rounded-brand-lg border border-surface-border bg-white p-4 shadow-apple-sm">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Payment Summary
            </h3>
            <dl className="mt-3 space-y-2 text-sm">
              <div className="flex justify-between">
                <dt className="text-slate-600">
                  Pitch tariff ({hours} {hours === 1 ? 'hr' : 'hrs'})
                </dt>
                <dd className="tabular-nums font-medium text-brand-obsidian">
                  {formatINR(totalTariff)}
                </dd>
              </div>
              {appliedDiscount > 0 && (
                <div className="flex justify-between text-brand-forest">
                  <dt>
                    Credit voucher{' '}
                    {lockData?.applied_voucher_code || couponPreview?.code || ''}
                  </dt>
                  <dd className="tabular-nums font-semibold">
                    -{formatINR(appliedDiscount)}
                  </dd>
                </div>
              )}
              <div className="flex justify-between border-t border-slate-100 pt-2">
                <dt className="font-semibold text-brand-obsidian">
                  {paymentMode === 'FULL' ? 'Pay online now (100%)' : 'Pay advance online now'}
                </dt>
                <dd className="tabular-nums text-base font-bold text-brand-brunswick">
                  {formatINR(payableAmount)}
                </dd>
              </div>
              <div className="flex justify-between text-xs text-slate-600">
                <dt>Balance due at turf (Cash / Soundbox UPI)</dt>
                <dd className="tabular-nums font-semibold text-brand-obsidian">
                  {formatINR(balanceDue)}
                </dd>
              </div>
            </dl>
            <p className="mt-3 flex items-center gap-1.5 border-t border-slate-100 pt-2.5 text-xs text-slate-500">
              <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-brand-forest" aria-hidden="true" />
              <span>
                Secured by Cashfree Payments · Includes ₹{platformFee} (₹20/hr + GST) platform fee
              </span>
            </p>
          </div>

          {slowStage !== null && (
            <SlowNetworkBanner
              steps={['Locking Slot', 'Creating Cashfree Order', 'Confirming']}
              activeIndex={slowStage}
              timedOut={slowTimedOut}
              onRetry={lockData ? handleRetryVerify : handleLockSlots}
              onKeepWaiting={() => setSlowTimedOut(false)}
            />
          )}

          {errorState && (
            <PortalErrorAlert
              title={errorState.title}
              reason={errorState.reason}
              safetyNote={errorState.safetyNote}
              primaryLabel={lockData ? 'Verify Payment Status' : 'Retry Lock'}
              onPrimary={lockData ? handleRetryVerify : handleLockSlots}
              secondaryLabel="Release Slot"
              onSecondary={handleReleaseAndClose}
            />
          )}
        </div>

        {/* Sticky Footer CTA */}
        <div className="border-t border-surface-border bg-white px-5 py-4">
          {!lockData ? (
            <button
              type="button"
              disabled={submitting || isOffline}
              onClick={handleLockSlots}
              className="btn-tactile flex min-h-[48px] w-full items-center justify-center gap-2 rounded-brand-md bg-brand-forest px-5 py-3 text-sm font-semibold text-white shadow-apple-sm hover:bg-brand-brunswick disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Lock className="h-4 w-4" aria-hidden="true" />
              <span>
                {submitting
                  ? 'Locking Slot for 5:00…'
                  : `Lock Slot & Pay ${formatINR(payableAmount)}`}
              </span>
            </button>
          ) : (
            <div className="space-y-2">
              <button
                type="button"
                disabled={submitting || isExpired || isOffline}
                onClick={handleProceedToCashfree}
                className="btn-tactile flex min-h-[48px] w-full items-center justify-center gap-2 rounded-brand-md bg-brand-forest px-5 py-3 text-sm font-semibold text-white shadow-apple-sm hover:bg-brand-brunswick disabled:cursor-not-allowed disabled:opacity-50"
              >
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                <span className="tabular-nums">
                  {isExpired
                    ? 'Hold Expired (00:00) — Pick New Slot'
                    : submitting
                    ? 'Opening Cashfree Checkout…'
                    : payableAmount <= 0
                    ? 'Confirm Match Pass with Voucher'
                    : `Pay ${formatINR(payableAmount)} via Cashfree (${formatCountdown(remainingSeconds)})`}
                </span>
              </button>
              <button
                type="button"
                disabled={releasing}
                onClick={handleReleaseAndClose}
                className="btn-tactile flex min-h-[44px] w-full items-center justify-center rounded-brand-md border border-surface-border bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-surface-cardMuted disabled:opacity-50"
              >
                {releasing ? 'Releasing Hold…' : 'Cancel & Release Slot Hold'}
              </button>
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
