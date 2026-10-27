import React, { useState } from 'react';
import {
  TrendingUp,
  Sparkles,
  Users,
  Clock,
  AlertTriangle,
  Send,
  CheckCircle2,
  Award,
  BarChart3,
  Zap,
  ArrowUpRight,
  Phone,
  Flame,
} from 'lucide-react';

interface HighValueSquad {
  rank: number;
  squad_name: string;
  captain_name: string;
  captain_phone: string;
  preferred_ground: 'MCGA' | 'MCGB' | 'MCGC';
  bookings_30d: number;
  hours_played: number;
  ltv_revenue: number;
  last_played_days_ago: number;
}

const TOP_10_SQUADS: HighValueSquad[] = [
  {
    rank: 1,
    squad_name: 'Royal Strikers XI',
    captain_name: 'Vikramjit Gill',
    captain_phone: '+91 98765 41200',
    preferred_ground: 'MCGA',
    bookings_30d: 14,
    hours_played: 28,
    ltv_revenue: 33600,
    last_played_days_ago: 2,
  },
  {
    rank: 2,
    squad_name: 'Mohali Floodlight Kings',
    captain_name: 'Harpreet Sandhu',
    captain_phone: '+91 98140 22910',
    preferred_ground: 'MCGB',
    bookings_30d: 12,
    hours_played: 24,
    ltv_revenue: 28800,
    last_played_days_ago: 3,
  },
  {
    rank: 3,
    squad_name: 'Sector 17 Titans',
    captain_name: 'Rohan Malhotra',
    captain_phone: '+91 98722 11904',
    preferred_ground: 'MCGA',
    bookings_30d: 11,
    hours_played: 22,
    ltv_revenue: 26400,
    last_played_days_ago: 5,
  },
  {
    rank: 4,
    squad_name: 'IT Park Night Owls',
    captain_name: 'Karanveer Sidhu',
    captain_phone: '+91 99150 88321',
    preferred_ground: 'MCGC',
    bookings_30d: 10,
    hours_played: 20,
    ltv_revenue: 23200,
    last_played_days_ago: 1,
  },
  {
    rank: 5,
    squad_name: 'Panchkula Hurricanes',
    captain_name: 'Amanpreet Brar',
    captain_phone: '+91 99155 77123',
    preferred_ground: 'MCGB',
    bookings_30d: 9,
    hours_played: 18,
    ltv_revenue: 21600,
    last_played_days_ago: 16,
  },
  {
    rank: 6,
    squad_name: 'Zirakpur Super Sixers',
    captain_name: 'Gurpreet Chawla',
    captain_phone: '+91 98780 65412',
    preferred_ground: 'MCGA',
    bookings_30d: 8,
    hours_played: 16,
    ltv_revenue: 19200,
    last_played_days_ago: 4,
  },
  {
    rank: 7,
    squad_name: 'Chandigarh Mavericks',
    captain_name: 'Siddharth Verma',
    captain_phone: '+91 98151 44098',
    preferred_ground: 'MCGC',
    bookings_30d: 8,
    hours_played: 16,
    ltv_revenue: 18400,
    last_played_days_ago: 19,
  },
  {
    rank: 8,
    squad_name: 'Phase 7 Gladiators',
    captain_name: 'Navजोत सिंह (Navjot)',
    captain_phone: '+91 98761 30921',
    preferred_ground: 'MCGB',
    bookings_30d: 7,
    hours_played: 14,
    ltv_revenue: 16800,
    last_played_days_ago: 6,
  },
  {
    rank: 9,
    squad_name: 'Infosys Spartans',
    captain_name: 'Ankit Sharma',
    captain_phone: '+91 97790 12844',
    preferred_ground: 'MCGA',
    bookings_30d: 6,
    hours_played: 12,
    ltv_revenue: 14400,
    last_played_days_ago: 21,
  },
  {
    rank: 10,
    squad_name: 'Kharar Smashers',
    captain_name: 'Manप्रीत ढिल्लों (Manpreet)',
    captain_phone: '+91 98555 90112',
    preferred_ground: 'MCGC',
    bookings_30d: 6,
    hours_played: 12,
    ltv_revenue: 13800,
    last_played_days_ago: 8,
  },
];

