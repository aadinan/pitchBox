import React, { useState } from 'react';
import { Filter, Plus, Eye, XCircle, DollarSign } from 'lucide-react';
import { BookingRecord } from '../types/turfbox';

interface TurfBoxBookingListViewProps {
  bookings: BookingRecord[];
  onOpenNewBooking: () => void;
  onPayBooking: (booking: BookingRecord) => void;
  onCancelBooking: (bookingId: string) => void;
}

export const TurfBoxBookingListView: React.FC<TurfBoxBookingListViewProps> = ({
  bookings,
  onOpenNewBooking,
  onPayBooking,
  onCancelBooking,
}) => {
  const [statusFilter, setStatusFilter] = useState<string>('ALL');

  const filteredBookings =
    statusFilter === 'ALL'
      ? bookings
      : bookings.filter((b) => b.status === statusFilter);

  const confirmedCount = bookings.filter((b) => b.status !== 'Cancelled').length;
  const totalRevenue = bookings
    .filter((b) => b.status !== 'Cancelled')
    .reduce((acc, item) => acc + item.total_amount, 0);

  return (
    <div data-testid="turfbox-booking-list-view" className="space-y-5">
      {/* Green/Teal Header Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-[#0F766E] via-[#0D9488] to-[#0B1120] p-5 border border-[#14B8A6]/30 shadow-lg flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <span className="inline-block px-2.5 py-0.5 rounded-full bg-black/30 text-[#14B8A6] font-mono text-[10px] font-extrabold uppercase tracking-widest mb-1.5">
            BOOKINGS
          </span>
          <h2 className="text-2xl font-extrabold text-white tracking-tight">
            Booking List
          </h2>
          <p className="text-xs font-medium text-teal-100 mt-0.5">
            Manage sessions & reservations
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={onOpenNewBooking}
            data-testid="booking-list-new-btn"
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#0D9488] hover:bg-[#0F766E] border border-white/20 text-white text-xs font-extrabold shadow-md transition"
          >
            <Plus className="w-4 h-4" />
            <span>+ New Booking</span>
          </button>

          <button
            type="button"
            onClick={() =>
              setStatusFilter((prev) => (prev === 'ALL' ? 'Confirmed' : 'ALL'))
            }
            data-testid="booking-list-filter-btn"
            className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-[#0B1120] hover:bg-[#1E293B] border border-[#334155] text-slate-200 text-xs font-bold transition"
          >
            <Filter className="w-3.5 h-3.5 text-[#14B8A6]" />
            <span>Filters</span>
          </button>
        </div>
      </div>

      {/* Subheader Summary Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 rounded-xl bg-[#0B1120] border border-[#1E293B] text-xs">
        <div className="font-bold text-slate-300" data-testid="booking-list-summary">
          Showing: <span className="font-mono text-white">{confirmedCount}</span> confirmed
          {' | '}
          Revenue:{' '}
          <span className="font-mono font-extrabold text-[#10B981]">
            ₹{totalRevenue.toLocaleString('en-IN')}
          </span>
        </div>
        <div className="text-[11px] font-mono text-slate-400">
          Click <span className="text-emerald-400 font-bold">$ PAY</span> to trigger
          Soundbox / Cash settlement
        </div>
      </div>

      {/* Full-Width Bookings Table */}
      <div className="rounded-2xl bg-[#0B1120] border border-[#1E293B] overflow-x-auto shadow-xl">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-[#1E293B] bg-[#0F172A]/80 text-[10px] font-extrabold uppercase tracking-wider text-slate-400">
              <th className="py-3.5 px-4">#</th>
              <th className="py-3.5 px-4">CUSTOMER</th>
              <th className="py-3.5 px-4">MOBILE</th>
              <th className="py-3.5 px-4">DATE</th>
              <th className="py-3.5 px-4">SLOT</th>
              <th className="py-3.5 px-4">TOTAL</th>
              <th className="py-3.5 px-4">STATUS</th>
              <th className="py-3.5 px-4 text-right">ACTIONS</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1E293B] text-xs">
            {filteredBookings.map((b, idx) => {
              const isPaid = b.payment_status === 'Fully Paid' || b.due_balance === 0;
              return (
                <tr
                  key={b.booking_id}
                  data-testid={`booking-row-${b.booking_id}`}
                  className="hover:bg-[#0F172A]/60 transition-colors"
                >
                  <td className="py-3.5 px-4 font-mono font-bold text-slate-400">
                    {idx + 1}
                  </td>
                  <td className="py-3.5 px-4">
                    <div className="font-extrabold text-white">{b.customer_name}</div>
                    <div className="text-[10px] font-mono text-slate-400">
                      Ref: #{b.booking_ref} • {b.ground_id}
                    </div>
                  </td>
                  <td className="py-3.5 px-4 font-mono text-slate-300">
                    {b.customer_phone}
                  </td>
                  <td className="py-3.5 px-4 font-mono text-slate-300">{b.date}</td>
                  <td className="py-3.5 px-4">
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#0F172A] border border-[#334155] font-mono text-[11px] font-bold text-cyan-300">
                      {b.slot_label} ({b.duration_hours}h)
                    </span>
                  </td>
                  <td className="py-3.5 px-4">
                    <div className="font-mono font-extrabold text-white">
                      ₹{b.total_amount}
                    </div>
                    <span
                      className={`inline-block mt-0.5 px-2 py-0.5 rounded text-[10px] font-extrabold uppercase ${
                        isPaid
                          ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                          : 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                      }`}
                    >
                      {isPaid ? 'Fully Paid' : `Unpaid (Due ₹${b.due_balance})`}
                    </span>
                  </td>
                  <td className="py-3.5 px-4">
                    <span
                      className={`inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-extrabold ${
                        b.status === 'Cancelled'
                          ? 'bg-rose-500/20 text-rose-300'
                          : 'bg-emerald-500/20 text-emerald-300'
                      }`}
                    >
                      {b.status}
                    </span>
                  </td>
                  <td className="py-3.5 px-4 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        title="View details"
                        className="p-1.5 rounded-lg bg-[#0F172A] border border-[#334155] text-slate-300 hover:text-white"
                      >
                        <Eye className="w-3.5 h-3.5" />
                      </button>

                      {b.status !== 'Cancelled' && (
                        <button
                          type="button"
                          onClick={() => onCancelBooking(b.booking_id)}
                          title="Cancel booking"
                          data-testid={`cancel-booking-${b.booking_id}`}
                          className="p-1.5 rounded-lg bg-[#0F172A] border border-rose-500/30 text-rose-400 hover:bg-rose-950"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                        </button>
                      )}

                      <button
                        type="button"
                        disabled={isPaid}
                        data-testid={`pay-booking-${b.booking_id}`}
                        onClick={() => onPayBooking(b)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-[#0D9488] hover:bg-[#0F766E] disabled:opacity-40 text-white font-mono text-[11px] font-extrabold shadow"
                      >
                        <DollarSign className="w-3 h-3" />
                        <span>$ PAY</span>
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};
