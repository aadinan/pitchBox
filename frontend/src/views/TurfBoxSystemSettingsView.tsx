import React, { useState, useEffect } from 'react';

export interface SystemSettingsState {
  brandName: string;
  venueAddress: string;
  googleMapsEmbedUrl: string;
  gstinNumber: string;
  upiMerchantVpa: string;
  linearMicroAdvancePerHour: number;
  holdTtlSeconds: number;
  lateCallCaptainMinutes: number;
  lateAutoReleaseMinutes: number;
  autoNotifyWaitingSquads: boolean;
  metaPhoneNumberId: string;
  metaWabaId: string;
  metaAccessToken: string;
  webhookVerifyToken: string;
}

const DEFAULT_SYSTEM_SETTINGS: SystemSettingsState = {
  brandName: 'TurfBox Arena - Kochi Sports Hub',
  venueAddress: 'NH-66 Bypass Service Road, Edappally, Kochi, Kerala 682024',
  googleMapsEmbedUrl: 'https://maps.google.com/?q=10.0261,76.3125',
  gstinNumber: '32AABCT4829K1Z5',
  upiMerchantVpa: '8921075089@upi',
  linearMicroAdvancePerHour: 100,
  holdTtlSeconds: 300,
  lateCallCaptainMinutes: 5,
  lateAutoReleaseMinutes: 10,
  autoNotifyWaitingSquads: true,
  metaPhoneNumberId: '109482716501928',
  metaWabaId: '982374615283910',
  metaAccessToken: 'EAAGm0PX4ZCpsBAJ9x8K2vL1qW0pLmN4...',
  webhookVerifyToken: 'turfbox_verify_kochi_2025_secret',
};

