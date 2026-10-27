import React from 'react';
import {
  Trophy,
  LayoutDashboard,
  Calendar,
  ClipboardList,
  Ticket,
  Sliders,
  Receipt,
  ArrowLeftRight,
  PieChart,
  LogOut,
  ChevronLeft,
  ChevronRight,
  MonitorCheck,
  ShieldCheck,
} from 'lucide-react';
import { NavigationTab } from '../types/turfbox';

interface TurfBoxSidebarProps {
  activeTab: NavigationTab;
  onSelectTab: (tab: NavigationTab) => void;
  isCollapsed: boolean;
  onToggleCollapse: () => void;
}

interface NavItemConfig {
  id: NavigationTab;
  label: string;
  icon: React.ReactNode;
  badge?: string;
  testId?: string;
}

export const TurfBoxSidebar: React.FC<TurfBoxSidebarProps> = ({
  activeTab,
  onSelectTab,
  isCollapsed,
  onToggleCollapse,
}) => {
  const overviewItems: NavItemConfig[] = [
    {
      id: 'dashboard',
      label: 'Dashboard',
      icon: <LayoutDashboard className="w-4 h-4 shrink-0" />,
    },
  ];

  const bookingItems: NavItemConfig[] = [
    {
      id: 'calendar',
      label: 'Booking Calendar',
      icon: <Calendar className="w-4 h-4 shrink-0" />,
    },
    {
      id: 'bookings',
      label: 'Booking List',
      icon: <ClipboardList className="w-4 h-4 shrink-0" />,
    },
    {
      id: 'pos',
      label: 'Caretaker POS / Check-in',
      icon: <MonitorCheck className="w-4 h-4 shrink-0" />,
    },
    {
      id: 'vouchers',
      label: 'Coupons / Vouchers',
      icon: <Ticket className="w-4 h-4 shrink-0" />,
    },
    {
      id: 'bulk_rules',
      label: 'Bulk Rules',
      icon: <Sliders className="w-4 h-4 shrink-0" />,
    },
  ];

  const financeItems: NavItemConfig[] = [
    {
      id: 'finance',
      label: 'Expenses',
      icon: <Receipt className="w-4 h-4 shrink-0" />,
    },
    {
      id: 'handover',
      label: 'Cash Handover',
      icon: <ArrowLeftRight className="w-4 h-4 shrink-0" />,
    },
    {
      id: 'partner_profit',
      label: 'Partner Profit',
      icon: <PieChart className="w-4 h-4 shrink-0" />,
    },
    {
      id: 'owner',
      label: 'Owner HQ',
      icon: <ShieldCheck className="w-4 h-4 shrink-0" />,
    },
  ];

  const renderSection = (title: string, items: NavItemConfig[]) => (
    <div className="mb-5">
      {!isCollapsed && (
        <div className="px-3 mb-2 text-[10px] font-extrabold uppercase tracking-widest text-slate-400">
          {title}
        </div>
      )}
      <div className="space-y-1">
        {items.map((item) => {
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              data-testid={`sidebar-link-${item.id}`}
              onClick={() => onSelectTab(item.id)}
              className={`relative w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-bold transition-all ${
                isActive
                  ? 'bg-gradient-to-r from-teal-600/25 to-emerald-600/15 text-teal-300 border border-teal-500/40 shadow-sm'
                  : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
              }`}
            >
              {isActive && (
                <span
                  data-testid={`active-pill-${item.id}`}
                  className="absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r bg-teal-400"
                />
              )}
              {item.icon}
              {!isCollapsed && <span className="truncate">{item.label}</span>}
            </button>
          );
        })}
      </div>
    </div>
  );

  return (
    <aside
      data-testid="turfbox-sidebar"
      className={`hidden lg:flex flex-col justify-between bg-slate-900 border-r border-slate-800 text-slate-300 transition-all duration-200 select-none ${
        isCollapsed ? 'w-20' : 'w-64'
      }`}
    >
      {/* Top Brand Header */}
      <div>
        <div className="flex items-center justify-between px-4 py-4 border-b border-slate-800">
          <div className="flex items-center gap-3 overflow-hidden">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-teal-500 via-emerald-600 to-indigo-600 flex items-center justify-center text-white shadow-md shrink-0">
              <Trophy className="w-5 h-5" />
            </div>
            {!isCollapsed && (
              <div className="leading-tight truncate">
                <div className="text-sm font-extrabold text-white tracking-tight">
                  Box Cricket Manager
                </div>
                <div className="text-[11px] font-semibold text-teal-400">
                  MCG Manager • Arena Ops
                </div>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Toggle sidebar"
            data-testid="sidebar-collapse-btn"
            className="p-1.5 rounded-lg bg-slate-800 text-slate-400 hover:text-white border border-slate-700"
          >
            {isCollapsed ? (
              <ChevronRight className="w-4 h-4" />
            ) : (
              <ChevronLeft className="w-4 h-4" />
            )}
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="p-3" aria-label="Sidebar Navigation">
          {renderSection('OVERVIEW', overviewItems)}
          {renderSection('BOOKINGS & OPS', bookingItems)}
          {renderSection('FINANCE & HQ', financeItems)}
        </nav>
      </div>

      {/* Footer Admin Profile Pill */}
      <div className="p-3 border-t border-slate-800">
        <div className="flex items-center justify-between px-3 py-2.5 rounded-xl bg-slate-800/70 border border-slate-700/80">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-teal-600 to-emerald-600 text-white font-extrabold text-xs flex items-center justify-center shrink-0">
              AD
            </div>
            {!isCollapsed && (
              <div className="leading-tight truncate">
                <div className="text-xs font-extrabold text-white">admin</div>
                <div className="text-[10px] font-mono uppercase text-emerald-400">
                  UNIFIED ADMIN
                </div>
              </div>
            )}
          </div>
          {!isCollapsed && (
            <button
              type="button"
              aria-label="Logout"
              className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 transition-colors"
            >
              <LogOut className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>
    </aside>
  );
};
