import React from 'react';
import {
  Bell,
  Calendar as CalendarIcon,
  Menu,
  Wifi,
  WifiOff,
  RefreshCw,
  ChevronDown,
} from 'lucide-react';
import { NavigationTab } from '../types/turfbox';

interface TurfBoxTopBarProps {
  activeTab: NavigationTab;
  onSelectTab: (tab: NavigationTab) => void;
  isOnline: boolean;
  isConnected: boolean;
  pendingOfflineCount: number;
  onSyncOffline: () => void;
  onToggleMobileMenu: () => void;
  onToggleNewBookingDrawer: () => void;
}

export const TurfBoxTopBar: React.FC<TurfBoxTopBarProps> = ({
  activeTab,
  onSelectTab,
  isOnline,
  isConnected,
  pendingOfflineCount,
  onSyncOffline,
  onToggleMobileMenu,
  onToggleNewBookingDrawer,
}) => {
  const topPills: { id: NavigationTab; label: string }[] = [
    { id: 'dashboard', label: 'Dashboard' },
    { id: 'calendar', label: 'Schedule' },
    { id: 'bookings', label: 'Bookings' },
    { id: 'finance', label: 'Reports' },
  ];

  return (
    <header
      data-testid="turfbox-topbar"
      className="sticky top-0 z-30 bg-[#0B1120]/95 backdrop-blur border-b border-[#1E293B] px-4 py-2.5"
    >
      <div className="flex items-center justify-between gap-3">
        {/* Left: Mobile Menu + Top Navigation Pill Tabs */}
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onToggleMobileMenu}
            aria-label="Open navigation menu"
            className="lg:hidden p-2 rounded-xl bg-[#0F172A] border border-[#1E293B] text-slate-300 hover:text-white"
          >
            <Menu className="w-5 h-5" />
          </button>

          <div
            role="navigation"
            aria-label="Top Bar Views"
            className="flex items-center gap-1 bg-[#0F172A] p-1 rounded-xl border border-[#1E293B]"
          >
            {topPills.map((pill) => {
              const active = activeTab === pill.id;
              return (
                <button
                  key={pill.id}
                  type="button"
                  data-testid={`topbar-pill-${pill.id}`}
                  onClick={() => onSelectTab(pill.id)}
                  className={`px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition-all ${
                    active
                      ? 'bg-[#0D9488] text-white shadow'
                      : 'text-slate-300 hover:text-white hover:bg-[#1E293B]/60'
                  }`}
                >
                  {pill.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Right: Date Label, Network Pill, Notifications & Admin Dropdown */}
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={onToggleNewBookingDrawer}
            data-testid="topbar-new-booking-btn"
            className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#0D9488] hover:bg-[#0F766E] text-white text-xs font-extrabold transition shadow-sm"
          >
            + New Booking
          </button>

          <div className="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#0F172A] border border-[#1E293B] text-xs font-semibold text-slate-300">
            <CalendarIcon className="w-3.5 h-3.5 text-[#14B8A6]" />
            <span>27 Oct 2026, Tuesday</span>
          </div>

          {pendingOfflineCount > 0 && (
            <button
              type="button"
              onClick={onSyncOffline}
              data-testid="offline-queue-badge"
              className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-amber-500 text-black font-extrabold text-xs"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Queue: {pendingOfflineCount}</span>
            </button>
          )}

          <div
            data-testid="network-status-pill"
            className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl font-mono text-[11px] font-bold border ${
              isOnline
                ? 'bg-emerald-950/80 text-emerald-300 border-emerald-500/50'
                : 'bg-rose-950/80 text-rose-200 border-rose-500/50'
            }`}
          >
            {isOnline ? (
              <>
                <Wifi className="w-3.5 h-3.5 text-emerald-400" />
                <span className="hidden sm:inline">
                  {isConnected ? 'WS LIVE' : '4G ONLINE'}
                </span>
              </>
            ) : (
              <>
                <WifiOff className="w-3.5 h-3.5 text-rose-400" />
                <span>OFFLINE</span>
              </>
            )}
          </div>

          <button
            type="button"
            aria-label="Notifications"
            className="relative p-2 rounded-xl bg-[#0F172A] border border-[#1E293B] text-slate-300 hover:text-white"
          >
            <Bell className="w-4 h-4" />
            <span className="absolute -top-1 -right-1 px-1.5 py-0.2 rounded-full bg-[#0D9488] text-[10px] font-mono font-extrabold text-white">
              12
            </span>
          </button>

          <div className="hidden sm:flex items-center gap-2 px-2.5 py-1.5 rounded-xl bg-[#0F172A] border border-[#1E293B] text-xs font-bold text-white">
            <span className="w-2 h-2 rounded-full bg-[#10B981]" />
            <span>admin</span>
            <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
          </div>
        </div>
      </div>
    </header>
  );
};
