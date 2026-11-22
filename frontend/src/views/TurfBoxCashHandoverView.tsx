import React, { useState, useEffect } from 'react';
import {
  Wallet,
  ArrowRightLeft,
  CheckCircle2,
  XCircle,
  Clock,
  UserCheck,
  PlusCircle,
  ShieldCheck,
  RefreshCw,
} from 'lucide-react';
import { formatINR } from '../utils/formatters';
import { DEFAULT_TURF_ID } from '../types/turfbox';

export interface StaffHoldingCard {
  staff_name: string;
  role: string;
  cash_in_hand: number;
  pending_handover: number;
}

export interface HandoverRecord {
  handover_id: string;
  turf_id: string;
  from_staff: string;
  to_recipient: string;
  amount: number;
  notes: string;
  status: 'PENDING' | 'APPROVED' | 'REJECTED';
  created_at: string;
  acted_at?: string | null;
  acted_by?: string | null;
}

const INITIAL_STAFF_HOLDINGS: StaffHoldingCard[] = [
  {
    staff_name: 'Ramesh (Day Caretaker)',
    role: 'Senior Caretaker',
    cash_in_hand: 8400,
    pending_handover: 3000,
  },
  {
    staff_name: 'Salim (Night Shift)',
    role: 'Night Caretaker',
    cash_in_hand: 6250,
    pending_handover: 0,
  },
  {
    staff_name: 'Tariq (Desk Manager)',
    role: 'Venue Manager',
    cash_in_hand: 4500,
    pending_handover: 1500,
  },
  {
    staff_name: 'Imran Bhai (Owner)',
    role: 'Managing Partner',
    cash_in_hand: 12800,
    pending_handover: 0,
  },
];

const INITIAL_HANDOVERS: HandoverRecord[] = [
  {
    handover_id: 'HND_901A4F',
    turf_id: DEFAULT_TURF_ID,
    from_staff: 'Ramesh (Day Caretaker)',
    to_recipient: 'Imran Bhai (Owner)',
    amount: 3000,
    notes: 'Morning & afternoon cash drawer drop',
    status: 'PENDING',
    created_at: '2025-05-15T14:20:00Z',
  },
  {
    handover_id: 'HND_882B1C',
    turf_id: DEFAULT_TURF_ID,
    from_staff: 'Tariq (Desk Manager)',
    to_recipient: 'Imran Bhai (Owner)',
    amount: 1500,
    notes: 'Walk-in tournament advance cash',
    status: 'PENDING',
    created_at: '2025-05-15T16:05:00Z',
  },
  {
    handover_id: 'HND_741D9E',
    turf_id: DEFAULT_TURF_ID,
    from_staff: 'Salim (Night Shift)',
    to_recipient: 'Imran Bhai (Owner)',
    amount: 5200,
    notes: 'Last night prime-time cash settlement',
    status: 'APPROVED',
    created_at: '2025-05-14T23:50:00Z',
    acted_at: '2025-05-15T09:10:00Z',
    acted_by: 'Imran Bhai (Owner)',
  },
];

export interface TurfBoxCashHandoverViewProps {
  onFinancialMutation?: () => void;
}

