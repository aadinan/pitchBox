import React, { useState, useEffect } from 'react';
import {
  Receipt,
  Plus,
  Filter,
  CheckCircle2,
  Clock,
  XCircle,
  Wallet,
  CreditCard,
  X,
} from 'lucide-react';
import { formatINR } from '../utils/formatters';
import { DEFAULT_TURF_ID } from '../types/turfbox';

export type TurfExpenseCategory =
  | 'Electricity/Floodlights'
  | 'Turf Maintenance'
  | 'Staff Salary'
  | 'Equipment'
  | 'Drinking Water'
  | 'Misc';

export interface TurfExpenseItem {
  expense_id: string;
  title: string;
  category: TurfExpenseCategory | string;
  amount: number;
  expense_date: string;
  recorded_by: string;
  payment_mode: 'CASH' | 'ONLINE';
  approval_status: 'APPROVED' | 'PENDING' | 'REJECTED';
  description?: string;
}

const EXPENSE_CATEGORIES: TurfExpenseCategory[] = [
  'Electricity/Floodlights',
  'Turf Maintenance',
  'Staff Salary',
  'Equipment',
  'Drinking Water',
  'Misc',
];

const INITIAL_EXPENSES: TurfExpenseItem[] = [
  {
    expense_id: 'EXP_401A',
    title: '200W LED Floodlight Driver Replacement (MCGA)',
    category: 'Electricity/Floodlights',
    amount: 4200,
    expense_date: '2025-05-14',
    recorded_by: 'Imran Bhai (Owner)',
    payment_mode: 'ONLINE',
    approval_status: 'APPROVED',
  },
  {
    expense_id: 'EXP_402B',
    title: 'Rubber Granules Top-up & Brushing Service',
    category: 'Turf Maintenance',
    amount: 6500,
    expense_date: '2025-05-12',
    recorded_by: 'Tariq (Desk Manager)',
    payment_mode: 'ONLINE',
    approval_status: 'APPROVED',
  },
  {
    expense_id: 'EXP_403C',
    title: '20L Bisleri Drinking Water Jars (x18)',
    category: 'Drinking Water',
    amount: 1080,
    expense_date: '2025-05-15',
    recorded_by: 'Ramesh (Day Caretaker)',
    payment_mode: 'CASH',
    approval_status: 'APPROVED',
  },
  {
    expense_id: 'EXP_404D',
    title: 'Match Balls (Nivia Shining Star x4) & Bibs Wash',
    category: 'Equipment',
    amount: 2850,
    expense_date: '2025-05-15',
    recorded_by: 'Ramesh (Day Caretaker)',
    payment_mode: 'CASH',
    approval_status: 'PENDING',
  },
  {
    expense_id: 'EXP_405E',
    title: 'Mid-Month Caretaker Salary Advance (Salim)',
    category: 'Staff Salary',
    amount: 5000,
    expense_date: '2025-05-10',
    recorded_by: 'Imran Bhai (Owner)',
    payment_mode: 'CASH',
    approval_status: 'APPROVED',
  },
];

export interface TurfBoxExpensesViewProps {
  onFinancialMutation?: () => void;
}

