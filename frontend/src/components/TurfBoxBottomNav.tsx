import React from 'react';
import { NavigationTab } from '../types/turfbox';

interface TurfBoxBottomNavProps {
  activeTab: NavigationTab;
  onSelectTab: (tab: NavigationTab) => void;
  onOpenNewBooking: () => void;
  onOpenSettleModal: () => void;
}

export const TurfBoxBottomNav: React.FC<TurfBoxBottomNavProps> = ({
  activeTab,
  onSelectTab,
  onOpenNewBooking,
  onOpenSettleModal,
}) => {
  return (
    <nav
      aria-label="Mobile Bottom Navigation"
      data-testid="turfbox-bottom-nav"
      className="lg:hidden fixed bottom-0 left-0 right-0 z-40 bg-[#0B1120]/95 backdrop-blur border-t border-[#1E293B] px-2 py-1.5"
    >
      <div className="grid grid-cols-5 gap-1 max-w-md mx-auto">
        <button
          type="button"
          data-testid="bottom-nav-dashboard"
          onClick={() => onSelectTab('dashboard')}
          className={`flex flex-col items-center justify-center py-1.5 rounded-xl text-[11px] font-extrabold transition ${
            activeTab === 'dashboard'
              ? 'text-[#14B8A6] bg-[#0D9488]/15'
              : 'text-slate-400 hover:text-white'
          }`}
        >
          <span className="text-base leading-none mb-0.5">📊</span>
          <span>Dashboard</span>
        </button>

        <button
          type="button"
          data-testid="bottom-nav-calendar"
          onClick={() => onSelectTab('calendar')}
          className={`flex flex-col items-center justify-center py-1.5 rounded-xl text-[11px] font-extrabold transition ${
            activeTab === 'calendar'
              ? 'text-[#14B8A6] bg-[#0D9488]/15'
              : 'text-slate-400 hover:text-white'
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
              ? 'text-[#14B8A6] bg-[#0D9488]/15'
              : 'text-slate-400 hover:text-white'
          }`}
        >
          <span className="text-base leading-none mb-0.5">📋</span>
          <span>Bookings</span>
        </button>

        <button
          type="button"
          data-testid="bottom-nav-new-booking"
          onClick={onOpenNewBooking}
          className="flex flex-col items-center justify-center py-1.5 rounded-xl text-[11px] font-extrabold bg-[#0D9488] text-white shadow"
        >
          <span className="text-base leading-none mb-0.5">➕</span>
          <span>New Booking</span>
        </button>

        <button
          type="button"
          data-testid="bottom-nav-settle"
          onClick={onOpenSettleModal}
          className="flex flex-col items-center justify-center py-1.5 rounded-xl text-[11px] font-extrabold text-amber-400 hover:bg-[#1E293B]"
        >
          <span className="text-base leading-none mb-0.5">💵</span>
          <span>Settle</span>
        </button>
      </div>
    </nav>
  );
};
