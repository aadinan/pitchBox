import React, { useState } from 'react';
import {
  ShieldAlert,
  Sparkles,
  Search,
  Ticket,
  Calendar,
  Tag,
  CheckCircle2,
  Receipt,
  Handshake,
  Sliders,
} from 'lucide-react';
import { TurfSlot, PitchType } from '../types/slot';
import { VoucherRecord } from '../types/admin';
import { ExpenseTrackerPanel } from '../components/ExpenseTrackerPanel';
import { PartnerProfitPanel } from '../components/PartnerProfitPanel';

const DEFAULT_TURF_ID = '11111111-2222-3333-4444-555555555555';

const INITIAL_VOUCHERS: VoucherRecord[] = [
  {
    voucher_id: 'VCH-GOLD-901',
    turf_id: DEFAULT_TURF_ID,
    customer_phone: '+919876543210',
    customer_name: 'Azd Squad',
    amount: 80,
    status: 'ACTIVE',
    voucher_type: 'GOLDEN_PASS_90D',
    expires_at: new Date(Date.now() + 85 * 86400000).toISOString(),
    created_at: new Date(Date.now() - 5 * 86400000).toISOString(),
  },
  {
    voucher_id: 'VCH-TIER1-302',
    turf_id: DEFAULT_TURF_ID,
    customer_phone: '+919900011122',
    customer_name: 'Vikram Strikers',
    amount: 80,
    status: 'ACTIVE',
    voucher_type: 'TIER1_CREDIT_30D',
    expires_at: new Date(Date.now() + 25 * 86400000).toISOString(),
    created_at: new Date(Date.now() - 5 * 86400000).toISOString(),
  },
  {
    voucher_id: 'VCH-REDEEM-109',
    turf_id: DEFAULT_TURF_ID,
    customer_phone: '+919811122233',
    customer_name: 'Ramesh XI',
    amount: 40,
    status: 'REDEEMED',
    voucher_type: 'TIER1_CREDIT_30D',
    expires_at: new Date(Date.now() + 14 * 86400000).toISOString(),
    created_at: new Date(Date.now() - 16 * 86400000).toISOString(),
  },
];

type ConsoleTab = 'OPERATIONS' | 'EXPENSES' | 'PARTNER_PROFITS';

interface ManagerConsoleViewProps {
  slots: TurfSlot[];
  turf_id?: string;
  onBulkBlockSlots: (pitch: PitchType, reason: 'MAINTENANCE' | 'TOURNAMENT' | 'RAIN') => void;
  onTriggerFlashFill: (slotId: string, discountRate: number) => void;
  onUpdatePitchPricing: (pitch: PitchType, newRate: number) => void;
}

