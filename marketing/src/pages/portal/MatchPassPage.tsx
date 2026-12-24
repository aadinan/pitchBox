import { useCallback, useEffect, useState } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  Calendar,
  CheckCircle2,
  Clock,
  MapPin,
  MessageCircle,
  Navigation,
  ShieldCheck,
  Ticket,
} from 'lucide-react';
import {
  MatchPassPayload,
  PortalApiError,
  fetchMatchPass,
  formatINR,
  verifyPortalBooking,
} from '../../lib/portalApi';
import {
  OfflineStatusPill,
  PortalErrorAlert,
  SlowNetworkBanner,
} from '../../components/portal/PortalStates';

export function MatchPassPage() {
  const navigate = useNavigate();
  const { id = '' } = useParams<{ id: string }>();
  const [searchParams] = useSearchParams();
  const location = useLocation();
  const statePass = (location.state as { matchPass?: MatchPassPayload } | null)?.matchPass;

  const lockIdParam = searchParams.get('lock_id');
  const orderIdParam = searchParams.get('order_id');

  const [pass, setPass] = useState<MatchPassPayload | null>(statePass || null);
  const [loading, setLoading] = useState(!statePass);
  const [error, setError] = useState<string | null>(null);
  const [slowLoading, setSlowLoading] = useState(false);
  const [slowTimedOut, setSlowTimedOut] = useState(false);
  const [isOffline, setIsOffline] = useState(
    typeof navigator !== 'undefined' ? !navigator.onLine : false
  );

  const loadPass = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    setSlowTimedOut(false);
    const slowTimer = window.setTimeout(() => setSlowLoading(true), 3000);
    const timeoutTimer = window.setTimeout(() => setSlowTimedOut(true), 10000);

    try {
      // If redirected back from Cashfree with lock_id/order_id, verify first
      if (lockIdParam) {
        const verified = await verifyPortalBooking({
          lock_id: lockIdParam,
          cashfree_order_id: orderIdParam,
        });
        setPass(verified);
        return;
      }

      const fetched = await fetchMatchPass(id);
      setPass(fetched);
    } catch (err) {
      setError(
        err instanceof PortalApiError
          ? err.message
          : 'Unable to load your Match Pass right now.'
      );
    } finally {
      window.clearTimeout(slowTimer);
      window.clearTimeout(timeoutTimer);
      setSlowLoading(false);
      setSlowTimedOut(false);
      setLoading(false);
    }
  }, [id, lockIdParam, orderIdParam]);

  useEffect(() => {
    if (!statePass || lockIdParam) {
      void loadPass();
    }
  }, [statePass, lockIdParam, loadPass]);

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

  return (
    <div className="min-h-[82vh] bg-[#0B221B] px-4 py-8 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-xl">
        <div className="mb-5 flex items-center justify-between gap-3">
          <Link
            to="/turfs"
            className="btn-tactile inline-flex min-h-[40px] items-center gap-1.5 rounded-brand-md border border-[#1E4639] bg-[#112D24] px-3.5 py-1.5 text-sm font-medium text-brand-frost hover:bg-[#163A2E]"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Book Another Slot
          </Link>
          {isOffline && <OfflineStatusPill />}
        </div>

        {slowLoading && (
          <div className="mb-4">
            <SlowNetworkBanner
              steps={['Verifying Payment', 'Issuing Match Pass', 'Rendering QR']}
              activeIndex={slowTimedOut ? 2 : 1}
              timedOut={slowTimedOut}
              onRetry={() => void loadPass()}
              onKeepWaiting={() => setSlowTimedOut(false)}
            />
          </div>
        )}

        {loading ? (
          <div
            className="overflow-hidden rounded-[22px] bg-white shadow-apple-lg"
            aria-busy="true"
          >
            <div className="h-28 animate-pulse bg-[#004D40]/40" />
            <div className="space-y-4 p-6">
              <div className="h-5 w-40 animate-pulse rounded bg-slate-200" />
              <div className="grid grid-cols-2 gap-3">
                <div className="h-16 animate-pulse rounded-brand-md bg-slate-100" />
                <div className="h-16 animate-pulse rounded-brand-md bg-slate-100" />
              </div>
              <div className="mx-auto h-44 w-44 animate-pulse rounded-brand-lg bg-slate-100" />
            </div>
          </div>
        ) : error || !pass ? (
          <div className="rounded-[22px] bg-white p-6 shadow-apple-lg">
            <PortalErrorAlert
              title="Match Pass not ready yet"
              reason={
                error || 'We could not find a confirmed booking for this reference.'
              }
              safetyNote="If UPI deducted money, our payment webhook confirms your pass automatically within seconds. Tap Retry below."
              primaryLabel="Retry"
              onPrimary={() => void loadPass()}
              secondaryLabel="Back to Turfs"
              onSecondary={() => navigate('/turfs')}
            />
          </div>
        ) : (
          <div className="animate-rise-in space-y-4">
            {/* Success Confirmation Banner (State 10) */}
            <div className="flex items-start gap-3 rounded-brand-lg border border-emerald-400/40 bg-brand-frost px-4 py-3 text-brand-brunswick shadow-apple-sm">
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-brand-forest" aria-hidden="true" />
              <div className="text-sm">
                <p className="font-bold">Match Pass Confirmed — {pass.booking_ref}</p>
                <p className="tabular-nums mt-0.5 text-xs text-emerald-900">
                  {formatINR(pass.payment.paid_online)} paid online ·{' '}
                  {pass.payment.balance_due > 0
                    ? `${formatINR(pass.payment.balance_due)} due at ${pass.venue.name} before kickoff.`
                    : 'Fully paid — zero balance due at turf.'}
                </p>
              </div>
            </div>

            {/* Branded Ticket Match Pass Card */}
            <article className="overflow-hidden rounded-[22px] bg-white shadow-apple-lg">
              {/* Wordmark Header */}
              <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
                <img
                  src="/boxmypitch-wordmark.png"
                  alt="BoxMyPitch"
                  className="h-8 w-auto min-w-[152px] object-contain"
                />
                <span className="inline-flex items-center gap-1 rounded-full bg-brand-frost px-2.5 py-1 text-[11px] font-bold uppercase tracking-wide text-brand-brunswick">
                  <Ticket className="h-3.5 w-3.5" aria-hidden="true" />
                  Confirmed
                </span>
              </div>

              {/* Green Hero Banner */}
              <div className="bg-gradient-to-r from-[#004D40] to-[#15803D] px-6 py-5 text-white">
                <p className="text-xs font-semibold uppercase tracking-wider text-brand-frost/90">
                  Official Match Pass
                </p>
                <div className="mt-1 flex items-baseline justify-between gap-3">
                  <h1 className="text-xl font-bold leading-tight">{pass.venue.name}</h1>
                  <span className="tabular-nums shrink-0 rounded-brand-sm bg-white/15 px-2.5 py-1 font-mono text-sm font-bold text-white">
                    {pass.booking_ref}
                  </span>
                </div>
                <p className="mt-1 flex items-center gap-1.5 text-xs text-emerald-100">
                  <MapPin className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>
                    {pass.venue.area}
                    {pass.venue.city ? `, ${pass.venue.city}` : ''}
                  </span>
                </p>
              </div>

              {/* 2x2 Match Particulars */}
              <div className="grid grid-cols-2 gap-3 px-6 pt-5">
                <div className="rounded-brand-md border border-surface-border bg-brand-chalk p-3">
                  <span className="flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    <Calendar className="h-3.5 w-3.5 text-brand-forest" aria-hidden="true" />
                    Date
                  </span>
                  <p className="mt-1 text-sm font-bold text-brand-obsidian">
                    {pass.schedule.date_display}
                  </p>
                </div>

                <div className="rounded-brand-md border border-surface-border bg-brand-chalk p-3">
                  <span className="flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    <Clock className="h-3.5 w-3.5 text-brand-forest" aria-hidden="true" />
                    Kickoff (IST)
                  </span>
                  <p className="tabular-nums mt-1 text-sm font-bold text-brand-obsidian">
                    {pass.schedule.time_range_ist}
                  </p>
                </div>

                <div className="rounded-brand-md border border-surface-border bg-brand-chalk p-3">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    Pitch
                  </span>
                  <p className="mt-1 text-sm font-bold text-brand-obsidian">
                    {pass.pitch.name}
                  </p>
                </div>

                <div className="rounded-brand-md border border-surface-border bg-brand-chalk p-3">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    Captain
                  </span>
                  <p className="mt-1 truncate text-sm font-bold text-brand-obsidian">
                    {pass.player.name}
                  </p>
                  <p className="tabular-nums text-[11px] text-slate-500">
                    {pass.player.phone_masked}
                  </p>
                </div>
              </div>

              {/* 3-Box Payment Breakdown */}
              <div className="grid grid-cols-3 gap-2.5 px-6 pt-4">
                <div className="rounded-brand-md border border-surface-border bg-white p-3 text-center">
                  <span className="block text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                    Total Tariff
                  </span>
                  <span className="tabular-nums mt-0.5 block text-sm font-bold text-brand-obsidian">
                    {formatINR(pass.payment.total_tariff)}
                  </span>
                </div>
                <div className="rounded-brand-md border border-emerald-200 bg-brand-frost/70 p-3 text-center">
                  <span className="block text-[10px] font-semibold uppercase tracking-wide text-brand-brunswick">
                    Paid Online
                  </span>
                  <span className="tabular-nums mt-0.5 block text-sm font-bold text-brand-forest">
                    {formatINR(pass.payment.paid_online)}
                  </span>
                </div>
                <div className="rounded-brand-md border border-amber-200 bg-amber-50 p-3 text-center">
                  <span className="block text-[10px] font-semibold uppercase tracking-wide text-amber-800">
                    Due at Turf
                  </span>
                  <span className="tabular-nums mt-0.5 block text-sm font-bold text-amber-900">
                    {formatINR(pass.payment.balance_due)}
                  </span>
                </div>
              </div>

              {/* Perforated Ticket Notch Divider */}
              <div className="relative my-5 flex items-center">
                <div className="h-6 w-3 rounded-r-full bg-[#0B221B]" aria-hidden="true" />
                <div className="flex-1 border-t-2 border-dashed border-slate-200" />
                <div className="h-6 w-3 rounded-l-full bg-[#0B221B]" aria-hidden="true" />
              </div>

              {/* QR Check-In Protocol */}
              <div className="px-6 pb-6 text-center">
                <div className="mx-auto inline-flex rounded-brand-lg border border-surface-border bg-white p-3 shadow-apple-sm">
                  <img
                    src={pass.qr_data_url}
                    alt={`Match Pass QR for ${pass.booking_ref}`}
                    className="h-44 w-44"
                  />
                </div>
                <p className="mt-3 text-xs font-semibold text-brand-obsidian">
                  Show this QR code to the ground caretaker at kickoff
                </p>
                <p className="mt-1 flex items-center justify-center gap-1 text-[11px] text-slate-500">
                  <ShieldCheck className="h-3.5 w-3.5 text-brand-forest" aria-hidden="true" />
                  <span>{pass.payment.platform_fee_note}</span>
                </p>

                {/* Primary Actions */}
                <div className="mt-5 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  <a
                    href={pass.whatsapp_share_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn-tactile inline-flex min-h-[46px] items-center justify-center gap-2 rounded-brand-md bg-brand-forest px-4 py-2.5 text-sm font-semibold text-white shadow-apple-sm hover:bg-brand-brunswick"
                  >
                    <MessageCircle className="h-4 w-4" aria-hidden="true" />
                    Share to WhatsApp
                  </a>
                  <a
                    href={pass.venue.maps_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn-tactile inline-flex min-h-[46px] items-center justify-center gap-2 rounded-brand-md border border-surface-border bg-white px-4 py-2.5 text-sm font-semibold text-brand-obsidian hover:bg-surface-cardMuted"
                  >
                    <Navigation className="h-4 w-4 text-brand-forest" aria-hidden="true" />
                    Directions
                  </a>
                </div>
              </div>
            </article>
          </div>
        )}
      </div>
    </div>
  );
}

export default MatchPassPage;
