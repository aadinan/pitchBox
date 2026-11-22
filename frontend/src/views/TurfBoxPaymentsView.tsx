import React, { useMemo, useState, useEffect } from 'react';
import { GroundTab } from '../types/turfbox';

export type PaymentModeType = 'UPI_ADVANCE' | 'UPI_SOUNDBOX' | 'CASH';
export type PaymentApprovalState = 'PENDING_APPROVAL' | 'APPROVED' | 'REJECTED';

export interface PaymentLedgerItem {
  payment_id: string;
  booking_ref: string;
  customer_name: string;
  customer_phone: string;
  ground_id: GroundTab;
  amount: number;
  payment_mode: PaymentModeType;
  payment_category: 'ADVANCE' | 'BALANCE' | 'FULL' | 'WALK_IN';
  collected_by: string;
  approval_status: PaymentApprovalState;
  txn_ref: string;
  notes: string;
  created_at: string;
}

const INITIAL_PAYMENTS: PaymentLedgerItem[] = [
  {
    payment_id: 'PAY-901',
    booking_ref: 'TB-8421',
    customer_name: 'Arjun Mehta',
    customer_phone: '+91 98201 12233',
    ground_id: 'MCGA',
    amount: 200,
    payment_mode: 'UPI_ADVANCE',
    payment_category: 'ADVANCE',
    collected_by: 'Razorpay / Webhook',
    approval_status: 'APPROVED',
    txn_ref: 'UTR412988012',
    notes: '2 hrs linear advance (@ ₹100/hr)',
    created_at: '08:15 AM',
  },
  {
    payment_id: 'PAY-902',
    booking_ref: 'TB-8421',
    customer_name: 'Arjun Mehta',
    customer_phone: '+91 98201 12233',
    ground_id: 'MCGA',
    amount: 2200,
    payment_mode: 'CASH',
    payment_category: 'BALANCE',
    collected_by: 'Ramesh (Caretaker)',
    approval_status: 'PENDING_APPROVAL',
    txn_ref: 'CSH-8421',
    notes: 'Counter cash collected before toss',
    created_at: '09:50 AM',
  },
  {
    payment_id: 'PAY-903',
    booking_ref: 'TB-8422',
    customer_name: 'Vikramaditya Joshi',
    customer_phone: '+91 98204 45566',
    ground_id: 'MCGB',
    amount: 1600,
    payment_mode: 'UPI_SOUNDBOX',
    payment_category: 'FULL',
    collected_by: 'Ramesh (Caretaker)',
    approval_status: 'APPROVED',
    txn_ref: 'SBOX-77419',
    notes: 'Paytm Soundbox verified audio alert',
    created_at: '11:20 AM',
  },
  {
    payment_id: 'PAY-904',
    booking_ref: 'TB-8425',
    customer_name: 'Karan Singhania',
    customer_phone: '+91 98112 23344',
    ground_id: 'MCGC',
    amount: 1400,
    payment_mode: 'CASH',
    payment_category: 'WALK_IN',
    collected_by: 'Suresh (Night Shift)',
    approval_status: 'PENDING_APPROVAL',
    txn_ref: 'CSH-8425',
    notes: 'Walk-in evening practice net slot',
    created_at: '02:05 PM',
  },
  {
    payment_id: 'PAY-905',
    booking_ref: 'TB-8429',
    customer_name: 'Siddharth Nair',
    customer_phone: '+91 98331 99887',
    ground_id: 'MCGB',
    amount: 300,
    payment_mode: 'UPI_ADVANCE',
    payment_category: 'ADVANCE',
    collected_by: 'Razorpay / Webhook',
    approval_status: 'APPROVED',
    txn_ref: 'UTR998123401',
    notes: '3 hrs linear advance (@ ₹100/hr)',
    created_at: '03:40 PM',
  },
];

interface TurfBoxPaymentsViewProps {
  onOpenOfflinePaymentModal?: () => void;
  onFinancialMutation?: () => void;
}