export const ManagerConsoleView: React.FC<ManagerConsoleViewProps> = ({
  slots,
  turf_id = DEFAULT_TURF_ID,
  onBulkBlockSlots,
  onTriggerFlashFill,
  onUpdatePitchPricing,
}) => {
  const [activeTab, setActiveTab] = useState<ConsoleTab>('OPERATIONS');
  const [blockPitch, setBlockPitch] = useState<PitchType>('7s Football');
  const [blockDate, setBlockDate] = useState<string>(
    new Date().toISOString().slice(0, 10)
  );
  const [startHour, setStartHour] = useState<string>('14:00');
  const [endHour, setEndHour] = useState<string>('18:00');
  const [blockReason, setBlockReason] = useState<'MAINTENANCE' | 'TOURNAMENT' | 'RAIN'>(
    'TOURNAMENT'
  );

  const [flashDiscountRate, setFlashDiscountRate] = useState<number>(600);
  const [searchPhone, setSearchPhone] = useState<string>('');
  const [vouchers, setVouchers] = useState<VoucherRecord[]>(INITIAL_VOUCHERS);
  const [managerBanner, setManagerBanner] = useState<string | null>(null);

  const openSlots = slots.filter(
    (s) => s.status === 'AVAILABLE' || s.status === 'FORFEITED'
  );

  const filteredVouchers = vouchers.filter(
    (v) =>
      v.customer_phone.toLowerCase().includes(searchPhone.trim().toLowerCase()) ||
      (v.customer_name || '').toLowerCase().includes(searchPhone.trim().toLowerCase())
  );

  const handleBulkBlockSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    onBulkBlockSlots(blockPitch, blockReason);
    setManagerBanner(
      `Blocked open slots on ${blockPitch} (${startHour}–${endHour}) for ${blockReason}.`
    );
    try {
      const [startH, startM] = startHour.split(':').map(Number);
      const [endH, endM] = endHour.split(':').map(Number);
      const [by, bm, bd] = blockDate.split('-').map(Number);
      const startDt = new Date(Date.UTC(by, bm - 1, bd, startH || 0, startM || 0, 0));
      const endDay = (endH || 0) <= (startH || 0) ? bd + 1 : bd;
      const endDt = new Date(Date.UTC(by, bm - 1, endDay, endH || 0, endM || 0, 0));

      await fetch('/api/v1/admin/bulk-block', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          turf_id,
          reason: blockReason,
          start_time: startDt.toISOString(),
          end_time: endDt.toISOString(),
        }),
      }).catch(() => null);
    } catch {
      // optimistic update retained
    }
  };

  const handleRedeemVoucher = (voucherId: string) => {
    setVouchers((prev) =>
      prev.map((v) =>
        v.voucher_id === voucherId ? { ...v, status: 'REDEEMED' } : v
      )
    );
    setManagerBanner(`Voucher ${voucherId} redeemed against walk-in/WhatsApp booking.`);
  };

  return (
    <div data-testid="manager-console-view" className="space-y-6">
      {/* Navigation Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-gray-800 pb-3">
        <button
          type="button"
          data-testid="tab-operations"
          onClick={() => setActiveTab('OPERATIONS')}
          className={`px-4 py-2 rounded-xl text-xs font-black uppercase tracking-wider flex items-center gap-1.5 transition ${
            activeTab === 'OPERATIONS'
              ? 'bg-[#10B981] text-black'
              : 'bg-[#0E1525] text-gray-300 border border-gray-800 hover:border-gray-700'
          }`}
        >
          <Sliders className="w-4 h-4" />
          Court Operations
        </button>

        <button
          type="button"
          data-testid="tab-expenses"
          onClick={() => setActiveTab('EXPENSES')}
          className={`px-4 py-2 rounded-xl text-xs font-black uppercase tracking-wider flex items-center gap-1.5 transition ${
            activeTab === 'EXPENSES'
              ? 'bg-[#F43F5E] text-white'
              : 'bg-[#0E1525] text-gray-300 border border-gray-800 hover:border-gray-700'
          }`}
        >
          <Receipt className="w-4 h-4" />
          Expenses
        </button>

        <button
          type="button"
          data-testid="tab-partner-profits"
          onClick={() => setActiveTab('PARTNER_PROFITS')}
          className={`px-4 py-2 rounded-xl text-xs font-black uppercase tracking-wider flex items-center gap-1.5 transition ${
            activeTab === 'PARTNER_PROFITS'
              ? 'bg-[#06B6D4] text-black'
              : 'bg-[#0E1525] text-gray-300 border border-gray-800 hover:border-gray-700'
          }`}
        >
          <Handshake className="w-4 h-4" />
          Partner Profits
        </button>
      </div>

      {managerBanner && (
        <div
          data-testid="manager-action-banner"
          className="p-3.5 rounded-xl bg-emerald-950 border-2 border-emerald-400 text-emerald-100 text-xs font-bold flex items-center justify-between"
        >
          <span className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            {managerBanner}
          </span>
          <button
            type="button"
            onClick={() => setManagerBanner(null)}
            className="underline font-black uppercase"
          >
            Dismiss
          </button>
        </div>
      )}

      {activeTab === 'EXPENSES' && <ExpenseTrackerPanel turf_id={turf_id} />}

      {activeTab === 'PARTNER_PROFITS' && (
        <PartnerProfitPanel turf_id={turf_id} />
      )}

      {activeTab === 'OPERATIONS' && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* 1. Bulk Slot Blocker & Pricing Override */}
            <section className="bg-[#0E1525] border-2 border-gray-800 rounded-2xl p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-gray-800 pb-3">
                <div>
                  <h2 className="text-base font-black uppercase tracking-wider text-white flex items-center gap-2">
                    <ShieldAlert className="w-5 h-5 text-amber-400" />
                    Bulk Slot Blocker & Pricing Override
                  </h2>
                  <p className="text-xs text-gray-400 font-bold">
                    Lock courts for Corporate Tournaments, Rain, or Turf Maintenance
                  </p>
                </div>
              </div>

              <form onSubmit={handleBulkBlockSubmit} className="space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label
                      htmlFor="target-pitch-select"
                      className="block text-xs font-black uppercase text-gray-300 mb-1"
                    >
                      Target Pitch
                    </label>
                    <select
                      id="target-pitch-select"
                      name="target_pitch"
                      aria-label="Target Pitch"
                      value={blockPitch}
                      onChange={(e) => setBlockPitch(e.target.value as PitchType)}
                      className="w-full rounded-xl bg-gray-900 border-2 border-gray-700 px-3 py-2 text-sm font-bold text-white"
                    >
                      <option value="5s Football">5s Football</option>
                      <option value="7s Football">7s Football</option>
                      <option value="11s Football">11s Football</option>
                      <option value="Box Cricket">Box Cricket</option>
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="bulk-block-reason"
                      className="block text-xs font-black uppercase text-gray-300 mb-1"
                    >
                      Block Reason
                    </label>
                    <select
                      id="bulk-block-reason"
                      name="block_reason"
                      aria-label="Block Reason"
                      data-testid="bulk-block-reason"
                      value={blockReason}
                      onChange={(e) =>
                        setBlockReason(
                          e.target.value as 'MAINTENANCE' | 'TOURNAMENT' | 'RAIN'
                        )
                      }
                      className="w-full rounded-xl bg-gray-900 border-2 border-gray-700 px-3 py-2 text-sm font-bold text-white"
                    >
                      <option value="TOURNAMENT">
                        🏆 Corporate / Academy Tournament
                      </option>
                      <option value="RAIN">🌧️ Heavy Rain / Waterlogged</option>
                      <option value="MAINTENANCE">
                        🛠️ Net & Turf Maintenance
                      </option>
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-3">
                  <div>
                    <label
                      htmlFor="block-date-input"
                      className="block text-xs font-black uppercase text-gray-300 mb-1"
                    >
                      Date
                    </label>
                    <input
                      id="block-date-input"
                      name="block_date"
                      type="date"
                      value={blockDate}
                      onChange={(e) => setBlockDate(e.target.value)}
                      className="w-full rounded-xl bg-gray-900 border-2 border-gray-700 px-3 py-2 text-xs font-bold text-white"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="start-time-input"
                      className="block text-xs font-black uppercase text-gray-300 mb-1"
                    >
                      Start Time
                    </label>
                    <input
                      id="start-time-input"
                      name="start_time"
                      type="time"
                      value={startHour}
                      onChange={(e) => setStartHour(e.target.value)}
                      className="w-full rounded-xl bg-gray-900 border-2 border-gray-700 px-3 py-2 text-xs font-bold text-white"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="end-time-input"
                      className="block text-xs font-black uppercase text-gray-300 mb-1"
                    >
                      End Time
                    </label>
                    <input
                      id="end-time-input"
                      name="end_time"
                      type="time"
                      value={endHour}
                      onChange={(e) => setEndHour(e.target.value)}
                      className="w-full rounded-xl bg-gray-900 border-2 border-gray-700 px-3 py-2 text-xs font-bold text-white"
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  data-testid="submit-bulk-block-btn"
                  className="w-full py-3 rounded-xl bg-amber-400 hover:bg-amber-300 text-black font-black text-sm uppercase tracking-wider"
                >
                  <Calendar className="w-4 h-4 inline mr-1.5" />
                  Execute Bulk Block on {blockPitch}
                </button>
              </form>

              {/* Dynamic Tier Pricing Adjustment */}
              <div className="pt-3 border-t border-gray-800">
                <p className="text-xs font-black uppercase text-gray-400 mb-2 flex items-center gap-1.5">
                  <Tag className="w-3.5 h-3.5 text-emerald-400" />
                  1-Tap Standard vs Prime Tariff Override ({blockPitch})
                </p>
                <div className="grid grid-cols-2 gap-2.5">
                  <button
                    type="button"
                    onClick={() => {
                      onUpdatePitchPricing(blockPitch, 800);
                      setManagerBanner(
                        `Updated ${blockPitch} to Standard Off-Peak Rate (₹800/hr).`
                      );
                    }}
                    className="py-2.5 px-3 rounded-xl bg-gray-900 hover:bg-gray-800 border border-gray-600 text-xs font-black text-emerald-300"
                  >
                    ☀️ Set Standard ₹800/hr
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      onUpdatePitchPricing(blockPitch, 1200);
                      setManagerBanner(
                        `Updated ${blockPitch} to Prime Floodlight Rate (₹1,200/hr).`
                      );
                    }}
                    className="py-2.5 px-3 rounded-xl bg-gray-900 hover:bg-gray-800 border border-gray-600 text-xs font-black text-amber-300"
                  >
                    ⚡ Set Prime ₹1,200/hr
                  </button>
                </div>
              </div>
            </section>

            {/* 2. Dead-Hour & Forfeit Flash-Fill Broadcast */}
            <section className="bg-[#0E1525] border-2 border-gray-800 rounded-2xl p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-gray-800 pb-3">
                <div>
                  <h2 className="text-base font-black uppercase tracking-wider text-white flex items-center gap-2">
                    <Sparkles className="w-5 h-5 text-emerald-400" />
                    Flash-Fill Broadcast Engine
                  </h2>
                  <p className="text-xs text-gray-400 font-bold">
                    Monetize dead afternoon hours or last-minute forfeits via instant WhatsApp blast
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <label className="text-xs font-black uppercase text-gray-300">
                  Flash Offer Rate (₹/hr):
                </label>
                <input
                  id="flash-discount-input"
                  name="flash_discount_rate"
                  type="number"
                  aria-label="Flash Offer Rate"
                  data-testid="flash-discount-input"
                  value={flashDiscountRate}
                  onChange={(e) => setFlashDiscountRate(Number(e.target.value))}
                  className="w-32 rounded-xl bg-gray-900 border-2 border-emerald-500 px-3 py-1.5 text-sm font-black text-emerald-300"
                />
              </div>

              <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
                {openSlots.length === 0 ? (
                  <p className="text-xs text-gray-400 font-bold">
                    No vacant slots available for Flash-Fill right now.
                  </p>
                ) : (
                  openSlots.map((slot) => (
                    <div
                      key={slot.slot_id}
                      className="flex items-center justify-between gap-2 bg-gray-900/90 border border-gray-700 rounded-xl p-3"
                    >
                      <div>
                        <p className="text-xs font-black text-white">
                          {slot.pitch_type} •{' '}
                          {new Date(slot.start_time).toLocaleTimeString([], {
                            hour: '2-digit',
                            minute: '2-digit',
                          })}
                        </p>
                        <p className="text-[11px] font-bold text-gray-400">
                          Current: ₹{slot.hourly_rate}/hr
                          {slot.flash_discount_active && (
                            <span className="ml-2 text-emerald-400 font-black">
                              (FLASH LIVE)
                            </span>
                          )}
                        </p>
                      </div>
                      <button
                        type="button"
                        data-testid={`flash-fill-btn-${slot.slot_id}`}
                        onClick={() => {
                          onTriggerFlashFill(slot.slot_id, flashDiscountRate);
                          setManagerBanner(
                            `Broadcasted Flash-Fill ₹${flashDiscountRate}/hr for ${slot.pitch_type}!`
                          );
                        }}
                        className="px-3 py-2 rounded-xl bg-emerald-400 hover:bg-emerald-300 text-black font-black text-xs uppercase"
                      >
                        ⚡ Blast ₹{flashDiscountRate}
                      </button>
                    </div>
                  ))
                )}
              </div>
            </section>
          </div>

          {/* 3. Customer & 90-Day Golden Match Pass Voucher Directory */}
          <section className="bg-[#0E1525] border-2 border-gray-800 rounded-2xl p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-gray-800 pb-3">
              <div>
                <h2 className="text-base font-black uppercase tracking-wider text-white flex items-center gap-2">
                  <Ticket className="w-5 h-5 text-amber-400" />
                  Single-Venue Credit Vouchers & 90-Day Golden Match Passes
                </h2>
                <p className="text-xs text-gray-400 font-bold">
                  Zero-cash-refund policy • All credits stay locked to this venue
                </p>
              </div>

              <div className="relative w-full sm:w-72">
                <Search className="w-4 h-4 text-gray-400 absolute left-3 top-2.5" />
                <input
                  id="voucher-phone-search"
                  name="voucher_search"
                  aria-label="Search captain phone or name"
                  type="text"
                  placeholder="Search captain phone or name..."
                  data-testid="voucher-phone-search"
                  value={searchPhone}
                  onChange={(e) => setSearchPhone(e.target.value)}
                  className="w-full rounded-xl bg-gray-900 border-2 border-gray-700 pl-9 pr-3 py-2 text-xs font-bold text-white"
                />
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-gray-800 text-gray-400 uppercase font-black">
                    <th className="py-2.5 px-3">Voucher ID</th>
                    <th className="py-2.5 px-3">Captain / Phone</th>
                    <th className="py-2.5 px-3">Pass Type</th>
                    <th className="py-2.5 px-3">Net Value</th>
                    <th className="py-2.5 px-3">Expires</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-800/70 font-bold">
                  {filteredVouchers.map((v) => (
                    <tr key={v.voucher_id} className="hover:bg-gray-900/50">
                      <td className="py-3 px-3 font-black text-white">
                        {v.voucher_id}
                      </td>
                      <td className="py-3 px-3 text-gray-200">
                        {v.customer_name} ({v.customer_phone})
                      </td>
                      <td className="py-3 px-3">
                        <span className="px-2 py-0.5 rounded bg-amber-950 text-amber-300 border border-amber-500/40 text-[11px] font-black">
                          {v.voucher_type === 'GOLDEN_PASS_90D'
                            ? '90-Day Golden Pass'
                            : '30-Day Tier-1 Pass'}
                        </span>
                      </td>
                      <td className="py-3 px-3 font-black text-emerald-400">
                        ₹{v.amount}
                      </td>
                      <td className="py-3 px-3 text-gray-400">
                        {new Date(v.expires_at).toLocaleDateString()}
                      </td>
                      <td className="py-3 px-3">
                        <span
                          className={`px-2 py-0.5 rounded text-[11px] font-black uppercase ${
                            v.status === 'ACTIVE'
                              ? 'bg-emerald-950 text-emerald-300 border border-emerald-500'
                              : 'bg-gray-800 text-gray-400'
                          }`}
                        >
                          {v.status}
                        </span>
                      </td>
                      <td className="py-3 px-3 text-right">
                        {v.status === 'ACTIVE' && (
                          <button
                            type="button"
                            data-testid={`redeem-voucher-${v.voucher_id}`}
                            onClick={() => handleRedeemVoucher(v.voucher_id)}
                            className="px-3 py-1 rounded-lg bg-amber-400 text-black font-black uppercase"
                          >
                            Redeem Pass
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
};
