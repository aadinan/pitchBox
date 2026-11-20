import React, { useState, useRef, useEffect } from 'react';
import {
  Bell,
  Calendar as CalendarIcon,
  Menu,
  Wifi,
  WifiOff,
  RefreshCw,
  ChevronDown,
  Plus,
  Check,
  CheckCheck,
  Settings,
  Users,
  LogOut,
} from 'lucide-react';
import { NavigationTab, AuthUser } from '../types/turfbox';
import { getTodayDateString, formatDisplayDate } from '../utils/dateUtils';

interface NotificationItem {
  id: string;
  type: 'booking' | 'hold' | 'sos' | 'offline';
  title: string;
  description: string;
  timeAgo: string;
  read: boolean;
  targetTab: NavigationTab;
}

const INITIAL_NOTIFICATIONS: NotificationItem[] = [
  {
    id: 'notif-1',
    type: 'booking',
    title: 'New WhatsApp Booking #896D40',
    description: 'Ramesh XI confirmed 7s Football • ₹300 advance received',
    timeAgo: '2m ago',
    read: false,
    targetTab: 'bookings',
  },
  {
    id: 'notif-2',
    type: 'hold',
    title: 'Slot Hold Warning',
    description: 'Hold on MCGC Cricket expiring in 1m 45s',
    timeAgo: '3m ago',
    read: false,
    targetTab: 'calendar',
  },
  {
    id: 'notif-3',
    type: 'sos',
    title: 'Late Check-in SOS',
    description: 'Vikram Strikers kickoff overdue (+8 mins)',
    timeAgo: '8m ago',
    read: false,
    targetTab: 'pos',
  },
  {
    id: 'notif-4',
    type: 'offline',
    title: 'Offline Payment Queued',
    description: '₹800 cash settlement awaiting auto-sync',
    timeAgo: '15m ago',
    read: false,
    targetTab: 'finance',
  },
];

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
  currentUser?: AuthUser | null;
  onSignOut?: () => void;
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
  currentUser,
  onSignOut,
}) => {
  const [notifications, setNotifications] = useState<NotificationItem[]>(INITIAL_NOTIFICATIONS);
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const [isUserMenuOpen, setIsUserMenuOpen] = useState(false);
  const [currentRole, setCurrentRole] = useState<'admin' | 'manager' | 'caretaker'>('admin');

  const notifRef = useRef<HTMLDivElement>(null);
  const userMenuRef = useRef<HTMLDivElement>(null);

  const unreadCount = notifications.filter((n) => !n.read).length;

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      const target = e.target as Node;
      if (notifRef.current && !notifRef.current.contains(target)) {
        setIsNotificationsOpen(false);
      }
      if (userMenuRef.current && !userMenuRef.current.contains(target)) {
        setIsUserMenuOpen(false);
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsNotificationsOpen(false);
        setIsUserMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, []);

  const handleMarkAllRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
  };

  const handleNotificationClick = (item: NotificationItem) => {
    setNotifications((prev) =>
      prev.map((n) => (n.id === item.id ? { ...n, read: true } : n))
    );
    onSelectTab(item.targetTab);
    setIsNotificationsOpen(false);
  };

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

          {/* Interactive Notification Bell Popover */}
          <div className="relative" ref={notifRef}>
            <button
              type="button"
              aria-label="Notifications"
              data-testid="topbar-notification-bell"
              onClick={() => {
                setIsNotificationsOpen((prev) => !prev);
                setIsUserMenuOpen(false);
              }}
              className="relative p-2 rounded-xl bg-slate-50 border border-slate-200 text-slate-600 hover:text-slate-900 transition-colors"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span
                  data-testid="notification-unread-count"
                  className="absolute -top-1 -right-1 px-1.5 py-0.2 rounded-full bg-teal-600 text-[10px] font-mono font-extrabold text-white"
                >
                  {unreadCount}
                </span>
              )}
            </button>

            {isNotificationsOpen && (
              <div
                data-testid="notifications-popover"
                className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl bg-white border border-slate-200 shadow-xl p-3 z-50 animate-in fade-in slide-in-from-top-2 duration-150"
              >
                <div className="flex items-center justify-between pb-2.5 mb-2 border-b border-slate-100">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-black uppercase tracking-wider text-slate-800">
                      Live Alerts
                    </span>
                    {unreadCount > 0 && (
                      <span className="px-1.5 py-0.5 rounded-full bg-teal-50 border border-teal-200 text-[10px] font-mono font-bold text-teal-700">
                        {unreadCount} unread
                      </span>
                    )}
                  </div>
                  {unreadCount > 0 && (
                    <button
                      type="button"
                      data-testid="mark-all-read-btn"
                      onClick={handleMarkAllRead}
                      className="text-[11px] font-bold text-teal-600 hover:text-teal-700 flex items-center gap-1"
                    >
                      <CheckCheck className="w-3.5 h-3.5" />
                      Mark read
                    </button>
                  )}
                </div>

                <div className="space-y-1.5 max-h-80 overflow-y-auto">
                  {notifications.map((item) => (
                    <div
                      key={item.id}
                      data-testid={`notification-item-${item.id}`}
                      onClick={() => handleNotificationClick(item)}
                      className={`p-2.5 rounded-xl border transition-all cursor-pointer text-left ${
                        item.read
                          ? 'bg-white border-slate-100 hover:bg-slate-50'
                          : 'bg-teal-50/40 border-teal-100 hover:bg-teal-50/70'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-1 mb-1">
                        <span className="text-xs font-extrabold text-slate-900 leading-snug">
                          {item.title}
                        </span>
                        <span className="text-[10px] font-mono text-slate-400 whitespace-nowrap">
                          {item.timeAgo}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-600 leading-snug">
                        {item.description}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Interactive User / Operator Switcher */}
          <div className="relative" ref={userMenuRef}>
            <button
              type="button"
              data-testid="topbar-user-menu-btn"
              onClick={() => {
                setIsUserMenuOpen((prev) => !prev);
                setIsNotificationsOpen(false);
              }}
              className="hidden sm:flex items-center gap-2 px-2.5 py-1.5 rounded-xl bg-slate-50 hover:bg-slate-100 border border-slate-200 text-xs font-bold text-slate-800 transition-colors"
            >
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
              <span className="capitalize">
                {currentUser ? (currentUser.name.split(' ')[0] + ' (' + currentUser.role + ')') : currentRole}
              </span>
              <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
            </button>

            {isUserMenuOpen && (
              <div
                data-testid="user-menu-popover"
                className="absolute right-0 mt-2 w-64 rounded-2xl bg-white border border-slate-200 shadow-xl p-3 z-50 animate-in fade-in slide-in-from-top-2 duration-150 space-y-3"
              >
                <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-100">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-[10px] font-mono uppercase tracking-wider text-slate-500 font-bold">
                      Current Operator
                    </span>
                    <span className="px-1.5 py-0.2 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700 text-[10px] font-bold">
                      {currentUser?.role || 'Online'}
                    </span>
                  </div>
                  <p className="text-xs font-extrabold text-slate-900">
                    {currentUser ? currentUser.name : 'GreenPlay Sports Arena'}
                  </p>
                  <p className="text-[11px] font-mono text-slate-500">
                    {currentUser ? `Phone: ${currentUser.mobile}` : 'ID: admin@greenplay.in'}
                  </p>
                </div>

                {currentUser?.role?.toUpperCase() === 'OWNER' && (
                  <div>
                    <span className="block text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1.5 px-1">
                      Switch Workspace Role
                    </span>
                    <div className="space-y-1">
                      {[
                        { role: 'admin', label: 'Admin / Owner', desc: 'Full Financials & Audit' },
                        { role: 'manager', label: 'Arena Manager', desc: 'Schedules & WhatsApp' },
                        { role: 'caretaker', label: 'Caretaker Desk', desc: 'POS Check-in & Soundbox' },
                      ].map((opt) => (
                        <button
                          key={opt.role}
                          type="button"
                          data-testid={`switch-role-${opt.role}`}
                          onClick={() => {
                            setCurrentRole(opt.role as any);
                            if (opt.role === 'caretaker') onSelectTab('pos');
                            else if (opt.role === 'manager') onSelectTab('calendar');
                            else onSelectTab('dashboard');
                            setIsUserMenuOpen(false);
                          }}
                          className={`w-full flex items-center justify-between p-2 rounded-xl text-left transition ${
                            (currentUser?.role.toLowerCase() === opt.role || currentRole === opt.role)
                              ? 'bg-teal-50 border border-teal-200 text-teal-900 font-extrabold'
                              : 'hover:bg-slate-50 text-slate-700 font-bold'
                          }`}
                        >
                          <div>
                            <p className="text-xs">{opt.label}</p>
                            <p className="text-[10px] font-normal text-slate-500">{opt.desc}</p>
                          </div>
                          {(currentUser?.role.toLowerCase() === opt.role || currentRole === opt.role) && (
                            <Check className="w-3.5 h-3.5 text-teal-600" />
                          )}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <div className="pt-2 border-t border-slate-100 space-y-1">
                  <button
                    type="button"
                    onClick={() => {
                      onSelectTab('users');
                      setIsUserMenuOpen(false);
                    }}
                    className="w-full flex items-center gap-2 p-2 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-50 hover:text-slate-900 text-left transition"
                  >
                    <Users className="w-3.5 h-3.5 text-slate-400" />
                    <span>User & Staff Management</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      onSelectTab('settings');
                      setIsUserMenuOpen(false);
                    }}
                    className="w-full flex items-center gap-2 p-2 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-50 hover:text-slate-900 text-left transition"
                  >
                    <Settings className="w-3.5 h-3.5 text-slate-400" />
                    <span>System Settings</span>
                  </button>
                  {onSignOut && (
                    <button
                      type="button"
                      data-testid="topbar-signout-btn"
                      onClick={() => {
                        setIsUserMenuOpen(false);
                        onSignOut();
                      }}
                      className="w-full flex items-center gap-2 p-2 rounded-xl text-xs font-bold text-rose-600 hover:bg-rose-50 hover:text-rose-700 text-left transition cursor-pointer"
                    >
                      <LogOut className="w-3.5 h-3.5 text-rose-500" />
                      <span>Sign Out</span>
                    </button>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};