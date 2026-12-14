import React, { useState } from 'react';
import {
  Filter,
  Plus,
  Eye,
  XCircle,
  Trash2,
  Share2,
  Copy,
  Check,
  X,
  Ticket,
  Download,
} from 'lucide-react';
import { BookingRecord } from '../types/turfbox';
import { getTodayDateString } from '../utils/dateUtils';

interface TurfBoxBookingListViewProps {
  bookings: BookingRecord[];
  onOpenNewBooking: () => void;
  onPayBooking: (booking: BookingRecord) => void;
  onCancelBooking: (bookingId: string) => void;
  onDeleteBooking?: (bookingId: string) => void;
  selectedDate?: string;
  onSelectDate?: (date: string) => void;
}

export const TurfBoxBookingListView: React.FC<TurfBoxBookingListViewProps> = ({
  bookings,
  onOpenNewBooking,
  onPayBooking,
  onCancelBooking,
  onDeleteBooking,
  selectedDate,
  onSelectDate: _onSelectDate,
}) => {
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [dateFilter, setDateFilter] = useState<string>('ALL'); // ALL, TODAY, SELECTED
  const [groundFilter, setGroundFilter] = useState<string>('ALL'); // ALL, MCGA, MCGB, MCGC
  const [selectedMatchPass, setSelectedMatchPass] = useState<BookingRecord | null>(null);
  const [copiedTicket, setCopiedTicket] = useState<boolean>(false);
  const [voucherToast, setVoucherToast] = useState<string | null>(null);

  const filteredBookings = bookings.filter((b) => {
    if (statusFilter !== 'ALL' && b.status !== statusFilter) return false;
    if (dateFilter === 'TODAY' && b.date !== getTodayDateString()) return false;
    if (dateFilter === 'SELECTED' && selectedDate && b.date !== selectedDate) return false;
    if (groundFilter !== 'ALL' && b.ground_id.toUpperCase() !== groundFilter.toUpperCase()) return false;
    return true;
  });

  const confirmedCount = bookings.filter((b) => b.status !== 'Cancelled').length;
  const totalRevenue = bookings
    .filter((b) => b.status !== 'Cancelled')
    .reduce((acc, item) => acc + item.total_amount, 0);

  const handleCancelClick = async (b: BookingRecord) => {
    try {
      await fetch(`/api/v1/crm/bookings/${b.booking_id}/cancel`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      }).catch(() => null);
    } finally {
      onCancelBooking(b.booking_id);
      setVoucherToast(
        `Booking #${b.booking_ref} cancelled. Issued 90-Day Golden Match Pass Voucher (VCH-${b.booking_ref}) for ₹${b.advance_paid || 100}!`
      );
    }
  };

  const handleDeleteClick = async (b: BookingRecord) => {
    try {
      await fetch(`/api/v1/crm/bookings/${b.booking_id}`, {
        method: 'DELETE',
      }).catch(() => null);
    } finally {
      if (onDeleteBooking) {
        onDeleteBooking(b.booking_id);
      }
      setVoucherToast(
        `Booking #${b.booking_ref} permanently deleted. Slot ${b.slot_label} on ${b.ground_id} restored to Available.`
      );
    }
  };

  const formatMatchPassText = (b: BookingRecord) =>
    `🏆 *BOXMYPITCH GOLDEN MATCH PASS*\nRef: #${b.booking_ref}\nCaptain: ${b.customer_name} (${b.customer_phone})\nArena: ${b.ground_id} (${b.pitch_type})\nDate: ${b.date} | Slot: ${b.slot_label}\nTotal: ₹${b.total_amount} | Due at Turf: ₹${b.due_balance}`;

  const handleCopyMatchPass = (b: BookingRecord) => {
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      navigator.clipboard.writeText(formatMatchPassText(b)).catch(() => null);
    }
    setCopiedTicket(true);
    setTimeout(() => setCopiedTicket(false), 2000);
  };

  return (
    <div data-testid="turfbox-booking-list-view" className="space-y-5">
      {/* Royal Emerald/Indigo Header Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-teal-600 via-emerald-600 to-indigo-700 p-5 border border-teal-500/30 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <span className="inline-block px-2.5 py-0.5 rounded-full bg-white/20 text-white font-mono text-[10px] font-extrabold uppercase tracking-widest mb-1.5">
            BOOKINGS
          </span>
          <h2 className="text-2xl font-extrabold text-white tracking-tight">
            Booking List
          </h2>
          <p className="text-xs font-medium text-teal-50 mt-0.5">
            Manage sessions, Match Passes, cancellations & settlements
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={onOpenNewBooking}
            data-testid="booking-list-new-btn"
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-white text-teal-800 hover:bg-teal-50 text-xs font-extrabold shadow-sm transition cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>New Booking</span>
          </button>

          <button
            type="button"
            onClick={() =>
              setStatusFilter((prev) => (prev === 'ALL' ? 'Confirmed' : 'ALL'))
            }
            data-testid="booking-list-filter-btn"
            className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-slate-900/30 hover:bg-slate-900/50 border border-white/20 text-white text-xs font-bold transition"
          >
            <Filter className="w-3.5 h-3.5 text-teal-200" />
            <span>{statusFilter === 'ALL' ? 'Filters' : `Filter: ${statusFilter}`}</span>
          </button>
        </div>
      </div>

      {/* Voucher / Action Toast */}
      {voucherToast && (
        <div
          data-testid="booking-voucher-toast"
          className="flex items-center justify-between gap-3 px-4 py-3 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 text-xs font-bold shadow-sm"
        >
          <div className="flex items-center gap-2">
            <Ticket className="w-4 h-4 text-amber-600 shrink-0" />
            <span>{voucherToast}</span>
          </div>
          <button
            type="button"
            onClick={() => setVoucherToast(null)}
            className="text-amber-700 hover:text-amber-950 font-extrabold uppercase text-[10px]"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Subheader Summary Bar & Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 rounded-xl bg-white border border-slate-200 shadow-sm text-xs">
        <div className="flex items-center gap-2 flex-wrap">
          <div className="font-bold text-slate-600" data-testid="booking-list-summary">
            Showing: <span className="font-mono text-slate-900">{confirmedCount}</span> confirmed
            {' | '}
            Revenue:{' '}
            <span className="font-mono font-extrabold text-emerald-600">
              ₹{totalRevenue.toLocaleString('en-IN')}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {/* Date Filter */}
          <div className="flex items-center gap-1 bg-slate-100 p-0.5 rounded-lg border border-slate-200">
            <button
              type="button"
              data-testid="filter-date-all"
              onClick={() => setDateFilter('ALL')}
              className={`px-2 py-1 rounded-md text-[10px] font-extrabold uppercase transition-all ${
                dateFilter === 'ALL'
                  ? 'bg-white text-teal-800 shadow-2xs font-black'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              All Dates
            </button>
            <button
              type="button"
              data-testid="filter-date-today"
              onClick={() => setDateFilter('TODAY')}
              className={`px-2 py-1 rounded-md text-[10px] font-extrabold uppercase transition-all ${
                dateFilter === 'TODAY'
                  ? 'bg-white text-teal-800 shadow-2xs font-black'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Today
            </button>
            {selectedDate && selectedDate !== getTodayDateString() && (
              <button
                type="button"
                data-testid="filter-date-selected"
                onClick={() => setDateFilter('SELECTED')}
                className={`px-2 py-1 rounded-md text-[10px] font-extrabold uppercase transition-all ${
                  dateFilter === 'SELECTED'
                    ? 'bg-white text-teal-800 shadow-2xs font-black'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {selectedDate}
              </button>
            )}
          </div>

          {/* Ground Filter */}
          <select
            data-testid="booking-list-ground-filter"
            value={groundFilter}
            onChange={(e) => setGroundFilter(e.target.value)}
            className="px-2 py-1 rounded-lg bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-700 outline-none"
          >
            <option value="ALL">All Grounds</option>
            <option value="MCGA">MCGA (7s)</option>
            <option value="MCGB">MCGB (5s)</option>
            <option value="MCGC">MCGC (Cricket)</option>
          </select>
        </div>
      </div>

      {/* Full-Width Bookings Table */}
      <div className="rounded-2xl bg-white border border-slate-200 overflow-x-auto shadow-sm">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-bold uppercase tracking-wider text-slate-500">
              <th className="py-3 px-3.5 w-10">#</th>
              <th className="py-3 px-3.5">Customer</th>
              <th className="py-3 px-3.5 whitespace-nowrap">Mobile</th>
              <th className="py-3 px-3.5 whitespace-nowrap">Date</th>
              <th className="py-3 px-3.5 whitespace-nowrap">Slot</th>
              <th className="py-3 px-3.5 whitespace-nowrap">Total</th>
              <th className="py-3 px-3.5 whitespace-nowrap">Status</th>
              <th className="py-3 px-3.5 text-right whitespace-nowrap">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-xs">
            {filteredBookings.map((b, idx) => {
              const isPaid = b.payment_status === 'Fully Paid' || b.due_balance === 0;
              return (
                <tr
                  key={b.booking_id}
                  data-testid={`booking-row-${b.booking_id}`}
                  className="hover:bg-slate-50/80 transition-colors align-middle"
                >
                  <td className="py-3 px-3.5 font-medium text-slate-400 tabular-nums">
                    {idx + 1}
                  </td>
                  <td className="py-3 px-3.5">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="font-bold text-slate-900">{b.customer_name}</span>
                      {b.source === 'WHATSAPP' ? (
                        <span
                          data-testid={`badge-source-${b.booking_id}`}
                          className="inline-flex items-center px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] font-bold uppercase tracking-wide"
                        >
                          WhatsApp
                        </span>
                      ) : (
                        <span
                          data-testid={`badge-source-${b.booking_id}`}
                          className="inline-flex items-center px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 border border-slate-200 text-[10px] font-bold uppercase tracking-wide"
                        >
                          Walk-in
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-slate-500 mt-0.5">
                      #{b.booking_ref} · {b.ground_id}
                    </div>
                  </td>
                  <td className="py-3 px-3.5 font-medium text-slate-700 whitespace-nowrap tabular-nums">
                    {b.customer_phone}
                  </td>
                  <td className="py-3 px-3.5 font-medium text-slate-700 whitespace-nowrap tabular-nums">
                    {b.date}
                  </td>
                  <td className="py-3 px-3.5 whitespace-nowrap">
                    <span className="inline-flex items-center px-2.5 py-1 rounded-lg bg-teal-50 border border-teal-200 text-[11px] font-semibold text-teal-800 tabular-nums">
                      {b.slot_label} ({b.duration_hours}h)
                    </span>
                  </td>
                  <td className="py-3 px-3.5 whitespace-nowrap">
                    <div className="font-bold text-slate-900 tabular-nums">
                      ₹{b.total_amount.toLocaleString('en-IN')}
                    </div>
                    <span
                      className={`inline-block mt-0.5 px-2 py-0.5 rounded text-[10px] font-semibold ${
                        isPaid
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          : 'bg-amber-50 text-amber-700 border border-amber-200'
                      }`}
                    >
                      {isPaid ? 'Paid' : `Due ₹${b.due_balance.toLocaleString('en-IN')}`}
                    </span>
                  </td>
                  <td className="py-3 px-3.5 whitespace-nowrap">
                    <span
                      className={`inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-semibold ${
                        b.status === 'Cancelled'
                          ? 'bg-rose-50 text-rose-700 border border-rose-200'
                          : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                      }`}
                    >
                      {b.status}
                    </span>
                  </td>
                  <td className="py-3 px-3.5 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1.5">
                      {/* 1. View Match Pass Button */}
                      <button
                        type="button"
                        title="View Match Pass"
                        data-testid={`view-booking-${b.booking_id}`}
                        onClick={() => setSelectedMatchPass(b)}
                        className="p-1.5 rounded-lg bg-slate-100 border border-slate-200 text-slate-700 hover:bg-teal-50 hover:text-teal-700 hover:border-teal-200 transition cursor-pointer"
                      >
                        <Eye className="w-3.5 h-3.5" />
                      </button>

                      {/* 2. Cancel Booking Button */}
                      {b.status !== 'Cancelled' && (
                        <button
                          type="button"
                          onClick={() => handleCancelClick(b)}
                          title="Cancel booking & issue voucher"
                          data-testid={`cancel-booking-${b.booking_id}`}
                          className="p-1.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-700 hover:bg-amber-100 transition cursor-pointer"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                        </button>
                      )}

                      {/* 3. Delete Booking Button */}
                      <button
                        type="button"
                        onClick={() => handleDeleteClick(b)}
                        title="Delete booking permanently"
                        data-testid={`delete-booking-${b.booking_id}`}
                        className="p-1.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-600 hover:bg-rose-100 transition cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>

                      {/* 4. Clean Pay Button */}
                      <button
                        type="button"
                        disabled={isPaid}
                        data-testid={`pay-booking-${b.booking_id}`}
                        onClick={() => onPayBooking(b)}
                        className="inline-flex items-center justify-center px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:opacity-40 text-white text-xs font-bold shadow-xs transition cursor-pointer"
                      >
                        Pay
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Match Pass Preview & WhatsApp Share Modal */}
      {selectedMatchPass && (
        <div
          data-testid="match-pass-modal"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4"
        >
          <div className="w-full max-w-md rounded-2xl bg-white border border-slate-200 shadow-xl overflow-hidden">
            <div className="bg-gradient-to-r from-teal-600 via-emerald-600 to-indigo-700 px-5 py-4 flex items-center justify-between text-white">
              <div>
                <span className="text-[10px] font-mono uppercase tracking-widest text-teal-100">
                  OFFICIAL GOLDEN TICKET
                </span>
                <h3 className="text-base font-extrabold">
                  Match Pass #{selectedMatchPass.booking_ref}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedMatchPass(null)}
                aria-label="Close Match Pass Modal"
                data-testid="close-match-pass-modal"
                className="p-1.5 rounded-lg bg-white/20 text-white hover:bg-white/30"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-5 space-y-4">
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2 text-xs">
                <div className="flex justify-between">
                  <span className="font-semibold text-slate-500">Captain:</span>
                  <span className="font-extrabold text-slate-900">
                    {selectedMatchPass.customer_name}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="font-semibold text-slate-500">Mobile:</span>
                  <span className="font-mono font-bold text-slate-800">
                    {selectedMatchPass.customer_phone}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="font-semibold text-slate-500">Ground / Pitch:</span>
                  <span className="font-bold text-teal-700">
                    {selectedMatchPass.ground_id} ({selectedMatchPass.pitch_type})
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="font-semibold text-slate-500">Date & Slot:</span>
                  <span className="font-mono font-bold text-slate-800">
                    {selectedMatchPass.date} • {selectedMatchPass.slot_label}
                  </span>
                </div>
                <div className="border-t border-slate-200 pt-2 flex justify-between">
                  <span className="font-bold text-slate-600">Due Balance at Turf:</span>
                  <span className="font-mono text-sm font-extrabold text-emerald-600">
                    ₹{selectedMatchPass.due_balance}
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  data-testid="copy-match-pass-btn"
                  onClick={() => handleCopyMatchPass(selectedMatchPass)}
                  className="flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-800 font-extrabold text-xs transition"
                >
                  {copiedTicket ? (
                    <>
                      <Check className="w-4 h-4 text-emerald-600" />
                      <span>Copied!</span>
                    </>
                  ) : (
                    <>
                      <Copy className="w-4 h-4" />
                      <span>Copy Ticket Text</span>
                    </>
                  )}
                </button>

                <a
                  href={`https://wa.me/91${selectedMatchPass.customer_phone.replace(/\D/g, '')}?text=${encodeURIComponent(
                    formatMatchPassText(selectedMatchPass)
                  )}`}
                  target="_blank"
                  rel="noreferrer"
                  data-testid="whatsapp-share-pass-btn"
                  className="flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-extrabold text-xs transition shadow-sm"
                >
                  <Share2 className="w-4 h-4" />
                  <span>WhatsApp Share</span>
                </a>
              </div>

              {/* Shareable High-Resolution Match Pass Graphic */}
              <a
                href={
                  selectedMatchPass.match_pass_url ||
                  `/api/v1/schedule/match-pass/${selectedMatchPass.booking_ref.replace('#', '')}`
                }
                target="_blank"
                rel="noreferrer"
                download={`match-pass-${selectedMatchPass.booking_ref.replace('#', '')}.png`}
                data-testid="download-pass-image-btn"
                className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-gradient-to-r from-teal-600 to-emerald-600 hover:from-teal-700 hover:to-emerald-700 text-white font-extrabold text-xs shadow-sm transition"
              >
                <Download className="w-4 h-4" />
                <span>Download / Share Pass Image (PNG)</span>
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