export const TurfBoxGrowthInsightsView: React.FC = () => {
  const [triggeredCampaigns, setTriggeredCampaigns] = useState<string[]>([]);
  const [activeToast, setActiveToast] = useState<string | null>(null);

  const handleActionTrigger = (campaignId: string, description: string) => {
    if (!triggeredCampaigns.includes(campaignId)) {
      setTriggeredCampaigns((prev) => [...prev, campaignId]);
    }
    setActiveToast(description);
    setTimeout(() => setActiveToast(null), 4000);
  };

  return (
    <div className="space-y-6 bg-slate-50 text-slate-900">
      {/* Header */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-6 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider bg-teal-50 text-teal-700 border border-teal-200">
              growth_insights.php
            </span>
            <span className="text-xs text-slate-500 font-medium">
              Revenue, Occupancy &amp; Captain Retention Intelligence
            </span>
          </div>
          <h1 className="text-2xl font-black text-slate-900 mt-1 flex items-center gap-2.5">
            <TrendingUp className="w-6 h-6 text-teal-600" />
            Growth Insights &amp; 1-Click Revenue Triggers
          </h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Identify prime-slot wastage, dead-hour weekday occupancy gaps, and dormant high-LTV captains with instant WhatsApp broadcast actions.
          </p>
        </div>

        <button
          type="button"
          onClick={() =>
            handleActionTrigger(
              'GLOBAL_FLASH_FILL',
              'Dispatched FLASH200 WhatsApp Coupon + Pillow Schedule Grid PNG to 38 inactive weekday captains!'
            )
          }
          className="px-4 py-3 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-xs sm:text-sm shadow-sm transition flex items-center gap-2 self-start lg:self-auto"
        >
          <Send className="w-4 h-4" />
          Broadcast Flash-Fill Coupon to Inactive Squads
        </button>
      </div>

      {activeToast && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-3 rounded-xl flex items-center justify-between shadow-sm">
          <div className="flex items-center gap-2 text-sm font-bold">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            {activeToast}
          </div>
          <button
            type="button"
            onClick={() => setActiveToast(null)}
            className="text-xs font-bold text-emerald-700 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* 4 Core Intelligence Pillars */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Revenue Intelligence
            </span>
            <BarChart3 className="w-5 h-5 text-teal-600" />
          </div>
          <div className="text-2xl font-black font-mono text-slate-900 mt-2">
            ₹942 / hr
          </div>
          <div className="flex items-center gap-1 text-xs font-bold text-emerald-600 mt-1">
            <ArrowUpRight className="w-3.5 h-3.5" />
            +14.2% RevPASH vs last 30 days
          </div>
          <p className="text-xs text-slate-500 mt-2">
            Floodlight surge (18:00–23:00) contributes 68% of total net revenue.
          </p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Occupancy Intelligence
            </span>
            <Clock className="w-5 h-5 text-teal-600" />
          </div>
          <div className="flex items-baseline gap-3 mt-2">
            <div>
              <span className="text-2xl font-black font-mono text-emerald-600">
                88%
              </span>
              <span className="text-[11px] font-bold text-slate-500 ml-1">Peak</span>
            </div>
            <span className="text-slate-300">/</span>
            <div>
              <span className="text-2xl font-black font-mono text-amber-600">
                24%
              </span>
              <span className="text-[11px] font-bold text-slate-500 ml-1">Dead-Hr</span>
            </div>
          </div>
          <p className="text-xs text-slate-500 mt-2">
            11:00–16:00 Mon–Thu has 76% vacancy across MCGB &amp; MCGC.
          </p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Customer Intelligence
            </span>
            <Users className="w-5 h-5 text-teal-600" />
          </div>
          <div className="text-2xl font-black font-mono text-slate-900 mt-2">
            74.6% Repeat
          </div>
          <div className="flex items-center gap-1 text-xs font-bold text-teal-700 mt-1">
            112 Active Squad Captains
          </div>
          <p className="text-xs text-slate-500 mt-2">
            19 high-value captains haven&apos;t booked in &gt;14 days (Win-back ready).
          </p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-rose-600">
              Prime-Slot Wastage
            </span>
            <AlertTriangle className="w-5 h-5 text-rose-600" />
          </div>
          <div className="text-2xl font-black font-mono text-rose-600 mt-2">
            ₹18,400 Lost
          </div>
          <div className="text-xs font-bold text-slate-700 mt-1">
            15 Prime Floodlight Hours Unsold
          </div>
          <p className="text-xs text-slate-500 mt-2">
            Mostly single-hour gaps (21:00–22:00) stranded between 2-hour bookings.
          </p>
        </div>
      </div>

      {/* Smart Actionable Recommendations + Occupancy Comparison */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* Smart Recommendations */}
        <div className="xl:col-span-7 bg-white border border-slate-200 shadow-sm rounded-2xl p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-base font-black text-slate-900 flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-teal-600" />
                Smart Recommendations (1-Click Actionable Triggers)
              </h2>
              <p className="text-xs text-slate-500">
                Automated playbooks powered by 30-day booking telemetry
              </p>
            </div>
          </div>

          <div className="space-y-3">
            {/* Recommendation 1 */}
            <div className="p-4 rounded-xl border border-slate-200 bg-slate-50/70 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded text-[10px] font-black uppercase bg-amber-50 text-amber-800 border border-amber-200">
                    Dead-Hour Fill
                  </span>
                  <span className="text-xs font-mono font-bold text-emerald-700">
                    Est. +₹14,400 / wk
                  </span>
                </div>
                <h3 className="text-sm font-bold text-slate-900">
                  Vacant Weekday Afternoon Slots (Tue–Thu, 14:00–17:00)
                </h3>
                <p className="text-xs text-slate-600">
                  MCGB and MCGC have 18 unsold afternoon slots this week. Broadcast a flat ₹200 OFF code (<span className="font-mono font-bold">FLASH200</span>) to 28 college &amp; IT shift captains.
                </p>
              </div>
              <button
                type="button"
                onClick={() =>
                  handleActionTrigger(
                    'REC_DEAD_HOUR',
                    'Sent FLASH200 WhatsApp Broadcast to 28 afternoon-affinity captains!'
                  )
                }
                className={`px-3.5 py-2.5 rounded-xl text-xs font-bold shrink-0 transition flex items-center gap-1.5 ${
                  triggeredCampaigns.includes('REC_DEAD_HOUR')
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : 'bg-teal-600 hover:bg-teal-700 text-white shadow-sm'
                }`}
              >
                <Zap className="w-3.5 h-3.5" />
                {triggeredCampaigns.includes('REC_DEAD_HOUR')
                  ? 'Broadcast Sent'
                  : '1-Click Broadcast'}
              </button>
            </div>

            {/* Recommendation 2 */}
            <div className="p-4 rounded-xl border border-slate-200 bg-slate-50/70 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded text-[10px] font-black uppercase bg-rose-50 text-rose-700 border border-rose-200">
                    Prime-Slot Wastage
                  </span>
                  <span className="text-xs font-mono font-bold text-emerald-700">
                    Est. +₹9,600 / wk
                  </span>
                </div>
                <h3 className="text-sm font-bold text-slate-900">
                  Eliminate 1-Hour Stranded Floodlight Gaps on MCGA
                </h3>
                <p className="text-xs text-slate-600">
                  8 bookings last week left an orphaned 21:00–22:00 slot. Auto-offer ₹150 off 3rd hour extension to captains booked for 19:00–21:00.
                </p>
              </div>
              <button
                type="button"
                onClick={() =>
                  handleActionTrigger(
                    'REC_ORPHAN_GAP',
                    'Activated 3rd-Hour Extension Upsell on WhatsApp for all 19:00–21:00 captains!'
                  )
                }
                className={`px-3.5 py-2.5 rounded-xl text-xs font-bold shrink-0 transition flex items-center gap-1.5 ${
                  triggeredCampaigns.includes('REC_ORPHAN_GAP')
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : 'bg-teal-600 hover:bg-teal-700 text-white shadow-sm'
                }`}
              >
                <Zap className="w-3.5 h-3.5" />
                {triggeredCampaigns.includes('REC_ORPHAN_GAP')
                  ? 'Upsell Active'
                  : 'Enable Auto-Upsell'}
              </button>
            </div>

            {/* Recommendation 3 */}
            <div className="p-4 rounded-xl border border-slate-200 bg-slate-50/70 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded text-[10px] font-black uppercase bg-teal-50 text-teal-700 border border-teal-200">
                    Captain Retention
                  </span>
                  <span className="text-xs font-mono font-bold text-emerald-700">
                    3 Dormant VIP Squads
                  </span>
                </div>
                <h3 className="text-sm font-bold text-slate-900">
                  Win-Back Top-10 Squads Inactive &gt; 14 Days
                </h3>
                <p className="text-xs text-slate-600">
                  Panchkula Hurricanes, Chandigarh Mavericks &amp; Infosys Spartans haven&apos;t booked in 16+ days. Send personalized 7-Day Availability PNG + Captain 15% VIP pass.
                </p>
              </div>
              <button
                type="button"
                onClick={() =>
                  handleActionTrigger(
                    'REC_VIP_WINBACK',
                    'Sent VIP Captain Win-Back + 7-Day Availability PNG to 3 dormant Top-10 squads!'
                  )
                }
                className={`px-3.5 py-2.5 rounded-xl text-xs font-bold shrink-0 transition flex items-center gap-1.5 ${
                  triggeredCampaigns.includes('REC_VIP_WINBACK')
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : 'bg-teal-600 hover:bg-teal-700 text-white shadow-sm'
                }`}
              >
                <Send className="w-3.5 h-3.5" />
                {triggeredCampaigns.includes('REC_VIP_WINBACK')
                  ? 'VIP Ping Sent'
                  : 'Ping 3 VIP Captains'}
              </button>
            </div>
          </div>
        </div>

        {/* Occupancy Intelligence Breakdown */}
        <div className="xl:col-span-5 bg-white border border-slate-200 shadow-sm rounded-2xl p-6 space-y-5">
          <div className="border-b border-slate-100 pb-3">
            <h2 className="text-base font-black text-slate-900 flex items-center gap-2">
              <Flame className="w-5 h-5 text-teal-600" />
              Occupancy Intelligence by Day-Part &amp; Ground
            </h2>
            <p className="text-xs text-slate-500">
              Peak vs Dead-Hour utilization across MCGA, MCGB, MCGC
            </p>
          </div>

          <div className="space-y-4">
            {[
              {
                label: 'Evening Floodlight Peak (18:00 – 23:00)',
                pct: 88,
                rate: '₹1,200/hr',
                color: 'bg-emerald-600',
                badge: 'High Demand',
              },
              {
                label: 'Morning Turf Sessions (06:00 – 11:00)',
                pct: 64,
                rate: '₹600/hr',
                color: 'bg-teal-600',
                badge: 'Steady',
              },
              {
                label: 'Late Night Corporate (23:00 – 01:00)',
                pct: 52,
                rate: '₹1,000/hr',
                color: 'bg-sky-600',
                badge: 'Growing',
              },
              {
                label: 'Afternoon Dead-Hours (11:00 – 16:00)',
                pct: 24,
                rate: '₹600/hr',
                color: 'bg-amber-500',
                badge: 'Needs Flash-Fill',
              },
            ].map((slot) => (
              <div key={slot.label} className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-bold text-slate-800">{slot.label}</span>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-slate-500">{slot.rate}</span>
                    <span className="font-mono font-black text-slate-900">
                      {slot.pct}%
                    </span>
                  </div>
                </div>
                <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden border border-slate-200">
                  <div
                    className={`h-full ${slot.color} rounded-full`}
                    style={{ width: `${slot.pct}%` }}
                  />
                </div>
              </div>
            ))}
          </div>

          <div className="pt-2 border-t border-slate-100 grid grid-cols-3 gap-2.5 text-center">
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-[11px] font-bold text-slate-500">MCGA (Main)</div>
              <div className="text-lg font-black font-mono text-teal-700 mt-0.5">
                78% Occ
              </div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-[11px] font-bold text-slate-500">MCGB (Box)</div>
              <div className="text-lg font-black font-mono text-teal-700 mt-0.5">
                69% Occ
              </div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-[11px] font-bold text-slate-500">MCGC (Academy)</div>
              <div className="text-lg font-black font-mono text-amber-700 mt-0.5">
                54% Occ
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Top 10 High-Value Squads Table */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl overflow-hidden">
        <div className="p-6 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <h2 className="text-base font-black text-slate-900 flex items-center gap-2">
              <Award className="w-5 h-5 text-teal-600" />
              Top 10 High-Value Squads &amp; Repeat Captains
            </h2>
            <p className="text-xs text-slate-500">
              Ranked by 30-day Net Revenue &amp; Booking Frequency across MCGA, MCGB, MCGC
            </p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full bg-white divide-y divide-slate-200">
            <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3.5 text-left">Rank &amp; Squad</th>
                <th className="px-4 py-3.5 text-left">Captain &amp; WhatsApp</th>
                <th className="px-4 py-3.5 text-left">Home Turf</th>
                <th className="px-4 py-3.5 text-left">30d Bookings</th>
                <th className="px-4 py-3.5 text-left">30d Revenue</th>
                <th className="px-4 py-3.5 text-left">Recency</th>
                <th className="px-4 py-3.5 text-right">1-Click Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-sm">
              {TOP_10_SQUADS.map((squad) => {
                const isDormant = squad.last_played_days_ago >= 14;
                return (
                  <tr key={squad.rank} className="hover:bg-slate-50/80 transition">
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2.5">
                        <span className="w-6 h-6 rounded-full bg-teal-50 border border-teal-200 text-teal-800 font-mono text-xs font-black flex items-center justify-center">
                          #{squad.rank}
                        </span>
                        <span className="font-bold text-slate-900">
                          {squad.squad_name}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="font-semibold text-slate-800 text-xs">
                        {squad.captain_name}
                      </div>
                      <div className="text-xs font-mono text-slate-500 flex items-center gap-1">
                        <Phone className="w-3 h-3 text-slate-400" />
                        {squad.captain_phone}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="px-2 py-0.5 rounded text-xs font-black bg-slate-100 text-slate-700 border border-slate-200">
                        {squad.preferred_ground}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 font-mono text-xs font-bold text-slate-800">
                      {squad.bookings_30d} matches ({squad.hours_played} hrs)
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="font-mono font-black text-emerald-700">
                        ₹{squad.ltv_revenue.toLocaleString('en-IN')}
                      </span>
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold border ${
                          isDormant
                            ? 'bg-rose-50 text-rose-700 border-rose-200'
                            : 'bg-emerald-50 text-emerald-700 border-emerald-200'
                        }`}
                      >
                        {squad.last_played_days_ago}d ago
                      </span>
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() =>
                          handleActionTrigger(
                            `SQUAD_${squad.rank}`,
                            `Sent personalized WhatsApp slot invite to ${squad.captain_name} (${squad.squad_name})!`
                          )
                        }
                        className="px-3 py-1.5 rounded-lg text-xs font-bold bg-white border border-slate-300 hover:bg-teal-50 hover:border-teal-300 hover:text-teal-800 text-slate-700 transition inline-flex items-center gap-1.5"
                      >
                        <Send className="w-3 h-3 text-teal-600" />
                        {isDormant ? 'Send Win-Back' : 'Invite Next Slot'}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default TurfBoxGrowthInsightsView;
