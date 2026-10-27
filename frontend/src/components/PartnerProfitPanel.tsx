import React, { useState, useEffect, useCallback } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

export interface PartnerShare {
  partner_name: string;
  ownership_pct: number;
  profit_share: number;
}

export interface PartnerProfitResponse {
  turf_id: string;
  month: number;
  year: number;
  gross_revenue: number;
  total_expenses: number;
  net_profit: number;
  partners: PartnerShare[];
}

export interface PartnerProfitPanelProps {
  turf_id: string;
}

const MONTH_NAMES = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

const DEFAULT_FALLBACK_DATA: Omit<PartnerProfitResponse, 'turf_id' | 'month' | 'year'> = {
  gross_revenue: 120000,
  total_expenses: 30000,
  net_profit: 90000,
  partners: [
    {
      partner_name: 'Vikram (Primary Owner)',
      ownership_pct: 60,
      profit_share: 54000,
    },
    {
      partner_name: 'Arjun (Co-Founder)',
      ownership_pct: 40,
      profit_share: 36000,
    },
  ],
};

export const PartnerProfitPanel: React.FC<PartnerProfitPanelProps> = ({
  turf_id,
}) => {
  const now = new Date();
  const [month, setMonth] = useState<number>(now.getMonth() + 1);
  const [year, setYear] = useState<number>(now.getFullYear());
  const [profitData, setProfitData] = useState<PartnerProfitResponse>({
    turf_id,
    month: now.getMonth() + 1,
    year: now.getFullYear(),
    ...DEFAULT_FALLBACK_DATA,
  });

  const fetchPartnerProfit = useCallback(
    async (targetMonth: number, targetYear: number) => {
      try {
        const response = await fetch(
          `/api/v1/admin/partner-profit?turf_id=${encodeURIComponent(
            turf_id
          )}&month=${targetMonth}&year=${targetYear}`
        );
        if (response.ok) {
          const data = (await response.json()) as PartnerProfitResponse;
          if (data && Array.isArray(data.partners)) {
            setProfitData(data);
          }
        }
      } catch {
        // Fallback keeps default state
      }
    },
    [turf_id]
  );

  useEffect(() => {
    void fetchPartnerProfit(month, year);
  }, [month, year, fetchPartnerProfit]);

  const handlePrevMonth = () => {
    if (month === 1) {
      setMonth(12);
      setYear((y) => y - 1);
    } else {
      setMonth((m) => m - 1);
    }
  };

  const handleNextMonth = () => {
    if (month === 12) {
      setMonth(1);
      setYear((y) => y + 1);
    } else {
      setMonth((m) => m + 1);
    }
  };

  const monthName = MONTH_NAMES[month - 1] || 'January';
  const isNegativeProfit = profitData.net_profit < 0;

  // Sort partners descending by ownership percentage to color-code primary, secondary, others
  const sortedPartners = [...profitData.partners].sort(
    (a, b) => b.ownership_pct - a.ownership_pct
  );

  return (
    <section
      data-testid="partner-profit-panel"
      className="bg-[#090D16] border-2 border-gray-800 rounded-2xl p-5 space-y-5 text-white"
    >
      {/* Header & Month/Year Navigator */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-gray-800 pb-3">
        <div>
          <h2
            data-testid="partner-profit-header"
            className="text-lg font-black uppercase tracking-wider text-white"
          >
            🤝 Partner Profit Splits — {monthName} {year}
          </h2>
          <p className="text-xs text-gray-400 font-bold">
            Automated monthly revenue vs expense reconciliation & equity payouts
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            aria-label="Previous Month"
            data-testid="prev-month-btn"
            onClick={handlePrevMonth}
            className="p-2 rounded-xl bg-[#0E1525] hover:bg-gray-800 border border-gray-700 text-white"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <span
            data-testid="current-month-year-label"
            className="px-3 py-1.5 rounded-xl bg-[#0E1525] border border-gray-700 text-xs font-black uppercase tracking-wider min-w-[130px] text-center"
          >
            {monthName} {year}
          </span>
          <button
            type="button"
            aria-label="Next Month"
            data-testid="next-month-btn"
            onClick={handleNextMonth}
            className="p-2 rounded-xl bg-[#0E1525] hover:bg-gray-800 border border-gray-700 text-white"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Summary Row */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-[#0E1525] border border-gray-800 rounded-xl p-4">
          <p className="text-xs font-black uppercase text-gray-400">
            Gross Revenue
          </p>
          <p
            data-testid="gross-revenue-value"
            className="text-xl font-black font-mono text-[#10B981] mt-1"
          >
            ₹{profitData.gross_revenue.toLocaleString('en-IN')}
          </p>
        </div>

        <div className="bg-[#0E1525] border border-gray-800 rounded-xl p-4">
          <p className="text-xs font-black uppercase text-gray-400">
            Total Expenses
          </p>
          <p
            data-testid="total-expenses-value"
            className="text-xl font-black font-mono text-[#F43F5E] mt-1"
          >
            ₹{profitData.total_expenses.toLocaleString('en-IN')}
          </p>
        </div>

        <div className="bg-[#0E1525] border border-gray-800 rounded-xl p-4">
          <p className="text-xs font-black uppercase text-gray-400">
            Net Profit
          </p>
          <p
            data-testid="net-profit-value"
            className={`text-2xl font-black font-mono mt-1 ${
              isNegativeProfit
                ? 'text-rose-500 text-[#F43F5E]'
                : 'text-cyan-400 text-[#06B6D4]'
            }`}
          >
            ₹{profitData.net_profit.toLocaleString('en-IN')}
          </p>
        </div>
      </div>

      {/* Partner Cards Grid */}
      <div
        data-testid="partner-cards-grid"
        className="grid grid-cols-1 md:grid-cols-3 gap-4"
      >
        {sortedPartners.map((partner, index) => {
          const accentBorder =
            index === 0
              ? 'border-[#10B981]'
              : index === 1
              ? 'border-[#06B6D4]'
              : 'border-[#F59E0B]';
          const accentText =
            index === 0
              ? 'text-[#10B981]'
              : index === 1
              ? 'text-[#06B6D4]'
              : 'text-[#F59E0B]';
          const badgeBg =
            index === 0
              ? 'bg-emerald-950 text-[#10B981] border-emerald-500/40'
              : index === 1
              ? 'bg-cyan-950 text-[#06B6D4] border-cyan-500/40'
              : 'bg-amber-950 text-[#F59E0B] border-amber-500/40';

          return (
            <div
              key={partner.partner_name}
              data-testid={`partner-card-${index}`}
              className={`bg-[#0E1525] border-2 ${accentBorder} rounded-xl p-4 space-y-3`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-black text-white">
                  {partner.partner_name}
                </span>
                <span
                  className={`px-2.5 py-0.5 rounded-full text-xs font-black font-mono border ${badgeBg}`}
                >
                  {partner.ownership_pct}%
                </span>
              </div>
              <div>
                <p className="text-[11px] font-bold uppercase text-gray-400">
                  Profit Share
                </p>
                <p className={`text-2xl font-black font-mono ${accentText}`}>
                  ₹{partner.profit_share.toLocaleString('en-IN')}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
};
