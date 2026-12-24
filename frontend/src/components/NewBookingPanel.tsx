import React, { useState, useEffect, useRef } from 'react';
import {
  CalendarPlus,
  X,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Clock,
  WifiOff,
  RefreshCw,
} from 'lucide-react';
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

interface ReceiptState {
  customerName: string;
  customerPhone: string;
  groundCode: string;
  date: string;
  startTime: string;
  endTime: string;
  durationHours: number;
  totalAmount: number;
  advancePaid: number;
  dueBalance: number;
}

const DRAFT_STORAGE_KEY = 'boxmypitch_new_booking_draft_v1';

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
  const [touched, setTouched] = useState<{
    name?: boolean;
    phone?: boolean;
    time?: boolean;
    advance?: boolean;
  }>({});

  const [submitting, setSubmitting] = useState<boolean>(false);
  const [slowStage, setSlowStage] = useState<0 | 1 | 2>(0);
  const [isOnline, setIsOnline] = useState<boolean>(
    typeof navigator !== 'undefined' ? navigator.onLine : true
  );
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [receipt, setReceipt] = useState<ReceiptState | null>(null);
  const [sheetVisible, setSheetVisible] = useState<boolean>(false);

  const prevMobileOpenRef = useRef<boolean>(isOpenMobile);
  const slowTimerRef = useRef<number | null>(null);
  const timeoutTimerRef = useRef<number | null>(null);

  const clearTimers = () => {
    if (slowTimerRef.current !== null) {
      window.clearTimeout(slowTimerRef.current);
      slowTimerRef.current = null;
    }
    if (timeoutTimerRef.current !== null) {
      window.clearTimeout(timeoutTimerRef.current);
      timeoutTimerRef.current = null;
    }
  };

  // Restore saved local draft on mount (protects against 401 session expiry)
  useEffect(() => {
    try {
      const saved = localStorage.getItem(DRAFT_STORAGE_KEY);
      if (!saved) return;
      const draft = JSON.parse(saved) as Partial<{
        customerName: string;
        customerPhone: string;
        notes: string;
      }>;
      if (draft.customerName) setCustomerName(draft.customerName);
      if (draft.customerPhone) setCustomerPhone(draft.customerPhone);
      if (draft.notes) setNotes(draft.notes);
    } catch {
      // Ignore storage access errors
    }
  }, []);

  useEffect(() => {
    try {
      if (customerName || customerPhone || notes) {
        localStorage.setItem(
          DRAFT_STORAGE_KEY,
          JSON.stringify({ customerName, customerPhone, notes })
        );
      } else {
        localStorage.removeItem(DRAFT_STORAGE_KEY);
      }
    } catch {
      // Ignore storage access errors
    }
  }, [customerName, customerPhone, notes]);

  useEffect(() => {
    const onOnline = () => setIsOnline(true);
    const onOffline = () => setIsOnline(false);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      clearTimers();
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, []);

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
  const startMins = parseTimeMinutes(startTime);
  const endMins = parseTimeMinutes(endTime);
  const grossAmount = Math.round(pricePerHour * Math.max(1, durationHours));
  const totalAmount = Math.max(0, grossAmount - discount);
  const dueBalance = Math.max(0, totalAmount - advancePaid);

  // State 9: Per-field inline validation
  const nameValid = customerName.trim().length >= 2;
  const nameError =
    touched.name && !nameValid
      ? 'Enter player or team name (min 2 chars).'
      : null;

  const phoneDigits = customerPhone.replace(/\D/g, '');
  const phoneValid = phoneDigits.length === 10;
  const phoneError =
    touched.phone && !phoneValid
      ? 'Enter a 10-digit Indian mobile number.'
      : null;

  const timeInvalid = endMins <= startMins;
  const timeError =
    touched.time && timeInvalid
      ? 'End time must be after start time.'
      : null;

  const advanceTooHigh = advancePaid > totalAmount;
  const advanceError =
    touched.advance && advanceTooHigh
      ? `Advance (₹${advancePaid}) exceeds total (₹${totalAmount}).`
      : null;

  const handleBackdropClick = (e: React.MouseEvent<HTMLElement>) => {
    if (isOpenMobile && e.target === e.currentTarget) {
      onCloseMobile?.();
    }
  };

  const performCreate = async () => {
    const targetDate = bookingDate || selectedDate || getTodayDateString();
    const payload: NewBookingFormPayload = {
      customer_name: customerName.trim(),
      customer_phone: phoneDigits || customerPhone.trim(),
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

    clearTimers();
    setSubmitting(true);
    setErrorMessage(null);
    setReceipt(null);
    setSlowStage(0);

    slowTimerRef.current = window.setTimeout(() => setSlowStage(1), 3000);
    timeoutTimerRef.current = window.setTimeout(() => setSlowStage(2), 10000);

    try {
      await onCreateBooking(payload);
      triggerHaptic();
      setReceipt({
        customerName: payload.customer_name,
        customerPhone: payload.customer_phone,
        groundCode: payload.ground_id,
        date: payload.date,
        startTime: payload.start_time,
        endTime: payload.end_time,
        durationHours,
        totalAmount,
        advancePaid,
        dueBalance,
      });
      setCustomerName('');
      setCustomerPhone('');
      setNotes('');
      setDiscount(0);
      setAdvancePaid(0);
      setTouched({});
      try {
        localStorage.removeItem(DRAFT_STORAGE_KEY);
      } catch {
        // Ignore storage errors
      }
    } catch (err: any) {
      setErrorMessage(
        err?.message || 'Could not save booking to server right now. Please retry.'
      );
    } finally {
      clearTimers();
      setSubmitting(false);
      setSlowStage(0);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setTouched({ name: true, phone: true, time: true, advance: true });
    if (!nameValid || !phoneValid || timeInvalid || advanceTooHigh) {
      return;
    }
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      setIsOnline(false);
      setErrorMessage(
        'You are offline. Your booking draft is saved locally — reconnect to lock this slot.'
      );
      return;
    }
    await performCreate();
  };

  const labelBaseClass =
    'block text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-1 select-none';

  const inputBaseClass =
    'w-full h-9 px-2.5 rounded-lg bg-brand-chalk border border-surface-border text-xs font-semibold text-brand-obsidian placeholder-slate-400 hover:border-slate-300 focus:border-brand-forest focus:ring-2 focus:ring-brand-forest/15 focus:bg-white focus:outline-none transition duration-150';

  return (
    <aside
      data-testid="new-booking-panel"
      role={isOpenMobile ? 'dialog' : undefined}
      aria-modal={isOpenMobile ? true : undefined}
      aria-label="New Booking"
      onClick={handleBackdropClick}
      className={`${
        isOpenMobile
          ? `fixed inset-0 z-50 bg-brand-obsidian/40 backdrop-blur-sm transition-opacity duration-200 ease-out motion-reduce:transition-none flex items-end sm:items-center justify-center p-0 sm:p-4 ${
              sheetVisible ? 'opacity-100' : 'opacity-0'
            } xl:opacity-100 xl:static xl:z-auto xl:bg-transparent xl:backdrop-blur-none xl:p-0 xl:block`
          : 'hidden xl:block'
      } w-full xl:w-80 shrink-0 xl:sticky xl:top-16 xl:self-start`}
    >
      <div
        className={`${
          isOpenMobile
            ? `w-full max-w-md xl:max-w-none rounded-t-3xl sm:rounded-2xl bg-white border border-surface-border shadow-2xl xl:shadow-sm overflow-hidden max-h-[90vh] sm:max-h-[88vh] xl:h-[calc(100vh-64px)] xl:max-h-[calc(100vh-64px)] flex flex-col transform-gpu transition-transform duration-250 ease-out ${
                sheetVisible ? 'translate-y-0 sm:scale-100' : 'translate-y-8 sm:translate-y-3 sm:scale-[0.98]'
              } xl:translate-y-0 xl:scale-100`
            : 'w-full rounded-2xl bg-white border border-surface-border shadow-sm overflow-hidden xl:h-[calc(100vh-64px)] xl:max-h-[calc(100vh-64px)] flex flex-col'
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
        <div className="bg-gradient-to-r from-[#004D40] to-[#15803D] px-3.5 py-2.5 flex items-center justify-between gap-2 shrink-0">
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
                <option key={opt.code} value={opt.code} className="text-brand-obsidian bg-white">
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
          noValidate
          className="p-3.5 pb-[max(0.875rem,env(safe-area-inset-bottom))] space-y-2.5 overflow-y-auto overscroll-contain flex-1"
        >
          {/* State 4: Offline Pill */}
          {!isOnline && (
            <div
              role="status"
              className="flex items-center gap-2 px-3 py-2 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-[11px] font-semibold"
            >
              <WifiOff className="w-3.5 h-3.5 text-amber-700 shrink-0" />
              <span>Offline — draft saved locally. Reconnect to book.</span>
            </div>
          )}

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
                onChange={(e) => {
                  setCustomerName(e.target.value);
                  setTouched((t) => ({ ...t, name: true }));
                }}
                className={`${inputBaseClass} ${
                  nameError ? 'border-action-danger focus:border-action-danger focus:ring-red-100' : ''
                }`}
              />
              {nameError && (
                <p className="mt-1 text-[10px] font-medium text-action-danger leading-tight">
                  {nameError}
                </p>
              )}
              {touched.name && nameValid && (
                <p className="mt-1 text-[10px] font-medium text-brand-forest flex items-center gap-1 leading-tight">
                  <CheckCircle2 className="w-3 h-3 shrink-0" />
                  Valid
                </p>
              )}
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
                onChange={(e) => {
                  setCustomerPhone(e.target.value);
                  setTouched((t) => ({ ...t, phone: true }));
                }}
                className={`${inputBaseClass} font-mono tabular-nums font-bold ${
                  phoneError ? 'border-action-danger focus:border-action-danger focus:ring-red-100' : ''
                }`}
              />
              {phoneError && (
                <p className="mt-1 text-[10px] font-medium text-action-danger leading-tight">
                  {phoneError}
                </p>
              )}
              {touched.phone && phoneValid && (
                <p className="mt-1 text-[10px] font-medium text-brand-forest flex items-center gap-1 leading-tight">
                  <CheckCircle2 className="w-3 h-3 shrink-0" />
                  Valid
                </p>
              )}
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
          <div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="nb-start" className={labelBaseClass}>
                  START
                </label>
                <select
                  id="nb-start"
                  data-testid="nb-start-select"
                  value={startTime}
                  onChange={(e) => {
                    setStartTime(e.target.value);
                    setTouched((t) => ({ ...t, time: true }));
                  }}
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
                  onChange={(e) => {
                    setEndTime(e.target.value);
                    setTouched((t) => ({ ...t, time: true }));
                  }}
                  className={`${inputBaseClass} px-2 font-mono tabular-nums font-bold cursor-pointer ${
                    timeError ? 'border-action-danger' : ''
                  }`}
                >
                  {TIME_OPTIONS.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            {timeError && (
              <p className="mt-1 text-[10px] font-medium text-action-danger">
                {timeError}
              </p>
            )}
          </div>

          {/* Row: PRICE/H, DISC., ADV. */}
          <div>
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
                  className={`${inputBaseClass} px-2 font-mono tabular-nums font-bold text-amber-700`}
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
                  onChange={(e) => {
                    setAdvancePaid(Math.max(0, Number(e.target.value) || 0));
                    setTouched((t) => ({ ...t, advance: true }));
                  }}
                  className={`${inputBaseClass} px-2 font-mono tabular-nums font-bold text-brand-forest ${
                    advanceError ? 'border-action-danger' : ''
                  }`}
                />
              </div>
            </div>
            {advanceError && (
              <p className="mt-1 text-[10px] font-medium text-action-danger">
                {advanceError}
              </p>
            )}
          </div>

          {/* Calculated Totals Summary Card */}
          <div className="bg-brand-chalk border border-surface-border rounded-xl px-3 py-2.5 space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-bold text-[10px] text-slate-500 uppercase tracking-wider flex items-center gap-1.5">
                TOTAL AMOUNT
                <span className="text-[10px] font-mono tabular-nums font-bold px-1.5 py-0.5 rounded bg-white border border-surface-border text-slate-600">
                  {durationHours}h
                </span>
              </span>
              <span
                data-testid="nb-total-amount"
                className="font-mono tabular-nums font-bold text-xs text-brand-obsidian"
              >
                ₹{totalAmount}
              </span>
            </div>

            <div className="border-t border-surface-border pt-1.5 flex items-baseline justify-between">
              <span className="font-bold text-[10px] text-slate-600 uppercase tracking-wider">
                DUE BALANCE
              </span>
              <span
                data-testid="nb-due-balance"
                className="font-mono tabular-nums font-extrabold text-base leading-none tracking-tight text-brand-brunswick"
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

          {/* State 5: Slow Network Stepped Progress */}
          {submitting && slowStage > 0 && (
            <div
              role="status"
              className="flex flex-col gap-1.5 px-3 py-2 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-[11px]"
            >
              <div className="flex items-center gap-2 font-bold">
                <Clock className="w-3.5 h-3.5 text-amber-700 shrink-0" />
                <span>
                  {slowStage === 2
                    ? 'Still confirming slot lock (slow connection)'
                    : 'Saving → Syncing → Confirming'}
                </span>
              </div>
              <p className="text-[10px] text-amber-800 pl-5">
                Do not close — no duplicate booking will be created.
              </p>
              {slowStage === 2 && (
                <button
                  type="button"
                  onClick={() => setSlowStage(1)}
                  className="self-start pl-5 font-bold underline text-brand-brunswick cursor-pointer"
                >
                  Keep Waiting
                </button>
              )}
            </div>
          )}

          {/* State 3: Structured Error Alert */}
          {errorMessage && (
            <div
              data-testid="nb-feedback"
              role="alert"
              className="px-3 py-2.5 rounded-lg bg-action-dangerSoftBg border border-red-200 text-red-900 text-[11px] space-y-1"
            >
              <div className="flex items-start gap-2">
                <AlertCircle className="w-3.5 h-3.5 shrink-0 text-action-danger mt-0.5" />
                <span className="leading-snug font-semibold">{errorMessage}</span>
              </div>
              <p className="pl-5 text-[10px] text-brand-brunswick font-medium">
                No duplicate booking was created. Your draft stays filled above.
              </p>
              <button
                type="button"
                disabled={submitting}
                onClick={performCreate}
                className="ml-5 inline-flex items-center gap-1 font-bold text-brand-forest hover:text-brand-brunswick underline cursor-pointer"
              >
                <RefreshCw className="w-3 h-3" />
                Retry Booking
              </button>
            </div>
          )}

          {/* State 10: Frost Blue / Forest Green Receipt-Style Success Card */}
          {receipt && (
            <div
              data-testid="nb-feedback"
              role="status"
              aria-live="polite"
              className="p-3 rounded-xl bg-brand-frost border border-brand-forest/30 text-brand-brunswick text-[11px] space-y-1.5"
            >
              <div className="flex items-center gap-2 font-bold text-xs">
                <CheckCircle2 className="w-4 h-4 shrink-0 text-brand-forest" />
                <span>Booking created and synced!</span>
              </div>
              <div className="pl-6 space-y-0.5 tabular-nums text-[10.5px]">
                <p>
                  <strong className="text-brand-obsidian">{receipt.customerName}</strong>{' '}
                  ({receipt.groundCode})
                </p>
                <p>
                  {receipt.date} · {receipt.startTime} – {receipt.endTime} IST ({receipt.durationHours}h)
                </p>
                <p>
                  Paid: <strong className="text-brand-forest">₹{receipt.advancePaid}</strong> · Due at Turf:{' '}
                  <strong className="text-brand-obsidian">₹{receipt.dueBalance}</strong> (Total ₹{receipt.totalAmount})
                </p>
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            data-testid="nb-submit-btn"
            className="w-full min-h-[44px] h-11 px-4 rounded-xl bg-brand-forest hover:bg-brand-brunswick active:scale-[0.98] transition shadow-sm hover:shadow-md text-white font-extrabold text-xs uppercase tracking-wider disabled:opacity-50 disabled:pointer-events-none cursor-pointer flex items-center justify-center gap-2"
          >
            {submitting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>{slowStage >= 1 ? 'Syncing Slot...' : 'Creating Booking...'}</span>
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
