import React, { useState } from 'react';
import { ShieldCheck, Trophy, Phone, Lock, ArrowRight, AlertCircle, Loader2 } from 'lucide-react';
import { AuthUser } from '../types/turfbox';

interface LoginViewProps {
  onLoginSuccess: (user: AuthUser, token: string) => void;
}

export const LoginView: React.FC<LoginViewProps> = ({ onLoginSuccess }) => {
  const [mobile, setMobile] = useState('');
  const [password, setPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const showSuperAdminQuickDemo =
    Boolean(import.meta.env.DEV) || import.meta.env.MODE === 'test';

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

  const handleQuickLogin = (roleMobile: string, rolePass: string) => {
    setMobile(roleMobile);
    setPassword(rolePass);
    handleLogin(roleMobile, rolePass);
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center items-center p-4 sm:p-6 lg:p-8 relative overflow-hidden font-sans">
      {/* Subtle Background Glows */}
      <div className="absolute top-[-10%] left-[-10%] w-[500px] h-[500px] bg-teal-100/60 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[500px] h-[500px] bg-emerald-100/50 rounded-full blur-3xl pointer-events-none" />

      <div className="max-w-md w-full bg-white border border-slate-200/80 rounded-3xl shadow-xl p-8 relative z-10 animate-in fade-in zoom-in-95 duration-200">
        {/* BoxMyPitch Branding */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-gradient-to-tr from-emerald-600 to-teal-700 text-white shadow-lg shadow-teal-700/20 mb-3">
            <Trophy className="w-7 h-7" />
          </div>
          <div className="flex items-center justify-center gap-2 mb-1">
            <h1 className="text-2xl font-black text-slate-900 tracking-tight">BoxMyPitch</h1>
            <span className="px-2 py-0.5 rounded-full bg-teal-50 border border-teal-200/80 text-teal-800 text-[11px] font-extrabold uppercase tracking-wide">
              v1.2 Operations
            </span>
          </div>
          <p className="text-xs font-medium text-slate-500">
            Unified Ground Operations & RBAC Control Hub
          </p>
        </div>

        {/* Error Alert */}
        {errorMessage && (
          <div className="mb-6 p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-medium flex items-center gap-2.5 animate-in slide-in-from-top-1">
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Login Form */}
        <form onSubmit={handleFormSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
              Mobile Number
            </label>
            <div className="relative">
              <Phone className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="tel"
                value={mobile}
                onChange={(e) => setMobile(e.target.value)}
                placeholder="e.g. 9999999999"
                className="w-full pl-10 pr-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-semibold text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-teal-600/30 focus:border-teal-600 transition"
                required
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
              Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full pl-10 pr-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-semibold text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-teal-600/30 focus:border-teal-600 transition"
                required
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="w-full mt-2 py-3 px-4 bg-gradient-to-r from-emerald-600 to-teal-700 hover:from-emerald-700 hover:to-teal-800 active:scale-[0.99] text-white text-xs font-bold rounded-xl shadow-md shadow-teal-700/20 transition flex items-center justify-center gap-2 disabled:opacity-60 cursor-pointer"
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
        </form>

        {/* 1-Click Quick Demo Login Section */}
        <div className="mt-8 pt-6 border-t border-slate-100">
          <div className="flex items-center justify-between mb-3">
            <span className="text-[11px] font-extrabold text-slate-400 uppercase tracking-wider">
              1-Click Demo Profiles
            </span>
            <span className="flex items-center gap-1 text-[10px] font-bold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full border border-emerald-200">
              <ShieldCheck className="w-3 h-3" />
              Argon2 Protected
            </span>
          </div>

          <div className="grid grid-cols-1 gap-2">
            {showSuperAdminQuickDemo && (
              <button
                type="button"
                data-testid="quick-login-super-admin"
                onClick={() => handleQuickLogin('9000000000', 'superadmin123')}
                className="flex items-center justify-between p-2.5 rounded-xl border border-indigo-200/90 hover:border-indigo-400 hover:bg-indigo-50/60 transition group text-left"
              >
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-lg bg-indigo-100/80 text-indigo-800 flex items-center justify-center font-bold text-xs group-hover:bg-indigo-600 group-hover:text-white transition">
                    🛡️
                  </div>
                  <div>
                    <div className="text-xs font-extrabold text-slate-900 flex items-center gap-1.5">
                      Super Admin
                      <span className="text-[9px] px-1.5 py-0.2 rounded-full bg-indigo-50 text-indigo-700 font-bold border border-indigo-200">
                        SUPER_ADMIN
                      </span>
                    </div>
                    <div className="text-[10px] font-medium text-slate-400">
                      BoxMyPitch HQ Multi-Tenant Control Plane (9000000000)
                    </div>
                  </div>
                </div>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:text-indigo-700 transition" />
              </button>
            )}

            <button
              type="button"
              onClick={() => handleQuickLogin('9999999999', 'owner123')}
              className="flex items-center justify-between p-2.5 rounded-xl border border-slate-200/90 hover:border-teal-300 hover:bg-teal-50/50 transition group text-left"
            >
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-teal-100/70 text-teal-800 flex items-center justify-center font-bold text-xs group-hover:bg-teal-600 group-hover:text-white transition">
                  👑
                </div>
                <div>
                  <div className="text-xs font-extrabold text-slate-900 flex items-center gap-1.5">
                    Arjun Nair
                    <span className="text-[9px] px-1.5 py-0.2 rounded-full bg-slate-100 text-slate-600 font-bold border border-slate-200">
                      OWNER
                    </span>
                  </div>
                  <div className="text-[10px] font-medium text-slate-400">
                    Full Financials, Partners & Audit (9999999999)
                  </div>
                </div>
              </div>
              <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:text-teal-700 transition" />
            </button>

            <button
              type="button"
              onClick={() => handleQuickLogin('8888888888', 'manager123')}
              className="flex items-center justify-between p-2.5 rounded-xl border border-slate-200/90 hover:border-emerald-300 hover:bg-emerald-50/50 transition group text-left"
            >
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-emerald-100/70 text-emerald-800 flex items-center justify-center font-bold text-xs group-hover:bg-emerald-600 group-hover:text-white transition">
                  👔
                </div>
                <div>
                  <div className="text-xs font-extrabold text-slate-900 flex items-center gap-1.5">
                    Salim Mohammed
                    <span className="text-[9px] px-1.5 py-0.2 rounded-full bg-slate-100 text-slate-600 font-bold border border-slate-200">
                      MANAGER
                    </span>
                  </div>
                  <div className="text-[10px] font-medium text-slate-400">
                    Schedules, Approvals & Expenses (8888888888)
                  </div>
                </div>
              </div>
              <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:text-emerald-700 transition" />
            </button>

            <button
              type="button"
              onClick={() => handleQuickLogin('7777777777', 'caretaker123')}
              className="flex items-center justify-between p-2.5 rounded-xl border border-slate-200/90 hover:border-cyan-300 hover:bg-cyan-50/50 transition group text-left"
            >
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-cyan-100/70 text-cyan-800 flex items-center justify-center font-bold text-xs group-hover:bg-cyan-600 group-hover:text-white transition">
                  ⚽
                </div>
                <div>
                  <div className="text-xs font-extrabold text-slate-900 flex items-center gap-1.5">
                    Ramesh Kumar
                    <span className="text-[9px] px-1.5 py-0.2 rounded-full bg-slate-100 text-slate-600 font-bold border border-slate-200">
                      CARETAKER
                    </span>
                  </div>
                  <div className="text-[10px] font-medium text-slate-400">
                    POS Check-in, Soundbox & Handover (7777777777)
                  </div>
                </div>
              </div>
              <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:text-cyan-700 transition" />
            </button>
          </div>
        </div>

        <div className="mt-6 text-center">
          <p className="text-[11px] text-slate-400">
            Powered by Antigravity 2.0 & Meta WhatsApp Cloud API
          </p>
        </div>
      </div>
    </div>
  );
};
