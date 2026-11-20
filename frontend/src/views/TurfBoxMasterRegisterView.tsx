import React, { useMemo, useState, useEffect } from 'react';
import { GroundTab } from '../types/turfbox';

export interface DailyRegisterEntry {
  entry_id: string;
  timestamp: string;
  ground_id: GroundTab;
  entry_type: 'CREDIT' | 'DEBIT';
  category: string;
  description: string;
  payment_mode: 'UPI_ADVANCE' | 'UPI_SOUNDBOX' | 'CASH';
  staff_name: string;
  amount: number;
}

const INITIAL_REGISTER_ENTRIES: DailyRegisterEntry[] = [
  {
    entry_id: 'REG-101',
    timestamp: '08:15 AM',
    ground_id: 'MCGA',
    entry_type: 'CREDIT',
    category: 'Online Advance (TB-8421)',
    description: 'Arjun Mehta - 2 hrs linear advance (@ ₹100/hr)',
    payment_mode: 'UPI_ADVANCE',
    staff_name: 'Razorpay Webhook',
    amount: 200,
  },
  {
    entry_id: 'REG-102',
    timestamp: '09:50 AM',
    ground_id: 'MCGA',
    entry_type: 'CREDIT',
    category: 'Counter Cash (TB-8421)',
    description: 'Arjun Mehta - Match balance settlement',
    payment_mode: 'CASH',
    staff_name: 'Ramesh (Caretaker)',
    amount: 2200,
  },
  {
    entry_id: 'REG-103',
    timestamp: '11:20 AM',
    ground_id: 'MCGB',
    entry_type: 'CREDIT',
    category: 'Soundbox Full (TB-8422)',
    description: 'Vikramaditya Joshi - Paytm Soundbox QR',
    payment_mode: 'UPI_SOUNDBOX',
    staff_name: 'Ramesh (Caretaker)',
    amount: 1600,
  },
  {
    entry_id: 'REG-104',
    timestamp: '11:45 AM',
    ground_id: 'MCGA',
    entry_type: 'DEBIT',
    category: 'Turf Maintenance Expense',
    description: 'Heavy pitch roller diesel & lime marking powder',
    payment_mode: 'CASH',
    staff_name: 'Ramesh (Caretaker)',
    amount: 450,
  },
  {
    entry_id: 'REG-105',
    timestamp: '01:30 PM',
    ground_id: 'MCGB',
    entry_type: 'DEBIT',
    category: 'Match Consumables',
    description: '2x Red Leather Balls + 20L Drinking Water',
    payment_mode: 'CASH',
    staff_name: 'Ramesh (Caretaker)',
    amount: 350,
  },
  {
    entry_id: 'REG-106',
    timestamp: '02:05 PM',
    ground_id: 'MCGC',
    entry_type: 'CREDIT',
    category: 'Walk-in Cash (TB-8425)',
    description: 'Karan Singhania - Coaching net session',
    payment_mode: 'CASH',
    staff_name: 'Suresh (Night Shift)',
    amount: 1400,
  },
  {
    entry_id: 'REG-107',
    timestamp: '03:00 PM',
    ground_id: 'MCGA',
    entry_type: 'DEBIT',
    category: 'Owner Cash Handover',
    description: 'Mid-day safe drop handed over to Managing Partner',
    payment_mode: 'CASH',
    staff_name: 'Ramesh (Caretaker)',
    amount: 1000,
  },
];

