import React, { useState, useEffect, useRef } from 'react';
import { CalendarPlus, X, CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';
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
  onSelectGround?: (ground: GroundTab) => void;
  onCreateBooking: (payload: NewBookingFormPayload) => Promise<void> | void;
}

interface PitchOption {
  code: string;
  label: string;
  defaultRate: number;
}

const DEFAULT_PITCH_OPTIONS: PitchOption[] = [
  { code: 'MCGA', label: 'MCGA - 7s Football', defaultRate: 900 },
  { code: 'MCGB', label: 'MCGB - 5s Football', defaultRate: 700 },
  { code: 'FULL_7S', label: '7s/9s Full Ground', defaultRate: 1400 },
  { code: 'MCGC', label: 'MCGC - Box Cricket', defaultRate: 800 },
];

interface FeedbackState {
  type: 'success' | 'error';
  message: string;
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

export function parseTimeMinutes(timeStr: string): number {
  const match = timeStr.trim().match(/^(\d{1,2}):(\d{2})\s*(AM|PM)$/i);
  if (!match) return 0;
  let hours = parseInt(match[1], 10);
  const minutes = parseInt(match[2], 10);
  const period = match[3].toUpperCase();
  if (period === 'PM' && hours !== 12) hours += 12;
  if (period === 'AM' && hours === 12) hours = 0;
  return hours * 60 + minutes;
}

export function computeDurationHours(start: string, end: string): number {
  const startMins = parseTimeMinutes(start);
  const endMins = parseTimeMinutes(end);
  const diffMins = endMins - startMins;
  if (diffMins <= 0) {
    return 1;
  }
  return Math.max(0.5, Math.round((diffMins / 60) * 10) / 10);
}

function triggerHaptic(): void {
  if (typeof window !== 'undefined' && 'vibrate' in navigator) {
    try {
      navigator.vibrate(10);
    } catch (_) {
      // Ignore unsupported haptic vibration errors
    }
  }
}

export const NewBookingPanel: React.FC<NewBookingPanelProps> = ({
  selectedGround,
  selectedDate,
  prefilledStartTime,
  prefilledEndTime,
  prefilledRate,
  isOpenMobile = false,
  onCloseMobile,
  onSelectGround,
  onCreateBooking,
}) => {
  const [pitchOptions, setPitchOptions] = useState<PitchOption[]>(DEFAULT_PITCH_OPTIONS);
  const [groundCode, setGroundCode] = useState<string>(selectedGround || 'MCGA');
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
  const [feedback, setFeedback] = useState<FeedbackState | null>(null);
  const [sheetVisible, setSheetVisible] = useState<boolean>(false);

  const prevMobileOpenRef = useRef<boolean>(isOpenMobile);

  useEffect(() => {
    let active = true;
    fetch('/api/v1/admin/grounds')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!active || !Array.isArray(data) || data.length === 0) return;
        const mapped: PitchOption[] = data
          .filter((g: any) => g.is_active !== false && g.code)
          .map((g: any) => ({
            code: String(g.code).toUpperCase(),
            label: g.name ? `${g.code} - ${g.name}` : String(g.code),
            defaultRate: Number(g.day_rate || g.prime_rate || 800),
          }));
        if (mapped.length > 0) {
          setPitchOptions(mapped);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (selectedGround) {
      setGroundCode(selectedGround);
    }
  }, [selectedGround]);

  useEffect(() => {
    if (selectedDate) setBookingDate(selectedDate);
  }, [selectedDate]);

  useEffect(() => {
    if (prefilledStartTime) setStartTime(prefilledStartTime);
    if (prefilledEndTime) setEndTime(prefilledEndTime);
    if (typeof prefilledRate === 'number') setPricePerHour(prefilledRate);
  }, [prefilledStartTime, prefilledEndTime, prefilledRate]);

  useEffect(() => {
    if (prevMobileOpenRef.current !== isOpenMobile) {
      triggerHaptic();
      prevMobileOpenRef.current = isOpenMobile;
    }

    if (isOpenMobile) {
      const rafId = window.requestAnimationFrame(() => {
        setSheetVisible(true);
      });
      return () => window.cancelAnimationFrame(rafId);
    }

    setSheetVisible(false);
  }, [isOpenMobile]);

  useEffect(() => {
    if (!isOpenMobile || !onCloseMobile) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onCloseMobile();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpenMobile, onCloseMobile]);

  const handleGroundChange = (nextCode: string) => {
    setGroundCode(nextCode);
    const matched = pitchOptions.find((p) => p.code === nextCode);
    if (matched && matched.defaultRate > 0) {
      setPricePerHour(matched.defaultRate);
    }
    if (
      onSelectGround &&
      (nextCode === 'MCGA' || nextCode === 'MCGB' || nextCode === 'MCGC')
    ) {
      onSelectGround(nextCode as GroundTab);
    }
  };

  const durationHours = computeDurationHours(startTime, endTime);
  const grossAmount = Math.round(pricePerHour * Math.max(1, durationHours));
  const totalAmount = Math.max(0, grossAmount - discount);
  const dueBalance = Math.max(0, totalAmount - advancePaid);

  const handleBackdropClick = (e: React.MouseEvent<HTMLElement>) => {
    if (isOpenMobile && e.target === e.currentTarget) {
      onCloseMobile?.();
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!customerName.trim() || !customerPhone.trim()) {
      setFeedback({
        type: 'error',
        message: 'Customer Name and Mobile Number are required.',
      });
      return;
    }

    const targetDate = bookingDate || selectedDate || getTodayDateString();

    const payload: NewBookingFormPayload = {
      customer_name: customerName.trim(),
      customer_phone: customerPhone.trim(),
      ground_id: groundCode || selectedGround,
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
      await onCreateBooking(payload);
      triggerHaptic();
      setCustomerName('');
      setCustomerPhone('');
      setNotes('');
      setDiscount(0);
      setAdvancePaid(0);
      setFeedback({
        type: 'success',
        message: 'Booking created and synced!',
      });
    } catch (err: any) {
      setFeedback({
        type: 'error',
        message: err?.message || 'Failed to create booking.',
      });
    } finally {
      setSubmitting(false);
    }
  };

  const labelBaseClass =
    'block text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-1 select-none';

  const inputBaseClass =
    'w-full h-9 px-2.5 rounded-lg bg-slate-50/90 border border-slate-200 text-xs font-semibold text-slate-900 placeholder-slate-400 hover:border-slate-300 focus:border-teal-600 focus:ring-2 focus:ring-teal-500/15 focus:bg-white focus:outline-none transition duration-150';

  return (
    <aside
      data-testid="new-booking-panel"
      role={isOpenMobile ? 'dialog' : undefined}
      aria-modal={isOpenMobile ? true : undefined}
      aria-label="New Booking"
      onClick={handleBackdropClick}
      className={`${
        isOpenMobile
          ? `fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-sm transition-opacity duration-200 ease-out motion-reduce:transition-none flex items-end sm:items-center justify-center p-0 sm:p-4 ${
              sheetVisible ? 'opacity-100' : 'opacity-0'
            } xl:opacity-100 xl:static xl:z-auto xl:bg-transparent xl:backdrop-blur-none xl:p-0 xl:block`
          : 'hidden xl:block'
      } w-full xl:w-80 shrink-0 xl:sticky xl:top-16 xl:self-start`}
    >
      <div
        className={`${
          isOpenMobile
            ? `w-full max-w-md xl:max-w-none rounded-t-3xl sm:rounded-2xl bg-white border border-slate-200/90 shadow-2xl xl:shadow-sm overflow-hidden max-h-[90vh] sm:max-h-[88vh] xl:h-[calc(100vh-64px)] xl:max-h-[calc(100vh-64px)] flex flex-col transform-gpu transition-transform duration-250 ease-out ${
                sheetVisible ? 'translate-y-0 sm:scale-100' : 'translate-y-8 sm:translate-y-3 sm:scale-[0.98]'
              } xl:translate-y-0 xl:scale-100`
            : 'w-full rounded-2xl bg-white border border-slate-200/80 shadow-sm overflow-hidden xl:h-[calc(100vh-64px)] xl:max-h-[calc(100vh-64px)] flex flex-col'
        }`}
      >
        {/* Mobile Bottom-Sheet Drag Handle Pill */}
        {isOpenMobile && (
          <div className="bg-white sm:hidden shrink-0 pt-1">
            <div
              aria-hidden="true"
              className="w-12 h-1.5 rounded-full bg-slate-300 mx-auto my-2"
            />
          </div>
        )}

        {/* Header with Interactive Pitch / Ground Selector */}
        <div className="bg-gradient-to-r from-teal-600 via-emerald-600 to-indigo-700 px-3.5 py-2.5 flex items-center justify-between gap-2 shrink-0">
          <div className="flex items-center gap-2 text-white shrink-0">
            <div className="w-6 h-6 rounded-lg bg-white/15 ring-1 ring-white/20 flex items-center justify-center shrink-0">
              <CalendarPlus className="w-3.5 h-3.5 text-white" />
            </div>
            <h3 className="text-xs font-extrabold tracking-tight whitespace-nowrap">
              New Booking
            </h3>
          </div>
          <div className="flex items-center gap-1.5 min-w-0">
            <select
              aria-label="Select Pitch / Ground"
              data-testid="nb-ground-select"
              value={groundCode}
              onChange={(e) => handleGroundChange(e.target.value)}
              className="max-w-[150px] truncate text-[11px] font-bold px-2 py-1 rounded-lg bg-white/15 hover:bg-white/25 ring-1 ring-inset ring-white/25 text-white focus:outline-none focus:ring-2 focus:ring-white cursor-pointer"
            >
              {pitchOptions.map((opt) => (
                <option key={opt.code} value={opt.code} className="text-slate-900 bg-white">
                  {opt.label}
                </option>
              ))}
            </select>
            {isOpenMobile && onCloseMobile && (
              <button
                type="button"
                onClick={onCloseMobile}
                aria-label="Close booking drawer"
                className="min-h-[34px] min-w-[34px] flex items-center justify-center rounded-lg bg-white/15 text-white hover:bg-white/25 cursor-pointer xl:hidden"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>

        <form
          onSubmit={handleSubmit}
          className="p-3.5 pb-[max(0.875rem,env(safe-area-inset-bottom))] space-y-2.5 overflow-y-auto overscroll-contain flex-1"
        >
          {/* Customer Name & Mobile (Compact 2-Column) */}
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label htmlFor="nb-customer" className={labelBaseClass}>
                CUSTOMER *
              </label>
              <input
                id="nb-customer"
                data-testid="nb-customer-input"
                type="text"
                autoComplete="name"
                placeholder="Full Name"
                value={customerName}
                onChange={(e) => setCustomerName(e.target.value)}
                className={inputBaseClass}
              />
            </div>
            <div>
              <label htmlFor="nb-mobile" className={labelBaseClass}>
                MOBILE *
              </label>
              <input
                id="nb-mobile"
                data-testid="nb-mobile-input"
                type="tel"
                inputMode="tel"
                autoComplete="tel"
                placeholder="9876543210"
                value={customerPhone}
                onChange={(e) => setCustomerPhone(e.target.value)}
                className={`${inputBaseClass} font-mono tabular-nums font-bold`}
              />
            </div>
          </div>

          {/* Date & Pitch (Compact 2-Column) */}
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label htmlFor="nb-date" className={labelBaseClass}>
                DATE *
              </label>
              <input
                id="nb-date"
                data-testid="nb-date-input"
                type="date"
                value={bookingDate}
                onChange={(e) => setBookingDate(e.target.value)}
                className={`${inputBaseClass} font-mono tabular-nums font-bold px-2`}
              />
            </div>
            <div>
              <label htmlFor="nb-pitch-inline" className={labelBaseClass}>
                PITCH *
              </label>
              <select
                id="nb-pitch-inline"
                value={groundCode}
                onChange={(e) => handleGroundChange(e.target.value)}
                className={`${inputBaseClass} px-2 cursor-pointer`}
              >
                {pitchOptions.map((opt) => (
                  <option key={opt.code} value={opt.code}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Start & End Time Dropdowns */}
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label htmlFor="nb-start" className={labelBaseClass}>
                START
              </label>
              <select
                id="nb-start"
                data-testid="nb-start-select"
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                className={`${inputBaseClass} px-2 font-mono tabular-nums font-bold cursor-pointer`}
              >
                {TIME_OPTIONS.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="nb-end" className={labelBaseClass}>
                END
              </label>
              <select
                id="nb-end"
                data-testid="nb-end-select"
                value={endTime}
                onChange={(e) => setEndTime(e.target.value)}
                className={`${inputBaseClass} px-2 font-mono tabular-nums font-bold cursor-pointer`}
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
              <label htmlFor="nb-price" className={labelBaseClass}>
                PRICE/H
              </label>
              <input
                id="nb-price"
                data-testid="nb-price-input"
                type="number"
                inputMode="numeric"
                min={0}
                value={pricePerHour}
                onChange={(e) => setPricePerHour(Math.max(0, Number(e.target.value) || 0))}
                className={`${inputBaseClass} px-2 font-mono tabular-nums font-bold`}
              />
            </div>

            <div>
              <label htmlFor="nb-disc" className={labelBaseClass}>
                DISC.
              </label>
              <input
                id="nb-disc"
                data-testid="nb-discount-input"
                type="number"
                inputMode="numeric"
                min={0}
                value={discount}
                onChange={(e) => setDiscount(Math.max(0, Number(e.target.value) || 0))}
                className={`${inputBaseClass} px-2 font-mono tabular-nums font-bold text-amber-600`}
              />
            </div>

            <div>
              <label htmlFor="nb-adv" className={labelBaseClass}>
                ADV.
              </label>
              <input
                id="nb-adv"
                data-testid="nb-advance-input"
                type="number"
                inputMode="numeric"
                min={0}
                value={advancePaid}
                onChange={(e) => setAdvancePaid(Math.max(0, Number(e.target.value) || 0))}
                className={`${inputBaseClass} px-2 font-mono tabular-nums font-bold text-emerald-700`}
              />
            </div>
          </div>

          {/* Calculated Totals Summary Card */}
          <div className="bg-slate-50 border border-slate-200/80 rounded-xl px-3 py-2.5 space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-bold text-[10px] text-slate-500 uppercase tracking-wider flex items-center gap-1.5">
                TOTAL AMOUNT
                <span className="text-[10px] font-mono tabular-nums font-bold px-1.5 py-0.5 rounded bg-white border border-slate-200 text-slate-600">
                  {durationHours}h
                </span>
              </span>
              <span
                data-testid="nb-total-amount"
                className="font-mono tabular-nums font-bold text-xs text-slate-900"
              >
                ₹{totalAmount}
              </span>
            </div>

            <div className="border-t border-slate-200/80 pt-1.5 flex items-baseline justify-between">
              <span className="font-bold text-[10px] text-slate-600 uppercase tracking-wider">
                DUE BALANCE
              </span>
              <span
                data-testid="nb-due-balance"
                className="font-mono tabular-nums font-extrabold text-base leading-none tracking-tight text-teal-700"
              >
                ₹{dueBalance}
              </span>
            </div>
          </div>

          {/* Compact Single-Line Notes */}
          <div>
            <label htmlFor="nb-notes" className={labelBaseClass}>
              NOTES (OPTIONAL)
            </label>
            <input
              id="nb-notes"
              data-testid="nb-notes-input"
              type="text"
              placeholder="Team name, equipment request..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className={`${inputBaseClass} font-medium`}
            />
          </div>

          {feedback && (
            <div
              data-testid="nb-feedback"
              role="status"
              aria-live="polite"
              className={`flex items-center gap-2 px-3 py-2 rounded-lg border text-[11px] font-bold ${
                feedback.type === 'success'
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
                  : 'bg-rose-50 border-rose-200 text-rose-700'
              }`}
            >
              {feedback.type === 'success' ? (
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0 text-emerald-600" />
              ) : (
                <AlertCircle className="w-3.5 h-3.5 shrink-0 text-rose-600" />
              )}
              <span className="leading-snug">{feedback.message}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            data-testid="nb-submit-btn"
            className="w-full h-10 px-4 rounded-xl bg-gradient-to-r from-teal-600 to-emerald-600 hover:from-teal-700 hover:to-emerald-700 active:scale-[0.98] transition shadow-sm hover:shadow-md text-white font-extrabold text-xs uppercase tracking-wider disabled:opacity-50 disabled:pointer-events-none cursor-pointer flex items-center justify-center gap-2"
          >
            {submitting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Creating Booking...</span>
              </>
            ) : (
              <span>Create Booking</span>
            )}
          </button>
        </form>
      </div>
    </aside>
  );
};