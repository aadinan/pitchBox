import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  Clock,
  ExternalLink,
  Flame,
  Lock,
  MapPin,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import {
  HourlySlot,
  PortalApiError,
  VenueSlotsResponse,
  addDaysISO,
  fetchVenueSlots,
  formatINR,
  formatShortDateChip,
  formatTimeISTNow,
  getTodayIST,
} from '../../lib/portalApi';
import {
  OfflineStatusPill,
  PortalEmptyCard,
  PortalErrorAlert,
  PortalNoResultsCard,
  SlotGridSkeleton,
  SlowNetworkBanner,
} from '../../components/portal/PortalStates';
import { CheckoutDrawer } from '../../components/portal/CheckoutDrawer';

const POLL_INTERVAL_MS = 15000;

export function VenueDetailPage() {
  const navigate = useNavigate();
  const { slug = '' } = useParams<{ slug: string }>();
  const [searchParams, setSearchParams] = useSearchParams();

  const todayIST = useMemo(() => getTodayIST(), []);
  const dateStrip = useMemo(
    () => Array.from({ length: 7 }, (_, i) => addDaysISO(todayIST, i)),
    [todayIST]
  );

  const initialDate = searchParams.get('date') || todayIST;
  const initialWindow = searchParams.get('window') || 'all';

  const [selectedDate, setSelectedDate] = useState<string>(initialDate);
  const [selectedCourtId, setSelectedCourtId] = useState<string | undefined>(undefined);
  const [windowFilter, setWindowFilter] = useState<string>(initialWindow);

  const [data, setData] = useState<VenueSlotsResponse | null>(null);
  const [selectedTimes, setSelectedTimes] = useState<string[]>([]);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [slowLoading, setSlowLoading] = useState(false);
  const [slowTimedOut, setSlowTimedOut] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isOffline, setIsOffline] = useState(
    typeof navigator !== 'undefined' ? !navigator.onLine : false
  );
  const [lastSyncedLabel, setLastSyncedLabel] = useState<string | null>(null);

  const slowTimerRef = useRef<number | null>(null);
  const timeoutTimerRef = useRef<number | null>(null);
  const cacheKey = `bmp_portal_slots_${slug}_${selectedCourtId || 'default'}_${selectedDate}`;

  const loadSlots = useCallback(
    async (opts: { silent?: boolean } = {}) => {
      if (!slug) return;
      if (opts.silent) {
        setRefreshing(true);
      } else {
        setLoading(true);
        setError(null);
        setSlowLoading(false);
        setSlowTimedOut(false);
        slowTimerRef.current = window.setTimeout(() => setSlowLoading(true), 3000);
        timeoutTimerRef.current = window.setTimeout(() => setSlowTimedOut(true), 10000);
      }

      try {
        const res = await fetchVenueSlots(slug, {
          courtId: selectedCourtId,
          date: selectedDate,
        });
        setData(res);
        if (!selectedCourtId && res.selected_court_id) {
          setSelectedCourtId(res.selected_court_id);
        }
        // Automatically deselect any slot that just got locked or booked
        setSelectedTimes((prev) =>
          prev.filter((t) => {
            const match = res.slots.find((s) => s.start_time === t);
            return match && match.status === 'AVAILABLE' && !match.is_past;
          })
        );
        const synced = formatTimeISTNow();
        setLastSyncedLabel(synced);
        setError(null);
        try {
          window.localStorage.setItem(cacheKey, JSON.stringify({ res, synced }));
        } catch {
          // Ignore storage error
        }
      } catch (err) {
        if (err instanceof PortalApiError && err.isOffline) {
          setIsOffline(true);
          try {
            const cached = window.localStorage.getItem(cacheKey);
            if (cached) {
              const parsed = JSON.parse(cached) as { res: VenueSlotsResponse; synced: string };
              setData(parsed.res);
              setLastSyncedLabel(parsed.synced);
              setError(null);
              return;
            }
          } catch {
            // Fall through
          }
        }
        if (!opts.silent) {
          setError(
            err instanceof PortalApiError
              ? err.message
              : 'Unable to fetch live slot availability for this venue.'
          );
        }
      } finally {
        if (slowTimerRef.current) window.clearTimeout(slowTimerRef.current);
        if (timeoutTimerRef.current) window.clearTimeout(timeoutTimerRef.current);
        setSlowLoading(false);
        setSlowTimedOut(false);
        setLoading(false);
        setRefreshing(false);
      }
    },
    [slug, selectedCourtId, selectedDate, cacheKey]
  );

  useEffect(() => {
    void loadSlots();
  }, [loadSlots]);

  // 15-second auto-polling (paused when Checkout Drawer is open or tab hidden)
  useEffect(() => {
    if (drawerOpen) return;
    const interval = window.setInterval(() => {
      if (document.visibilityState === 'visible' && navigator.onLine) {
        void loadSlots({ silent: true });
      }
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(interval);
  }, [drawerOpen, loadSlots]);

  useEffect(() => {
    const onOnline = () => {
      setIsOffline(false);
      void loadSlots({ silent: true });
    };
    const onOffline = () => setIsOffline(true);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, [loadSlots]);

  const handleDateSelect = (d: string) => {
    setSelectedDate(d);
    setSelectedTimes([]);
    const next = new URLSearchParams(searchParams);
    next.set('date', d);
    setSearchParams(next, { replace: true });
  };

  const handlePitchSelect = (courtId: string) => {
    setSelectedCourtId(courtId);
    setSelectedTimes([]);
  };

  const toggleSlot = (slot: HourlySlot) => {
    if (slot.status !== 'AVAILABLE' || slot.is_past) return;
    setSelectedTimes((prev) => {
      if (prev.includes(slot.start_time)) {
        return prev.filter((t) => t !== slot.start_time);
      }
      if (prev.length >= 6) return prev;
      return [...prev, slot.start_time].sort();
    });
  };

  const activePitch = useMemo(() => {
    if (!data) return null;
    return (
      data.pitches.find((p) => p.id === (selectedCourtId || data.selected_court_id)) ||
      data.pitches[0] ||
      null
    );
  }, [data, selectedCourtId]);

  const filteredSlots = useMemo(() => {
    if (!data) return [];
    if (windowFilter === 'morning') {
      return data.slots.filter((s) => s.day_part === 'Morning');
    }
    if (windowFilter === 'evening') {
      return data.slots.filter((s) => s.day_part === 'Evening');
    }
    if (windowFilter === 'late') {
      return data.slots.filter((s) => s.day_part === 'Late Night');
    }
    return data.slots;
  }, [data, windowFilter]);

  const groupedSlots = useMemo(() => {
    const groups: { key: string; label: string; items: HourlySlot[] }[] = [
      { key: 'Morning', label: 'Morning (6:00 AM – 12:00 PM)', items: [] },
      { key: 'Afternoon', label: 'Afternoon (12:00 PM – 4:00 PM)', items: [] },
      { key: 'Evening', label: 'Evening Floodlight (4:00 PM – 10:00 PM)', items: [] },
      { key: 'Late Night', label: 'Late Night (10:00 PM – 2:00 AM)', items: [] },
    ];
    for (const s of filteredSlots) {
      const target = groups.find((g) => g.key === s.day_part) || groups[2];
      target.items.push(s);
    }
    return groups.filter((g) => g.items.length > 0);
  }, [filteredSlots]);

  const selectedSlotObjects = useMemo(() => {
    if (!data) return [];
    return selectedTimes
      .map((t) => data.slots.find((s) => s.start_time === t))
      .filter((s): s is HourlySlot => Boolean(s));
  }, [data, selectedTimes]);

  const selectedTotal = useMemo(
    () => selectedSlotObjects.reduce((sum, s) => sum + s.price, 0),
    [selectedSlotObjects]
  );

  const selectedAdvance = useMemo(() => {
    if (!data) return 0;
    return Math.min(selectedTotal, data.venue.advance_per_hour * selectedSlotObjects.length);
  }, [data, selectedTotal, selectedSlotObjects.length]);

  return (
    <div className="min-h-[82vh] bg-brand-chalk pb-28">
      {/* Venue Header */}
      <section className="border-b border-surface-border bg-white">
        <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Link
              to="/turfs"
              className="btn-tactile inline-flex min-h-[40px] items-center gap-1.5 rounded-brand-md border border-surface-border bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-surface-cardMuted"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              All Turfs
            </Link>

            <div className="flex flex-wrap items-center gap-2">
              {isOffline && <OfflineStatusPill lastSyncedLabel={lastSyncedLabel} />}
              <button
                type="button"
                onClick={() => void loadSlots({ silent: true })}
                disabled={refreshing || loading}
                className="btn-tactile inline-flex min-h-[40px] items-center gap-1.5 rounded-brand-md border border-surface-border bg-white px-3 py-1.5 text-xs font-semibold text-brand-obsidian hover:bg-surface-cardMuted disabled:opacity-60"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`}
                  aria-hidden="true"
                />
                <span>{lastSyncedLabel ? `Synced ${lastSyncedLabel}` : 'Refresh'}</span>
              </button>
            </div>
          </div>

          {data ? (
            <div className="mt-5 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
              <div>
                <h1 className="text-2xl font-bold tracking-tight text-brand-obsidian sm:text-3xl">
                  {data.venue.name}
                </h1>
                <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-sm text-slate-600">
                  <span className="inline-flex items-center gap-1.5">
                    <MapPin className="h-4 w-4 text-brand-forest" aria-hidden="true" />
                    {data.venue.area}
                    {data.venue.city ? `, ${data.venue.city}` : ''}
                  </span>
                  <a
                    href={data.venue.maps_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-brand-forest hover:text-brand-brunswick"
                  >
                    Directions
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                  </a>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2.5">
                <span className="tabular-nums inline-flex items-center gap-1.5 rounded-full bg-brand-frost px-3 py-1.5 text-xs font-semibold text-brand-brunswick">
                  <ShieldCheck className="h-3.5 w-3.5 text-brand-forest" aria-hidden="true" />
                  Advance {formatINR(data.venue.advance_per_hour)}/hr
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-surface-border bg-surface-cardMuted px-3 py-1.5 text-xs font-medium text-slate-700">
                  <Clock className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
                  Live · Auto-refreshes every 15s
                </span>
              </div>
            </div>
          ) : loading ? (
            <div className="mt-5 space-y-2.5">
              <div className="h-8 w-64 animate-pulse rounded bg-slate-200" />
              <div className="h-4 w-48 animate-pulse rounded bg-slate-100" />
            </div>
          ) : null}
        </div>
      </section>

      <section className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
        {/* Horizontal 7-Day Date Strip */}
        <div
          className="flex gap-2 overflow-x-auto pb-1"
          role="tablist"
          aria-label="Select booking date"
        >
          {dateStrip.map((d) => {
            const chip = formatShortDateChip(d, todayIST);
            const active = selectedDate === d;
            return (
              <button
                key={d}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => handleDateSelect(d)}
                className={`btn-tactile flex min-h-[68px] min-w-[74px] shrink-0 flex-col items-center justify-center rounded-brand-lg border px-3 py-2 text-center ${
                  active
                    ? 'border-brand-forest bg-brand-forest text-white shadow-apple-sm'
                    : 'border-surface-border bg-white text-brand-obsidian hover:border-slate-300'
                }`}
              >
                <span
                  className={`text-[11px] font-semibold uppercase tracking-wide ${
                    active ? 'text-brand-frost' : 'text-slate-500'
                  }`}
                >
                  {chip.top}
                </span>
                <span className="tabular-nums text-lg font-bold leading-tight">
                  {chip.day}
                </span>
                <span
                  className={`text-[11px] font-medium ${
                    active ? 'text-emerald-100' : 'text-slate-500'
                  }`}
                >
                  {chip.month}
                </span>
              </button>
            );
          })}
        </div>

        {/* Pitch Switcher Tabs + Window Chips */}
        {data && (
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap gap-2" role="tablist" aria-label="Select pitch">
              {data.pitches.map((p) => {
                const active = activePitch?.id === p.id;
                return (
                  <button
                    key={p.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => handlePitchSelect(p.id)}
                    className={`btn-tactile inline-flex min-h-[44px] items-center gap-2 rounded-brand-md border px-4 py-2 text-sm font-semibold ${
                      active
                        ? 'border-brand-brunswick bg-brand-frost text-brand-brunswick'
                        : 'border-surface-border bg-white text-slate-700 hover:bg-surface-cardMuted'
                    }`}
                  >
                    <span>{p.name}</span>
                    <span className="rounded-full bg-white/80 px-2 py-0.5 text-[11px] font-medium uppercase text-slate-600">
                      {p.pitch_type}
                    </span>
                  </button>
                );
              })}
            </div>

            <div className="flex flex-wrap gap-1.5">
              {[
                { id: 'all', label: 'All Hours' },
                { id: 'morning', label: 'Morning' },
                { id: 'evening', label: 'Evening' },
                { id: 'late', label: 'Late Night' },
              ].map((w) => (
                <button
                  key={w.id}
                  type="button"
                  onClick={() => setWindowFilter(w.id)}
                  className={`btn-tactile inline-flex min-h-[38px] items-center rounded-full border px-3 py-1 text-xs font-semibold ${
                    windowFilter === w.id
                      ? 'border-brand-obsidian bg-brand-obsidian text-white'
                      : 'border-surface-border bg-white text-slate-600 hover:bg-surface-cardMuted'
                  }`}
                >
                  {w.label}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Status Legend (Never color alone!) */}
        <div className="flex flex-wrap items-center gap-4 text-xs font-medium text-slate-600">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" aria-hidden="true" />
            Available
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-amber-500" aria-hidden="true" />
            Locked 5m
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-red-500" aria-hidden="true" />
            Booked
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Flame className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
            Peak Floodlight
          </span>
        </div>

        {slowLoading && (
          <SlowNetworkBanner
            steps={['Connecting', 'Syncing Pitch Grid', 'Checking Locks']}
            activeIndex={slowTimedOut ? 2 : 1}
            timedOut={slowTimedOut}
            onRetry={() => void loadSlots()}
            onKeepWaiting={() => setSlowTimedOut(false)}
          />
        )}

        {/* Slot Matrix States */}
        {loading ? (
          <SlotGridSkeleton />
        ) : error ? (
          <PortalErrorAlert
            title="Unable to load live slots"
            reason={error}
            safetyNote="Existing bookings are completely safe. Retry to view the live IST schedule."
            primaryLabel="Retry"
            onPrimary={() => void loadSlots()}
            secondaryLabel="Browse Other Turfs"
            onSecondary={() => navigate('/turfs')}
          />
        ) : !data || data.pitches.length === 0 ? (
          <PortalEmptyCard
            icon={<Clock className="h-6 w-6" aria-hidden="true" />}
            title="No pitches open for booking yet"
            description="This venue has not published active pitches yet. Check back soon or explore nearby arenas."
            ctaLabel="Browse Other Turfs"
            onCta={() => navigate('/turfs')}
          />
        ) : groupedSlots.length === 0 ? (
          <PortalNoResultsCard
            criteriaSummary="No slots match the selected time window."
            suggestion="Switch back to All Hours to see every available IST slot for this date."
            primaryLabel="Show All Hours"
            onPrimary={() => setWindowFilter('all')}
          />
        ) : (
          <div className="space-y-7">
            {groupedSlots.map((group) => (
              <div key={group.key}>
                <h2 className="mb-3 text-sm font-bold text-brand-obsidian">
                  {group.label}
                </h2>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
                  {group.items.map((slot) => {
                    const isSelected = selectedTimes.includes(slot.start_time);
                    const disabled = slot.status !== 'AVAILABLE' || slot.is_past;

                    let cardStyle =
                      'border-surface-border bg-white text-brand-obsidian hover:border-brand-forest hover:bg-brand-frost/30';
                    let pillStyle = 'bg-brand-frost text-brand-forest';
                    let dotStyle = 'bg-emerald-500';
                    let statusLabel = 'Available';

                    if (isSelected) {
                      cardStyle =
                        'border-brand-forest bg-brand-forest text-white shadow-apple-sm ring-2 ring-brand-forest/25';
                      pillStyle = 'bg-white/20 text-white';
                      dotStyle = 'bg-white';
                      statusLabel = 'Selected';
                    } else if (slot.status === 'BOOKED') {
                      cardStyle =
                        'border-red-200 bg-red-50/70 text-red-900 opacity-80 cursor-not-allowed';
                      pillStyle = 'bg-red-100 text-red-800';
                      dotStyle = 'bg-red-500';
                      statusLabel = 'Booked';
                    } else if (slot.status === 'LOCKED') {
                      cardStyle =
                        'border-amber-200 bg-amber-50/80 text-amber-900 cursor-not-allowed';
                      pillStyle = 'bg-amber-100 text-amber-800';
                      dotStyle = 'bg-amber-500';
                      statusLabel = 'Locked 5m';
                    } else if (slot.is_past) {
                      cardStyle =
                        'border-surface-border bg-surface-cardMuted text-slate-400 cursor-not-allowed';
                      pillStyle = 'bg-slate-200 text-slate-500';
                      dotStyle = 'bg-slate-400';
                      statusLabel = 'Passed';
                    }

                    return (
                      <button
                        key={slot.slot_id}
                        type="button"
                        disabled={disabled}
                        onClick={() => toggleSlot(slot)}
                        aria-pressed={isSelected}
                        className={`btn-tactile flex min-h-[84px] flex-col items-start justify-between rounded-brand-md border p-3 text-left ${cardStyle}`}
                      >
                        <div className="flex w-full items-start justify-between gap-2">
                          <span className="tabular-nums text-xs font-bold leading-snug">
                            {slot.label}
                          </span>
                          {slot.is_peak && !slot.is_past && (
                            <span
                              className={`inline-flex shrink-0 items-center gap-0.5 rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                                isSelected
                                  ? 'bg-white/20 text-white'
                                  : 'bg-amber-100 text-amber-800'
                              }`}
                            >
                              <Flame className="h-2.5 w-2.5" aria-hidden="true" />
                              Peak
                            </span>
                          )}
                        </div>

                        <div className="mt-2 flex w-full items-center justify-between gap-1.5">
                          <span className="tabular-nums text-sm font-bold">
                            {formatINR(slot.price)}
                          </span>
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${pillStyle}`}
                          >
                            <span
                              className={`h-1.5 w-1.5 rounded-full ${dotStyle}`}
                              aria-hidden="true"
                            />
                            {statusLabel}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Sticky Bottom Selection Bar */}
      {data && activePitch && selectedSlotObjects.length > 0 && (
        <div className="fixed bottom-0 left-0 right-0 z-30 border-t border-surface-border bg-white/95 backdrop-blur-md shadow-apple-lg">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-6 lg:px-8">
            <div className="min-w-0">
              <p className="tabular-nums text-sm font-bold text-brand-obsidian">
                {selectedSlotObjects.length}{' '}
                {selectedSlotObjects.length === 1 ? 'hour' : 'hours'} selected ·{' '}
                {formatINR(selectedTotal)} total
              </p>
              <p className="tabular-nums text-xs text-slate-600">
                Pay just <strong className="text-brand-brunswick">{formatINR(selectedAdvance)}</strong>{' '}
                advance online ({formatINR(data.venue.advance_per_hour)}/hr) or 100% upfront
              </p>
            </div>

            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={() => setSelectedTimes([])}
                className="btn-tactile inline-flex min-h-[44px] items-center rounded-brand-md border border-surface-border bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-surface-cardMuted"
              >
                Clear
              </button>
              <button
                type="button"
                onClick={() => setDrawerOpen(true)}
                className="btn-tactile inline-flex min-h-[44px] items-center gap-2 rounded-brand-md bg-brand-forest px-5 py-2.5 text-sm font-semibold text-white shadow-apple-sm hover:bg-brand-brunswick"
              >
                <Lock className="h-4 w-4" aria-hidden="true" />
                Continue to Checkout
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Screen 3: Checkout & Advance Pay Drawer */}
      {data && activePitch && (
        <CheckoutDrawer
          isOpen={drawerOpen}
          venue={data.venue}
          pitch={activePitch}
          date={selectedDate}
          selectedSlots={selectedSlotObjects}
          onClose={() => setDrawerOpen(false)}
          onSlotReleased={() => void loadSlots({ silent: true })}
        />
      )}
    </div>
  );
}

export default VenueDetailPage;