export const TurfBoxPaymentsView: React.FC<TurfBoxPaymentsViewProps> = ({
  onOpenOfflinePaymentModal,
  onFinancialMutation,
}) => {
  const [records, setRecords] = useState<PaymentLedgerItem[]>(INITIAL_PAYMENTS);
  const [groundFilter, setGroundFilter] = useState<'ALL' | GroundTab>('ALL');
  const [modeFilter, setModeFilter] = useState<'ALL' | PaymentModeType>('ALL');
  const [statusFilter, setStatusFilter] = useState<'ALL' | PaymentApprovalState>('ALL');
  const [searchQuery, setSearchQuery] = useState('');

  const loadLedger = async () => {
    try {
      const res = await fetch('/api/v1/payments/ledger');
      if (res.ok) {
        const data = await res.json();
        if (data && Array.isArray(data.records) && data.records.length > 0) {
          const mapped: PaymentLedgerItem[] = data.records.map((r: any) => ({
            payment_id: r.payment_id,
            booking_ref: r.booking_ref,
            customer_name: r.customer_name,
            customer_phone: r.customer_phone || '',
            ground_id: r.ground_id as GroundTab,
            amount: r.amount,
            payment_mode: r.payment_mode as PaymentModeType,
            payment_category: r.payment_category || 'ADVANCE',
            collected_by: r.collected_by || 'Staff',
            approval_status: r.approval_status as PaymentApprovalState,
            txn_ref: r.txn_ref || r.payment_id,
            notes: r.notes || '',
            created_at: r.created_at || '10:00 AM',
          }));
          setRecords(mapped);
        }
      }
    } catch {
      // fallback to initial
    }
  };

  useEffect(() => {
    loadLedger();
  }, []);

  const handleApprovalChange = async (paymentId: string, newStatus: PaymentApprovalState) => {
    try {
      const endpoint =
        newStatus === 'APPROVED'
          ? `/api/v1/payments/${paymentId}/approve`
          : `/api/v1/payments/${paymentId}/reject`;
      await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      });
    } catch {
      // optimistic update
    }
    setRecords((prev) =>
      prev.map((item) =>
        item.payment_id === paymentId ? { ...item, approval_status: newStatus } : item
      )
    );
    onFinancialMutation?.();
  };

  const handleApproveAllPending = async () => {
    try {
      await fetch('/api/v1/payments/approve-all', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      });
    } catch {
      // optimistic
    }
    setRecords((prev) =>
      prev.map((item) =>
        item.approval_status === 'PENDING_APPROVAL'
          ? { ...item, approval_status: 'APPROVED' }
          : item
      )
    );
    onFinancialMutation?.();
  };

  const filteredRecords = useMemo(() => {
    return records.filter((rec) => {
      if (groundFilter !== 'ALL' && rec.ground_id !== groundFilter) return false;
      if (modeFilter !== 'ALL' && rec.payment_mode !== modeFilter) return false;
      if (statusFilter !== 'ALL' && rec.approval_status !== statusFilter) return false;
      if (searchQuery.trim() !== '') {
        const q = searchQuery.toLowerCase();
        const matchRef = rec.booking_ref.toLowerCase().includes(q);
        const matchName = rec.customer_name.toLowerCase().includes(q);
        const matchTxn = rec.txn_ref.toLowerCase().includes(q);
        if (!matchRef && !matchName && !matchTxn) return false;
      }
      return true;
    });
  }, [records, groundFilter, modeFilter, statusFilter, searchQuery]);

  const metrics = useMemo(() => {
    const activeRecords = records.filter((r) => r.approval_status !== 'REJECTED');
    const expectedSlotRevenue = activeRecords.reduce((acc, r) => acc + r.amount, 0);
    const approvedCollections = records
      .filter((r) => r.approval_status === 'APPROVED')
      .reduce((acc, r) => acc + r.amount, 0);
    const pendingApprovalAmount = records
      .filter((r) => r.approval_status === 'PENDING_APPROVAL')
      .reduce((acc, r) => acc + r.amount, 0);
    const onlineAdvanceTotal = records
      .filter((r) => r.payment_mode === 'UPI_ADVANCE' && r.approval_status === 'APPROVED')
      .reduce((acc, r) => acc + r.amount, 0);
    const soundboxTotal = records
      .filter((r) => r.payment_mode === 'UPI_SOUNDBOX' && r.approval_status === 'APPROVED')
      .reduce((acc, r) => acc + r.amount, 0);
    const cashApprovedTotal = records
      .filter((r) => r.payment_mode === 'CASH' && r.approval_status === 'APPROVED')
      .reduce((acc, r) => acc + r.amount, 0);

    return {
      expectedSlotRevenue,
      approvedCollections,
      pendingApprovalAmount,
      onlineAdvanceTotal,
      soundboxTotal,
      cashApprovedTotal,
      pendingCount: records.filter((r) => r.approval_status === 'PENDING_APPROVAL').length,
    };
  }, [records]);

  const isCrossCheckBalanced = metrics.expectedSlotRevenue === metrics.approvedCollections;

  return (
    <div className="bg-slate-50 text-slate-900 space-y-6">
      {/* Header Bar */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider bg-teal-50 text-teal-700 border border-teal-200">
              payments.php
            </span>
            <h2 className="text-xl font-bold text-slate-900">
              Payments &amp; Collection Approval Ledger
            </h2>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Reconcile ₹100/hr online advances, Soundbox UPI alerts, and caretaker cash collections.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {metrics.pendingCount > 0 && (
            <button
              type="button"
              onClick={handleApproveAllPending}
              className="px-4 py-2 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white shadow-sm transition"
            >
              Approve All Pending ({metrics.pendingCount})
            </button>
          )}
          {onOpenOfflinePaymentModal && (
            <button
              type="button"
              onClick={onOpenOfflinePaymentModal}
              className="px-4 py-2 rounded-xl text-xs font-bold bg-teal-600 hover:bg-teal-700 text-white shadow-sm transition"
            >
              + Log Offline Payment
            </button>
          )}
        </div>
      </div>

      {/* Revenue Cross-Check Banner */}
      <div
        className={`rounded-2xl p-4 border shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4 ${
          isCrossCheckBalanced
            ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
            : 'bg-amber-50 border-amber-200 text-amber-900'
        }`}
      >
        <div className="flex items-start gap-3">
          <div
            className={`w-9 h-9 rounded-xl flex items-center justify-center font-bold text-sm shrink-0 ${
              isCrossCheckBalanced
                ? 'bg-emerald-600 text-white'
                : 'bg-amber-500 text-white'
            }`}
          >
            {isCrossCheckBalanced ? '✓' : '!'}
          </div>
          <div>
            <h3 className="text-sm font-bold">
              {isCrossCheckBalanced
                ? 'Revenue Cross-Check Matched: 100% Collections Approved'
                : `Revenue Cross-Check Alert: ₹${metrics.pendingApprovalAmount.toLocaleString('en-IN')} Awaiting Owner Approval`}
            </h3>
            <p className="text-xs opacity-85 mt-0.5">
              Expected Active Slot Collections:{' '}
              <span className="font-bold">
                ₹{metrics.expectedSlotRevenue.toLocaleString('en-IN')}
              </span>{' '}
              | Approved Realized Revenue:{' '}
              <span className="font-bold">
                ₹{metrics.approvedCollections.toLocaleString('en-IN')}
              </span>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-4 text-xs font-semibold">
          <div className="bg-white/80 px-3 py-1.5 rounded-xl border border-slate-200 text-slate-800">
            Online Advances: <span className="font-bold text-teal-700">₹{metrics.onlineAdvanceTotal.toLocaleString('en-IN')}</span>
          </div>
          <div className="bg-white/80 px-3 py-1.5 rounded-xl border border-slate-200 text-slate-800">
            Soundbox UPI: <span className="font-bold text-indigo-700">₹{metrics.soundboxTotal.toLocaleString('en-IN')}</span>
          </div>
          <div className="bg-white/80 px-3 py-1.5 rounded-xl border border-slate-200 text-slate-800">
            Approved Cash: <span className="font-bold text-emerald-700">₹{metrics.cashApprovedTotal.toLocaleString('en-IN')}</span>
          </div>
        </div>
      </div>

      {/* KPI Summary Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Expected Slot Collections
          </p>
          <p className="text-2xl font-extrabold text-slate-900 mt-1">
            ₹{metrics.expectedSlotRevenue.toLocaleString('en-IN')}
          </p>
          <p className="text-xs text-slate-500 mt-1">Across MCGA, MCGB &amp; MCGC</p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-700">
            Approved Revenue
          </p>
          <p className="text-2xl font-extrabold text-emerald-700 mt-1">
            ₹{metrics.approvedCollections.toLocaleString('en-IN')}
          </p>
          <p className="text-xs text-slate-500 mt-1">Verified in Master Daily Register</p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[11px] font-bold uppercase tracking-wider text-amber-700">
            Pending Approval Queue
          </p>
          <p className="text-2xl font-extrabold text-amber-600 mt-1">
            ₹{metrics.pendingApprovalAmount.toLocaleString('en-IN')}
          </p>
          <p className="text-xs text-slate-500 mt-1">{metrics.pendingCount} caretaker entries pending</p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[11px] font-bold uppercase tracking-wider text-teal-700">
            UPI Advance + Soundbox
          </p>
          <p className="text-2xl font-extrabold text-teal-700 mt-1">
            ₹{(metrics.onlineAdvanceTotal + metrics.soundboxTotal).toLocaleString('en-IN')}
          </p>
          <p className="text-xs text-slate-500 mt-1">Digital bank-settled inflows</p>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {(['ALL', 'MCGA', 'MCGB', 'MCGC'] as const).map((g) => (
            <button
              key={g}
              type="button"
              onClick={() => setGroundFilter(g)}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold transition ${
                groundFilter === g
                  ? 'bg-teal-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              {g === 'ALL' ? 'All Grounds' : g}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            aria-label="Filter by Payment Mode"
            value={modeFilter}
            onChange={(e) => setModeFilter(e.target.value as 'ALL' | PaymentModeType)}
            className="bg-white border border-slate-300 text-slate-900 text-xs rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500"
          >
            <option value="ALL">All Modes</option>
            <option value="UPI_ADVANCE">Online Advance (₹100/hr)</option>
            <option value="UPI_SOUNDBOX">Soundbox UPI</option>
            <option value="CASH">Physical Cash</option>
          </select>

          <select
            aria-label="Filter by Approval Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as 'ALL' | PaymentApprovalState)}
            className="bg-white border border-slate-300 text-slate-900 text-xs rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500"
          >
            <option value="ALL">All Statuses</option>
            <option value="PENDING_APPROVAL">Pending Approval</option>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
          </select>

          <input
            type="text"
            placeholder="Search Booking Ref, Customer, UTR..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="bg-white border border-slate-300 text-slate-900 text-xs rounded-xl px-3 py-2 w-60 focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
        </div>
      </div>

      {/* Payments Table */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full bg-white divide-y divide-slate-200 text-left">
            <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3.5">Payment ID / Time</th>
                <th className="px-4 py-3.5">Booking &amp; Customer</th>
                <th className="px-4 py-3.5">Ground</th>
                <th className="px-4 py-3.5">Mode &amp; Ref</th>
                <th className="px-4 py-3.5">Collected By</th>
                <th className="px-4 py-3.5 text-right">Amount</th>
                <th className="px-4 py-3.5 text-center">Approval Status</th>
                <th className="px-4 py-3.5 text-right">1-Click Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-xs text-slate-800">
              {filteredRecords.map((rec) => (
                <tr key={rec.payment_id} className="hover:bg-slate-50/80 transition">
                  <td className="px-4 py-3.5 whitespace-nowrap">
                    <div className="font-bold text-slate-900">{rec.payment_id}</div>
                    <div className="text-[11px] text-slate-500">{rec.created_at}</div>
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="flex items-center gap-1.5">
                      <span className="font-bold text-teal-700">{rec.booking_ref}</span>
                      <span className="text-slate-900 font-semibold">{rec.customer_name}</span>
                    </div>
                    <div className="text-[11px] text-slate-500">{rec.notes}</div>
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap">
                    <span className="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-slate-100 text-slate-800 border border-slate-200">
                      {rec.ground_id}
                    </span>
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap">
                    <span
                      className={`inline-flex px-2 py-0.5 rounded-md text-[10px] font-bold uppercase ${
                        rec.payment_mode === 'UPI_ADVANCE'
                          ? 'bg-teal-50 text-teal-700 border border-teal-200'
                          : rec.payment_mode === 'UPI_SOUNDBOX'
                          ? 'bg-indigo-50 text-indigo-700 border border-indigo-200'
                          : 'bg-amber-50 text-amber-800 border border-amber-200'
                      }`}
                    >
                      {rec.payment_mode.replace('_', ' ')}
                    </span>
                    <div className="text-[11px] text-slate-500 font-mono mt-0.5">
                      {rec.txn_ref}
                    </div>
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap font-medium text-slate-700">
                    {rec.collected_by}
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap text-right font-extrabold text-slate-900 text-sm">
                    ₹{rec.amount.toLocaleString('en-IN')}
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap text-center">
                    {rec.approval_status === 'APPROVED' && (
                      <span className="px-2.5 py-1 rounded-full text-[10px] font-bold uppercase bg-emerald-50 text-emerald-700 border border-emerald-200">
                        Approved
                      </span>
                    )}
                    {rec.approval_status === 'PENDING_APPROVAL' && (
                      <span className="px-2.5 py-1 rounded-full text-[10px] font-bold uppercase bg-amber-50 text-amber-700 border border-amber-200">
                        Pending Approval
                      </span>
                    )}
                    {rec.approval_status === 'REJECTED' && (
                      <span className="px-2.5 py-1 rounded-full text-[10px] font-bold uppercase bg-rose-50 text-rose-700 border border-rose-200">
                        Rejected
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={rec.approval_status === 'APPROVED'}
                        onClick={() => handleApprovalChange(rec.payment_id, 'APPROVED')}
                        className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition ${
                          rec.approval_status === 'APPROVED'
                            ? 'bg-slate-100 text-slate-400 cursor-not-allowed'
                            : 'bg-emerald-600 hover:bg-emerald-700 text-white shadow-sm'
                        }`}
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        disabled={rec.approval_status === 'REJECTED'}
                        onClick={() => handleApprovalChange(rec.payment_id, 'REJECTED')}
                        className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition ${
                          rec.approval_status === 'REJECTED'
                            ? 'bg-slate-100 text-slate-400 cursor-not-allowed'
                            : 'bg-white hover:bg-rose-50 text-rose-600 border border-rose-200'
                        }`}
                      >
                        Reject
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {filteredRecords.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-500 text-xs">
                    No payment records match the selected filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default TurfBoxPaymentsView;
