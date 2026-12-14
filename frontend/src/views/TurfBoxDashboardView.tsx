import React, { useState } from 'react';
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
  X,
} from 'lucide-react';
import { FinancialSnapshot, NavigationTab } from '../types/turfbox';

interface TurfBoxDashboardViewProps {
  snapshot: FinancialSnapshot;
  onOpenNewBooking: () => void;
  onNavigateTab: (tab: NavigationTab) => void;
  onOpenOfflineSettle: () => void;
  onAddExpense?: (expense: {
    category: string;
    amount: number;
    payment_mode: 'CASH' | 'ONLINE';
    notes: string;
  }) => void;
}

export const TurfBoxDashboardView: React.FC<TurfBoxDashboardViewProps> = ({
  snapshot,
  onOpenNewBooking,
  onNavigateTab,
  onOpenOfflineSettle,
  onAddExpense,
}) => {
  const [isExpenseModalOpen, setIsExpenseModalOpen] = useState<boolean>(false);
  const [isPartnerModalOpen, setIsPartnerModalOpen] = useState<boolean>(false);
  const [expCategory, setExpCategory] = useState<string>('Floodlight Diesel / Power');
  const [expAmount, setExpAmount] = useState<number>(500);
  const [expMode, setExpMode] = useState<'CASH' | 'ONLINE'>('CASH');
  const [expNotes, setExpNotes] = useState<string>('');

  const kpiCards = [
    {
      id: 'revenue_approved',
      label: 'REVENUE (APPROVED)',
      value: `₹${snapshot.revenue_approved.toLocaleString('en-IN')}`,
      sub: 'Confirmed & settled matches',
      icon: <TrendingUp className="w-5 h-5 text-emerald-600" />,
      accent: 'border-slate-200',
    },
    {
      id: 'cash_collected',
      label: 'CASH COLLECTED',
      value: `₹${snapshot.cash_collected.toLocaleString('en-IN')}`,
      sub: 'Physical desk settlements',
      icon: <Banknote className="w-5 h-5 text-amber-600" />,
      accent: 'border-slate-200',
    },
    {
      id: 'online_collected_net',
      label: 'ONLINE COLLECTED (NET)',
      value: `₹${snapshot.online_collected_net.toLocaleString('en-IN')}`,
      sub: `Coll: ₹${snapshot.online_gross_collection} | Exp: ₹${snapshot.online_expenses}`,
      icon: <Smartphone className="w-5 h-5 text-teal-600" />,
      accent: 'border-slate-200',
    },
    {
      id: 'physical_cash_with_staff',
      label: 'PHYSICAL CASH WITH STAFF',
      value: `₹${snapshot.physical_cash_with_staff.toLocaleString('en-IN')}`,
      sub: 'Awaiting owner handover',
      icon: <Wallet className="w-5 h-5 text-indigo-600" />,
      accent: 'border-slate-200',
    },
    {
      id: 'pending_approval',
      label: 'PENDING APPROVAL',
      value: `${snapshot.pending_approval}`,
      sub: 'Unverified handovers / vouchers',
      icon: <Hourglass className="w-5 h-5 text-amber-500" />,
      accent: 'border-slate-200',
    },
    {
      id: 'total_expenses',
      label: 'TOTAL EXPENSES',
      value: `₹${snapshot.total_expenses.toLocaleString('en-IN')}`,
      sub: 'Turf maintenance & power',
      icon: <Receipt className="w-5 h-5 text-rose-600" />,
      accent: 'border-slate-200',
    },
    {
      id: 'net_revenue',
      label: 'NET REVENUE',
      value: `₹${snapshot.net_revenue.toLocaleString('en-IN')}`,
      sub: 'Approved revenue minus expenses',
      icon: <Trophy className="w-5 h-5 text-emerald-600" />,
      accent: 'border-slate-200',
    },
    {
      id: 'current_holding_cash',
      label: 'CURRENT HOLDING CASH',
      value: `₹${snapshot.current_holding_cash.toLocaleString('en-IN')}`,
      sub: 'Net drawer balance after expenses',
      icon: <Archive className="w-5 h-5 text-sky-600" />,
      accent: 'border-slate-200',
    },
  ];

  const handleExpenseSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (onAddExpense && expAmount > 0) {
      onAddExpense({
        category: expCategory,
        amount: expAmount,
        payment_mode: expMode,
        notes: expNotes,
      });
    }
    setIsExpenseModalOpen(false);
    setExpNotes('');
  };

  return (
    <div data-testid="turfbox-dashboard-view" className="space-y-6">
      {/* Top Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-teal-600 via-emerald-600 to-indigo-700 p-5 border border-teal-500/30 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="inline-block px-2.5 py-0.5 rounded-full bg-white/20 text-white font-mono text-[10px] font-extrabold uppercase tracking-widest mb-1.5">
            OVERVIEW
          </span>
          <h2 className="text-2xl font-extrabold text-white tracking-tight">
            Dashboard
          </h2>
          <p className="text-xs font-medium text-teal-50 mt-0.5">
            {new Date().toLocaleDateString('en-US', { month: 'long', year: 'numeric' })} · Financial snapshot
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {/* Month Selector Pill */}
          <div className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-slate-900/30 border border-white/20 text-xs font-bold text-white">
            <span>{new Date().toLocaleDateString('en-US', { month: 'long', year: 'numeric' })}</span>
            <span className="px-2 py-0.5 rounded-full bg-emerald-400/20 text-emerald-200 font-mono text-[10px] font-extrabold uppercase">
              Open
            </span>
          </div>

          <button
            type="button"
            onClick={onOpenNewBooking}
            data-testid="dashboard-new-booking-btn"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white text-teal-800 hover:bg-teal-50 text-xs font-extrabold shadow-sm cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>New Booking</span>
          </button>

          <button
            type="button"
            onClick={() => onNavigateTab('bookings')}
            data-testid="dashboard-booking-list-btn"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-900/30 hover:bg-slate-900/50 border border-white/20 text-white text-xs font-bold"
          >
            <ClipboardList className="w-4 h-4 text-teal-200" />
            <span>Booking List</span>
          </button>
        </div>
      </div>

      {/* 8-Metric Financial Cards (4x2 Grid) in Crisp White */}
      <div
        data-testid="dashboard-kpi-grid"
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
      >
        {kpiCards.map((card) => (
          <div
            key={card.id}
            data-testid={`kpi-card-${card.id}`}
            className={`p-4 rounded-2xl bg-white border ${card.accent} shadow-sm flex flex-col justify-between gap-3`}
          >
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">
                {card.label}
              </span>
              <div className="p-2 rounded-xl bg-slate-50 border border-slate-200">
                {card.icon}
              </div>
            </div>
            <div>
              <div className="text-2xl font-mono font-extrabold text-slate-900">
                {card.value}
              </div>
              <div className="text-[11px] font-medium text-slate-500 mt-0.5">
                {card.sub}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Action Buttons Bar */}
      <div className="flex flex-wrap items-center gap-3 p-3.5 rounded-2xl bg-white border border-slate-200 shadow-sm">
        <button
          type="button"
          onClick={onOpenOfflineSettle}
          data-testid="action-offline-payment"
          className="px-4 py-2 rounded-xl bg-gradient-to-r from-teal-600 to-emerald-600 hover:from-teal-700 hover:to-emerald-700 text-white text-xs font-extrabold transition shadow-sm"
        >
          Offline Payment
        </button>

        <button
          type="button"
          onClick={() => setIsExpenseModalOpen(true)}
          data-testid="action-add-expense"
          className="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-extrabold transition shadow-sm"
        >
          Add Expense
        </button>

        <button
          type="button"
          onClick={() => onNavigateTab('owner')}
          data-testid="action-reports"
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-slate-50 hover:bg-slate-100 border border-slate-200 text-slate-800 text-xs font-bold transition"
        >
          <FileBarChart className="w-3.5 h-3.5 text-teal-600" />
          <span>Reports</span>
        </button>

        <button
          type="button"
          onClick={() => setIsPartnerModalOpen(true)}
          data-testid="action-partner-profit"
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-slate-50 hover:bg-slate-100 border border-slate-200 text-slate-800 text-xs font-bold transition"
        >
          <PieChart className="w-3.5 h-3.5 text-emerald-600" />
          <span>Partner Profit</span>
        </button>
      </div>

      {/* Visual Breakdown Cards (3 Columns) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* 1. Revenue by Ground */}
        <div
          data-testid="card-revenue-by-ground"
          className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-4"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-extrabold text-slate-900">Revenue by Ground</h3>
            <span className="text-[11px] font-mono font-bold text-teal-600">
              MCGA / MCGB / MCGC
            </span>
          </div>
          <div className="space-y-3">
            {snapshot.revenue_by_ground.map((g) => (
              <div
                key={g.ground_id}
                className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between"
              >
                <div>
                  <div className="text-xs font-extrabold text-slate-900">
                    {g.ground_id} — {g.ground_label}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    {g.bookings_count} completed sessions
                  </div>
                </div>
                <div className="font-mono text-sm font-extrabold text-emerald-600">
                  ₹{g.revenue.toLocaleString('en-IN')}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* 2. Cash vs Online */}
        <div
          data-testid="card-cash-vs-online"
          className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-4"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-extrabold text-slate-900">Cash vs Online</h3>
            <span className="text-[11px] font-mono text-slate-500">Collection Split</span>
          </div>

          <div className="space-y-3 pt-1">
            <div>
              <div className="flex justify-between text-xs font-bold mb-1">
                <span className="text-amber-600">💵 Cash Collection</span>
                <span className="font-mono text-slate-900">
                  ₹{snapshot.cash_vs_online.cash_amount.toLocaleString('en-IN')} (
                  {snapshot.cash_vs_online.cash_pct}%)
                </span>
              </div>
              <div className="w-full h-2.5 rounded-full bg-slate-100 overflow-hidden">
                <div
                  className="h-full bg-amber-500 rounded-full"
                  style={{ width: `${snapshot.cash_vs_online.cash_pct}%` }}
                />
              </div>
            </div>

            <div>
              <div className="flex justify-between text-xs font-bold mb-1">
                <span className="text-teal-600">🔊 UPI / Online Net</span>
                <span className="font-mono text-slate-900">
                  ₹{snapshot.cash_vs_online.online_amount.toLocaleString('en-IN')} (
                  {snapshot.cash_vs_online.online_pct}%)
                </span>
              </div>
              <div className="w-full h-2.5 rounded-full bg-slate-100 overflow-hidden">
                <div
                  className="h-full bg-teal-600 rounded-full"
                  style={{ width: `${snapshot.cash_vs_online.online_pct}%` }}
                />
              </div>
            </div>
          </div>
        </div>

        {/* 3. User Wise Holding Balances */}
        <div
          data-testid="card-user-holding-balances"
          className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-4"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-extrabold text-slate-900">
              User Wise Holding Balances
            </h3>
            <span className="text-[11px] font-mono font-bold text-amber-600">
              Anti-Leakage
            </span>
          </div>

          <div className="space-y-2.5">
            {snapshot.staff_holdings.map((staff) => (
              <div
                key={staff.staff_name}
                className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between"
              >
                <div>
                  <div className="text-xs font-extrabold text-slate-900">
                    {staff.staff_name}
                  </div>
                  <div className="text-[10px] font-mono uppercase text-slate-500">
                    {staff.role}
                  </div>
                </div>
                <div className="text-right">
                  <div className="font-mono text-xs font-extrabold text-amber-700">
                    In Hand: ₹{staff.cash_in_hand.toLocaleString('en-IN')}
                  </div>
                  <div className="font-mono text-[10px] text-slate-500">
                    Pending: ₹{staff.pending_handover.toLocaleString('en-IN')}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Add Expense Modal */}
      {isExpenseModalOpen && (
        <div
          data-testid="add-expense-modal"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4"
        >
          <div className="w-full max-w-md rounded-2xl bg-white border border-slate-200 shadow-xl overflow-hidden">
            <div className="bg-gradient-to-r from-rose-600 to-rose-700 px-5 py-4 flex items-center justify-between text-white">
              <h3 className="text-sm font-extrabold uppercase tracking-wider">
                + Record Turf Expense
              </h3>
              <button
                type="button"
                onClick={() => setIsExpenseModalOpen(false)}
                className="p-1 rounded-lg bg-white/20 text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={handleExpenseSubmit} className="p-5 space-y-3.5 text-xs">
              <div>
                <label className="block font-extrabold text-slate-600 uppercase mb-1">
                  Expense Category
                </label>
                <input
                  type="text"
                  data-testid="expense-category-input"
                  value={expCategory}
                  onChange={(e) => setExpCategory(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 font-semibold text-slate-900"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-extrabold text-slate-600 uppercase mb-1">
                    Amount (₹)
                  </label>
                  <input
                    type="number"
                    data-testid="expense-amount-input"
                    value={expAmount}
                    onChange={(e) => setExpAmount(Number(e.target.value) || 0)}
                    className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 font-mono font-bold text-slate-900"
                  />
                </div>
                <div>
                  <label className="block font-extrabold text-slate-600 uppercase mb-1">
                    Paid Via
                  </label>
                  <select
                    value={expMode}
                    onChange={(e) => setExpMode(e.target.value as 'CASH' | 'ONLINE')}
                    className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 font-bold text-slate-900"
                  >
                    <option value="CASH">Physical Cash Drawer</option>
                    <option value="ONLINE">Online / UPI</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block font-extrabold text-slate-600 uppercase mb-1">
                  Notes
                </label>
                <input
                  type="text"
                  placeholder="Bill ref or vendor name"
                  value={expNotes}
                  onChange={(e) => setExpNotes(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 text-slate-900"
                />
              </div>
              <button
                type="submit"
                data-testid="submit-expense-btn"
                className="w-full py-2.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white font-extrabold uppercase tracking-wider"
              >
                Save Expense & Deduct Balance
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Partner Profit Split Modal */}
      {isPartnerModalOpen && (
        <div
          data-testid="partner-profit-modal"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4"
        >
          <div className="w-full max-w-md rounded-2xl bg-white border border-slate-200 shadow-xl overflow-hidden">
            <div className="bg-gradient-to-r from-teal-600 via-emerald-600 to-indigo-700 px-5 py-4 flex items-center justify-between text-white">
              <h3 className="text-sm font-extrabold uppercase tracking-wider">
                Partner Profit Distribution
              </h3>
              <button
                type="button"
                onClick={() => setIsPartnerModalOpen(false)}
                className="p-1 rounded-lg bg-white/20 text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-5 space-y-4 text-xs">
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex justify-between items-center">
                <span className="font-bold text-slate-600">Net Distributable Profit:</span>
                <span className="font-mono text-base font-extrabold text-emerald-600">
                  ₹{snapshot.net_revenue.toLocaleString('en-IN')}
                </span>
              </div>
              <div className="space-y-2.5">
                <div className="p-3 rounded-xl border border-slate-200 flex justify-between">
                  <div>
                    <div className="font-extrabold text-slate-900">Managing Partner A</div>
                    <div className="text-[11px] text-slate-500">60% Equity Share</div>
                  </div>
                  <div className="font-mono font-extrabold text-teal-700">
                    ₹{Math.round(snapshot.net_revenue * 0.6).toLocaleString('en-IN')}
                  </div>
                </div>
                <div className="p-3 rounded-xl border border-slate-200 flex justify-between">
                  <div>
                    <div className="font-extrabold text-slate-900">Investor Partner B</div>
                    <div className="text-[11px] text-slate-500">40% Equity Share</div>
                  </div>
                  <div className="font-mono font-extrabold text-teal-700">
                    ₹{Math.round(snapshot.net_revenue * 0.4).toLocaleString('en-IN')}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
