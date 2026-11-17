import React from 'react';
import {
  Bell,
  Calendar as CalendarIcon,
  Menu,
  Wifi,
  WifiOff,
  RefreshCw,
  ChevronDown,
  Plus,
} from 'lucide-react';
import { NavigationTab } from '../types/turfbox';
import { getTodayDateString, formatDisplayDate } from '../utils/dateUtils';

interface TurfBoxTopBarProps {
  activeTab: NavigationTab;
  onSelectTab: (tab: NavigationTab) => void;
  isOnline: boolean;
  isConnected: boolean;
  pendingOfflineCount: number;
  onSyncOffline: () => void;
  onToggleMobileMenu: () => void;
  onToggleNewBookingDrawer: () => void;
  selectedDate?: string;
  onSelectDate?: (date: string) => void;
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
  selectedDate,
  onSelectDate,
}) => {
  const topPills: { id: NavigationTab; label: string }[] = [
    { id: 'dashboard', label: 'Dashboard' },
    { id: 'calendar', label: 'Schedule' },
    { id: 'bookings', label: 'Bookings' },
    { id: 'owner', label: 'Reports' },
  ];

  return (
    <header
      data-testid="turfbox-topbar"
      className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-slate-200 px-4 py-2.5 shadow-sm"
    >
      <div className="flex items-center justify-between gap-3">
        {/* Left: Mobile Menu + Top Navigation Pill Tabs */}
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onToggleMobileMenu}
            aria-label="Open navigation menu"
            className="lg:hidden p-2 rounded-xl bg-slate-100 border border-slate-200 text-slate-700 hover:text-slate-900"
          >
            <Menu className="w-5 h-5" />
          </button>

          <div
            role="navigation"
            aria-label="Top Bar Views"
            className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl border border-slate-200"
          >
            {topPills.map((pill) => {
              const active =
                activeTab === pill.id ||
                (pill.id === 'owner' && activeTab === 'finance');
              return (
                <button
                  key={pill.id}
                  type="button"
                  data-testid={`topbar-pill-${pill.id === 'owner' ? 'finance' : pill.id}`}
                  onClick={() => onSelectTab(pill.id)}
                  className={`px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition-all ${
                    active
                      ? 'bg-gradient-to-r from-teal-600 to-emerald-600 text-white shadow-sm'
                      : 'text-slate-600 hover:text-slate-900 hover:bg-white/70'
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
            className="hidden sm:inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-gradient-to-r from-teal-600 to-emerald-600 hover:from-teal-700 hover:to-emerald-700 text-white text-xs font-extrabold transition shadow-sm"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>New Booking</span>
          </button>

          <div className="hidden md:flex items-center gap-1.5">
            <label
              className="relative flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-50 hover:bg-slate-100 border border-slate-200 text-xs font-semibold text-slate-700 cursor-pointer transition-colors shadow-2xs"
              title="Click to select operating date"
            >
              <CalendarIcon className="w-3.5 h-3.5 text-teal-600" />
              <span data-testid="topbar-display-date">
                {formatDisplayDate(selectedDate || getTodayDateString())}
              </span>
              <input
                type="date"
                data-testid="topbar-date-picker"
                value={selectedDate || getTodayDateString()}
                onChange={(e) => onSelectDate && e.target.value && onSelectDate(e.target.value)}
                className="absolute inset-0 opacity-0 cursor-pointer w-full h-full"
              />
            </label>
            {selectedDate && selectedDate !== getTodayDateString() && (
              <button
                type="button"
                data-testid="topbar-jump-today-btn"
                onClick={() => onSelectDate && onSelectDate(getTodayDateString())}
                className="px-2 py-1 rounded-lg bg-teal-50 hover:bg-teal-100 text-teal-700 border border-teal-200 text-[10px] font-extrabold uppercase tracking-wide transition-colors"
                title="Jump to today's date"
              >
                Today
              </button>
            )}
          </div>

          {pendingOfflineCount > 0 && (
            <button
              type="button"
              onClick={onSyncOffline}
              data-testid="offline-queue-badge"
              className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-amber-500 text-white font-extrabold text-xs shadow-sm"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Queue: {pendingOfflineCount}</span>
            </button>
          )}

          <div
            data-testid="network-status-pill"
            className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl font-mono text-[11px] font-bold border ${
              isOnline
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-rose-50 text-rose-700 border-rose-200'
            }`}
          >
            {isOnline ? (
              <>
                <Wifi className="w-3.5 h-3.5 text-emerald-600" />
                <span className="hidden sm:inline">
                  {isConnected ? 'WS LIVE' : '4G ONLINE'}
                </span>
              </>
            ) : (
              <>
                <WifiOff className="w-3.5 h-3.5 text-rose-600" />
                <span>OFFLINE</span>
              </>
            )}
          </div>

          <button
            type="button"
            aria-label="Notifications"
            className="relative p-2 rounded-xl bg-slate-50 border border-slate-200 text-slate-600 hover:text-slate-900"
          >
            <Bell className="w-4 h-4" />
            <span className="absolute -top-1 -right-1 px-1.5 py-0.2 rounded-full bg-teal-600 text-[10px] font-mono font-extrabold text-white">
              12
            </span>
          </button>

          <div className="hidden sm:flex items-center gap-2 px-2.5 py-1.5 rounded-xl bg-slate-50 border border-slate-200 text-xs font-bold text-slate-800">
            <span className="w-2 h-2 rounded-full bg-emerald-500" />
            <span>admin</span>
            <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
          </div>
        </div>
      </div>
    </header>
  );
};