export const TurfBoxExpensesView: React.FC<TurfBoxExpensesViewProps> = ({ onFinancialMutation }) => {
  const [expenses, setExpenses] = useState<TurfExpenseItem[]>(INITIAL_EXPENSES);
  const [categoryFilter, setCategoryFilter] = useState<string>('ALL');
  const [dateFilter, setDateFilter] = useState<string>('');
  const [isModalOpen, setIsModalOpen] = useState<boolean>(false);

  // New Expense Form State
  const [title, setTitle] = useState<string>('');
  const [category, setCategory] = useState<TurfExpenseCategory>('Electricity/Floodlights');
  const [amount, setAmount] = useState<string>('');
  const [expenseDate, setExpenseDate] = useState<string>(
    new Date().toISOString().split('T')[0]
  );
  const [paidBy, setPaidBy] = useState<string>('Ramesh (Day Caretaker)');
  const [paymentMode, setPaymentMode] = useState<'CASH' | 'ONLINE'>('CASH');

  useEffect(() => {
    const fetchExpenses = async () => {
      try {
        const res = await fetch(`/api/v1/admin/expenses?turf_id=${DEFAULT_TURF_ID}`);
        if (!res.ok) return;
        const data = await res.json();
        if (Array.isArray(data) && data.length > 0) {
          setExpenses(data);
        }
      } catch {
        // Fallback to initial expenses
      }
    };
    fetchExpenses();
  }, []);

  const handleAddExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    const numAmount = parseFloat(amount);
    if (!title.trim() || isNaN(numAmount) || numAmount <= 0) return;

    const newItem: TurfExpenseItem = {
      expense_id: `EXP_${Math.random().toString(36).substring(2, 7).toUpperCase()}`,
      title: title.trim(),
      category,
      amount: numAmount,
      expense_date: expenseDate,
      recorded_by: paidBy,
      payment_mode: paymentMode,
      approval_status: 'APPROVED',
      description: title.trim(),
    };

    setExpenses((prev) => [newItem, ...prev]);
    setTitle('');
    setAmount('');
    setIsModalOpen(false);

    try {
      await fetch('/api/v1/admin/expenses', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          turf_id: DEFAULT_TURF_ID,
          title: newItem.title,
          category: newItem.category,
          amount: newItem.amount,
          description: newItem.title,
          expense_date: newItem.expense_date,
          recorded_by: newItem.recorded_by,
          payment_mode: newItem.payment_mode,
          approval_status: newItem.approval_status,
        }),
      });
    } catch {
      // Keep local state
    }
    onFinancialMutation?.();
  };

  const handleApprovalToggle = async (
    expenseId: string,
    nextStatus: 'APPROVED' | 'REJECTED'
  ) => {
    setExpenses((prev) =>
      prev.map((item) =>
        item.expense_id === expenseId ? { ...item, approval_status: nextStatus } : item
      )
    );

    try {
      await fetch(`/api/v1/admin/expenses/${expenseId}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          turf_id: DEFAULT_TURF_ID,
          approval_status: nextStatus,
        }),
      });
    } catch {
      // Keep optimistic state
    }
    onFinancialMutation?.();
  };

  const filteredExpenses = expenses.filter((item) => {
    if (categoryFilter !== 'ALL' && item.category !== categoryFilter) return false;
    if (dateFilter && item.expense_date !== dateFilter) return false;
    return true;
  });

  const approvedTotal = filteredExpenses
    .filter((e) => e.approval_status !== 'REJECTED')
    .reduce((sum, e) => sum + e.amount, 0);

  const cashExpensesTotal = filteredExpenses
    .filter((e) => e.payment_mode === 'CASH' && e.approval_status !== 'REJECTED')
    .reduce((sum, e) => sum + e.amount, 0);

  const onlineExpensesTotal = filteredExpenses
    .filter((e) => e.payment_mode === 'ONLINE' && e.approval_status !== 'REJECTED')
    .reduce((sum, e) => sum + e.amount, 0);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 p-4 md:p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider bg-teal-50 text-teal-700 border border-teal-200">
              expenses.php &amp; expense_add.php
            </span>
            <span className="text-xs text-slate-500 font-medium">
              Petty Cash &amp; Bank Expense Tracker
            </span>
          </div>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-1">
            Venue Operating Expenses
          </h1>
        </div>

        <button
          onClick={() => setIsModalOpen(true)}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-sm shadow-sm transition"
        >
          <Plus className="w-4 h-4" />
          Add New Expense
        </button>
      </div>

      {/* Summary KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
            Total Approved Expenses
          </p>
          <p className="text-2xl font-extrabold text-rose-600 mt-1">
            {formatINR(approvedTotal)}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            {filteredExpenses.length} logged vouchers in view
          </p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
            Paid via Physical Cash (Drawer Offset)
          </p>
          <p className="text-2xl font-extrabold text-amber-600 mt-1">
            {formatINR(cashExpensesTotal)}
          </p>
          <p className="text-xs text-slate-500 mt-1">Deducted from caretaker cash holding</p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
            Paid via Online / Bank UPI
          </p>
          <p className="text-2xl font-extrabold text-teal-700 mt-1">
            {formatINR(onlineExpensesTotal)}
          </p>
          <p className="text-xs text-slate-500 mt-1">Direct owner bank / UPI settlement</p>
        </div>
      </div>

      {/* Inline Quick-Entry Bar + Filter Controls */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-600">
            <Filter className="w-4 h-4 text-teal-600" />
            Filter:
          </div>

          <select
            aria-label="Filter by Expense Category"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-xl px-3 py-1.5 text-xs font-semibold bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
          >
            <option value="ALL">All Categories</option>
            {EXPENSE_CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>

          <input
            type="date"
            aria-label="Filter by Expense Date"
            value={dateFilter}
            onChange={(e) => setDateFilter(e.target.value)}
            className="rounded-xl px-3 py-1.5 text-xs font-semibold bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
          />

          {(categoryFilter !== 'ALL' || dateFilter !== '') && (
            <button
              onClick={() => {
                setCategoryFilter('ALL');
                setDateFilter('');
              }}
              className="text-xs font-bold text-teal-700 hover:underline"
            >
              Reset Filters
            </button>
          )}
        </div>

        <div className="text-xs text-slate-500 font-medium">
          Showing <span className="font-bold text-slate-800">{filteredExpenses.length}</span>{' '}
          expense records
        </div>
      </div>

      {/* Expenses Table */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full bg-white divide-y divide-slate-200 text-left">
            <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3">Expense Title</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Paid By</th>
                <th className="px-4 py-3">Payment Mode</th>
                <th className="px-4 py-3">Amount</th>
                <th className="px-4 py-3">Approval Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-sm">
              {filteredExpenses.map((exp) => (
                <tr key={exp.expense_id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2.5">
                      <span className="p-2 rounded-xl bg-slate-100 text-slate-600">
                        <Receipt className="w-4 h-4" />
                      </span>
                      <div>
                        <p className="font-bold text-slate-900">{exp.title}</p>
                        <p className="text-[11px] text-slate-400 font-mono">{exp.expense_id}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <span className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200">
                      {exp.category}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-600 font-medium">{exp.expense_date}</td>
                  <td className="px-4 py-3 text-slate-800 font-semibold">{exp.recorded_by}</td>
                  <td className="px-4 py-3">
                    {exp.payment_mode === 'CASH' ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md text-xs font-bold bg-amber-50 text-amber-700 border border-amber-200">
                        <Wallet className="w-3 h-3" />
                        CASH
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md text-xs font-bold bg-teal-50 text-teal-700 border border-teal-200">
                        <CreditCard className="w-3 h-3" />
                        ONLINE
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 font-extrabold text-slate-900">
                    {formatINR(exp.amount)}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      {exp.approval_status === 'APPROVED' && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          Approved
                        </span>
                      )}
                      {exp.approval_status === 'PENDING' && (
                        <div className="flex items-center gap-1.5">
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
                            <Clock className="w-3 h-3" />
                            Pending
                          </span>
                          <button
                            onClick={() => handleApprovalToggle(exp.expense_id, 'APPROVED')}
                            className="px-2 py-0.5 rounded bg-emerald-600 text-white text-[11px] font-bold hover:bg-emerald-700"
                          >
                            Approve
                          </button>
                          <button
                            onClick={() => handleApprovalToggle(exp.expense_id, 'REJECTED')}
                            className="px-2 py-0.5 rounded bg-rose-50 text-rose-700 border border-rose-200 text-[11px] font-bold hover:bg-rose-100"
                          >
                            Reject
                          </button>
                        </div>
                      )}
                      {exp.approval_status === 'REJECTED' && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
                          <XCircle className="w-3.5 h-3.5" />
                          Rejected
                        </span>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add Expense Modal (expense_add.php) */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-slate-200 shadow-xl rounded-2xl max-w-md w-full p-6 text-slate-800 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-wider text-teal-700">
                  expense_add.php
                </span>
                <h3 className="text-lg font-extrabold text-slate-900">Record Venue Expense</h3>
              </div>
              <button
                onClick={() => setIsModalOpen(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleAddExpense} className="space-y-4">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                  Expense Title / Particulars
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Floodlight Relay Repair MCGB"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full rounded-xl px-3 py-2 text-sm bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                    Category
                  </label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value as TurfExpenseCategory)}
                    className="w-full rounded-xl px-3 py-2 text-sm bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
                  >
                    {EXPENSE_CATEGORIES.map((cat) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                    Amount (₹)
                  </label>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    required
                    placeholder="e.g. 1200"
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    className="w-full rounded-xl px-3 py-2 text-sm bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                    Date
                  </label>
                  <input
                    type="date"
                    required
                    value={expenseDate}
                    onChange={(e) => setExpenseDate(e.target.value)}
                    className="w-full rounded-xl px-3 py-2 text-sm bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                    Payment Mode
                  </label>
                  <select
                    value={paymentMode}
                    onChange={(e) => setPaymentMode(e.target.value as 'CASH' | 'ONLINE')}
                    className="w-full rounded-xl px-3 py-2 text-sm bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
                  >
                    <option value="CASH">Cash (Petty Cash)</option>
                    <option value="ONLINE">Online / UPI</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                  Paid By
                </label>
                <select
                  value={paidBy}
                  onChange={(e) => setPaidBy(e.target.value)}
                  className="w-full rounded-xl px-3 py-2 text-sm bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
                >
                  <option value="Ramesh (Day Caretaker)">Ramesh (Day Caretaker)</option>
                  <option value="Salim (Night Shift)">Salim (Night Shift)</option>
                  <option value="Tariq (Desk Manager)">Tariq (Desk Manager)</option>
                  <option value="Imran Bhai (Owner)">Imran Bhai (Owner)</option>
                </select>
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-slate-300 text-slate-700 text-sm font-semibold hover:bg-slate-100"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-sm font-bold shadow-sm"
                >
                  Save Expense
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default TurfBoxExpensesView;
