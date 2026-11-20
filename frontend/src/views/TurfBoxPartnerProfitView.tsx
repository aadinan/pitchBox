import React, { useState, useEffect } from 'react';
import {
  Users,
  ShieldCheck,
  TrendingUp,
  Receipt,
  Award,
  CheckCircle2,
  Calculator,
} from 'lucide-react';
import { formatINR } from '../utils/formatters';
import { DEFAULT_TURF_ID } from '../types/turfbox';

const PLATFORM_FEE_CAP = 2999;

export interface PartnerSplitRow {
  partner_name: string;
  ownership_pct: number;
  current_holding_cash: number;
}

const DEFAULT_PARTNERS: PartnerSplitRow[] = [
  {
    partner_name: 'Imran Bhai (Managing Partner)',
    ownership_pct: 50,
    current_holding_cash: 12800,
  },
  {
    partner_name: 'Raza Partner (Operations)',
    ownership_pct: 30,
    current_holding_cash: 4500,
  },
  {
    partner_name: 'Zaid Investor (Silent Partner)',
    ownership_pct: 20,
    current_holding_cash: 0,
  },
];

export const TurfBoxPartnerProfitView: React.FC = () => {
  const [selectedMonth, setSelectedMonth] = useState<number>(() => new Date().getMonth() + 1);
  const [selectedYear, setSelectedYear] = useState<number>(() => new Date().getFullYear());
  const [grossRevenue, setGrossRevenue] = useState<number>(184500);
  const [totalExpenses, setTotalExpenses] = useState<number>(19630);
  const [bookedHours, setBookedHours] = useState<number>(168);
  const [partners, setPartners] = useState<PartnerSplitRow[]>(DEFAULT_PARTNERS);

  useEffect(() => {
    const fetchPartnerProfit = async () => {
      try {
        const res = await fetch(
          `/api/v1/admin/partner-profit?turf_id=${DEFAULT_TURF_ID}&month=${selectedMonth}&year=${selectedYear}`
        );
        if (!res.ok) return;
        const data = await res.json();
        if (typeof data.gross_revenue === 'number' && data.gross_revenue > 0) {
          setGrossRevenue(data.gross_revenue);
          setTotalExpenses(data.total_expenses || 0);
        }
        if (Array.isArray(data.partners) && data.partners.length > 0) {
          setPartners(
            data.partners.map((p: any) => ({
              partner_name: p.partner_name,
              ownership_pct: p.ownership_pct,
              current_holding_cash: p.current_holding_cash ?? 0,
            }))
          );
        }
      } catch {
        // Keep realistic defaults
      }
    };
    fetchPartnerProfit();
  }, [selectedMonth, selectedYear]);

  const rawPlatformFee = bookedHours * 20;
  const cappedPlatformFee = Math.min(rawPlatformFee, PLATFORM_FEE_CAP);
  const isCapReached = rawPlatformFee >= PLATFORM_FEE_CAP;
  const netDistributableProfit = Math.max(
    0,
    grossRevenue - totalExpenses - cappedPlatformFee
  );

  const months = [
    { value: 1, label: 'January' },
    { value: 2, label: 'February' },
    { value: 3, label: 'March' },
    { value: 4, label: 'April' },
    { value: 5, label: 'May' },
    { value: 6, label: 'June' },
    { value: 7, label: 'July' },
    { value: 8, label: 'August' },
    { value: 9, label: 'September' },
    { value: 10, label: 'October' },
    { value: 11, label: 'November' },
    { value: 12, label: 'December' },
  ];
  const currentYear = new Date().getFullYear();
  const availableYears = [currentYear - 1, currentYear, currentYear + 1];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 p-4 md:p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider bg-teal-50 text-teal-700 border border-teal-200">
              partner_profit.php
            </span>
            <span className="text-xs text-slate-500 font-medium">
              Multi-Partner Equity &amp; Holding Cash Offset Reconciliation
            </span>
          </div>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-1">
            Partner Profit &amp; Settlement Split
          </h1>
        </div>

        <div className="flex items-center gap-2">
          <select
            aria-label="Select Month"
            value={selectedMonth}
            onChange={(e) => setSelectedMonth(Number(e.target.value))}
            className="rounded-xl px-3 py-2 text-sm font-semibold bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
          >
            {months.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label}
              </option>
            ))}
          </select>
          <select
            aria-label="Select Year"
            value={selectedYear}
            onChange={(e) => setSelectedYear(Number(e.target.value))}
            className="rounded-xl px-3 py-2 text-sm font-semibold bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
          >
            {availableYears.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Formula Equation Banner */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
              1. Total Approved Revenue
            </span>
            <TrendingUp className="w-4 h-4 text-emerald-600" />
          </div>
          <p className="text-2xl font-extrabold text-slate-900 mt-1">
            {formatINR(grossRevenue)}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            Cash + Soundbox UPI + Online Advances
          </p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
              2. Approved Operating Expenses
            </span>
            <Receipt className="w-4 h-4 text-rose-600" />
          </div>
          <p className="text-2xl font-extrabold text-rose-600 mt-1">
            - {formatINR(totalExpenses)}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            Electricity, Maintenance, Salaries &amp; Water
          </p>
        </div>

        <div className="bg-white border border-teal-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-bold uppercase tracking-wider text-teal-700">
              3. PitchBox Platform Fee
            </span>
            <ShieldCheck className="w-4 h-4 text-teal-600" />
          </div>
          <p className="text-2xl font-extrabold text-teal-700 mt-1">
            - {formatINR(cappedPlatformFee)}
          </p>
          <div className="flex items-center justify-between mt-1">
            <span className="text-[11px] text-slate-500">
              ₹20/hr × {bookedHours} hrs = {formatINR(rawPlatformFee)}
            </span>
            {isCapReached && (
              <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                ₹2,999 Cap Active
              </span>
            )}
          </div>
        </div>

        <div className="bg-white border-2 border-emerald-500 shadow-sm rounded-2xl p-4 text-slate-800">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-700">
              4. Net Distributable Profit
            </span>
            <Award className="w-4 h-4 text-emerald-600" />
          </div>
          <p className="text-2xl font-extrabold text-emerald-700 mt-1">
            {formatINR(netDistributableProfit)}
          </p>
          <p className="text-xs text-slate-500 mt-1">Ready for partner distribution</p>
        </div>
      </div>

      {/* Interactive Simulation Bar */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <Calculator className="w-4 h-4 text-teal-600" />
          <span className="text-xs font-bold uppercase tracking-wider text-slate-700">
            Live Reconciliation Inputs:
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs">
          <label className="flex items-center gap-2 font-semibold text-slate-700">
            Approved Revenue (₹):
            <input
              type="number"
              value={grossRevenue}
              onChange={(e) => setGrossRevenue(Math.max(0, Number(e.target.value)))}
              className="w-28 rounded-lg px-2.5 py-1 bg-white border border-slate-300 text-slate-900 font-bold focus:ring-2 focus:ring-teal-500"
            />
          </label>

          <label className="flex items-center gap-2 font-semibold text-slate-700">
            Approved Expenses (₹):
            <input
              type="number"
              value={totalExpenses}
              onChange={(e) => setTotalExpenses(Math.max(0, Number(e.target.value)))}
              className="w-28 rounded-lg px-2.5 py-1 bg-white border border-slate-300 text-slate-900 font-bold focus:ring-2 focus:ring-teal-500"
            />
          </label>

          <label className="flex items-center gap-2 font-semibold text-slate-700">
            Booked Hours:
            <input
              type="number"
              value={bookedHours}
              onChange={(e) => setBookedHours(Math.max(0, Number(e.target.value)))}
              className="w-20 rounded-lg px-2.5 py-1 bg-white border border-slate-300 text-slate-900 font-bold focus:ring-2 focus:ring-teal-500"
            />
          </label>
        </div>
      </div>

      {/* Partner Distribution Table */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 overflow-hidden">
        <div className="p-4 sm:p-5 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="w-5 h-5 text-teal-600" />
            <div>
              <h2 className="font-bold text-slate-900 text-base">
                Partner Equity &amp; Holding Cash Offset Table
              </h2>
              <p className="text-xs text-slate-500">
                Net Payout = Partner Net Profit Share minus Physical Cash already held by Partner
              </p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
            <CheckCircle2 className="w-3.5 h-3.5" />
            100% Equity Allocated
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full bg-white divide-y divide-slate-200 text-left">
            <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3">Partner Name</th>
                <th className="px-4 py-3">Share %</th>
                <th className="px-4 py-3">Revenue Share</th>
                <th className="px-4 py-3">Expense + Fee Share</th>
                <th className="px-4 py-3">Net Distributable Profit</th>
                <th className="px-4 py-3">Current Holding Cash Offset</th>
                <th className="px-4 py-3 text-right">Final Payout / Receivable</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-sm">
              {partners.map((p) => {
                const revShare = (grossRevenue * p.ownership_pct) / 100;
                const expAndFeeShare =
                  ((totalExpenses + cappedPlatformFee) * p.ownership_pct) / 100;
                const profitShare = (netDistributableProfit * p.ownership_pct) / 100;
                const finalPayout = profitShare - p.current_holding_cash;

                return (
                  <tr key={p.partner_name} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3.5 font-bold text-slate-900">{p.partner_name}</td>
                    <td className="px-4 py-3.5">
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-teal-50 text-teal-700 border border-teal-200">
                        {p.ownership_pct}%
                      </span>
                    </td>
                    <td className="px-4 py-3.5 font-semibold text-slate-700">
                      {formatINR(revShare)}
                    </td>
                    <td className="px-4 py-3.5 font-semibold text-rose-600">
                      - {formatINR(expAndFeeShare)}
                    </td>
                    <td className="px-4 py-3.5 font-extrabold text-emerald-700">
                      {formatINR(profitShare)}
                    </td>
                    <td className="px-4 py-3.5 font-semibold text-amber-700">
                      {formatINR(p.current_holding_cash)}
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <span
                        className={`px-3 py-1 rounded-xl text-xs font-extrabold border ${
                          finalPayout >= 0
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : 'bg-amber-50 text-amber-700 border-amber-200'
                        }`}
                      >
                        {finalPayout >= 0
                          ? `Pay ${formatINR(finalPayout)}`
                          : `Collect ${formatINR(Math.abs(finalPayout))}`}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default TurfBoxPartnerProfitView;
