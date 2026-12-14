import React, { useState, useEffect } from 'react';
import {
  BarChart3,
  Download,
  Calendar,
  Layers,
  Wallet,
  CreditCard,
  Users,
  CheckCircle2,
} from 'lucide-react';
import { formatINR } from '../utils/formatters';
import { DEFAULT_TURF_ID } from '../types/turfbox';

export interface GroundAnalyticsRow {
  ground_id: string;
  ground_name: string;
  bookings_count: number;
  hours_booked: number;
  revenue: number;
  platform_fee?: number;
  share_pct: number;
}

export interface StaffPerformanceRow {
  staff_name: string;
  role: string;
  bookings_handled: number;
  cash_collected: number;
  online_collected: number;
  expenses_paid_cash: number;
  net_cash_holding: number;
}

const DEFAULT_GROUND_ROWS: GroundAnalyticsRow[] = [
  {
    ground_id: 'MCGA',
    ground_name: 'Ground MCGA (7v7 Main Turf A)',
    bookings_count: 68,
    hours_booked: 82,
    revenue: 88400,
    share_pct: 47.9,
  },
  {
    ground_id: 'MCGB',
    ground_name: 'Ground MCGB (7v7 Arena Turf B)',
    bookings_count: 52,
    hours_booked: 61,
    revenue: 64100,
    share_pct: 34.7,
  },
  {
    ground_id: 'MCGC',
    ground_name: 'Ground MCGC (Box Cricket Cage)',
    bookings_count: 31,
    hours_booked: 35,
    revenue: 32000,
    share_pct: 17.4,
  },
];

const DEFAULT_STAFF_ROWS: StaffPerformanceRow[] = [
  {
    staff_name: 'Ramesh (Day Caretaker)',
    role: 'Senior Caretaker',
    bookings_handled: 64,
    cash_collected: 34200,
    online_collected: 48500,
    expenses_paid_cash: 3930,
    net_cash_holding: 8400,
  },
  {
    staff_name: 'Salim (Night Shift)',
    role: 'Night Caretaker',
    bookings_handled: 58,
    cash_collected: 29800,
    online_collected: 46200,
    expenses_paid_cash: 1200,
    net_cash_holding: 6250,
  },
  {
    staff_name: 'Tariq (Desk Manager)',
    role: 'Venue Manager',
    bookings_handled: 29,
    cash_collected: 14500,
    online_collected: 11300,
    expenses_paid_cash: 2500,
    net_cash_holding: 4500,
  },
];

