import React from 'react';
import {
  TrendingUp,
  Banknote,
  Smartphone,
  Wallet,
  Hourglass,
  Receipt,
  Trophy,
  Archive,
  Plus,
  ClipboardList,
  FileBarChart,
  PieChart,
} from 'lucide-react';
import { FinancialSnapshot, NavigationTab } from '../types/turfbox';

interface TurfBoxDashboardViewProps {
  snapshot: FinancialSnapshot;
  onOpenNewBooking: () => void;
  onNavigateTab: (tab: NavigationTab) => void;
  onOpenOfflineSettle: () => void;
}

export const TurfBoxDashboardView: React.FC<TurfBoxDashboardViewProps> = ({
  snapshot,
  onOpenNewBooking,
  onNavigateTab,
  onOpenOfflineSettle,
}) => {
  const kpiCards = [
    {
      id: 'revenue_approved',
      label: 'REVENUE (APPROVED)',
      value: `₹${snapshot.revenue_approved.toLocaleString('en-IN')}`,
      sub: 'Confirmed & settled matches',
      icon: <TrendingUp className="w-5 h-5 text-[#10B981]" />,
      accent: 'border-[#10B981]/40',
    },
    {
      id: 'cash_collected',
      label: 'CASH COLLECTED',
      value: `₹${snapshot.cash_collected.toLocaleString('en-IN')}`,
      sub: 'Physical desk settlements',
      icon: <Banknote className="w-5 h-5 text-amber-400" />,
      accent: 'border-amber-500/40',
    },
    {
      id: 'online_collected_net',
      label: 'ONLINE COLLECTED (NET)',
      value: `₹${snapshot.online_collected_net.toLocaleString('en-IN')}`,
      sub: `Coll: ₹${snapshot.online_gross_collection} | Exp: ₹${snapshot.online_expenses}`,
      icon: <Smartphone className="w-5 h-5 text-cyan-400" />,
      accent: 'border-cyan-500/40',
    },
    {
      id: 'physical_cash_with_staff',
      label: 'PHYSICAL CASH WITH STAFF',
      value: `₹${snapshot.physical_cash_with_staff.toLocaleString('en-IN')}`,
      sub: 'Awaiting owner handover',
      icon: <Wallet className="w-5 h-5 text-[#14B8A6]" />,
      accent: 'border-[#14B8A6]/40',
    },
    {
      id: 'pending_approval',
      label: 'PENDING APPROVAL',
      value: `${snapshot.pending_approval}`,
      sub: 'Unverified handovers / vouchers',
      icon: <Hourglass className="w-5 h-5 text-amber-300" />,
      accent: 'border-amber-400/40',
    },
    {
      id: 'total_expenses',
      label: 'TOTAL EXPENSES',
      value: `₹${snapshot.total_expenses.toLocaleString('en-IN')}`,
      sub: 'Turf maintenance & power',
      icon: <Receipt className="w-5 h-5 text-rose-400" />,
      accent: 'border-rose-500/40',
    },
    {
      id: 'net_revenue',
      label: 'NET REVENUE',
      value: `₹${snapshot.net_revenue.toLocaleString('en-IN')}`,
      sub: 'Approved revenue minus expenses',
      icon: <Trophy className="w-5 h-5 text-emerald-400" />,
      accent: 'border-emerald-500/40',
    },
    {
      id: 'current_holding_cash',
      label: 'CURRENT HOLDING CASH',
      value: `₹${snapshot.current_holding_cash.toLocaleString('en-IN')}`,
      sub: 'Net drawer balance after expenses',
      icon: <Archive className="w-5 h-5 text-sky-400" />,
      accent: 'border-sky-500/40',
    },
  ];

  return (
    <div data-testid="turfbox-dashboard-view" className="space-y-6">
      {/* Top Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-[#0F766E] via-[#0D9488] to-[#0B1120] p-5 border border-[#14B8A6]/30 shadow-lg flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="inline-block px-2.5 py-0.5 rounded-full bg-black/30 text-[#14B8A6] font-mono text-[10px] font-extrabold uppercase tracking-widest mb-1.5">
            OVERVIEW
          </span>
          <h2 className="text-2xl font-extrabold text-white tracking-tight">
            Dashboard
          </h2>
          <p className="text-xs font-medium text-teal-100 mt-0.5">
            October 2026 · Financial snapshot
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {/* Month Selector Pill */}
          <div className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#090D16]/80 border border-[#1E293B] text-xs font-bold text-white">
            <span>October 2026</span>
            <span className="px-2 py-0.5 rounded-full bg-emerald-500/20 text-[#10B981] font-mono text-[10px] font-extrabold uppercase">
              Open
            </span>
          </div>

          <button
            type="button"
            onClick={onOpenNewBooking}
            data-testid="dashboard-new-booking-btn"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0D9488] hover:bg-[#0F766E] border border-white/20 text-white text-xs font-extrabold shadow"
          >
            <Plus className="w-4 h-4" />
            <span>+ New Booking</span>
          </button>

          <button
            type="button"
            onClick={() => onNavigateTab('bookings')}
            data-testid="dashboard-booking-list-btn"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#0B1120] hover:bg-[#1E293B] border border-[#334155] text-slate-200 text-xs font-bold"
          >
            <ClipboardList className="w-4 h-4 text-[#14B8A6]" />
            <span>Booking List</span>
          </button>
        </div>
      </div>

      {/* 8-Metric Financial Cards (4x2 Grid) */}
      <div
        data-testid="dashboard-kpi-grid"
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
      >
        {kpiCards.map((card) => (
          <div
            key={card.id}
            data-testid={`kpi-card-${card.id}`}
            className={`p-4 rounded-2xl bg-[#0B1120] border ${card.accent} shadow-md flex flex-col justify-between gap-3`}
          >
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-extrabold uppercase tracking-wider text-slate-400">
                {card.label}
              </span>
              <div className="p-2 rounded-xl bg-[#0F172A] border border-[#1E293B]">
                {card.icon}
              </div>
            </div>
            <div>
              <div className="text-2xl font-mono font-extrabold text-white">
                {card.value}
              </div>
              <div className="text-[11px] font-medium text-slate-400 mt-0.5">
                {card.sub}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Action Buttons Bar */}
      <div className="flex flex-wrap items-center gap-3 p-3.5 rounded-2xl bg-[#0B1120] border border-[#1E293B]">
        <button
          type="button"
          onClick={onOpenOfflineSettle}
          data-testid="action-offline-payment"
          className="px-4 py-2 rounded-xl bg-[#0D9488] hover:bg-[#0F766E] text-white text-xs font-extrabold transition shadow"
        >
          Offline Payment
        </button>

        <button
          type="button"
          onClick={() => onNavigateTab('finance')}
          data-testid="action-add-expense"
          className="px-4 py-2 rounded-xl bg-[#F43F5E] hover:bg-rose-600 text-white text-xs font-extrabold transition shadow"
        >
          Add Expense
        </button>

        <button
          type="button"
          onClick={() => onNavigateTab('finance')}
          data-testid="action-reports"
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0F172A] hover:bg-[#1E293B] border border-[#334155] text-slate-200 text-xs font-bold transition"
        >
          <FileBarChart className="w-3.5 h-3.5 text-cyan-400" />
          <span>Reports</span>
        </button>

        <button
          type="button"
          onClick={() => onNavigateTab('partner_profit')}
          data-testid="action-partner-profit"
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0F172A] hover:bg-[#1E293B] border border-[#334155] text-slate-200 text-xs font-bold transition"
        >
          <PieChart className="w-3.5 h-3.5 text-emerald-400" />
          <span>Partner Profit</span>
        </button>
      </div>

      {/* Visual Breakdown Cards (3 Columns) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* 1. Revenue by Ground */}
        <div
          data-testid="card-revenue-by-ground"
          className="p-5 rounded-2xl bg-[#0B1120] border border-[#1E293B] space-y-4"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-extrabold text-white">Revenue by Ground</h3>
            <span className="text-[11px] font-mono text-[#14B8A6]">MCGA / MCGB / MCGC</span>
          </div>
          <div className="space-y-3">
            {snapshot.revenue_by_ground.map((g) => (
              <div
                key={g.ground_id}
                className="p-3 rounded-xl bg-[#0F172A] border border-[#1E293B] flex items-center justify-between"
              >
                <div>
                  <div className="text-xs font-extrabold text-white">
                    {g.ground_id} — {g.ground_label}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    {g.bookings_count} completed sessions
                  </div>
                </div>
                <div className="font-mono text-sm font-extrabold text-[#10B981]">
                  ₹{g.revenue.toLocaleString('en-IN')}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* 2. Cash vs Online */}
        <div
          data-testid="card-cash-vs-online"
          className="p-5 rounded-2xl bg-[#0B1120] border border-[#1E293B] space-y-4"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-extrabold text-white">Cash vs Online</h3>
            <span className="text-[11px] font-mono text-slate-400">Collection Split</span>
          </div>

          <div className="space-y-3 pt-1">
            <div>
              <div className="flex justify-between text-xs font-bold mb-1">
                <span className="text-amber-400">💵 Cash Collection</span>
                <span className="font-mono text-white">
                  ₹{snapshot.cash_vs_online.cash_amount.toLocaleString('en-IN')} (
                  {snapshot.cash_vs_online.cash_pct}%)
                </span>
              </div>
              <div className="w-full h-2.5 rounded-full bg-[#0F172A] overflow-hidden">
                <div
                  className="h-full bg-amber-400 rounded-full"
                  style={{ width: `${snapshot.cash_vs_online.cash_pct}%` }}
                />
              </div>
            </div>

            <div>
              <div className="flex justify-between text-xs font-bold mb-1">
                <span className="text-[#14B8A6]">🔊 UPI / Online Net</span>
                <span className="font-mono text-white">
                  ₹{snapshot.cash_vs_online.online_amount.toLocaleString('en-IN')} (
                  {snapshot.cash_vs_online.online_pct}%)
                </span>
              </div>
              <div className="w-full h-2.5 rounded-full bg-[#0F172A] overflow-hidden">
                <div
                  className="h-full bg-[#0D9488] rounded-full"
                  style={{ width: `${snapshot.cash_vs_online.online_pct}%` }}
                />
              </div>
            </div>
          </div>
        </div>

        {/* 3. User Wise Holding Balances */}
        <div
          data-testid="card-user-holding-balances"
          className="p-5 rounded-2xl bg-[#0B1120] border border-[#1E293B] space-y-4"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-extrabold text-white">
              User Wise Holding Balances
            </h3>
            <span className="text-[11px] font-mono text-amber-400">Anti-Leakage</span>
          </div>

          <div className="space-y-2.5">
            {snapshot.staff_holdings.map((staff) => (
              <div
                key={staff.staff_name}
                className="p-3 rounded-xl bg-[#0F172A] border border-[#1E293B] flex items-center justify-between"
              >
                <div>
                  <div className="text-xs font-extrabold text-white">
                    {staff.staff_name}
                  </div>
                  <div className="text-[10px] font-mono uppercase text-slate-400">
                    {staff.role}
                  </div>
                </div>
                <div className="text-right">
                  <div className="font-mono text-xs font-extrabold text-amber-300">
                    In Hand: ₹{staff.cash_in_hand.toLocaleString('en-IN')}
                  </div>
                  <div className="font-mono text-[10px] text-slate-400">
                    Pending: ₹{staff.pending_handover.toLocaleString('en-IN')}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
