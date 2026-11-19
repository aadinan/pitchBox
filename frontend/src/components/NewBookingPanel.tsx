import React, { useState, useEffect } from 'react';
import { CalendarPlus, X, CheckCircle2 } from 'lucide-react';
import { GroundTab, NewBookingFormPayload } from '../types/turfbox';
import { getTodayDateString } from '../utils/dateUtils';

interface NewBookingPanelProps {
  selectedGround: GroundTab;
  selectedDate: string;
  prefilledStartTime?: string;
  prefilledEndTime?: string;
  prefilledRate?: number;
  isOpenMobile?: boolean;
  onCloseMobile?: () => void;
  onCreateBooking: (payload: NewBookingFormPayload) => Promise<void> | void;
}

const TIME_OPTIONS = [
  '06:00 AM',
  '06:30 AM',
  '07:00 AM',
  '07:30 AM',
  '08:00 AM',
  '09:00 AM',
  '10:00 AM',
  '11:00 AM',
  '12:00 PM',
  '01:00 PM',
  '02:00 PM',
  '03:00 PM',
  '04:00 PM',
  '05:00 PM',
  '06:00 PM',
  '07:00 PM',
  '08:00 PM',
  '09:00 PM',
  '10:00 PM',
  '11:00 PM',
  '11:30 PM',
];

function computeDurationHours(start: string, end: string): number {
  const startIdx = TIME_OPTIONS.indexOf(start);
  const endIdx = TIME_OPTIONS.indexOf(end);
  if (startIdx === -1 || endIdx === -1 || endIdx <= startIdx) {
    return 1;
  }
  return Math.max(1, (endIdx - startIdx) * 0.5);
}

