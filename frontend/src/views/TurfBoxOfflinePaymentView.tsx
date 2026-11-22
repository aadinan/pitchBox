import React, { useMemo, useState } from 'react';
import { GroundTab } from '../types/turfbox';

export interface OfflineCollectionEntry {
  payment_id: string;
  booking_ref: string;
  customer_name: string;
  customer_phone: string;
  ground_id: GroundTab;
  amount: number;
  payment_mode: 'CASH' | 'UPI_SOUNDBOX';
  staff_name: string;
  notes: string;
  approval_status: 'PENDING_APPROVAL' | 'APPROVED';
  logged_at: string;
}

export interface TurfBoxOfflinePaymentViewProps {
  onFinancialMutation?: () => void;
  selectedBooking?: any;
}

const INITIAL_OFFLINE_ENTRIES: OfflineCollectionEntry[] = [
  {
    payment_id: 'OFF-401',
    booking_ref: 'TB-8421',
    customer_name: 'Arjun Mehta',
    customer_phone: '+91 98201 12233',
    ground_id: 'MCGA',
    amount: 2200,
    payment_mode: 'CASH',
    staff_name: 'Ramesh (Caretaker)',
    notes: 'Remaining match balance collected at turf gate',
    approval_status: 'PENDING_APPROVAL',
    logged_at: '09:50 AM',
  },
  {
    payment_id: 'OFF-402',
    booking_ref: 'TB-8422',
    customer_name: 'Vikramaditya Joshi',
    customer_phone: '+91 98204 45566',
    ground_id: 'MCGB',
    amount: 1600,
    payment_mode: 'UPI_SOUNDBOX',
    staff_name: 'Ramesh (Caretaker)',
    notes: 'Walk-in full payment via Paytm Soundbox QR',
    approval_status: 'APPROVED',
    logged_at: '11:20 AM',
  },
  {
    payment_id: 'OFF-403',
    booking_ref: 'TB-8425',
    customer_name: 'Karan Singhania',
    customer_phone: '+91 98112 23344',
    ground_id: 'MCGC',
    amount: 1400,
    payment_mode: 'CASH',
    staff_name: 'Suresh (Night Shift)',
    notes: 'Evening box cricket session cash',
    approval_status: 'PENDING_APPROVAL',
    logged_at: '02:05 PM',
  },
];

