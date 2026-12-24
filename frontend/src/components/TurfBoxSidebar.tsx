import React from 'react';
import {
  LayoutDashboard,
  Calendar,
  ClipboardList,
  MonitorCheck,
  CreditCard,
  PlusCircle,
  BookOpen,
  ArrowLeftRight,
  Receipt,
  PieChart,
  BarChart3,
  Sliders,
  Ticket,
  TrendingUp,
  MessageSquare,
  Landmark,
  Users,
  Building,
  Settings,
  ShieldCheck,
  ChevronLeft,
  ChevronRight,
  LogOut,
} from 'lucide-react';
import { NavigationTab } from '../types/turfbox';

interface TurfBoxSidebarProps {
  activeTab: NavigationTab;
  onSelectTab: (tab: NavigationTab) => void;
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  userRole?: string;
  onSignOut?: () => void;
}

interface NavItemConfig {
  id: NavigationTab;
  label: string;
  icon: React.ReactNode;
  testId?: string;
}

export const TurfBoxSidebar: React.FC<TurfBoxSidebarProps> = ({
  activeTab,
  onSelectTab,
  isCollapsed,
  onToggleCollapse,
  userRole,
  onSignOut,
}) => {
  const overviewItems: NavItemConfig[] = [
    {
      id: 'dashboard',
      label: 'Dashboard',
      icon: <LayoutDashboard className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-dashboard',
    },
    {
      id: 'calendar',
      label: 'Booking Calendar',
      icon: <Calendar className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-calendar',
    },
    {
      id: 'bookings',
      label: 'Booking List',
      icon: <ClipboardList className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-bookings',
    },
    {
      id: 'pos',
      label: 'Caretaker POS / Check-in',
      icon: <MonitorCheck className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-pos',
    },
  ];

  const financeItems: NavItemConfig[] = [
    {
      id: 'payments',
      label: 'Payments & Approvals',
      icon: <CreditCard className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-payments',
    },
    {
      id: 'offline_payment',
      label: 'Offline Payment',
      icon: <PlusCircle className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-offline-payment',
    },
    {
      id: 'daily_register',
      label: 'Master Daily Register',
      icon: <BookOpen className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-daily-register',
    },
    {
      id: 'handover',
      label: 'Cash Handover',
      icon: <ArrowLeftRight className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-handover',
    },
    {
      id: 'finance',
      label: 'Expenses',
      icon: <Receipt className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-finance',
    },
    {
      id: 'partner_profit',
      label: 'Partner Profit',
      icon: <PieChart className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-partner-profit',
    },
    {
      id: 'reports',
      label: 'Reports & Analytics',
      icon: <BarChart3 className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-reports',
    },
  ];

  const growthItems: NavItemConfig[] = [
    {
      id: 'bulk_rules',
      label: 'Bulk Slot Actions',
      icon: <Sliders className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-bulk-rules',
    },
    {
      id: 'coupons',
      label: 'Coupons & Vouchers',
      icon: <Ticket className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-coupons',
    },
    {
      id: 'growth',
      label: 'Growth Insights',
      icon: <TrendingUp className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-growth',
    },
    {
      id: 'whatsapp_hub',
      label: 'WhatsApp Concierge Hub',
      icon: <MessageSquare className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-whatsapp-hub',
    },
  ];

  const settingsItems: NavItemConfig[] = [
    {
      id: 'grounds',
      label: 'Ground Management',
      icon: <Landmark className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-grounds',
    },
    {
      id: 'users',
      label: 'User & Staff',
      icon: <Users className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-users',
    },
    {
      id: 'partners',
      label: 'Partner Settings',
      icon: <Building className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-partners',
    },
    {
      id: 'settings',
      label: 'System Settings',
      icon: <Settings className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-settings',
    },
    {
      id: 'owner',
      label: 'Owner HQ',
      icon: <ShieldCheck className="w-4 h-4 shrink-0" />,
      testId: 'sidebar-link-owner',
    },
  ];

  const role = (userRole || 'OWNER').toUpperCase();
  const isOwner = role === 'OWNER' || role === 'SUPER_ADMIN' || role === 'SUPER ADMIN' || role === 'ADMIN';
  const isManager = role === 'MANAGER';
  const isCaretaker = role === 'CARETAKER';

  const visibleOverview = overviewItems.filter((item) => {
    if (isCaretaker) return item.id === 'calendar' || item.id === 'bookings' || item.id === 'pos';
    return true;
  });

  const visibleFinance = financeItems.filter((item) => {
    if (isCaretaker) return item.id === 'offline_payment' || item.id === 'handover';
    if (isManager) return item.id !== 'partner_profit';
    return true;
  });

  const visibleGrowth = isCaretaker ? [] : growthItems;
  const visibleSettings = isOwner ? settingsItems : [];

  const renderSection = (title: string, items: NavItemConfig[]) => (
    <div className="mb-4">
      {!isCollapsed && (
        <div className="px-3 mb-1.5 text-[10px] font-extrabold uppercase tracking-widest text-slate-400">
          {title}
        </div>
      )}
      <div className="space-y-0.5">
        {items.map((item) => {
          const isActive =
            activeTab === item.id ||
            (item.id === 'finance' && activeTab === 'expenses') ||
            (item.id === 'coupons' && activeTab === 'vouchers');
          return (
            <button
              key={item.id}
              type="button"
              data-testid={item.testId || `sidebar-link-${item.id}`}
              onClick={() => onSelectTab(item.id)}
              className={`relative w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-bold transition-all ${
                isActive
                  ? 'bg-teal-500/15 text-teal-400 border border-teal-500/30 shadow-sm'
                  : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
              }`}
            >
              {isActive && (
                <span
                  data-testid={`active-pill-${item.id}`}
                  className="absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r bg-teal-500"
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
      <div className="flex-1 overflow-y-auto">
        <div className="sticky top-0 bg-brand-obsidian z-10 flex items-center justify-between gap-2 px-3 py-3.5 border-b border-slate-800">
          <div className="flex items-center gap-2.5 min-w-0">
            {isCollapsed ? (
              <img
                src="/boxmypitch-icon.png"
                alt="BoxMyPitch"
                className="w-9 h-9 rounded-xl shadow-md shrink-0 object-cover"
              />
            ) : (
              <div className="flex flex-col gap-1 min-w-0">
                <div className="inline-flex items-center rounded-lg bg-brand-chalk px-2.5 py-1.5 shadow-sm">
                  <img
                    src="/boxmypitch-wordmark.png"
                    alt="BoxMyPitch"
                    className="h-7 w-auto min-w-[152px] object-contain"
                  />
                </div>
                <div className="px-1 text-[10px] font-semibold text-brand-frost/90 truncate">
                  Box Cricket Manager • Arena Ops
                </div>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Toggle sidebar"
            data-testid="sidebar-collapse-btn"
            className="p-1.5 rounded-lg bg-slate-800 text-slate-400 hover:text-white border border-slate-700 shrink-0"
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
          {visibleOverview.length > 0 && renderSection('OVERVIEW', visibleOverview)}
          {visibleFinance.length > 0 && renderSection('FINANCE & REGISTER', visibleFinance)}
          {visibleGrowth.length > 0 && renderSection('GROWTH & WHATSAPP AI', visibleGrowth)}
          {visibleSettings.length > 0 && renderSection('SETTINGS & ADMIN', visibleSettings)}
        </nav>
      </div>

      {/* Footer Admin Profile Pill */}
      <div className="p-3 border-t border-slate-800 bg-slate-900">
        <div className="flex items-center justify-between px-3 py-2 rounded-xl bg-slate-800/80 border border-slate-700/60">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="w-7 h-7 rounded-lg bg-teal-600 text-white font-extrabold text-xs flex items-center justify-center shrink-0">
              {role.slice(0, 2)}
            </div>
            {!isCollapsed && (
              <div className="leading-tight truncate">
                <div className="text-xs font-extrabold text-white truncate">
                  {role}
                </div>
                <div className="text-[10px] font-mono uppercase text-emerald-400">
                  {isOwner ? 'OWNER ACCESS' : `${role} ACCESS`}
                </div>
              </div>
            )}
          </div>
          {!isCollapsed && (
            <button
              type="button"
              aria-label="Logout"
              data-testid="sidebar-logout-btn"
              onClick={onSignOut}
              className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 transition-colors cursor-pointer"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>
    </aside>
  );
};

export default TurfBoxSidebar;