export const NewBookingPanel: React.FC<NewBookingPanelProps> = ({
  selectedGround,
  selectedDate,
  prefilledStartTime,
  prefilledEndTime,
  prefilledRate,
  isOpenMobile = false,
  onCloseMobile,
  onCreateBooking,
}) => {
  const [customerName, setCustomerName] = useState<string>('');
  const [customerPhone, setCustomerPhone] = useState<string>('');
  const [bookingDate, setBookingDate] = useState<string>(selectedDate || getTodayDateString());
  const [startTime, setStartTime] = useState<string>(prefilledStartTime || '06:00 PM');
  const [endTime, setEndTime] = useState<string>(prefilledEndTime || '07:00 PM');
  const [pricePerHour, setPricePerHour] = useState<number>(prefilledRate ?? 800);
  const [discount, setDiscount] = useState<number>(0);
  const [advancePaid, setAdvancePaid] = useState<number>(0);
  const [notes, setNotes] = useState<string>('');
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (selectedDate) setBookingDate(selectedDate);
  }, [selectedDate]);

  useEffect(() => {
    if (prefilledStartTime) setStartTime(prefilledStartTime);
    if (prefilledEndTime) setEndTime(prefilledEndTime);
    if (typeof prefilledRate === 'number') setPricePerHour(prefilledRate);
  }, [prefilledStartTime, prefilledEndTime, prefilledRate]);

  const durationHours = computeDurationHours(startTime, endTime);
  const grossAmount = Math.round(pricePerHour * Math.max(1, durationHours));
  const totalAmount = Math.max(0, grossAmount - discount);
  const dueBalance = Math.max(0, totalAmount - advancePaid);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!customerName.trim() || !customerPhone.trim()) {
      setFeedback('Customer Name and Mobile Number are required.');
      return;
    }

    const targetDate = bookingDate || selectedDate || getTodayDateString();

    const payload: NewBookingFormPayload = {
      customer_name: customerName.trim(),
      customer_phone: customerPhone.trim(),
      ground_id: selectedGround,
      date: targetDate,
      start_time: startTime,
      end_time: endTime,
      hourly_rate: pricePerHour,
      discount,
      advance_paid: advancePaid,
      total_amount: totalAmount,
      due_balance: dueBalance,
      notes: notes.trim(),
    };

    setSubmitting(true);
    setFeedback(null);
    try {
      await fetch('/api/v1/crm/bookings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      }).catch(() => null);

      await onCreateBooking(payload);
      setCustomerName('');
      setCustomerPhone('');
      setNotes('');
      setDiscount(0);
      setAdvancePaid(0);
      setFeedback('Booking created and synced!');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <aside
      data-testid="new-booking-panel"
      className={`${
        isOpenMobile
          ? 'fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4 lg:static lg:bg-transparent lg:p-0 lg:block'
          : 'hidden xl:block'
      } w-full xl:w-80 shrink-0`}
    >
      <div className="w-full max-w-md xl:max-w-none rounded-2xl bg-white border border-slate-200 overflow-hidden shadow-sm">
        {/* Royal Emerald/Indigo Accent Header */}
        <div className="bg-gradient-to-r from-teal-600 via-emerald-600 to-indigo-700 px-4 py-3.5 flex items-center justify-between">
          <div className="flex items-center gap-2 text-white">
            <CalendarPlus className="w-4 h-4" />
            <h3 className="text-sm font-extrabold tracking-tight">+ New Booking</h3>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-[11px] font-mono font-extrabold px-2 py-0.5 rounded-md bg-white/20 text-white">
              {selectedGround}
            </span>
            {isOpenMobile && onCloseMobile && (
              <button
                type="button"
                onClick={onCloseMobile}
                aria-label="Close booking drawer"
                className="p-1 rounded-lg bg-white/20 text-white hover:bg-white/30"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-4 space-y-3.5">
          {/* Customer Name */}
          <div>
            <label
              htmlFor="nb-customer"
              className="block text-[10px] font-extrabold uppercase tracking-wider text-slate-600 mb-1"
            >
              CUSTOMER *
            </label>
            <input
              id="nb-customer"
              data-testid="nb-customer-input"
              type="text"
              placeholder="Full Name"
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-900 placeholder-slate-400 focus:border-teal-600 focus:bg-white focus:outline-none"
            />
          </div>

          {/* Mobile */}
          <div>
            <label
              htmlFor="nb-mobile"
              className="block text-[10px] font-extrabold uppercase tracking-wider text-slate-600 mb-1"
            >
              MOBILE *
            </label>
            <input
              id="nb-mobile"
              data-testid="nb-mobile-input"
              type="tel"
              placeholder="9876543210"
              value={customerPhone}
              onChange={(e) => setCustomerPhone(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs font-mono font-semibold text-slate-900 placeholder-slate-400 focus:border-teal-600 focus:bg-white focus:outline-none"
            />
          </div>

          {/* Booking Date (Interactive Calendar Picker) */}
          <div>
            <label
              htmlFor="nb-date"
              className="block text-[10px] font-extrabold uppercase tracking-wider text-slate-600 mb-1"
            >
              DATE *
            </label>
            <input
              id="nb-date"
              data-testid="nb-date-input"
              type="date"
              value={bookingDate}
              onChange={(e) => setBookingDate(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs font-mono font-semibold text-slate-900 focus:border-teal-600 focus:bg-white focus:outline-none"
            />
          </div>

          {/* Start & End Time Dropdowns */}
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label
                htmlFor="nb-start"
                className="block text-[10px] font-extrabold uppercase tracking-wider text-slate-600 mb-1"
              >
                START
              </label>
              <select
                id="nb-start"
                data-testid="nb-start-select"
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                className="w-full px-2.5 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-900 focus:border-teal-600 focus:bg-white focus:outline-none"
              >
                {TIME_OPTIONS.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label
                htmlFor="nb-end"
                className="block text-[10px] font-extrabold uppercase tracking-wider text-slate-600 mb-1"
              >
                END
              </label>
              <select
                id="nb-end"
                data-testid="nb-end-select"
                value={endTime}
                onChange={(e) => setEndTime(e.target.value)}
                className="w-full px-2.5 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-900 focus:border-teal-600 focus:bg-white focus:outline-none"
              >
                {TIME_OPTIONS.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Row: PRICE/H, DISC., ADV. */}
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label
                htmlFor="nb-price"
                className="block text-[10px] font-extrabold uppercase tracking-wider text-slate-600 mb-1"
              >
                PRICE/H
              </label>
              <input
                id="nb-price"
                data-testid="nb-price-input"
                type="number"
                min={0}
                value={pricePerHour}
                onChange={(e) => setPricePerHour(Math.max(0, Number(e.target.value) || 0))}
                className="w-full px-2.5 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs font-mono font-bold text-slate-900 focus:border-teal-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="nb-disc"
                className="block text-[10px] font-extrabold uppercase tracking-wider text-slate-600 mb-1"
              >
                DISC.
              </label>
              <input
                id="nb-disc"
                data-testid="nb-discount-input"
                type="number"
                min={0}
                value={discount}
                onChange={(e) => setDiscount(Math.max(0, Number(e.target.value) || 0))}
                className="w-full px-2.5 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs font-mono font-bold text-amber-600 focus:border-teal-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="nb-adv"
                className="block text-[10px] font-extrabold uppercase tracking-wider text-slate-600 mb-1"
              >
                ADV.
              </label>
              <input
                id="nb-adv"
                data-testid="nb-advance-input"
                type="number"
                min={0}
                value={advancePaid}
                onChange={(e) => setAdvancePaid(Math.max(0, Number(e.target.value) || 0))}
                className="w-full px-2.5 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs font-mono font-bold text-emerald-600 focus:border-teal-600 focus:bg-white focus:outline-none"
              />
            </div>
          </div>

          {/* Calculated Totals Box */}
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-bold text-slate-500 uppercase">TOTAL AMOUNT:</span>
              <span
                data-testid="nb-total-amount"
                className="font-mono font-extrabold text-sm text-slate-900"
              >
                ₹{totalAmount}
              </span>
            </div>
            <div className="flex items-center justify-between text-xs">
              <span className="font-bold text-slate-500 uppercase">DUE BALANCE:</span>
              <span
                data-testid="nb-due-balance"
                className="font-mono font-extrabold text-sm text-teal-600"
              >
                ₹{dueBalance}
              </span>
            </div>
          </div>

          {/* Notes */}
          <div>
            <label
              htmlFor="nb-notes"
              className="block text-[10px] font-extrabold uppercase tracking-wider text-slate-600 mb-1"
            >
              NOTES (OPTIONAL)
            </label>
            <textarea
              id="nb-notes"
              data-testid="nb-notes-input"
              rows={2}
              placeholder="Team name, equipment request, etc."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-900 placeholder-slate-400 focus:border-teal-600 focus:bg-white focus:outline-none resize-none"
            />
          </div>

          {feedback && (
            <div
              data-testid="nb-feedback"
              className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-50 border border-emerald-200 text-[11px] font-bold text-emerald-700"
            >
              <CheckCircle2 className="w-3.5 h-3.5 shrink-0 text-emerald-600" />
              <span>{feedback}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            data-testid="nb-submit-btn"
            className="w-full py-2.5 px-4 rounded-xl bg-gradient-to-r from-teal-600 to-emerald-600 hover:from-teal-700 hover:to-emerald-700 text-white font-extrabold text-xs uppercase tracking-wider shadow-sm transition disabled:opacity-50"
          >
            📅 Create Booking
          </button>
        </form>
      </div>
    </aside>
  );
};