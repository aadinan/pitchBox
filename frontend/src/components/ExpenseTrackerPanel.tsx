import React, { useState, useEffect, useCallback } from 'react';
import {
  Zap,
  Droplets,
  Wrench,
  Users,
  Package,
  MoreHorizontal,
  Plus,
} from 'lucide-react';

export type ExpenseCategory =
  | 'ELECTRICITY'
  | 'WATER'
  | 'MAINTENANCE'
  | 'GROUNDSKEEPER_SALARY'
  | 'EQUIPMENT'
  | 'MISCELLANEOUS';

export interface ExpenseItem {
  expense_id: string;
  turf_id: string;
  category: ExpenseCategory;
  amount: number;
  description: string;
  expense_date: string;
  recorded_by: string;
  created_at: string;
}

export interface ExpenseTrackerPanelProps {
  turf_id: string;
}

const CATEGORY_META: Record<
  ExpenseCategory,
  { label: string; Icon: React.ComponentType<{ className?: string }> }
> = {
  ELECTRICITY: { label: 'Electricity', Icon: Zap },
  WATER: { label: 'Water', Icon: Droplets },
  MAINTENANCE: { label: 'Maintenance', Icon: Wrench },
  GROUNDSKEEPER_SALARY: { label: 'Groundskeeper Salary', Icon: Users },
  EQUIPMENT: { label: 'Equipment', Icon: Package },
  MISCELLANEOUS: { label: 'Miscellaneous', Icon: MoreHorizontal },
};