export const TurfBoxMasterRegisterView: React.FC = () => {
  const todayIso = new Date().toISOString().slice(0, 10);
  const [selectedDate, setSelectedDate] = useState<string>(todayIso);
  const [selectedGround, setSelectedGround] = useState<'ALL' | GroundTab>('ALL');
  const [entries, setEntries] = useState<DailyRegisterEntry[]>(INITIAL_REGISTER_ENTRIES);
  const [csvExportNotice, setCsvExportNotice] = useState<string | null>(null);

  useEffect(() => {
    const fetchRegister = async () => {
      try {
        const groundParam = selectedGround;
        const res = await fetch(
          `/api/v1/payments/daily-register?ground_id=${groundParam}&register_date=${selectedDate}`
        );
        if (res.ok) {
          const data = await res.json();
          if (data && Array.isArray(data.entries) && data.entries.length > 0) {
            const mapped: DailyRegisterEntry[] = data.entries.map((e: any) => ({
              entry_id: e.entry_id,
              timestamp: e.timestamp || '10:00 AM',
              ground_id: (e.ground_id || 'MCGA') as GroundTab,
              entry_type: (e.entry_type || 'CREDIT') as 'CREDIT' | 'DEBIT',
              category: e.category || 'General',
              description: e.description || '',
              payment_mode: (e.payment_mode || 'CASH') as 'UPI_ADVANCE' | 'UPI_SOUNDBOX' | 'CASH',
              staff_name: e.staff_name || 'Staff',
              amount: Number(e.amount || 0),
            }));
            setEntries(mapped);
          }
        }
      } catch {
        // keep fallback
      }
    };
    fetchRegister();
  }, [selectedDate, selectedGround]);

  const openingBalance = selectedGround === 'ALL' ? 5000 : 1500;

  const filteredEntries = useMemo(() => {
    if (selectedGround === 'ALL') return entries;
    return entries.filter((e) => e.ground_id === selectedGround);
  }, [entries, selectedGround]);

  const registerTotals = useMemo(() => {
    const totalCredits = filteredEntries
      .filter((e) => e.entry_type === 'CREDIT')
      .reduce((acc, e) => acc + e.amount, 0);
    const totalDebits = filteredEntries
      .filter((e) => e.entry_type === 'DEBIT')
      .reduce((acc, e) => acc + e.amount, 0);
    const closingBalance = openingBalance + totalCredits - totalDebits;

    return {
      openingBalance,
      totalCredits,
      totalDebits,
      closingBalance,
    };
  }, [filteredEntries, openingBalance]);

  const handleExportCsv = () => {
    const headers = [
      'Entry ID',
      'Date',
      'Time',
      'Ground',
      'Type',
      'Category',
      'Description',
      'Mode',
      'Staff',
      'Amount (INR)',
    ];
    const rows = filteredEntries.map((e) => [
      e.entry_id,
      selectedDate,
      e.timestamp,
      e.ground_id,
      e.entry_type,
      `"${e.category}"`,
      `"${e.description}"`,
      e.payment_mode,
      `"${e.staff_name}"`,
      e.entry_type === 'CREDIT' ? `+${e.amount}` : `-${e.amount}`,
    ]);
    const csvContent = [headers.join(','), ...rows.map((r) => r.join(','))].join('\n');

    if (typeof window !== 'undefined' && typeof URL.createObjectURL === 'function') {
      const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `TurfBox_Daily_Register_${selectedGround}_${selectedDate}.csv`);
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    }

    setCsvExportNotice(
      `Exported ${filteredEntries.length} ledger rows for ${selectedGround} (${selectedDate}).`
    );
  };

  return (
    <div className="bg-slate-50 text-slate-900 space-y-6">
      {/* Top Header */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider bg-teal-50 text-teal-700 border border-teal-200">
              daily_book.php
            </span>
            <h2 className="text-xl font-bold text-slate-900">
              Master Daily Register (Cash &amp; Settlement Book)
            </h2>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Unified daily cash book tracking Opening Balance, Credits (Inflows), Debits (Expenses &amp; Handovers), and Closing Balance.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2">
            <label htmlFor="register-date-picker" className="text-xs font-bold text-slate-600">
              Register Date:
            </label>
            <input
              id="register-date-picker"
              type="date"
              value={selectedDate}
              onChange={(e) => setSelectedDate(e.target.value)}
              className="bg-white border border-slate-300 text-slate-900 text-xs rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>

          <button
            type="button"
            onClick={handleExportCsv}
            className="px-4 py-2 rounded-xl text-xs font-bold bg-teal-600 hover:bg-teal-700 text-white shadow-sm transition"
          >
            Export CSV
          </button>
        </div>
      </div>

      {csvExportNotice && (
        <div className="bg-teal-50 border border-teal-200 text-teal-900 rounded-2xl px-4 py-3 text-xs font-bold flex items-center justify-between">
          <span>{csvExportNotice}</span>
          <button
            type="button"
            onClick={() => setCsvExportNotice(null)}
            className="text-teal-700 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Ground Tabs */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          {(['ALL', 'MCGA', 'MCGB', 'MCGC'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setSelectedGround(tab)}
              className={`px-4 py-2 rounded-xl text-xs font-bold transition ${
                selectedGround === tab
                  ? 'bg-teal-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              {tab === 'ALL' ? 'ALL GROUNDS (CONSOLIDATED)' : `GROUND ${tab}`}
            </button>
          ))}
        </div>

        <div className="text-xs font-semibold text-slate-600 pr-2">
          Showing <span className="font-bold text-slate-900">{filteredEntries.length}</span> entries for{' '}
          <span className="font-bold text-teal-700">{selectedDate}</span>
        </div>
      </div>

      {/* 4 Balance Pillar Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Opening Balance
          </p>
          <p className="text-2xl font-extrabold text-slate-900 mt-1">
            ₹{registerTotals.openingBalance.toLocaleString('en-IN')}
          </p>
          <p className="text-xs text-slate-500 mt-1">Brought forward at 06:00 AM</p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-700">
            + Total Credits (Inflow)
          </p>
          <p className="text-2xl font-extrabold text-emerald-700 mt-1">
            +₹{registerTotals.totalCredits.toLocaleString('en-IN')}
          </p>
          <p className="text-xs text-slate-500 mt-1">Advance + Counter Cash + Soundbox</p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[11px] font-bold uppercase tracking-wider text-rose-700">
            - Total Debits (Outflow)
          </p>
          <p className="text-2xl font-extrabold text-rose-600 mt-1">
            -₹{registerTotals.totalDebits.toLocaleString('en-IN')}
          </p>
          <p className="text-xs text-slate-500 mt-1">Turf Expenses &amp; Cash Handovers</p>
        </div>

        <div className="bg-white border border-teal-200 shadow-sm rounded-2xl p-4 text-slate-800 ring-1 ring-teal-500/20">
          <p className="text-[11px] font-bold uppercase tracking-wider text-teal-700">
            Closing Balance (Net Book)
          </p>
          <p className="text-2xl font-extrabold text-teal-700 mt-1">
            ₹{registerTotals.closingBalance.toLocaleString('en-IN')}
          </p>
          <p className="text-xs text-slate-500 mt-1">Auto-calculated register balance</p>
        </div>
      </div>

      {/* Master Daily Register Ledger Table */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full bg-white divide-y divide-slate-200 text-left">
            <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3.5">Entry ID / Time</th>
                <th className="px-4 py-3.5">Ground</th>
                <th className="px-4 py-3.5">Particulars &amp; Category</th>
                <th className="px-4 py-3.5">Mode</th>
                <th className="px-4 py-3.5">Logged By</th>
                <th className="px-4 py-3.5 text-right">Credit (Inflow)</th>
                <th className="px-4 py-3.5 text-right">Debit (Outflow)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-xs text-slate-800">
              {filteredEntries.map((row) => (
                <tr key={row.entry_id} className="hover:bg-slate-50/80 transition">
                  <td className="px-4 py-3.5 whitespace-nowrap">
                    <div className="font-bold text-slate-900">{row.entry_id}</div>
                    <div className="text-[11px] text-slate-500">{row.timestamp}</div>
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap">
                    <span className="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-slate-100 text-slate-800 border border-slate-200">
                      {row.ground_id}
                    </span>
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="font-bold text-slate-900">{row.category}</div>
                    <div className="text-[11px] text-slate-500">{row.description}</div>
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap">
                    <span className="px-2 py-0.5 rounded-md text-[10px] font-bold uppercase bg-slate-100 text-slate-700 border border-slate-200">
                      {row.payment_mode.replace('_', ' ')}
                    </span>
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap font-medium text-slate-700">
                    {row.staff_name}
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap text-right font-extrabold text-emerald-700">
                    {row.entry_type === 'CREDIT'
                      ? `+₹${row.amount.toLocaleString('en-IN')}`
                      : '—'}
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap text-right font-extrabold text-rose-600">
                    {row.entry_type === 'DEBIT'
                      ? `-₹${row.amount.toLocaleString('en-IN')}`
                      : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot className="bg-slate-50 font-bold text-xs text-slate-900 border-t-2 border-slate-200">
              <tr>
                <td colSpan={5} className="px-4 py-3.5 text-right uppercase text-[11px] text-slate-600">
                  Daily Register Totals (Opening ₹{registerTotals.openingBalance.toLocaleString('en-IN')}):
                </td>
                <td className="px-4 py-3.5 text-right text-emerald-700 font-extrabold">
                  +₹{registerTotals.totalCredits.toLocaleString('en-IN')}
                </td>
                <td className="px-4 py-3.5 text-right text-rose-600 font-extrabold">
                  -₹{registerTotals.totalDebits.toLocaleString('en-IN')}
                </td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>
    </div>
  );
};

export default TurfBoxMasterRegisterView;
