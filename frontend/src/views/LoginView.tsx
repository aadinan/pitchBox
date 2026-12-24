import React, { useState } from 'react';
import { Phone, Lock, ArrowRight, AlertCircle, Loader2 } from 'lucide-react';
import { AuthUser } from '../types/turfbox';

const CURRENT_TERMS_VERSION = '2026-12-v2';

interface LoginViewProps {
  onLoginSuccess: (user: AuthUser, token: string) => void;
}

export const LoginView: React.FC<LoginViewProps> = ({ onLoginSuccess }) => {
  const [mobile, setMobile] = useState('');
  const [password, setPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleLogin = async (mobileVal: string, passwordVal: string) => {
    setIsLoading(true);
    setErrorMessage(null);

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

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || 'Login failed. Please check credentials.');
      }

      localStorage.setItem('pitchbox_token', data.access_token);
      localStorage.setItem('pitchbox_user', JSON.stringify(data.user));
      onLoginSuccess(data.user, data.access_token);
    } catch (err: any) {
      setErrorMessage(err.message || 'Unable to connect to server');
    } finally {
      setIsLoading(false);
    }
  };

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!mobile || !password) {
      setErrorMessage('Please enter both mobile number and password');
      return;
    }
    handleLogin(mobile, password);
  };

  return (
    <div className="min-h-screen bg-brand-chalk text-brand-obsidian flex flex-col justify-center items-center p-4 sm:p-6 lg:p-8 relative overflow-hidden font-sans">
      {/* Subtle Brand Background Accents */}
      <div className="absolute top-[-10%] left-[-10%] w-[500px] h-[500px] bg-brand-frost/70 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[500px] h-[500px] bg-brand-frost/50 rounded-full blur-3xl pointer-events-none" />

      <div className="max-w-md w-full bg-white border border-surface-border rounded-[18px] shadow-xl p-8 relative z-10 animate-in fade-in zoom-in-95 duration-200">
        {/* BoxMyPitch Branding */}
        <div className="text-center mb-8">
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
        </div>

        {/* Error Alert */}
        {errorMessage && (
          <div className="mb-6 p-3.5 rounded-xl bg-action-dangerSoftBg border border-red-200 text-red-800 text-xs font-medium flex items-center gap-2.5 animate-in slide-in-from-top-1">
            <AlertCircle className="w-4 h-4 text-action-danger shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Login Form */}
        <form onSubmit={handleFormSubmit} className="space-y-4">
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
                value={mobile}
                onChange={(e) => setMobile(e.target.value)}
                placeholder="e.g. 9999999999"
                className="w-full pl-10 pr-4 py-2.5 bg-brand-chalk border border-surface-border rounded-[10px] text-sm font-medium text-brand-obsidian tabular-nums placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-brand-forest/25 focus:border-brand-forest transition"
                required
              />
            </div>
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
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full pl-10 pr-4 py-2.5 bg-brand-chalk border border-surface-border rounded-[10px] text-sm font-medium text-brand-obsidian placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-brand-forest/25 focus:border-brand-forest transition"
                required
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="w-full mt-2 min-h-[44px] py-3 px-4 bg-brand-forest hover:bg-brand-brunswick active:scale-[0.99] text-white text-sm font-semibold rounded-[10px] shadow-md transition flex items-center justify-center gap-2 disabled:opacity-60 cursor-pointer"
          >
            {isLoading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Signing In...</span>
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
