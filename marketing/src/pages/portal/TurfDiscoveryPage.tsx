import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Calendar,
  MapPin,
  Search,
  ShieldCheck,
  Sparkles,
  Sun,
  Moon,
  Sunset,
  X,
} from 'lucide-react';
import {
  PortalApiError,
  PublicVenue,
  addDaysISO,
  fetchPublicVenues,
  formatINR,
  formatTimeISTNow,
  getTodayIST,
} from '../../lib/portalApi';
import {
  OfflineStatusPill,
  PortalEmptyCard,
  PortalErrorAlert,
  PortalNoResultsCard,
  SlowNetworkBanner,
  VenueCardSkeletonGrid,
} from '../../components/portal/PortalStates';

const SPORT_CHIPS = ['All', '5v5', '7v7', 'Box Cricket'] as const;
const TIME_WINDOWS = [
  { id: 'all', label: 'All Day', icon: Calendar },
  { id: 'morning', label: 'Morning', icon: Sun },
  { id: 'evening', label: 'Evening Floodlight', icon: Sunset },
  { id: 'late', label: 'Late Night', icon: Moon },
] as const;

const CACHE_KEY = 'bmp_portal_venues_cache_v1';

export function TurfDiscoveryPage() {
  const todayIST = useMemo(() => getTodayIST(), []);
  const tomorrowIST = useMemo(() => addDaysISO(todayIST, 1), [todayIST]);

  const [cityQuery, setCityQuery] = useState('');
  const [sportFilter, setSportFilter] = useState<string>('All');
  const [selectedDate, setSelectedDate] = useState<string>(todayIST);
  const [timeWindow, setTimeWindow] = useState<string>('all');

  const [venues, setVenues] = useState<PublicVenue[]>([]);
  const [loading, setLoading] = useState(true);
  const [slowLoading, setSlowLoading] = useState(false);
  const [slowTimedOut, setSlowTimedOut] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isOffline, setIsOffline] = useState(
    typeof navigator !== 'undefined' ? !navigator.onLine : false
  );
  const [lastSyncedLabel, setLastSyncedLabel] = useState<string | null>(null);

  const slowTimerRef = useRef<number | null>(null);
  const timeoutTimerRef = useRef<number | null>(null);

  const loadVenues = useCallback(async () => {
    setLoading(true);
    setError(null);
    setSlowLoading(false);
    setSlowTimedOut(false);

    slowTimerRef.current = window.setTimeout(() => setSlowLoading(true), 3000);
    timeoutTimerRef.current = window.setTimeout(() => setSlowTimedOut(true), 10000);

    try {
      const res = await fetchPublicVenues({
        city: cityQuery,
        sport: sportFilter,
        date: selectedDate,
      });
      setVenues(res.venues);
      const synced = formatTimeISTNow();
      setLastSyncedLabel(synced);
      try {
        window.localStorage.setItem(
          CACHE_KEY,
          JSON.stringify({ venues: res.venues, synced })
        );
      } catch {
        // Ignore storage errors
      }
    } catch (err) {
      if (err instanceof PortalApiError && err.isOffline) {
        setIsOffline(true);
        try {
          const cached = window.localStorage.getItem(CACHE_KEY);
          if (cached) {
            const parsed = JSON.parse(cached) as { venues: PublicVenue[]; synced: string };
            setVenues(parsed.venues || []);
            setLastSyncedLabel(parsed.synced || null);
            setError(null);
            return;
          }
        } catch {
          // Fall through to error alert
        }
      }
      setError(
        err instanceof PortalApiError
          ? err.message
          : 'Unable to load open turfs right now.'
      );
    } finally {
      if (slowTimerRef.current) window.clearTimeout(slowTimerRef.current);
      if (timeoutTimerRef.current) window.clearTimeout(timeoutTimerRef.current);
      setSlowLoading(false);
      setSlowTimedOut(false);
      setLoading(false);
    }
  }, [cityQuery, sportFilter, selectedDate]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadVenues();
    }, 180);
    return () => window.clearTimeout(t);
  }, [loadVenues]);

  useEffect(() => {
    const onOnline = () => {
      setIsOffline(false);
      void loadVenues();
    };
    const onOffline = () => setIsOffline(true);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, [loadVenues]);

  const hasActiveFilters =
    cityQuery.trim().length > 0 ||
    sportFilter !== 'All' ||
    selectedDate !== todayIST ||
    timeWindow !== 'all';

  const clearFilters = () => {
    setCityQuery('');
    setSportFilter('All');
    setSelectedDate(todayIST);
    setTimeWindow('all');
  };

  const criteriaEcho = [
    sportFilter !== 'All' ? sportFilter : null,
    cityQuery.trim() ? `in '${cityQuery.trim()}'` : null,
    selectedDate === tomorrowIST ? 'for Tomorrow' : 'for Today',
    timeWindow !== 'all'
      ? TIME_WINDOWS.find((w) => w.id === timeWindow)?.label
      : null,
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <div className="min-h-[80vh] bg-brand-chalk">
      {/* Compact Brand Header */}
      <section className="border-b border-surface-border bg-[#0B221B] text-brand-chalk">
        <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#112D24] px-3 py-1 text-xs font-medium text-brand-frost">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                Zero Login · Live IST Slot Locks
              </span>
              <h1 className="mt-3 text-2xl font-bold tracking-tight text-white sm:text-3xl">
                Book a Turf or Box Cricket Pitch
              </h1>
              <p className="mt-1.5 max-w-xl text-sm text-emerald-100/80">
                Browse live availability, lock your pitch for 5 minutes with a low advance token, and get your Match Pass QR instantly.
              </p>
            </div>
            {isOffline && <OfflineStatusPill lastSyncedLabel={lastSyncedLabel} />}
          </div>

          {/* Search & Date Controls */}
          <div className="mt-6 grid grid-cols-1 gap-3 rounded-brand-xl bg-white p-3 text-brand-obsidian shadow-apple-lg md:grid-cols-12">
            <div className="relative md:col-span-6">
              <Search
                className="pointer-events-none absolute left-3.5 top-1/2 h-4.5 w-4.5 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="search"
                value={cityQuery}
                onChange={(e) => setCityQuery(e.target.value)}
                placeholder="Search city, area, or turf name (e.g., Kasaragod, Kochi)"
                aria-label="Search city, area, or turf name"
                className="h-11 w-full rounded-brand-md border border-surface-border bg-brand-chalk pl-10 pr-9 text-sm text-brand-obsidian placeholder:text-slate-400 focus:border-brand-forest focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-forest/20"
              />
              {cityQuery && (
                <button
                  type="button"
                  onClick={() => setCityQuery('')}
                  aria-label="Clear search"
                  className="absolute right-2.5 top-1/2 inline-flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-full text-slate-400 hover:bg-slate-200 hover:text-slate-700"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              )}
            </div>

            <div className="grid grid-cols-2 gap-2 md:col-span-4">
              <button
                type="button"
                onClick={() => setSelectedDate(todayIST)}
                className={`btn-tactile inline-flex h-11 items-center justify-center rounded-brand-md border text-sm font-semibold ${
                  selectedDate === todayIST
                    ? 'border-brand-forest bg-brand-frost text-brand-brunswick'
                    : 'border-surface-border bg-white text-slate-700 hover:bg-surface-cardMuted'
                }`}
              >
                Today
              </button>
              <button
                type="button"
                onClick={() => setSelectedDate(tomorrowIST)}
                className={`btn-tactile inline-flex h-11 items-center justify-center rounded-brand-md border text-sm font-semibold ${
                  selectedDate === tomorrowIST
                    ? 'border-brand-forest bg-brand-frost text-brand-brunswick'
                    : 'border-surface-border bg-white text-slate-700 hover:bg-surface-cardMuted'
                }`}
              >
                Tomorrow
              </button>
            </div>

            <button
              type="button"
              onClick={() => void loadVenues()}
              className="btn-tactile inline-flex h-11 items-center justify-center rounded-brand-md bg-brand-forest px-5 text-sm font-semibold text-white hover:bg-brand-brunswick md:col-span-2"
            >
              Find Turfs
            </button>
          </div>
        </div>
      </section>

      {/* Filter Chips & Results */}
      <section className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          {/* Sport Chips */}
          <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filter by sport">
            {SPORT_CHIPS.map((sport) => {
              const active = sportFilter === sport;
              return (
                <button
                  key={sport}
                  type="button"
                  onClick={() => setSportFilter(sport)}
                  className={`btn-tactile inline-flex min-h-[44px] items-center rounded-full border px-4 py-2 text-sm font-medium ${
                    active
                      ? 'border-brand-forest bg-brand-forest text-white shadow-apple-sm'
                      : 'border-surface-border bg-white text-slate-700 hover:border-slate-300'
                  }`}
                >
                  {sport}
                </button>
              );
            })}
          </div>

          {/* Time Window Chips */}
          <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filter by time window">
            {TIME_WINDOWS.map((win) => {
              const Icon = win.icon;
              const active = timeWindow === win.id;
              return (
                <button
                  key={win.id}
                  type="button"
                  onClick={() => setTimeWindow(win.id)}
                  className={`btn-tactile inline-flex min-h-[40px] items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold ${
                    active
                      ? 'border-brand-brunswick bg-brand-frost text-brand-brunswick'
                      : 'border-surface-border bg-white text-slate-600 hover:bg-surface-cardMuted'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{win.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Slow Network Banner */}
        {slowLoading && (
          <div className="mt-5">
            <SlowNetworkBanner
              steps={['Connecting', 'Fetching Turfs', 'Syncing Rates']}
              activeIndex={slowTimedOut ? 2 : 1}
              timedOut={slowTimedOut}
              onRetry={() => void loadVenues()}
              onKeepWaiting={() => setSlowTimedOut(false)}
            />
          </div>
        )}

        {/* Main Content States */}
        <div className="mt-6">
          {loading ? (
            <VenueCardSkeletonGrid />
          ) : error ? (
            <PortalErrorAlert
              title="Unable to load venues right now"
              reason={error}
              safetyNote="No bookings or payments were affected. Retry when your connection is steady."
              primaryLabel="Retry"
              onPrimary={() => void loadVenues()}
              secondaryLabel={hasActiveFilters ? 'Clear Filters' : undefined}
              onSecondary={hasActiveFilters ? clearFilters : undefined}
            />
          ) : venues.length === 0 ? (
            hasActiveFilters ? (
              <PortalNoResultsCard
                criteriaSummary={`No turfs found ${criteriaEcho}.`}
                suggestion="Try clearing the sport or city search, or switch between Today and Tomorrow."
                primaryLabel="Clear Filters"
                onPrimary={clearFilters}
              />
            ) : (
              <PortalEmptyCard
                icon={<MapPin className="h-6 w-6" aria-hidden="true" />}
                title="No public turfs listed yet"
                description="Partner arenas are going live shortly. Refresh to check newly onboarded grounds or contact BoxMyPitch support."
                ctaLabel="Refresh Venues"
                onCta={() => void loadVenues()}
              />
            )
          ) : (
            <>
              <div className="mb-4 flex items-center justify-between text-xs text-slate-600">
                <span className="tabular-nums font-medium">
                  Showing {venues.length} {venues.length === 1 ? 'venue' : 'venues'}
                  {lastSyncedLabel ? ` · Updated ${lastSyncedLabel} IST` : ''}
                </span>
                {hasActiveFilters && (
                  <button
                    type="button"
                    onClick={clearFilters}
                    className="font-semibold text-brand-forest hover:text-brand-brunswick"
                  >
                    Clear filters
                  </button>
                )}
              </div>

              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
                {venues.map((venue) => {
                  const params = new URLSearchParams();
                  params.set('date', selectedDate);
                  if (timeWindow !== 'all') params.set('window', timeWindow);
                  const detailUrl = `/turfs/${encodeURIComponent(venue.slug)}?${params.toString()}`;

                  return (
                    <article
                      key={venue.id}
                      className="surface-card surface-card-interactive group flex flex-col overflow-hidden rounded-brand-xl"
                    >
                      {/* Thumbnail */}
                      <div className="relative h-44 overflow-hidden bg-[#0B221B]">
                        {venue.thumbnail_url ? (
                          <img
                            src={venue.thumbnail_url}
                            alt={venue.name}
                            className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                          />
                        ) : (
                          <div className="flex h-full w-full flex-col items-center justify-center bg-gradient-to-br from-[#0B221B] via-[#112D24] to-[#004D40] p-5 text-center">
                            <span className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-frost/15 text-brand-frost ring-1 ring-brand-frost/25">
                              <Sparkles className="h-6 w-6" aria-hidden="true" />
                            </span>
                            <span className="mt-2.5 text-xs font-semibold uppercase tracking-wider text-brand-frost/90">
                              Floodlight Turf
                            </span>
                          </div>
                        )}
                        <span className="tabular-nums absolute left-3 top-3 inline-flex items-center gap-1 rounded-full bg-white/95 px-2.5 py-1 text-xs font-semibold text-brand-brunswick shadow-apple-sm">
                          <ShieldCheck className="h-3.5 w-3.5 text-brand-forest" aria-hidden="true" />
                          {formatINR(venue.advance_per_hour)}/hr Advance
                        </span>
                      </div>

                      {/* Card Body */}
                      <div className="flex flex-1 flex-col p-5">
                        <h2 className="text-lg font-bold text-brand-obsidian">
                          {venue.name}
                        </h2>
                        <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-600">
                          <MapPin className="h-4 w-4 shrink-0 text-brand-forest" aria-hidden="true" />
                          <span className="truncate">
                            {venue.area}
                            {venue.city ? `, ${venue.city}` : ''}
                          </span>
                        </p>

                        <div className="mt-3 flex flex-wrap gap-1.5">
                          {venue.active_sports.map((sp) => (
                            <span
                              key={sp}
                              className="rounded-full bg-brand-frost px-2.5 py-1 text-xs font-semibold text-brand-brunswick"
                            >
                              {sp}
                            </span>
                          ))}
                        </div>

                        <div className="mt-auto flex items-center justify-between gap-3 border-t border-slate-100 pt-4">
                          <div>
                            <span className="block text-[11px] font-medium uppercase tracking-wide text-slate-500">
                              Starting from
                            </span>
                            <span className="tabular-nums text-lg font-bold text-brand-obsidian">
                              {formatINR(venue.starting_rate)}
                              <span className="text-xs font-medium text-slate-500">/hr</span>
                            </span>
                          </div>
                          <Link
                            to={detailUrl}
                            className="btn-tactile inline-flex min-h-[44px] items-center gap-1.5 rounded-brand-md bg-brand-forest px-4 py-2 text-sm font-semibold text-white shadow-apple-sm hover:bg-brand-brunswick"
                          >
                            View Slots
                            <ArrowRight className="h-4 w-4" aria-hidden="true" />
                          </Link>
                        </div>
                      </div>
                    </article>
                  );
                })}
              </div>
            </>
          )}
        </div>
      </section>
    </div>
  );
}

export default TurfDiscoveryPage;
