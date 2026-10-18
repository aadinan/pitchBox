import React, { useState, useEffect } from 'react';
import { Volume2, Banknote, Split, ShieldCheck, X, AlertCircle } from 'lucide-react';
import { TurfSlot, PaymentMode } from '../types/slot';

interface SoundboxModalProps {
  slot: TurfSlot | null;
  isOpen: boolean;
  isOnline: boolean;
  onClose: () => void;
  onConfirmSettlement: (payload: {
    slotId: string;
    bookingId: string;
    paymentMode: PaymentMode;
    settledAmount: number;
    cashComponent: number;
    upiComponent: number;
    swipePercentage: number;
  }) => Promise<void>;
}

const SWIPE_THRESHOLD = 85;

export const SoundboxModal: React.FC<SoundboxModalProps> = ({
  slot,
  isOpen,
  isOnline,
  onClose,
  onConfirmSettlement,
}) => {
  const balanceDue = slot?.booking?.balance_due ?? 0;

  const [paymentMode, setPaymentMode] = useState<PaymentMode>('UPI_SOUNDBOX');
  const [cashAmount, setCashAmount] = useState<number>(0);
  const [upiAmount, setUpiAmount] = useState<number>(balanceDue);
  const [swipeProgress, setSwipeProgress] = useState<number>(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);

  useEffect(() => {
    if (slot && slot.booking) {
      const due = slot.booking.balance_due;
      setPaymentMode('UPI_SOUNDBOX');
      setCashAmount(0);
      setUpiAmount(due);
      setSwipeProgress(0);
      setErrorMessage(null);
    }
  }, [slot, isOpen]);

  if (!isOpen || !slot || !slot.booking) {
    return null;
  }

  const handleModeSelect = (mode: PaymentMode) => {
    setPaymentMode(mode);
    setErrorMessage(null);
    setSwipeProgress(0);

    if (mode === 'UPI_SOUNDBOX') {
      setCashAmount(0);
      setUpiAmount(balanceDue);
    } else if (mode === 'CASH') {
      setCashAmount(balanceDue);
      setUpiAmount(0);
    } else {
      const half = Math.floor(balanceDue / 2);
      setCashAmount(half);
      setUpiAmount(balanceDue - half);
    }
  };

  const handleCashChange = (valueStr: string) => {
    const parsed = Number(valueStr);
    const validCash = Number.isNaN(parsed) ? 0 : Math.max(0, parsed);
    setCashAmount(validCash);
    setErrorMessage(null);
  };

  const handleUpiChange = (valueStr: string) => {
    const parsed = Number(valueStr);
    const validUpi = Number.isNaN(parsed) ? 0 : Math.max(0, parsed);
    setUpiAmount(validUpi);
    setErrorMessage(null);
  };

  const totalEntered =
    paymentMode === 'SPLIT' ? cashAmount + upiAmount : balanceDue;
  const isSplitValid =
    paymentMode !== 'SPLIT' || Math.abs(cashAmount + upiAmount - balanceDue) < 0.01;

  const evaluateSwipeRelease = async (currentValue: number) => {
    if (!isSplitValid) {
      setErrorMessage(
        `Split mismatch: Cash (₹${cashAmount}) + UPI (₹${upiAmount}) must equal ₹${balanceDue}`
      );
      setSwipeProgress(0);
      return;
    }

    if (currentValue < SWIPE_THRESHOLD) {
      setSwipeProgress(0);
      setErrorMessage('Slide at least 85% across to confirm payment receipt.');
      return;
    }

    setSwipeProgress(100);
    setErrorMessage(null);
    setIsSubmitting(true);
    try {
      await onConfirmSettlement({
        slotId: slot.slot_id,
        bookingId: slot.booking!.booking_id,
        paymentMode,
        settledAmount: balanceDue,
        cashComponent: paymentMode === 'CASH' ? balanceDue : paymentMode === 'UPI_SOUNDBOX' ? 0 : cashAmount,
        upiComponent: paymentMode === 'UPI_SOUNDBOX' ? balanceDue : paymentMode === 'CASH' ? 0 : upiAmount,
        swipePercentage: currentValue,
      });
      onClose();
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Settlement failed');
      setSwipeProgress(0);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="soundbox-modal-title"
      data-testid="soundbox-modal"
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/85 p-0 sm:p-4"
    >
      <div className="w-full max-w-lg rounded-t-3xl sm:rounded-3xl bg-[#111726] border-t-4 sm:border-4 border-emerald-500 p-6 text-white outdoor-shadow space-y-5">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-gray-700 pb-4">
          <div>
            <span className="text-xs font-black uppercase tracking-widest text-emerald-400">
              Anti-Leakage Dual-Pill Drawer
            </span>
            <h2 id="soundbox-modal-title" className="text-2xl font-black">
              Confirm ₹{balanceDue} Received?
            </h2>
            <p className="text-xs font-bold text-gray-300 mt-0.5">
              Ref: #{slot.booking.booking_ref} • {slot.booking.captain_name}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-2 rounded-xl bg-gray-800 text-gray-300 hover:text-white border border-gray-600"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        {/* Dual-Pill + Split Selector */}
        <div className="grid grid-cols-3 gap-2.5">
          <button
            type="button"
            data-testid="pill-upi"
            onClick={() => handleModeSelect('UPI_SOUNDBOX')}
            className={`flex flex-col items-center justify-center p-3.5 rounded-2xl font-black text-xs uppercase border-2 transition-all ${
              paymentMode === 'UPI_SOUNDBOX'
                ? 'bg-emerald-500 text-black border-white shadow-lg scale-[1.02]'
                : 'bg-gray-900 text-gray-300 border-gray-700'
            }`}
          >
            <Volume2 className="w-6 h-6 mb-1" />
            🔊 UPI Soundbox
          </button>

          <button
            type="button"
            data-testid="pill-cash"
            onClick={() => handleModeSelect('CASH')}
            className={`flex flex-col items-center justify-center p-3.5 rounded-2xl font-black text-xs uppercase border-2 transition-all ${
              paymentMode === 'CASH'
                ? 'bg-amber-400 text-black border-white shadow-lg scale-[1.02]'
                : 'bg-gray-900 text-gray-300 border-gray-700'
            }`}
          >
            <Banknote className="w-6 h-6 mb-1" />
            💵 Cash Full
          </button>

          <button
            type="button"
            data-testid="pill-split"
            onClick={() => handleModeSelect('SPLIT')}
            className={`flex flex-col items-center justify-center p-3.5 rounded-2xl font-black text-xs uppercase border-2 transition-all ${
              paymentMode === 'SPLIT'
                ? 'bg-blue-500 text-white border-white shadow-lg scale-[1.02]'
                : 'bg-gray-900 text-gray-300 border-gray-700'
            }`}
          >
            <Split className="w-6 h-6 mb-1" />
            ⚡ Split Pay
          </button>
        </div>

        {/* Split Payment Inputs */}
        {paymentMode === 'SPLIT' && (
          <div className="p-4 rounded-2xl bg-black/60 border-2 border-blue-500/60 space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label
                  htmlFor="split-cash-input"
                  className="block text-xs font-black uppercase text-amber-300 mb-1"
                >
                  💵 Cash Component (₹)
                </label>
                <input
                  id="split-cash-input"
                  data-testid="split-cash-input"
                  type="number"
                  min={0}
                  max={balanceDue}
                  value={cashAmount}
                  onChange={(e) => handleCashChange(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl bg-gray-900 border-2 border-gray-600 text-white font-black text-lg focus:border-amber-400 focus:outline-none"
                />
              </div>
              <div>
                <label
                  htmlFor="split-upi-input"
                  className="block text-xs font-black uppercase text-emerald-300 mb-1"
                >
                  🔊 UPI Component (₹)
                </label>
                <input
                  id="split-upi-input"
                  data-testid="split-upi-input"
                  type="number"
                  min={0}
                  max={balanceDue}
                  value={upiAmount}
                  onChange={(e) => handleUpiChange(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl bg-gray-900 border-2 border-gray-600 text-white font-black text-lg focus:border-emerald-400 focus:outline-none"
                />
              </div>
            </div>

            <div className="flex items-center justify-between text-xs font-extrabold pt-1">
              <span className="text-gray-300">
                Entered Total: ₹{totalEntered} / Required: ₹{balanceDue}
              </span>
              {isSplitValid ? (
                <span data-testid="split-valid-badge" className="text-emerald-400">
                  ✓ Exact Match
                </span>
              ) : (
                <span data-testid="split-error-badge" className="text-red-400">
                  ✕ Diff: ₹{Math.abs(totalEntered - balanceDue)}
                </span>
              )}
            </div>
          </div>
        )}

        {/* Validation / Threshold Error */}
        {errorMessage && (
          <div
            role="alert"
            data-testid="modal-error"
            className="flex items-center gap-2 p-3 rounded-xl bg-red-950 border-2 border-red-500 text-red-200 text-xs font-bold"
          >
            <AlertCircle className="w-4 h-4 text-red-400 shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Swipe-to-Confirm Slider (>= 85% threshold) */}
        <div className="space-y-2 pt-2">
          <div className="flex items-center justify-between text-xs font-black uppercase tracking-wider">
            <span className="text-gray-300 flex items-center gap-1">
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
              Swipe to Confirm ₹{balanceDue} ({SWIPE_THRESHOLD}% Threshold)
            </span>
            <span data-testid="swipe-percentage" className="text-emerald-400 font-mono">
              {swipeProgress}%
            </span>
          </div>

          <div className="relative flex items-center">
            <input
              type="range"
              min={0}
              max={100}
              value={swipeProgress}
              disabled={isSubmitting || !isSplitValid}
              aria-label="Swipe to confirm settlement"
              data-testid="swipe-slider"
              onChange={(e) => {
                const nextVal = Number(e.target.value);
                setSwipeProgress(nextVal);
              }}
              onMouseUp={(e) => evaluateSwipeRelease(Number((e.target as HTMLInputElement).value))}
              onTouchEnd={(e) =>
                evaluateSwipeRelease(Number((e.target as HTMLInputElement).value))
              }
              className="w-full h-14 accent-emerald-400 bg-gray-800 rounded-2xl cursor-pointer border-2 border-emerald-500/80 px-2 disabled:opacity-40"
            />
          </div>
          <p className="text-[11px] font-bold text-gray-400 text-center">
            {isOnline
              ? 'Real-time ledger sync active • Instant WhatsApp GST Receipt'
              : 'Offline Queue Active • Will sync to /api/v1/crm/settle-offline when 4G restores'}
          </p>
        </div>
      </div>
    </div>
  );
};