export const TurfBoxCashHandoverView: React.FC<TurfBoxCashHandoverViewProps> = ({
  onFinancialMutation,
}) => {
  const [staffHoldings, setStaffHoldings] = useState<StaffHoldingCard[]>(INITIAL_STAFF_HOLDINGS);
  const [handovers, setHandovers] = useState<HandoverRecord[]>(INITIAL_HANDOVERS);
  const [fromStaff, setFromStaff] = useState<string>('Ramesh (Day Caretaker)');
  const [toRecipient, setToRecipient] = useState<string>('Imran Bhai (Owner)');
  const [amount, setAmount] = useState<string>('');
  const [notes, setNotes] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'PENDING' | 'APPROVED' | 'REJECTED'>('ALL');
  const [feedbackBanner, setFeedbackBanner] = useState<string | null>(null);

  const fetchHandoverOverview = async () => {
    try {
      const res = await fetch(`/api/v1/admin/cash-handovers?turf_id=${DEFAULT_TURF_ID}`);
      if (!res.ok) return;
      const data = await res.json();
      if (Array.isArray(data.staff_holdings) && data.staff_holdings.length > 0) {
        setStaffHoldings(data.staff_holdings);
      }
      if (Array.isArray(data.handovers) && data.handovers.length > 0) {
        setHandovers(data.handovers);
      }
    } catch {
      // Fallback to local state seamlessly
    }
  };

  useEffect(() => {
    fetchHandoverOverview();
  }, []);

  const handleCreateHandover = async (e: React.FormEvent) => {
    e.preventDefault();
    const numericAmount = parseFloat(amount);
    if (isNaN(numericAmount) || numericAmount <= 0) return;

    const newEntry: HandoverRecord = {
      handover_id: `HND_${Math.random().toString(36).substring(2, 8).toUpperCase()}`,
      turf_id: DEFAULT_TURF_ID,
      from_staff: fromStaff,
      to_recipient: toRecipient,
      amount: numericAmount,
      notes: notes.trim() || 'On-ground physical cash handover',
      status: 'PENDING',
      created_at: new Date().toISOString(),
    };

    // Optimistic atomic update
    setHandovers((prev) => [newEntry, ...prev]);
    setStaffHoldings((prev) =>
      prev.map((s) =>
        s.staff_name === fromStaff
          ? { ...s, pending_handover: s.pending_handover + numericAmount }
          : s
      )
    );
    setAmount('');
    setNotes('');
    setFeedbackBanner(`Handover request of ${formatINR(numericAmount)} logged from ${fromStaff}.`);

    try {
      const res = await fetch('/api/v1/admin/cash-handovers', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          turf_id: DEFAULT_TURF_ID,
          from_staff: fromStaff,
          to_recipient: toRecipient,
          amount: numericAmount,
          notes: newEntry.notes,
        }),
      });
      if (res.ok) {
        const updated = await res.json();
        setStaffHoldings(updated.staff_holdings);
        setHandovers(updated.handovers);
      }
    } catch {
      // Keep optimistic state
    }
    onFinancialMutation?.();
  };

  const handleHandoverAction = async (handoverId: string, action: 'APPROVE' | 'REJECT') => {
    const target = handovers.find((h) => h.handover_id === handoverId);
    if (!target || target.status !== 'PENDING') return;

    const nextStatus = action === 'APPROVE' ? 'APPROVED' : 'REJECTED';

    // Atomic optimistic update
    setHandovers((prev) =>
      prev.map((h) =>
        h.handover_id === handoverId
          ? {
              ...h,
              status: nextStatus,
              acted_at: new Date().toISOString(),
              acted_by: 'Imran Bhai (Owner)',
            }
          : h
      )
    );

    setStaffHoldings((prev) =>
      prev.map((s) => {
        if (s.staff_name === target.from_staff) {
          return {
            ...s,
            cash_in_hand:
              action === 'APPROVE'
                ? Math.max(0, s.cash_in_hand - target.amount)
                : s.cash_in_hand,
            pending_handover: Math.max(0, s.pending_handover - target.amount),
          };
        }
        if (action === 'APPROVE' && s.staff_name === target.to_recipient) {
          return {
            ...s,
            cash_in_hand: s.cash_in_hand + target.amount,
          };
        }
        return s;
      })
    );

    setFeedbackBanner(
      action === 'APPROVE'
        ? `Approved ${formatINR(target.amount)} handover from ${target.from_staff} to ${target.to_recipient}. Balances updated.`
        : `Rejected ${formatINR(target.amount)} handover request (${handoverId}).`
    );

    try {
      const res = await fetch(`/api/v1/admin/cash-handovers/${handoverId}/action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          turf_id: DEFAULT_TURF_ID,
          action,
          acted_by: 'Imran Bhai (Owner)',
        }),
      });
      if (res.ok) {
        const updated = await res.json();
        setStaffHoldings(updated.staff_holdings);
        setHandovers(updated.handovers);
      }
    } catch {
      // Keep optimistic state
    }
    onFinancialMutation?.();
  };

  const totalPhysicalCash = staffHoldings.reduce((acc, s) => acc + s.cash_in_hand, 0);
  const totalPendingAmount = handovers
    .filter((h) => h.status === 'PENDING')
    .reduce((acc, h) => acc + h.amount, 0);

  const filteredHandovers = handovers.filter((h) =>
    statusFilter === 'ALL' ? true : h.status === statusFilter
  );

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 p-4 md:p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider bg-teal-50 text-teal-700 border border-teal-200">
              cash_handover.php
            </span>
            <span className="text-xs text-slate-500 font-medium">
              Atomic Cash Drawer & Custodian Ledger
            </span>
          </div>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-1">
            Physical Cash Handover & Custody
          </h1>
        </div>

        <div className="flex items-center gap-3">
          <div className="bg-white border border-slate-200 shadow-sm rounded-2xl px-4 py-2.5 text-right">
            <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
              Total Venue Cash Pool
            </p>
            <p className="text-lg font-extrabold text-emerald-700">{formatINR(totalPhysicalCash)}</p>
          </div>
          <div className="bg-white border border-amber-200 shadow-sm rounded-2xl px-4 py-2.5 text-right">
            <p className="text-[10px] font-bold uppercase tracking-wider text-amber-700">
              Pending Approval
            </p>
            <p className="text-lg font-extrabold text-amber-600">{formatINR(totalPendingAmount)}</p>
          </div>
        </div>
      </div>

      {feedbackBanner && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-3 rounded-xl flex items-center justify-between text-sm font-medium">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{feedbackBanner}</span>
          </div>
          <button
            onClick={() => setFeedbackBanner(null)}
            className="text-xs font-bold text-emerald-700 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Section 1: Live "Who's Holding Money" Cards */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-600 flex items-center gap-2">
            <Wallet className="w-4 h-4 text-teal-600" />
            Who&apos;s Holding Money (Live Physical Cash Custody)
          </h2>
          <button
            onClick={fetchHandoverOverview}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-700 hover:text-teal-800"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Sync Balances
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {staffHoldings.map((staff) => {
            const availableToDrop = Math.max(0, staff.cash_in_hand - staff.pending_handover);
            return (
              <div
                key={staff.staff_name}
                className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-bold text-slate-900 text-sm">{staff.staff_name}</h3>
                      <p className="text-xs text-slate-500">{staff.role}</p>
                    </div>
                    <span className="p-2 rounded-xl bg-teal-50 text-teal-700 border border-teal-100">
                      <UserCheck className="w-4 h-4" />
                    </span>
                  </div>

                  <div className="mt-4 pt-3 border-t border-slate-100">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                      Physical Cash In Hand
                    </p>
                    <p className="text-2xl font-extrabold text-slate-900 mt-0.5">
                      {formatINR(staff.cash_in_hand)}
                    </p>
                  </div>
                </div>

                <div className="mt-3 pt-2.5 border-t border-slate-100 flex items-center justify-between text-xs">
                  {staff.pending_handover > 0 ? (
                    <span className="px-2 py-0.5 rounded-md bg-amber-50 text-amber-700 border border-amber-200 font-semibold">
                      In Transit: {formatINR(staff.pending_handover)}
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold">
                      All Drops Cleared
                    </span>
                  )}
                  <span className="text-slate-500 font-medium">
                    Free: {formatINR(availableToDrop)}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Section 2: Handover Form + Approval Ledger */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Handover Request Creation Form */}
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5 text-slate-800 h-fit">
          <div className="flex items-center gap-2 pb-3 mb-4 border-b border-slate-100">
            <PlusCircle className="w-5 h-5 text-teal-600" />
            <div>
              <h3 className="font-bold text-slate-900 text-base">Initiate Cash Handover</h3>
              <p className="text-xs text-slate-500">
                Log cash transfer from caretaker drawer to partner/owner
              </p>
            </div>
          </div>

          <form onSubmit={handleCreateHandover} className="space-y-4">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                From Staff (Custodian)
              </label>
              <select
                value={fromStaff}
                onChange={(e) => setFromStaff(e.target.value)}
                className="w-full rounded-xl px-3 py-2 text-sm bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
              >
                {staffHoldings.map((s) => (
                  <option key={s.staff_name} value={s.staff_name}>
                    {s.staff_name} ({formatINR(s.cash_in_hand)})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                To Partner / Owner
              </label>
              <select
                value={toRecipient}
                onChange={(e) => setToRecipient(e.target.value)}
                className="w-full rounded-xl px-3 py-2 text-sm bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
              >
                <option value="Imran Bhai (Owner)">Imran Bhai (Owner)</option>
                <option value="Raza Partner">Raza Partner</option>
                <option value="Main Safe Deposit">Main Safe Deposit</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                Handover Amount (₹)
              </label>
              <input
                type="number"
                min="1"
                step="1"
                required
                placeholder="e.g. 2500"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                className="w-full rounded-xl px-3 py-2 text-sm bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                Handover Notes
              </label>
              <input
                type="text"
                placeholder="e.g. Evening shift cash collection"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full rounded-xl px-3 py-2 text-sm bg-white border border-slate-300 text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>

            <button
              type="submit"
              className="w-full py-2.5 px-4 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-sm shadow-sm transition flex items-center justify-center gap-2"
            >
              <ArrowRightLeft className="w-4 h-4" />
              Submit Handover Request
            </button>
          </form>
        </div>

        {/* Handover Requests Table with 1-click Approve / Reject */}
        <div className="lg:col-span-2 bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 overflow-hidden">
          <div className="p-4 sm:p-5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div>
              <h3 className="font-bold text-slate-900 text-base">
                Handover Verification Queue & History
              </h3>
              <p className="text-xs text-slate-500">
                1-click Approve atomically deducts staff drawer balance & credits partner holding
              </p>
            </div>

            <div className="flex items-center gap-1.5">
              {(['ALL', 'PENDING', 'APPROVED', 'REJECTED'] as const).map((st) => (
                <button
                  key={st}
                  onClick={() => setStatusFilter(st)}
                  className={`px-2.5 py-1 rounded-lg text-xs font-bold transition ${
                    statusFilter === st
                      ? 'bg-teal-600 text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  {st}
                </button>
              ))}
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full bg-white divide-y divide-slate-200 text-left">
              <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase tracking-wider">
                <tr>
                  <th className="px-4 py-3">Ref / Date</th>
                  <th className="px-4 py-3">From Staff</th>
                  <th className="px-4 py-3">To Recipient</th>
                  <th className="px-4 py-3">Amount</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">1-Click Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 text-sm">
                {filteredHandovers.map((item) => (
                  <tr key={item.handover_id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3">
                      <p className="font-bold text-slate-900 text-xs">{item.handover_id}</p>
                      <p className="text-[11px] text-slate-500">
                        {new Date(item.created_at).toLocaleDateString('en-IN', {
                          day: '2-digit',
                          month: 'short',
                        })}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{item.from_staff}</p>
                      {item.notes && (
                        <p className="text-xs text-slate-500 truncate max-w-[180px]">
                          {item.notes}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-700">{item.to_recipient}</td>
                    <td className="px-4 py-3 font-extrabold text-slate-900">
                      {formatINR(item.amount)}
                    </td>
                    <td className="px-4 py-3">
                      {item.status === 'APPROVED' && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          Approved
                        </span>
                      )}
                      {item.status === 'PENDING' && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
                          <Clock className="w-3.5 h-3.5" />
                          Pending
                        </span>
                      )}
                      {item.status === 'REJECTED' && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
                          <XCircle className="w-3.5 h-3.5" />
                          Rejected
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {item.status === 'PENDING' ? (
                        <div className="inline-flex items-center gap-2">
                          <button
                            onClick={() => handleHandoverAction(item.handover_id, 'APPROVE')}
                            className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold shadow-sm transition"
                          >
                            Approve
                          </button>
                          <button
                            onClick={() => handleHandoverAction(item.handover_id, 'REJECT')}
                            className="px-2.5 py-1 rounded-lg bg-white hover:bg-rose-50 text-rose-700 border border-rose-200 text-xs font-bold transition"
                          >
                            Reject
                          </button>
                        </div>
                      ) : (
                        <span className="text-xs text-slate-400 font-medium">
                          {item.acted_by || 'Verified'}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}

                {filteredHandovers.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-slate-400 text-sm">
                      No cash handover records match the selected filter.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TurfBoxCashHandoverView;
