import React from 'react';
import { NavigationTab } from '../types/turfbox';

interface TurfBoxBottomNavProps {
  activeTab: NavigationTab;
  onSelectTab: (tab: NavigationTab) => void;
  onOpenNewBooking: () => void;
  onOpenSettleModal: () => void;
  userRole?: string;
}

export const TurfBoxBottomNav: React.FC<TurfBoxBottomNavProps> = ({
  activeTab,
  onSelectTab,
  onOpenNewBooking,
  onOpenSettleModal,
  userRole,
}) => {
  const isCaretaker = userRole?.toUpperCase() === 'CARETAKER';

  return (
    <nav
      aria-label="Mobile Bottom Navigation"
      data-testid="turfbox-bottom-nav"
      className="lg:hidden fixed bottom-0 left-0 right-0 z-40 bg-white/95 backdrop-blur border-t border-slate-200 px-2 py-1.5 shadow-lg"
    >
      <div className="grid grid-cols-5 gap-1 max-w-md mx-auto">
        {!isCaretaker ? (
          <button
            type="button"
            data-testid="bottom-nav-dashboard"
            onClick={() => onSelectTab('dashboard')}
            className={`flex flex-col items-center justify-center py-1.5 rounded-xl text-[11px] font-extrabold transition ${
              activeTab === 'dashboard'
                ? 'text-teal-700 bg-teal-50 border border-teal-200'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span className="text-base leading-none mb-0.5">📊</span>
            <span>Dashboard</span>
          </button>
        ) : (
          <button
            type="button"
            data-testid="bottom-nav-pos"
            onClick={() => onSelectTab('pos')}
            className={`flex flex-col items-center justify-center py-1.5 rounded-xl text-[11px] font-extrabold transition ${
              activeTab === 'pos'
                ? 'text-teal-700 bg-teal-50 border border-teal-200'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span className="text-base leading-none mb-0.5">🏟️</span>
            <span>Check-in</span>
          </button>
        )}

        <button
          type="button"
          data-testid="bottom-nav-calendar"
          onClick={() => onSelectTab('calendar')}
          className={`flex flex-col items-center justify-center py-1.5 rounded-xl text-[11px] font-extrabold transition ${
            activeTab === 'calendar'
              ? 'text-teal-700 bg-teal-50 border border-teal-200'
              : 'text-slate-600 hover:text-slate-900'
          }`}
        >
          <span className="text-base leading-none mb-0.5">📅</span>
          <span>Calendar</span>
        </button>

        <button
          type="button"
          data-testid="bottom-nav-bookings"
          onClick={() => onSelectTab('bookings')}
          className={`flex flex-col items-center justify-center py-1.5 rounded-xl text-[11px] font-extrabold transition ${
            activeTab === 'bookings'
              ? 'text-teal-700 bg-teal-50 border border-teal-200'
              : 'text-slate-600 hover:text-slate-900'
          }`}
        >
          <span className="text-base leading-none mb-0.5">📋</span>
          <span>Bookings</span>
        </button>

        <button
          type="button"
          data-testid="bottom-nav-new-booking"
          onClick={onOpenNewBooking}
          className="flex flex-col items-center justify-center py-1.5 rounded-xl text-[11px] font-extrabold bg-gradient-to-r from-teal-600 to-emerald-600 text-white shadow-sm"
        >
          <span className="text-base leading-none mb-0.5">➕</span>
          <span>New Booking</span>
        </button>

        <button
          type="button"
          data-testid="bottom-nav-settle"
          onClick={onOpenSettleModal}
          className="flex flex-col items-center justify-center py-1.5 rounded-xl text-[11px] font-extrabold text-amber-700 bg-amber-50 border border-amber-200 hover:bg-amber-100"
        >
          <span className="text-base leading-none mb-0.5">💵</span>
          <span>Settle</span>
        </button>
      </div>
    </nav>
  );
};