export const TurfBoxSystemSettingsView: React.FC = () => {
  const [config, setConfig] = useState<SystemSettingsState>(DEFAULT_SYSTEM_SETTINGS);
  const [savedBanner, setSavedBanner] = useState<string | null>(null);
  const [showSecrets, setShowSecrets] = useState<boolean>(false);

  useEffect(() => {
    fetch('/api/v1/admin/settings')
      .then((res) => {
        if (!res.ok) throw new Error('Settings fetch failed');
        return res.json();
      })
      .then((data) => {
        if (data && typeof data === 'object') {
          setConfig((prev) => ({ ...prev, ...data }));
        }
      })
      .catch(() => {
        // Retain default system settings
      });
  }, []);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await fetch('/api/v1/admin/settings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(config),
      });
    } catch {
      // Non-blocking
    }
    setSavedBanner(
      `System configuration saved. UPI VPA (${config.upiMerchantVpa}), Linear Advance (₹${config.linearMicroAdvancePerHour}/hr), and ${config.holdTtlSeconds}s Hold TTL synced.`
    );
    setTimeout(() => setSavedBanner(null), 4000);
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 p-4 md:p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-white border border-slate-200 shadow-sm rounded-2xl p-5">
        <div>
          <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-teal-50 text-teal-700 border border-teal-200">
            system_settings.php &bull; Global Engine Parameters
          </span>
          <h1 className="text-xl font-bold text-slate-900 mt-1">
            System Settings &amp; Integrations
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Configure venue branding, UPI payment locks, overdue match escalation ladders, and Meta WhatsApp Cloud API.
          </p>
        </div>

        <button
          type="button"
          onClick={handleSaveSettings}
          className="px-5 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-xs shadow-sm transition"
        >
          Save All Settings
        </button>
      </div>

      {savedBanner && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-3 rounded-xl text-xs font-semibold shadow-sm flex items-center justify-between">
          <span>✓ {savedBanner}</span>
          <button
            type="button"
            onClick={() => setSavedBanner(null)}
            className="text-emerald-700 font-bold"
          >
            ✕
          </button>
        </div>
      )}

      <form onSubmit={handleSaveSettings} className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 1. Venue Identity & GST */}
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 p-5 space-y-4">
          <div className="border-b border-slate-100 pb-3">
            <h2 className="text-sm font-bold text-slate-900">
              1. Turf Brand Identity &amp; Venue Location
            </h2>
            <p className="text-xs text-slate-500">
              Displayed on WhatsApp booking tickets, POS receipts, and public micro-site.
            </p>
          </div>

          <div>
            <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
              Turf Brand Name *
            </label>
            <input
              type="text"
              required
              value={config.brandName}
              onChange={(e) => setConfig({ ...config, brandName: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>

          <div>
            <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
              Venue Address *
            </label>
            <textarea
              rows={2}
              required
              value={config.venueAddress}
              onChange={(e) => setConfig({ ...config, venueAddress: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                Google Maps Embed / Pin URL
              </label>
              <input
                type="url"
                value={config.googleMapsEmbedUrl}
                onChange={(e) => setConfig({ ...config, googleMapsEmbedUrl: e.target.value })}
                className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>
            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                GSTIN Number
              </label>
              <input
                type="text"
                value={config.gstinNumber}
                onChange={(e) =>
                  setConfig({ ...config, gstinNumber: e.target.value.toUpperCase() })
                }
                className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-mono focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>
          </div>
        </div>

        {/* 2. Payment Config & Slot Lock Engine */}
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 p-5 space-y-4">
          <div className="border-b border-slate-100 pb-3">
            <h2 className="text-sm font-bold text-slate-900">
              2. Payment Config &amp; Redis Hold TTL
            </h2>
            <p className="text-xs text-slate-500">
              Controls instant UPI intent deep-links, linear micro-advance, and 5-minute slot hold expiry.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                UPI Merchant VPA *
              </label>
              <input
                type="text"
                required
                value={config.upiMerchantVpa}
                onChange={(e) => setConfig({ ...config, upiMerchantVpa: e.target.value })}
                className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-mono font-bold focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>

            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                Linear Micro-Advance (₹/hr)
              </label>
              <input
                type="number"
                min={50}
                step={50}
                required
                value={config.linearMicroAdvancePerHour}
                onChange={(e) =>
                  setConfig({ ...config, linearMicroAdvancePerHour: Number(e.target.value) })
                }
                className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-bold focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>

            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                5-Min Hold TTL (Seconds)
              </label>
              <input
                type="number"
                min={60}
                max={900}
                required
                value={config.holdTtlSeconds}
                onChange={(e) => setConfig({ ...config, holdTtlSeconds: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-bold focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>
          </div>

          <div className="p-3.5 rounded-xl bg-teal-50/70 border border-teal-200 text-xs text-teal-900 space-y-1">
            <div className="font-bold">Active Formula Preview:</div>
            <p>
              &bull; 1 Hour Slot = <strong>₹{config.linearMicroAdvancePerHour}</strong> advance
              &nbsp;|&nbsp; 2 Hours = <strong>₹{config.linearMicroAdvancePerHour * 2}</strong>{' '}
              advance
            </p>
            <p>
              &bull; Unpaid holds automatically release after{' '}
              <strong>
                {config.holdTtlSeconds}s ({Math.round(config.holdTtlSeconds / 60)} mins)
              </strong>{' '}
              back to the public availability pool.
            </p>
          </div>
        </div>

        {/* 3. Late Match Escalation Ladder */}
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 p-5 space-y-4">
          <div className="border-b border-slate-100 pb-3">
            <h2 className="text-sm font-bold text-slate-900">
              3. Late Match Escalation &amp; Overdue Ladder
            </h2>
            <p className="text-xs text-slate-500">
              Automated caretaker alerts when a booked squad is late for kick-off.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="p-3.5 rounded-xl bg-amber-50/60 border border-amber-200">
              <label className="block text-[11px] font-bold uppercase text-amber-900 mb-1">
                Stage 1: Call Captain Alert (+Mins)
              </label>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min={1}
                  max={30}
                  value={config.lateCallCaptainMinutes}
                  onChange={(e) =>
                    setConfig({ ...config, lateCallCaptainMinutes: Number(e.target.value) })
                  }
                  className="w-24 px-3 py-1.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-bold focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
                <span className="text-xs text-amber-800 font-medium">
                  mins past slot start &rarr; Prompt caretaker call
                </span>
              </div>
            </div>

            <div className="p-3.5 rounded-xl bg-rose-50/60 border border-rose-200">
              <label className="block text-[11px] font-bold uppercase text-rose-900 mb-1">
                Stage 2: Auto-Release to Waiting Squads (+Mins)
              </label>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min={5}
                  max={45}
                  value={config.lateAutoReleaseMinutes}
                  onChange={(e) =>
                    setConfig({ ...config, lateAutoReleaseMinutes: Number(e.target.value) })
                  }
                  className="w-24 px-3 py-1.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-bold focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
                <span className="text-xs text-rose-800 font-medium">
                  mins past start &rarr; Unlock for walk-ins
                </span>
              </div>
            </div>
          </div>

          <label className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-800 cursor-pointer">
            <span>
              Automatically broadcast WhatsApp alert to waitlisted squads at +{config.lateAutoReleaseMinutes}m mark
            </span>
            <input
              type="checkbox"
              checked={config.autoNotifyWaitingSquads}
              onChange={(e) =>
                setConfig({ ...config, autoNotifyWaitingSquads: e.target.checked })
              }
              className="rounded border-slate-300 text-teal-600 focus:ring-teal-500"
            />
          </label>
        </div>

        {/* 4. Meta WhatsApp Cloud API Credentials */}
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 p-5 space-y-4">
          <div className="border-b border-slate-100 pb-3 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                4. Meta WhatsApp Cloud API &amp; Webhook
              </h2>
              <p className="text-xs text-slate-500">
                Powers automated interactive slot pickers, UPI links, and instant booking confirmations.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowSecrets(!showSecrets)}
              className="text-xs font-semibold text-teal-600 hover:text-teal-800"
            >
              {showSecrets ? 'Hide Tokens' : 'Reveal Tokens'}
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                Phone Number ID
              </label>
              <input
                type="text"
                value={config.metaPhoneNumberId}
                onChange={(e) => setConfig({ ...config, metaPhoneNumberId: e.target.value })}
                className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-mono focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>

            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                WhatsApp Business Account (WABA) ID
              </label>
              <input
                type="text"
                value={config.metaWabaId}
                onChange={(e) => setConfig({ ...config, metaWabaId: e.target.value })}
                className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-mono focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
              Permanent System User Access Token
            </label>
            <input
              type={showSecrets ? 'text' : 'password'}
              value={config.metaAccessToken}
              onChange={(e) => setConfig({ ...config, metaAccessToken: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-mono focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>

          <div>
            <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
              Webhook Verify Token
            </label>
            <input
              type={showSecrets ? 'text' : 'password'}
              value={config.webhookVerifyToken}
              onChange={(e) => setConfig({ ...config, webhookVerifyToken: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-mono focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>
        </div>
      </form>
    </div>
  );
};

export default TurfBoxSystemSettingsView;