export const ExpenseTrackerPanel: React.FC<ExpenseTrackerPanelProps> = ({
  turf_id,
}) => {
  const todayIso = new Date().toISOString().slice(0, 10);

  const [category, setCategory] = useState<ExpenseCategory>('ELECTRICITY');
  const [amount, setAmount] = useState<string>('');
  const [description, setDescription] = useState<string>('');
  const [expenseDate, setExpenseDate] = useState<string>(todayIso);
  const [expenses, setExpenses] = useState<ExpenseItem[]>([]);
  const [submitting, setSubmitting] = useState<boolean>(false);

  const fetchExpenses = useCallback(async () => {
    try {
      const response = await fetch(
        `/api/v1/admin/expenses?turf_id=${encodeURIComponent(turf_id)}`
      );
      if (response.ok) {
        const data = (await response.json()) as ExpenseItem[];
        if (Array.isArray(data)) {
          setExpenses(data);
        }
      }
    } catch {
      // Offline / local fallback preserves current state
    }
  }, [turf_id]);

  useEffect(() => {
    void fetchExpenses();
  }, [fetchExpenses]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const numericAmount = parseFloat(amount);
    if (Number.isNaN(numericAmount) || numericAmount <= 0) {
      return;
    }

    setSubmitting(true);
    const payload = {
      turf_id,
      category,
      amount: numericAmount,
      description: description.trim() || CATEGORY_META[category].label,
      expense_date: expenseDate,
      recorded_by: 'Venue Manager',
    };

    try {
      const response = await fetch('/api/v1/admin/expenses', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (response.ok) {
        const created = (await response.json()) as ExpenseItem;
        setExpenses((prev) => [created, ...prev]);
      } else {
        const fallbackItem: ExpenseItem = {
          expense_id: `EXP_${Date.now()}`,
          turf_id,
          category,
          amount: numericAmount,
          description: payload.description,
          expense_date: expenseDate,
          recorded_by: payload.recorded_by,
          created_at: new Date().toISOString(),
        };
        setExpenses((prev) => [fallbackItem, ...prev]);
      }
      setAmount('');
      setDescription('');
    } catch {
      const fallbackItem: ExpenseItem = {
        expense_id: `EXP_${Date.now()}`,
        turf_id,
        category,
        amount: numericAmount,
        description: payload.description,
        expense_date: expenseDate,
        recorded_by: payload.recorded_by,
        created_at: new Date().toISOString(),
      };
      setExpenses((prev) => [fallbackItem, ...prev]);
      setAmount('');
      setDescription('');
    } finally {
      setSubmitting(false);
    }
  };

  const totalExpenses = expenses.reduce((sum, item) => sum + item.amount, 0);

  return (
    <section
      data-testid="expense-tracker-panel"
      className="bg-[#090D16] border-2 border-gray-800 rounded-2xl p-5 space-y-5 text-white"
    >
      <div className="flex items-center justify-between border-b border-gray-800 pb-3">
        <div>
          <h2 className="text-lg font-black uppercase tracking-wider text-white">
            💸 Expense Tracker
          </h2>
          <p className="text-xs text-gray-400 font-bold">
            Log operating costs (Electricity, Water, Maintenance & Salaries)
          </p>
        </div>
      </div>

      {/* Inline Quick-Add Form */}
      <form
        onSubmit={handleSubmit}
        data-testid="expense-quick-add-form"
        className="grid grid-cols-1 md:grid-cols-12 gap-3 bg-[#0E1525] p-4 rounded-xl border border-gray-800"
      >
        <div className="md:col-span-3">
          <label
            htmlFor="expense-category-select"
            className="block text-xs font-black uppercase text-gray-300 mb-1"
          >
            Category
          </label>
          <select
            id="expense-category-select"
            aria-label="Category"
            data-testid="expense-category-select"
            value={category}
            onChange={(e) => setCategory(e.target.value as ExpenseCategory)}
            className="w-full rounded-xl bg-[#090D16] border-2 border-gray-700 px-3 py-2.5 text-xs font-bold text-white"
          >
            <option value="ELECTRICITY">ELECTRICITY</option>
            <option value="WATER">WATER</option>
            <option value="MAINTENANCE">MAINTENANCE</option>
            <option value="GROUNDSKEEPER_SALARY">GROUNDSKEEPER_SALARY</option>
            <option value="EQUIPMENT">EQUIPMENT</option>
            <option value="MISCELLANEOUS">MISCELLANEOUS</option>
          </select>
        </div>

        <div className="md:col-span-2">
          <label
            htmlFor="expense-amount-input"
            className="block text-xs font-black uppercase text-gray-300 mb-1"
          >
            Amount (₹)
          </label>
          <div className="relative flex items-center">
            <span className="absolute left-3 text-sm font-black text-[#F59E0B] font-mono">
              ₹
            </span>
            <input
              id="expense-amount-input"
              aria-label="Amount"
              data-testid="expense-amount-input"
              type="number"
              min="1"
              step="any"
              required
              placeholder="0"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className="w-full rounded-xl bg-[#090D16] border-2 border-gray-700 pl-7 pr-3 py-2 text-base font-black font-mono text-[#F59E0B]"
            />
          </div>
        </div>

        <div className="md:col-span-3">
          <label
            htmlFor="expense-description-input"
            className="block text-xs font-black uppercase text-gray-300 mb-1"
          >
            Description
          </label>
          <input
            id="expense-description-input"
            aria-label="Description"
            data-testid="expense-description-input"
            type="text"
            maxLength={500}
            required
            placeholder="e.g. Floodlight EB Bill"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="w-full rounded-xl bg-[#090D16] border-2 border-gray-700 px-3 py-2.5 text-xs font-bold text-white"
          />
        </div>

        <div className="md:col-span-2">
          <label
            htmlFor="expense-date-input"
            className="block text-xs font-black uppercase text-gray-300 mb-1"
          >
            Date
          </label>
          <input
            id="expense-date-input"
            aria-label="Date"
            data-testid="expense-date-input"
            type="date"
            value={expenseDate}
            onChange={(e) => setExpenseDate(e.target.value)}
            className="w-full rounded-xl bg-[#090D16] border-2 border-gray-700 px-3 py-2.5 text-xs font-bold text-white"
          />
        </div>

        <div className="md:col-span-2 flex items-end">
          <button
            type="submit"
            disabled={submitting}
            data-testid="submit-expense-btn"
            className="w-full py-2.5 px-3 rounded-xl bg-[#F43F5E] hover:bg-rose-500 text-white font-black text-xs uppercase tracking-wider flex items-center justify-center gap-1"
          >
            <Plus className="w-4 h-4 inline" />
            ➕ Log Expense
          </button>
        </div>
      </form>

      {/* Expense List */}
      <div className="space-y-2.5" data-testid="expense-list">
        {expenses.length === 0 ? (
          <div
            data-testid="expense-empty-state"
            className="p-8 text-center rounded-xl border border-dashed border-gray-800 text-xs font-bold text-gray-400"
          >
            No expenses logged yet. Tap ➕ to add.
          </div>
        ) : (
          expenses.map((exp) => {
            const meta =
              CATEGORY_META[exp.category] || CATEGORY_META.MISCELLANEOUS;
            const IconComponent = meta.Icon;
            return (
              <div
                key={exp.expense_id}
                data-testid={`expense-row-${exp.expense_id}`}
                className="flex items-center justify-between bg-[#0E1525] border border-gray-800 rounded-xl px-4 py-3"
              >
                <div className="flex items-center gap-3">
                  <div className="p-2 rounded-lg bg-gray-900 border border-gray-700 text-[#06B6D4]">
                    <IconComponent className="w-4 h-4" />
                  </div>
                  <div>
                    <p className="text-xs font-black uppercase text-white">
                      {meta.label}
                    </p>
                    <p className="text-[11px] font-bold text-gray-400">
                      {exp.expense_date} • {exp.description}
                    </p>
                  </div>
                </div>
                <span className="text-sm font-black font-mono text-[#F59E0B]">
                  ₹{exp.amount.toLocaleString('en-IN')}
                </span>
              </div>
            );
          })
        )}
      </div>

      {/* Running Total Footer */}
      <div
        data-testid="expense-running-total"
        className="pt-3 border-t border-gray-800 flex items-center justify-between text-sm font-black"
      >
        <span className="text-gray-300 uppercase tracking-wider">
          Total Expenses This Month: ₹{totalExpenses.toLocaleString('en-IN')}
        </span>
        <span className="font-mono text-[#F59E0B] text-base">
          ₹{totalExpenses.toLocaleString('en-IN')}
        </span>
      </div>
    </section>
  );
};
