import React, { useState, useEffect, useCallback } from 'react';
import { RefreshCw } from 'lucide-react';
import { LedgerSummary } from '../types/admin';

export interface RevenueCrossCheckPanelProps {
  turf_id: string;
}

const DEFAULT_SUMMARY: LedgerSummary = {
  turf_id: '',
  advances_count: 0,
  advances_total: 0,
  owner_net_share: 0,
  platform_fee_total: 0,
  monthly_platform_fee: 0,
  monthly_fee_cap: null,
  soundbox_upi_total: 0,
  cash_total: 0,
  split_total: 0,
  auto_offset_balance: 0,
  today_total_revenue: 0,
  completed_matches_count: 0,
};

export const RevenueCrossCheckPanel: React.FC<RevenueCrossCheckPanelProps> = ({
  turf_id,
}) => {
  const [summary, setSummary] = useState<LedgerSummary>({
    ...DEFAULT_SUMMARY,
    turf_id,
  });
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [lastUpdated, setLastUpdated] = useState<string>(() =>
    new Date().toLocaleTimeString('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  );

  const todayFormatted = new Date().toLocaleDateString('en-IN', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });

  const fetchSummary = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await fetch(
        `/api/v1/admin/ledger-summary?turf_id=${encodeURIComponent(turf_id)}`
      );
      if (res.ok) {
        const data: LedgerSummary = await res.json();
        setSummary(data);
        setLastUpdated(
          new Date().toLocaleTimeString('en-IN', {
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
          })
        );
      }
    } catch {
      // Preserve last known state on transient network failure
    } finally {
      setIsLoading(false);
    }
  }, [turf_id]);

  useEffect(() => {
    fetchSummary();
  }, [fetchSummary]);

  const advanceRate = summary.advance_per_hour ?? 100;
  const ownerSharePerHr = Math.max(0, advanceRate - 20);

  return (
    <section
      data-testid="revenue-crosscheck-panel"
      className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm text-slate-900 space-y-5 font-sans"
    >
      {/* 1. Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div>
          <h2 className="text-base sm:text-lg font-bold tracking-tight text-slate-900">
            Revenue Cross-Check
          </h2>
          <p className="text-xs font-medium text-slate-500 mt-0.5">{todayFormatted}</p>
        </div>

        <div className="flex items-center gap-3">
          <span
            data-testid="crosscheck-last-updated"
            className="text-xs text-slate-400 tabular-nums"
          >
            Updated: {lastUpdated}
          </span>
          <button
            type="button"
            data-testid="crosscheck-refresh-btn"
            onClick={fetchSummary}
            disabled={isLoading}
            className="px-3 py-1.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-700 text-xs font-semibold flex items-center gap-1.5 hover:bg-emerald-50 hover:text-emerald-700 hover:border-emerald-200 transition cursor-pointer"
          >
            <RefreshCw
              className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`}
            />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* 2. Three-Column Metric Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-slate-50/70 border border-slate-200 rounded-xl p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            UPI / Soundbox
          </p>
          <p
            data-testid="metric-upi-soundbox"
            className="text-2xl font-extrabold text-teal-700 mt-1 tabular-nums"
          >
            ₹{summary.soundbox_upi_total.toLocaleString('en-IN')}
          </p>
        </div>

        <div className="bg-slate-50/70 border border-slate-200 rounded-xl p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Cash Collected
          </p>
          <p
            data-testid="metric-cash-collected"
            className="text-2xl font-extrabold text-amber-600 mt-1 tabular-nums"
          >
            ₹{summary.cash_total.toLocaleString('en-IN')}
          </p>
        </div>

        <div className="bg-emerald-50/60 border border-emerald-200 rounded-xl p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-700">
            Total Today
          </p>
          <p
            data-testid="metric-total-today"
            className="text-2xl font-extrabold text-emerald-700 mt-1 tabular-nums"
          >
            ₹{summary.today_total_revenue.toLocaleString('en-IN')}
          </p>
        </div>
      </div>

      {/* 3. Advance & Universal ₹20/hr Platform Fee Breakdown */}
      <div className="bg-slate-50/80 border border-slate-200/80 rounded-xl p-4 space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="p-3 rounded-xl bg-white border border-slate-200">
            <p className="text-[11px] font-bold text-slate-500 uppercase tracking-wide">
              ₹{advanceRate}/hr Micro-Advances
            </p>
            <p className="text-sm font-bold text-slate-900 mt-1 tabular-nums">
              {summary.advances_count} bookings · ₹
              {summary.advances_total.toLocaleString('en-IN')}
            </p>
          </div>

          <div className="p-3 rounded-xl bg-white border border-slate-200">
            <p className="text-[11px] font-bold text-slate-500 uppercase tracking-wide">
              Owner Net Share (₹{ownerSharePerHr}/hr)
            </p>
            <p
              data-testid="crosscheck-owner-net"
              className="text-sm font-bold text-emerald-700 mt-1 tabular-nums"
            >
              ₹{summary.owner_net_share.toLocaleString('en-IN')}
            </p>
          </div>

          <div className="p-3 rounded-xl bg-white border border-slate-200">
            <p className="text-[11px] font-bold text-slate-500 uppercase tracking-wide">
              Platform Fee (₹20/hr All Bookings)
            </p>
            <p
              data-testid="crosscheck-platform-fee"
              className="text-sm font-bold text-slate-900 mt-1 tabular-nums"
            >
              ₹{summary.monthly_platform_fee.toLocaleString('en-IN')}{' '}
              <span className="text-xs font-medium text-teal-700">
                (this month)
              </span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-medium text-slate-500 pt-1">
          <span>Universal Pay-Per-Hour Billing · Flat ₹20/hr across all confirmed bookings</span>
          <span className="font-semibold text-teal-700 tabular-nums">
            Today&apos;s Fee: ₹{summary.platform_fee_total.toLocaleString('en-IN')}
          </span>
        </div>
      </div>
    </section>
  );
};
