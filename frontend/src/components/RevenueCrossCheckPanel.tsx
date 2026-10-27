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
  monthly_fee_cap: 2999,
  is_cap_reached: false,
  fee_cap_progress: 0,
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

  const progressWidth = Math.min(Math.max(summary.fee_cap_progress, 0), 100);

  return (
    <section
      data-testid="revenue-crosscheck-panel"
      className="bg-[#090D16] border-2 border-[#1E293B] rounded-2xl p-4 sm:p-5 text-white space-y-4"
    >
      {/* 1. Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E293B] pb-3">
        <div>
          <h2 className="text-base sm:text-lg font-black tracking-tight text-white">
            📊 Revenue Cross-Check
          </h2>
          <p className="text-xs font-bold text-gray-400">{todayFormatted}</p>
        </div>

        <div className="flex items-center gap-2">
          <span
            data-testid="crosscheck-last-updated"
            className="text-[11px] font-mono text-gray-400"
          >
            Updated: {lastUpdated}
          </span>
          <button
            type="button"
            data-testid="crosscheck-refresh-btn"
            onClick={fetchSummary}
            disabled={isLoading}
            className="px-3 py-1.5 rounded-xl bg-[#0F1927] border border-[#06B6D4] text-[#06B6D4] text-xs font-black uppercase flex items-center gap-1.5 hover:bg-[#06B6D4]/10 transition"
          >
            <RefreshCw
              className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`}
            />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* 2. Three-Column Metric Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="bg-[#0F1927] border-2 border-[#06B6D4]/60 rounded-xl p-3.5">
          <p className="text-xs font-black uppercase text-[#06B6D4]">
            UPI / Soundbox
          </p>
          <p
            data-testid="metric-upi-soundbox"
            className="text-xl font-mono font-black text-[#06B6D4] mt-1"
          >
            ₹{summary.soundbox_upi_total.toLocaleString('en-IN')}
          </p>
        </div>

        <div className="bg-[#0F1927] border-2 border-[#F59E0B]/60 rounded-xl p-3.5">
          <p className="text-xs font-black uppercase text-[#F59E0B]">
            Cash Collected
          </p>
          <p
            data-testid="metric-cash-collected"
            className="text-xl font-mono font-black text-[#F59E0B] mt-1"
          >
            ₹{summary.cash_total.toLocaleString('en-IN')}
          </p>
        </div>

        <div className="bg-[#0F1927] border-2 border-[#10B981] rounded-xl p-3.5">
          <p className="text-xs font-black uppercase text-[#10B981]">
            Total Today
          </p>
          <p
            data-testid="metric-total-today"
            className="text-2xl font-mono font-black text-[#10B981] mt-1"
          >
            ₹{summary.today_total_revenue.toLocaleString('en-IN')}
          </p>
        </div>
      </div>

      {/* 3. Advance Breakdown */}
      <div className="bg-[#0F1927] border border-gray-800 rounded-xl p-3.5 space-y-2.5">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="p-2.5 rounded-lg bg-[#090D16] border border-gray-800">
            <p className="font-bold text-gray-400 uppercase">
              ₹100/hr Micro-Advances
            </p>
            <p className="text-sm font-mono font-black text-white mt-0.5">
              {summary.advances_count} bookings • ₹
              {summary.advances_total.toLocaleString('en-IN')}
            </p>
          </div>

          <div className="p-2.5 rounded-lg bg-[#090D16] border border-gray-800">
            <p className="font-bold text-gray-400 uppercase">
              Owner Net Share (₹80/hr)
            </p>
            <p
              data-testid="crosscheck-owner-net"
              className="text-sm font-mono font-black text-[#10B981] mt-0.5"
            >
              ₹{summary.owner_net_share.toLocaleString('en-IN')}
            </p>
          </div>

          <div className="p-2.5 rounded-lg bg-[#090D16] border border-gray-800">
            <p className="font-bold text-gray-400 uppercase">Platform Fee</p>
            <p className="text-sm font-mono font-black text-white mt-0.5">
              ₹{summary.monthly_platform_fee.toLocaleString('en-IN')}{' '}
              <span className="text-xs text-[#06B6D4]">
                ({summary.fee_cap_progress.toFixed(0)}% of ₹2,999/month cap)
              </span>
            </p>
          </div>
        </div>

        {summary.is_cap_reached && (
          <div
            data-testid="cap-reached-badge"
            className="px-3 py-2 rounded-xl bg-[#F43F5E]/20 border-2 border-[#F43F5E] text-[#F43F5E] text-xs font-black uppercase tracking-wide flex items-center justify-between"
          >
            <span>✅ CAP REACHED — No more fees this month</span>
            <span className="font-mono">₹2,999 / ₹2,999</span>
          </div>
        )}

        {/* 4. Monthly Fee Cap Progress Bar */}
        <div className="space-y-1 pt-1">
          <div className="flex items-center justify-between text-xs font-black uppercase">
            <span className="text-gray-300">Monthly Fee Cap</span>
            <span className="font-mono text-[#06B6D4]">
              {summary.fee_cap_progress.toFixed(0)}% of ₹2,999/month cap
            </span>
          </div>
          <div className="w-full h-3 bg-[#0F1927] border border-gray-700 rounded-full overflow-hidden">
            <div
              data-testid="fee-cap-progress-bar"
              className="h-full bg-[#06B6D4] transition-all duration-300"
              style={{ width: `${progressWidth}%` }}
            />
          </div>
        </div>
      </div>
    </section>
  );
};