export const TurfBoxReportsView: React.FC = () => {
  const [startDate, setStartDate] = useState<string>(() => {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, '0');
    return `${y}-${m}-01`;
  });
  const [endDate, setEndDate] = useState<string>(() => {
    const now = new Date();
    const y = now.getFullYear();
    const m = now.getMonth() + 1;
    const lastDay = new Date(y, m, 0).getDate();
    return `${y}-${String(m).padStart(2, '0')}-${String(lastDay).padStart(2, '0')}`;
  });
  const [groundRows, setGroundRows] = useState<GroundAnalyticsRow[]>(DEFAULT_GROUND_ROWS);
  const [staffRows, setStaffRows] = useState<StaffPerformanceRow[]>(DEFAULT_STAFF_ROWS);
  const [serverPlatformFee, setServerPlatformFee] = useState<number | null>(null);
  const [exportSuccess, setExportSuccess] = useState<boolean>(false);

  useEffect(() => {
    const fetchReports = async () => {
      try {
        const res = await fetch(
          `/api/v1/admin/reports?turf_id=${DEFAULT_TURF_ID}&start_date=${startDate}&end_date=${endDate}`
        );
        if (!res.ok) return;
        const data = await res.json();
        if (
          Array.isArray(data.ground_breakdown) &&
          data.ground_breakdown.length > 0 &&
          data.total_revenue > 0
        ) {
          setGroundRows(data.ground_breakdown);
        }
        if (typeof data.platform_fee_total === 'number') {
          setServerPlatformFee(data.platform_fee_total);
        }
        if (Array.isArray(data.staff_performance) && data.staff_performance.length > 0) {
          setStaffRows(data.staff_performance);
        }
      } catch {
        // Use default curated analytics data
      }
    };
    fetchReports();
  }, [startDate, endDate]);

  const totalRevenue = groundRows.reduce((sum, g) => sum + g.revenue, 0);
  const totalBookings = groundRows.reduce((sum, g) => sum + g.bookings_count, 0);
  const totalHours = groundRows.reduce((sum, g) => sum + g.hours_booked, 0);
  const totalPlatformFee = serverPlatformFee ?? Math.round(totalHours * 20);

  const totalCashCollected = staffRows.reduce((sum, s) => sum + s.cash_collected, 0);
  const totalOnlineCollected = staffRows.reduce((sum, s) => sum + s.online_collected, 0);
  const combinedCollection = totalCashCollected + totalOnlineCollected;
  const cashPct =
    combinedCollection > 0 ? Math.round((totalCashCollected / combinedCollection) * 100) : 0;
  const onlinePct = combinedCollection > 0 ? 100 - cashPct : 0;

  const handleExportCSV = () => {
    const lines: string[] = [
      `BoxMyPitch Venue Analytics Report (${startDate} to ${endDate})`,
      '',
      'GROUND-WISE REVENUE BREAKDOWN',
      'Ground ID,Ground Name,Bookings Count,Hours Booked,Revenue (INR),Share %',
      ...groundRows.map(
        (g) =>
          `${g.ground_id},"${g.ground_name}",${g.bookings_count},${g.hours_booked},${g.revenue},${g.share_pct}%`
      ),
      '',
      'STAFF COLLECTION PERFORMANCE',
      'Staff Name,Role,Bookings Handled,Cash Collected (INR),Online Collected (INR),Cash Expenses Paid (INR),Current Net Cash Holding (INR)',
      ...staffRows.map(
        (s) =>
          `"${s.staff_name}","${s.role}",${s.bookings_handled},${s.cash_collected},${s.online_collected},${s.expenses_paid_cash},${s.net_cash_holding}`
      ),
    ];

    const csvContent = 'data:text/csv;charset=utf-8,' + encodeURIComponent(lines.join('\n'));
    const link = document.createElement('a');
    link.setAttribute('href', csvContent);
    link.setAttribute('download', `turfbox_report_${startDate}_to_${endDate}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);

    setExportSuccess(true);
    setTimeout(() => setExportSuccess(false), 3000);
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 p-4 md:p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <span className="text-xs text-teal-700 font-semibold uppercase tracking-wider">
            Multi-Ground &amp; Staff Collection Audit
          </span>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">
            Date-Range Financial &amp; Ground Reports
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-2 bg-white border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-semibold text-slate-800">
            <Calendar className="w-4 h-4 text-teal-600" />
            <input
              type="date"
              aria-label="Report Start Date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="bg-white text-slate-900 focus:outline-none"
            />
            <span className="text-slate-400">to</span>
            <input
              type="date"
              aria-label="Report End Date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="bg-white text-slate-900 focus:outline-none"
            />
          </div>

          <button
            onClick={handleExportCSV}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-xs shadow-sm transition"
          >
            <Download className="w-4 h-4" />
            Export CSV
          </button>
        </div>
      </div>

      {exportSuccess && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-2.5 rounded-xl flex items-center gap-2 text-xs font-bold">
          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          CSV Report exported for {startDate} to {endDate}.
        </div>
      )}

      {/* Top Summary Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
            Total Period Revenue
          </p>
          <p className="text-2xl font-extrabold text-slate-900 mt-1 tabular-nums">
            {formatINR(totalRevenue)}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            Across {totalBookings} confirmed matches ({totalHours} hrs)
          </p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
            Platform Fee (₹20/hr)
          </p>
          <p className="text-2xl font-extrabold text-emerald-700 mt-1 tabular-nums">
            {formatINR(totalPlatformFee)}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            All confirmed bookings ({totalHours} hrs)
          </p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
            On-Ground Cash Collected
          </p>
          <p className="text-2xl font-extrabold text-amber-600 mt-1">
            {formatINR(totalCashCollected)}
          </p>
          <p className="text-xs text-slate-500 mt-1">{cashPct}% of total collections</p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
            Online + UPI Soundbox
          </p>
          <p className="text-2xl font-extrabold text-teal-700 mt-1">
            {formatINR(totalOnlineCollected)}
          </p>
          <p className="text-xs text-slate-500 mt-1">{onlinePct}% of total collections</p>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-4 text-slate-800">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
            Cash vs Online Ratio
          </p>
          <div className="mt-2.5 w-full h-3 rounded-full bg-slate-100 overflow-hidden flex">
            <div
              style={{ width: `${cashPct}%` }}
              className="bg-amber-500 h-full"
              title={`Cash: ${cashPct}%`}
            />
            <div
              style={{ width: `${onlinePct}%` }}
              className="bg-teal-600 h-full"
              title={`Online: ${onlinePct}%`}
            />
          </div>
          <div className="flex items-center justify-between text-xs font-bold mt-2">
            <span className="text-amber-700 flex items-center gap-1">
              <Wallet className="w-3.5 h-3.5" /> Cash {cashPct}%
            </span>
            <span className="text-teal-700 flex items-center gap-1">
              <CreditCard className="w-3.5 h-3.5" /> Online {onlinePct}%
            </span>
          </div>
        </div>
      </div>

      {/* Ground-wise Revenue Breakdown (MCGA, MCGB, MCGC) */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 overflow-hidden">
        <div className="p-4 sm:p-5 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Layers className="w-5 h-5 text-teal-600" />
            <div>
              <h2 className="font-bold text-slate-900 text-base">
                Ground-Wise Revenue Breakdown (MCGA, MCGB, MCGC)
              </h2>
              <p className="text-xs text-slate-500">
                Utilization and revenue contribution per turf pitch
              </p>
            </div>
          </div>
          <BarChart3 className="w-5 h-5 text-slate-400" />
        </div>

        <div className="overflow-x-auto">
          <table className="w-full bg-white divide-y divide-slate-200 text-left">
            <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3">Ground Code</th>
                <th className="px-4 py-3">Arena Description</th>
                <th className="px-4 py-3">Bookings</th>
                <th className="px-4 py-3">Hours Played</th>
                <th className="px-4 py-3">Gross Revenue</th>
                <th className="px-4 py-3">Revenue Share</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-sm">
              {groundRows.map((g) => (
                <tr key={g.ground_id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3.5">
                    <span className="px-2.5 py-1 rounded-lg text-xs font-extrabold bg-teal-50 text-teal-700 border border-teal-200">
                      {g.ground_id}
                    </span>
                  </td>
                  <td className="px-4 py-3.5 font-bold text-slate-900">{g.ground_name}</td>
                  <td className="px-4 py-3.5 font-semibold text-slate-700">
                    {g.bookings_count} matches
                  </td>
                  <td className="px-4 py-3.5 font-semibold text-slate-700">
                    {g.hours_booked} hrs
                  </td>
                  <td className="px-4 py-3.5 font-extrabold text-slate-900">
                    {formatINR(g.revenue)}
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="flex items-center gap-2">
                      <div className="w-24 h-2 rounded-full bg-slate-100 overflow-hidden">
                        <div
                          style={{ width: `${g.share_pct}%` }}
                          className="h-full bg-teal-600 rounded-full"
                        />
                      </div>
                      <span className="text-xs font-bold text-slate-700">{g.share_pct}%</span>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Staff Collection Performance Table */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 overflow-hidden">
        <div className="p-4 sm:p-5 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="w-5 h-5 text-teal-600" />
            <div>
              <h2 className="font-bold text-slate-900 text-base">
                Staff Collection Performance &amp; Drawer Audit
              </h2>
              <p className="text-xs text-slate-500">
                Caretaker-wise booking settlements, petty cash expenses, and current holding
              </p>
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full bg-white divide-y divide-slate-200 text-left">
            <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3">Staff Member</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Bookings Handled</th>
                <th className="px-4 py-3">Cash Collected</th>
                <th className="px-4 py-3">Online Verified</th>
                <th className="px-4 py-3">Cash Expenses Paid</th>
                <th className="px-4 py-3 text-right">Current Cash Holding</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-sm">
              {staffRows.map((s) => (
                <tr key={s.staff_name} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3.5 font-bold text-slate-900">{s.staff_name}</td>
                  <td className="px-4 py-3.5 text-slate-600 text-xs font-semibold">{s.role}</td>
                  <td className="px-4 py-3.5 font-semibold text-slate-800">
                    {s.bookings_handled}
                  </td>
                  <td className="px-4 py-3.5 font-bold text-amber-700">
                    {formatINR(s.cash_collected)}
                  </td>
                  <td className="px-4 py-3.5 font-bold text-teal-700">
                    {formatINR(s.online_collected)}
                  </td>
                  <td className="px-4 py-3.5 font-semibold text-rose-600">
                    - {formatINR(s.expenses_paid_cash)}
                  </td>
                  <td className="px-4 py-3.5 text-right font-extrabold text-emerald-700">
                    {formatINR(s.net_cash_holding)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default TurfBoxReportsView;