export const TurfBoxOfflinePaymentView: React.FC<TurfBoxOfflinePaymentViewProps> = ({
  onFinancialMutation,
  selectedBooking,
}) => {
  const [entries, setEntries] = useState<OfflineCollectionEntry[]>(INITIAL_OFFLINE_ENTRIES);
  const [bookingRef, setBookingRef] = useState('TB-8430');
  const [customerName, setCustomerName] = useState('');
  const [customerPhone, setCustomerPhone] = useState('');
  const [groundId, setGroundId] = useState<GroundTab>('MCGA');
  const [amount, setAmount] = useState<string>('1200');
  const [paymentMode, setPaymentMode] = useState<'CASH' | 'UPI_SOUNDBOX'>('CASH');
  const [staffName, setStaffName] = useState('Ramesh (Caretaker)');
  const [notes, setNotes] = useState('');
  const [bannerMessage, setBannerMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleLogOfflinePayment = async (e: React.FormEvent) => {
    e.preventDefault();
    const numericAmount = Number(amount);
    if (!customerName.trim() || Number.isNaN(numericAmount) || numericAmount <= 0) {
      return;
    }

    const cleanRef = bookingRef.trim().toUpperCase() || 'WALK-IN';
    const cleanPhone = customerPhone.trim() || '+91 98000 00000';
    const cleanNotes = notes.trim() || 'Counter collection logged';

    // Compute payment category based on due balance / walk-in status
    const category = cleanRef === 'WALK-IN'
      ? 'WALK_IN'
      : selectedBooking && selectedBooking.due_balance !== undefined
        ? (numericAmount >= (selectedBooking.due_balance || 0) ? 'BALANCE' : 'ADVANCE')
        : (numericAmount >= 1000 ? 'BALANCE' : 'ADVANCE');

    let returnedId = `OFF-${400 + entries.length + 1}`;
    try {
      const res = await fetch('/api/v1/payments/offline', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          booking_ref: cleanRef,
          customer_name: customerName.trim(),
          customer_phone: cleanPhone,
          ground_id: groundId,
          amount: numericAmount,
          payment_mode: paymentMode,
          payment_category: category,
          notes: cleanNotes,
        }),
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Server returned ${res.status}`);
      }
      const data = await res.json();
      if (data && data.record && data.record.payment_id) {
        returnedId = data.record.payment_id;
      }
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to record offline payment on server.');
      return;
    }

    const newEntry: OfflineCollectionEntry = {
      payment_id: returnedId,
      booking_ref: cleanRef,
      customer_name: customerName.trim(),
      customer_phone: cleanPhone,
      ground_id: groundId,
      amount: numericAmount,
      payment_mode: paymentMode,
      staff_name: staffName,
      notes: cleanNotes,
      approval_status: 'PENDING_APPROVAL',
      logged_at: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setEntries((prev) => [newEntry, ...prev]);
    setBannerMessage(
      `Logged ₹${numericAmount.toLocaleString('en-IN')} (${paymentMode.replace(
        '_',
        ' '
      )}) for ${newEntry.customer_name}. Sent to Owner Approval Queue.`
    );
    setErrorMessage(null);
    setCustomerName('');
    setCustomerPhone('');
    setNotes('');
    onFinancialMutation?.();
  };

  const staffHoldings = useMemo(() => {
    const map: Record<string, { cash: number; soundbox: number }> = {
      'Ramesh (Caretaker)': { cash: 0, soundbox: 0 },
      'Suresh (Night Shift)': { cash: 0, soundbox: 0 },
      'Mahesh (Supervisor)': { cash: 0, soundbox: 0 },
    };
    entries.forEach((item) => {
      if (!map[item.staff_name]) {
        map[item.staff_name] = { cash: 0, soundbox: 0 };
      }
      if (item.payment_mode === 'CASH') {
        map[item.staff_name].cash += item.amount;
      } else {
        map[item.staff_name].soundbox += item.amount;
      }
    });
    return Object.entries(map);
  }, [entries]);

  return (
    <div className="bg-slate-50 text-slate-900 space-y-6">
      {/* Header */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider bg-teal-50 text-teal-700 border border-teal-200">
              payment_add.php
            </span>
            <h2 className="text-xl font-bold text-slate-900">
              Record Offline Counter &amp; Walk-In Payment
            </h2>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Log physical cash or Paytm/PhonePe Soundbox collections at the turf counter. Automatically updates caretaker cash-in-hand.
          </p>
        </div>
      </div>

      {bannerMessage && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-2xl p-4 text-xs font-bold flex items-center justify-between">
          <span>{bannerMessage}</span>
          <button
            type="button"
            onClick={() => setBannerMessage(null)}
            className="text-emerald-700 hover:underline ml-4"
          >
            Dismiss
          </button>
        </div>
      )}

      {errorMessage && (
        <div className="bg-rose-50 border border-rose-200 text-rose-900 rounded-2xl p-4 text-xs font-bold flex items-center justify-between">
          <span>{errorMessage}</span>
          <button
            type="button"
            onClick={() => setErrorMessage(null)}
            className="text-rose-700 hover:underline ml-4"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: Offline Payment Form */}
        <form
          onSubmit={handleLogOfflinePayment}
          className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5 space-y-4 text-slate-800 lg:col-span-1"
        >
          <h3 className="text-sm font-bold text-slate-900 border-b border-slate-100 pb-2.5">
            New Counter Collection Entry
          </h3>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                Booking Ref
              </label>
              <input
                type="text"
                value={bookingRef}
                onChange={(e) => setBookingRef(e.target.value)}
                placeholder="TB-8430 or WALK-IN"
                className="w-full bg-white border border-slate-300 text-slate-900 text-xs rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>

            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                Ground / Turf
              </label>
              <select
                aria-label="Ground"
                value={groundId}
                onChange={(e) => setGroundId(e.target.value as GroundTab)}
                className="w-full bg-white border border-slate-300 text-slate-900 text-xs rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500"
              >
                <option value="MCGA">MCGA (Main Turf A)</option>
                <option value="MCGB">MCGB (Championship B)</option>
                <option value="MCGC">MCGC (Practice Arena C)</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
              Customer / Captain Name *
            </label>
            <input
              type="text"
              required
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
              placeholder="e.g. Rohit Kulkarni"
              className="w-full bg-white border border-slate-300 text-slate-900 text-xs rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                WhatsApp Phone
              </label>
              <input
                type="text"
                value={customerPhone}
                onChange={(e) => setCustomerPhone(e.target.value)}
                placeholder="+91 98200 00000"
                className="w-full bg-white border border-slate-300 text-slate-900 text-xs rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>

            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                Amount Collected (₹) *
              </label>
              <input
                type="number"
                min={1}
                required
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                className="w-full bg-white border border-slate-300 text-slate-900 font-bold text-xs rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                Collection Mode
              </label>
              <select
                aria-label="Collection Mode"
                value={paymentMode}
                onChange={(e) => setPaymentMode(e.target.value as 'CASH' | 'UPI_SOUNDBOX')}
                className="w-full bg-white border border-slate-300 text-slate-900 text-xs rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500"
              >
                <option value="CASH">Physical Cash</option>
                <option value="UPI_SOUNDBOX">Soundbox UPI QR</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                Collected By Staff
              </label>
              <select
                aria-label="Collected By Staff"
                value={staffName}
                onChange={(e) => setStaffName(e.target.value)}
                className="w-full bg-white border border-slate-300 text-slate-900 text-xs rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500"
              >
                <option value="Ramesh (Caretaker)">Ramesh (Caretaker)</option>
                <option value="Suresh (Night Shift)">Suresh (Night Shift)</option>
                <option value="Mahesh (Supervisor)">Mahesh (Supervisor)</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
              Collection Notes / Remarks
            </label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Paid before 2nd hour floodlights"
              className="w-full bg-white border border-slate-300 text-slate-900 text-xs rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>

          <button
            type="submit"
            className="w-full py-2.5 px-4 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-xs shadow-sm transition"
          >
            Submit Collection to Approval Queue
          </button>
        </form>

        {/* Right: Staff Holding Summary & Recent Offline Log Table */}
        <div className="lg:col-span-2 space-y-6">
          {/* Staff Holding Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {staffHoldings.map(([staff, balances]) => (
              <div
                key={staff}
                className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800"
              >
                <p className="text-[11px] font-bold uppercase text-slate-500 truncate">{staff}</p>
                <p className="text-xl font-extrabold text-slate-900 mt-1">
                  ₹{balances.cash.toLocaleString('en-IN')}{' '}
                  <span className="text-[11px] font-semibold text-amber-700">Cash in Hand</span>
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  Soundbox Verified: ₹{balances.soundbox.toLocaleString('en-IN')}
                </p>
              </div>
            ))}
          </div>

          {/* Logged Counter Payments Table */}
          <div className="bg-white border border-slate-200 shadow-sm rounded-2xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">
                Today&apos;s Counter &amp; Walk-In Collections ({entries.length})
              </h3>
              <span className="text-[11px] text-slate-500">
                Synced with Master Daily Register
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full bg-white divide-y divide-slate-200 text-left">
                <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase tracking-wider">
                  <tr>
                    <th className="px-4 py-3">Entry / Time</th>
                    <th className="px-4 py-3">Customer &amp; Ref</th>
                    <th className="px-4 py-3">Ground</th>
                    <th className="px-4 py-3">Mode</th>
                    <th className="px-4 py-3">Staff</th>
                    <th className="px-4 py-3 text-right">Amount</th>
                    <th className="px-4 py-3 text-center">Queue Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 text-xs text-slate-800">
                  {entries.map((item) => (
                    <tr key={item.payment_id} className="hover:bg-slate-50">
                      <td className="px-4 py-3 whitespace-nowrap">
                        <div className="font-bold text-slate-900">{item.payment_id}</div>
                        <div className="text-[11px] text-slate-500">{item.logged_at}</div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-bold text-slate-900">
                          <span className="text-teal-700 mr-1.5">{item.booking_ref}</span>
                          {item.customer_name}
                        </div>
                        <div className="text-[11px] text-slate-500">{item.notes}</div>
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        <span className="px-2 py-0.5 rounded-md text-[11px] font-bold bg-slate-100 text-slate-800">
                          {item.ground_id}
                        </span>
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        <span
                          className={`px-2 py-0.5 rounded-md text-[10px] font-bold uppercase ${
                            item.payment_mode === 'CASH'
                              ? 'bg-amber-50 text-amber-800 border border-amber-200'
                              : 'bg-indigo-50 text-indigo-700 border border-indigo-200'
                          }`}
                        >
                          {item.payment_mode.replace('_', ' ')}
                        </span>
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-slate-700 font-medium">
                        {item.staff_name}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-right font-extrabold text-slate-900">
                        ₹{item.amount.toLocaleString('en-IN')}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-center">
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                            item.approval_status === 'APPROVED'
                              ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                              : 'bg-amber-50 text-amber-700 border border-amber-200'
                          }`}
                        >
                          {item.approval_status.replace('_', ' ')}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TurfBoxOfflinePaymentView;
