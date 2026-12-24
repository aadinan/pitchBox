import React, { useEffect, useRef, useState } from 'react';
import {
  Phone,
  Lock,
  ArrowRight,
  AlertCircle,
  CheckCircle2,
  Clock,
  Loader2,
  WifiOff,
  RefreshCw,
} from 'lucide-react';
import { AuthUser } from '../types/turfbox';

const CURRENT_TERMS_VERSION = '2026-12-v2';

interface LoginViewProps {
  onLoginSuccess: (user: AuthUser, token: string) => void;
}

export const LoginView: React.FC<LoginViewProps> = ({ onLoginSuccess }) => {
  const [mobile, setMobile] = useState('');
  const [password, setPassword] = useState('');
  const [touched, setTouched] = useState<{ mobile?: boolean; password?: boolean }>({});
  const [isLoading, setIsLoading] = useState(false);
  const [slowStage, setSlowStage] = useState<0 | 1 | 2>(0);
  const [isOnline, setIsOnline] = useState<boolean>(
    typeof navigator !== 'undefined' ? navigator.onLine : true
  );
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [sessionExpired, setSessionExpired] = useState<boolean>(false);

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

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      if (params.get('reason') === 'session_expired') {
        setSessionExpired(true);
      }
      const handleOnline = () => setIsOnline(true);
      const handleOffline = () => setIsOnline(false);
      window.addEventListener('online', handleOnline);
      window.addEventListener('offline', handleOffline);
      return () => {
        clearTimers();
        window.removeEventListener('online', handleOnline);
        window.removeEventListener('offline', handleOffline);
      };
    }
    return () => clearTimers();
  }, []);

  const mobileDigits = mobile.replace(/\D/g, '');
  const mobileValid = mobileDigits.length === 10;
  const mobileError =
    touched.mobile && !mobileValid
      ? 'Enter a 10-digit Indian mobile number (e.g., 9876543210).'
      : null;

  const passwordValid = password.length > 0;
  const passwordError =
    touched.password && !passwordValid
      ? 'Enter your staff password to continue.'
      : null;

  const handleLogin = async (mobileVal: string, passwordVal: string) => {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      setIsOnline(false);
      setErrorMessage(
        'No internet connection detected. Reconnect to sign in — existing venue data stays safe.'
      );
      return;
    }

    clearTimers();
    setIsLoading(true);
    setErrorMessage(null);
    setSlowStage(0);

    slowTimerRef.current = window.setTimeout(() => setSlowStage(1), 3000);
    timeoutTimerRef.current = window.setTimeout(() => setSlowStage(2), 10000);

    try {
      const response = await fetch('/api/v1/auth/login', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          mobile: mobileVal.trim(),
          password: passwordVal,
          accepted_terms_version: CURRENT_TERMS_VERSION,
        }),
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        if (response.status === 401) {
          throw new Error(
            data.detail || 'Invalid mobile number or password. Double-check and retry.'
          );
        }
        throw new Error(
          data.detail || `Unable to sign in (HTTP ${response.status}). Please retry.`
        );
      }

      localStorage.setItem('pitchbox_token', data.access_token);
      localStorage.setItem('pitchbox_user', JSON.stringify(data.user));
      setSessionExpired(false);
      onLoginSuccess(data.user, data.access_token);
    } catch (err: any) {
      if (typeof navigator !== 'undefined' && !navigator.onLine) {
        setIsOnline(false);
      }
      setErrorMessage(
        err?.message ||
          'Unable to reach the BoxMyPitch server right now. Please retry.'
      );
    } finally {
      clearTimers();
      setIsLoading(false);
      setSlowStage(0);
    }
  };

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setTouched({ mobile: true, password: true });
    if (!mobileValid || !passwordValid) return;
    handleLogin(mobileDigits, password);
  };

  return (
    <div className="min-h-screen bg-brand-chalk text-brand-obsidian flex flex-col justify-center items-center p-4 sm:p-6 lg:p-8 relative overflow-hidden font-sans">
      {/* Subtle Brand Background Accents */}
      <div className="absolute top-[-10%] left-[-10%] w-[500px] h-[500px] bg-brand-frost/70 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[500px] h-[500px] bg-brand-frost/50 rounded-full blur-3xl pointer-events-none" />

      <div className="max-w-md w-full bg-white border border-surface-border rounded-[18px] shadow-xl p-8 relative z-10 animate-in fade-in zoom-in-95 duration-200">
        {/* BoxMyPitch Branding */}
        <div className="text-center mb-7">
          <div className="flex items-center justify-center mb-4">
            <img
              src="/boxmypitch-wordmark.png"
              alt="BoxMyPitch"
              className="h-12 w-auto min-w-[152px] max-w-[230px] object-contain"
            />
          </div>
          <h1 className="sr-only">BoxMyPitch</h1>
          <p className="text-xs font-medium text-slate-600">
            Unified Ground Operations &amp; RBAC Control Hub
          </p>
          {!isOnline && (
            <div
              role="status"
              className="mt-3 inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-900"
            >
              <WifiOff className="w-3.5 h-3.5 text-amber-700" />
              <span>Offline · Reconnect to sign in</span>
            </div>
          )}
        </div>

        {/* State 8: Session Expired Notice */}
        {sessionExpired && (
          <div
            role="status"
            className="mb-5 p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-start gap-2.5"
          >
            <Clock className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold">Your session expired for security</p>
              <p className="mt-0.5 text-amber-800">
                Your venue bookings and unsaved drafts stay safe locally. Sign in again to restore access.
              </p>
            </div>
          </div>
        )}

        {/* State 5: Slow Network Stepped Progress */}
        {isLoading && slowStage > 0 && (
          <div
            role="status"
            className="mb-5 p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs space-y-2"
          >
            <div className="flex items-start gap-2">
              <Clock className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
              <div>
                <p className="font-bold">
                  {slowStage === 2
                    ? 'Still connecting (slow network)'
                    : 'Verifying → Syncing Venue → Opening Hub'}
                </p>
                <p className="mt-0.5 text-amber-800">
                  Your account and bookings are safe. Keep this screen open.
                </p>
              </div>
            </div>
            {slowStage === 2 && (
              <div className="flex gap-3 pl-6">
                <button
                  type="button"
                  onClick={() => setSlowStage(1)}
                  className="font-semibold underline text-amber-900 cursor-pointer"
                >
                  Keep Waiting
                </button>
                <button
                  type="button"
                  onClick={() => handleLogin(mobileDigits, password)}
                  className="font-semibold underline text-brand-brunswick cursor-pointer"
                >
                  Retry Now
                </button>
              </div>
            )}
          </div>
        )}

        {/* State 3: Structured Error Alert */}
        {errorMessage && (
          <div
            role="alert"
            className="mb-5 p-3.5 rounded-xl bg-action-dangerSoftBg border border-red-200 text-red-900 text-xs space-y-1.5"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 text-action-danger shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold">{errorMessage}</p>
                <p className="mt-0.5 text-[11px] font-medium text-brand-brunswick">
                  Your venue bookings and ledger data are completely safe.
                </p>
              </div>
            </div>
            <div className="flex items-center gap-4 pl-6 pt-1">
              <button
                type="button"
                disabled={isLoading || !mobileValid || !passwordValid}
                onClick={() => handleLogin(mobileDigits, password)}
                className="inline-flex items-center gap-1 font-semibold text-brand-forest hover:text-brand-brunswick underline disabled:opacity-50 cursor-pointer"
              >
                <RefreshCw className="w-3 h-3" />
                Retry Sign In
              </button>
              <a
                href="https://wa.me/918921075089"
                target="_blank"
                rel="noopener noreferrer"
                className="font-medium text-slate-600 hover:text-brand-obsidian underline"
              >
                Contact Support
              </a>
            </div>
          </div>
        )}

        {/* Login Form with State 9 Inline Field Validation */}
        <form onSubmit={handleFormSubmit} noValidate className="space-y-4">
          <div>
            <label
              htmlFor="login-mobile"
              className="block text-xs font-semibold text-brand-obsidian uppercase tracking-wider mb-1.5"
            >
              Mobile Number
            </label>
            <div className="relative">
              <Phone className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="login-mobile"
                type="tel"
                inputMode="numeric"
                maxLength={10}
                value={mobile}
                onChange={(e) => {
                  setMobile(e.target.value.replace(/\D/g, '').slice(0, 10));
                  setTouched((t) => ({ ...t, mobile: true }));
                }}
                placeholder="e.g. 9876543210"
                className={`w-full min-h-[44px] pl-10 pr-4 py-2.5 bg-brand-chalk border rounded-[10px] text-sm font-medium text-brand-obsidian tabular-nums placeholder:text-slate-400 focus:outline-none focus:ring-2 transition ${
                  mobileError
                    ? 'border-action-danger focus:ring-red-200 focus:border-action-danger'
                    : 'border-surface-border focus:ring-brand-forest/25 focus:border-brand-forest'
                }`}
              />
            </div>
            {mobileError ? (
              <p className="mt-1.5 flex items-center gap-1.5 text-xs font-medium text-action-danger">
                <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                <span>{mobileError}</span>
              </p>
            ) : touched.mobile && mobileValid ? (
              <p className="mt-1.5 flex items-center gap-1.5 text-xs font-medium text-brand-forest">
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                <span>Valid 10-digit mobile number</span>
              </p>
            ) : (
              <p className="mt-1 text-[11px] text-slate-500">
                Enter your registered 10-digit staff mobile number.
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="login-password"
              className="block text-xs font-semibold text-brand-obsidian uppercase tracking-wider mb-1.5"
            >
              Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="login-password"
                type="password"
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  setTouched((t) => ({ ...t, password: true }));
                }}
                placeholder="••••••••"
                className={`w-full min-h-[44px] pl-10 pr-4 py-2.5 bg-brand-chalk border rounded-[10px] text-sm font-medium text-brand-obsidian placeholder:text-slate-400 focus:outline-none focus:ring-2 transition ${
                  passwordError
                    ? 'border-action-danger focus:ring-red-200 focus:border-action-danger'
                    : 'border-surface-border focus:ring-brand-forest/25 focus:border-brand-forest'
                }`}
              />
            </div>
            {passwordError ? (
              <p className="mt-1.5 flex items-center gap-1.5 text-xs font-medium text-action-danger">
                <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                <span>{passwordError}</span>
              </p>
            ) : touched.password && passwordValid ? (
              <p className="mt-1.5 flex items-center gap-1.5 text-xs font-medium text-brand-forest">
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                <span>Password entered</span>
              </p>
            ) : null}
          </div>

          <button
            type="submit"
            disabled={isLoading || !isOnline}
            className="w-full mt-2 min-h-[44px] py-3 px-4 bg-brand-forest hover:bg-brand-brunswick active:scale-[0.99] text-white text-sm font-semibold rounded-[10px] shadow-md transition flex items-center justify-center gap-2 disabled:opacity-60 cursor-pointer"
          >
            {isLoading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>{slowStage >= 1 ? 'Syncing Venue...' : 'Signing In...'}</span>
              </>
            ) : (
              <>
                <span>Sign In to Facility</span>
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>

          <p className="pt-1 text-center text-[11px] leading-relaxed text-slate-500">
            By signing in or continuing, you automatically accept the BoxMyPitch{' '}
            <a
              href="https://boxmypitch.in/terms"
              target="_blank"
              rel="noopener noreferrer"
              className="font-semibold text-brand-forest hover:text-brand-brunswick underline underline-offset-2"
            >
              Terms &amp; Partner Agreement
            </a>{' '}
            (including applicable platform fees and revisions). View our{' '}
            <a
              href="https://boxmypitch.in/refund-policy"
              target="_blank"
              rel="noopener noreferrer"
              className="font-semibold text-brand-forest hover:text-brand-brunswick underline underline-offset-2"
            >
              Refund Policy
            </a>
            .
          </p>
        </form>

        <div className="mt-6 pt-5 border-t border-surface-border text-center">
          <p className="text-[11px] font-medium text-slate-500">
            © 2026 BoxMyPitch • Secure Venue Operations
          </p>
        </div>
      </div>
    </div>
  );
};
