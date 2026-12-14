import React, { useState, useEffect } from 'react';
import { GroundTab } from '../types/turfbox';

export interface GroundFacilityConfig {
  id: string;
  code: GroundTab | string;
  name: string;
  sportType: 'Football' | 'Cricket' | 'Multi-Sport';
  slotDurationMinutes: 30 | 60;
  openTime: string;
  closeTime: string;
  crossMidnight: boolean;
  is24Hours?: boolean;
  daytimeRate: number;
  floodlightRate: number;
  weekendSurgePct: number;
  facilities: string[];
  isActive: boolean;
}

const TIME_SLOTS_12H: { value: string; label: string }[] = [
  ...Array.from({ length: 48 }, (_, idx) => {
    const h24 = Math.floor(idx / 2);
    const mins = (idx % 2) * 30;
    const value = `${String(h24).padStart(2, '0')}:${String(mins).padStart(2, '0')}`;
    const period = h24 >= 12 ? 'PM' : 'AM';
    const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
    const label = `${String(h12).padStart(2, '0')}:${String(mins).padStart(2, '0')} ${period}`;
    return { value, label };
  }),
  { value: '23:59', label: '11:59 PM' },
];

function format24To12Hour(hhmm: string): string {
  const match = (hhmm || '').trim().match(/^(\d{1,2}):(\d{2})$/);
  if (!match) return hhmm || '06:00 AM';
  const h24 = Number(match[1]);
  const mins = match[2];
  const period = h24 >= 12 ? 'PM' : 'AM';
  const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
  return `${String(h12).padStart(2, '0')}:${mins} ${period}`;
}

const INITIAL_GROUNDS: GroundFacilityConfig[] = [
  {
    id: 'grd-1',
    code: 'MCGA',
    name: 'MCGA - 7s Football',
    sportType: 'Football',
    slotDurationMinutes: 60,
    openTime: '06:00',
    closeTime: '02:00',
    crossMidnight: true,
    daytimeRate: 900,
    floodlightRate: 1200,
    weekendSurgePct: 15,
    facilities: ['FIFA Quality Pro Turf', 'LED Floodlights', 'Dugout Seating', 'Drinking Water'],
    isActive: true,
  },
  {
    id: 'grd-2',
    code: 'MCGB',
    name: 'MCGB - 5s Football',
    sportType: 'Football',
    slotDurationMinutes: 60,
    openTime: '06:00',
    closeTime: '02:00',
    crossMidnight: true,
    daytimeRate: 700,
    floodlightRate: 1000,
    weekendSurgePct: 10,
    facilities: ['Shockpad Base', 'LED Floodlights', 'Change Rooms'],
    isActive: true,
  },
  {
    id: 'grd-3',
    code: 'MCGC',
    name: 'MCGC - Box Cricket',
    sportType: 'Cricket',
    slotDurationMinutes: 60,
    openTime: '06:00',
    closeTime: '02:00',
    crossMidnight: true,
    daytimeRate: 600,
    floodlightRate: 800,
    weekendSurgePct: 10,
    facilities: ['High-Roof Netting', 'Astro Pitch', 'Digital Scoreboard', 'Bowling Machine Ready'],
    isActive: true,
  },
];

const AVAILABLE_FACILITY_TAGS = [
  'FIFA Quality Pro Turf',
  'LED Floodlights',
  'Dugout Seating',
  'Drinking Water',
  'Shockpad Base',
  'Change Rooms',
  'High-Roof Netting',
  'Astro Pitch',
  'Digital Scoreboard',
  'Bowling Machine Ready',
  'Free Parking',
  'First Aid Kit',
];

export const TurfBoxGroundSettingsView: React.FC = () => {
  const [grounds, setGrounds] = useState<GroundFacilityConfig[]>(INITIAL_GROUNDS);
  const [editingGround, setEditingGround] = useState<GroundFacilityConfig | null>(null);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    fetch('/api/v1/admin/grounds')
      .then((res) => {
        if (!res.ok) throw new Error('Failed to fetch grounds');
        return res.json();
      })
      .then((data: any[]) => {
        if (isMounted && Array.isArray(data) && data.length > 0) {
          const mapped: GroundFacilityConfig[] = data.map((d) => {
            const is24 = Boolean(d.is_24_hours) || (d.open_time === '00:00' && d.close_time === '23:59');
            const openVal = is24 ? '00:00' : (d.open_time || '06:00');
            const closeVal = is24 ? '23:59' : (d.close_time || '02:00');
            return {
              id: d.id,
              code: d.code,
              name: d.name,
              sportType: (d.sport_type === 'Cricket' ? 'Cricket' : d.sport_type === 'Multi-Sport' ? 'Multi-Sport' : 'Football'),
              slotDurationMinutes: (d.slot_duration_minutes === 30 ? 30 : 60),
              openTime: openVal,
              closeTime: closeVal,
              crossMidnight: !is24 && closeVal < openVal,
              is24Hours: is24,
              daytimeRate: d.day_rate || 600,
              floodlightRate: d.prime_rate || 1000,
              weekendSurgePct: d.weekend_surge_pct || 10,
              facilities: d.facilities || [],
              isActive: d.is_active !== false,
            };
          });
          setGrounds(mapped);
        }
      })
      .catch(() => {});
    return () => {
      isMounted = false;
    };
  }, []);

  const triggerToast = (msg: string) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(null), 3500);
  };

  const handleOpenCreate = () => {
    setEditingGround({
      id: `grd-${Date.now()}`,
      code: '',
      name: '',
      sportType: 'Football',
      slotDurationMinutes: 60,
      openTime: '06:00',
      closeTime: '02:00',
      crossMidnight: true,
      is24Hours: false,
      daytimeRate: 800,
      floodlightRate: 1100,
      weekendSurgePct: 0,
      facilities: ['LED Floodlights', 'Drinking Water'],
      isActive: true,
    });
    setIsModalOpen(true);
  };

  const handleOpenEdit = (ground: GroundFacilityConfig) => {
    setEditingGround({ ...ground, facilities: [...ground.facilities] });
    setIsModalOpen(true);
  };

  const handleToggleActive = (id: string) => {
    setGrounds((prev) =>
      prev.map((g) => {
        if (g.id === id) {
          const nextState = !g.isActive;
          fetch(`/api/v1/admin/grounds/${encodeURIComponent(g.code || id)}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ is_active: nextState }),
          }).catch(() => {});
          triggerToast(`${g.code} marked as ${nextState ? 'Active' : 'Maintenance / Inactive'}`);
          return { ...g, isActive: nextState };
        }
        return g;
      })
    );
  };

  const handleToggleFacility = (tag: string) => {
    if (!editingGround) return;
    const exists = editingGround.facilities.includes(tag);
    const updated = exists
      ? editingGround.facilities.filter((f) => f !== tag)
      : [...editingGround.facilities, tag];
    setEditingGround({ ...editingGround, facilities: updated });
  };

  const handleSaveGround = (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingGround || !editingGround.code.trim() || !editingGround.name.trim()) return;

    const exists = grounds.some((g) => g.id === editingGround.id || g.code.toUpperCase() === editingGround.code.toUpperCase());
    const method = exists ? 'PUT' : 'POST';
    const url = exists
      ? `/api/v1/admin/grounds/${encodeURIComponent(editingGround.code || editingGround.id)}`
      : '/api/v1/admin/grounds';
    const payload = {
      id: editingGround.id,
      code: editingGround.code,
      name: editingGround.name,
      sport_type: editingGround.sportType,
      format_label: editingGround.name,
      open_time: editingGround.is24Hours ? '00:00' : editingGround.openTime,
      close_time: editingGround.is24Hours ? '23:59' : editingGround.closeTime,
      is_24_hours: Boolean(editingGround.is24Hours),
      slot_duration_minutes: editingGround.slotDurationMinutes,
      day_rate: editingGround.daytimeRate,
      prime_rate: editingGround.floodlightRate,
      linked_ground_codes: [editingGround.code],
      is_active: editingGround.isActive,
      facilities: editingGround.facilities,
      weekend_surge_pct: editingGround.weekendSurgePct,
    };
    fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }).catch(() => {});

    setGrounds((prev) => {
      const idx = prev.findIndex((g) => g.id === editingGround.id || g.code.toUpperCase() === editingGround.code.toUpperCase());
      if (idx >= 0) {
        const copy = [...prev];
        copy[idx] = editingGround;
        return copy;
      }
      return [...prev, editingGround];
    });

    setIsModalOpen(false);
    triggerToast(`Ground configuration saved for ${editingGround.code} (${editingGround.name})`);
    setEditingGround(null);
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 p-4 md:p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-white border border-slate-200 shadow-sm rounded-2xl p-5">
        <div>
          <h1 className="text-xl font-bold text-slate-900">
            Ground &amp; Pitch Facility Configuration
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Manage arena dimensions, operating hours (12-hour AM/PM or 24-hour open), base tariffs, and pitch amenities.
          </p>
        </div>
        <button
          type="button"
          onClick={handleOpenCreate}
          className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-semibold text-xs shadow-sm transition"
        >
          <span>+ Add New Ground</span>
        </button>
      </div>

      {toastMessage && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-3 rounded-xl text-xs font-semibold flex items-center justify-between shadow-sm">
          <span>{toastMessage}</span>
          <button
            type="button"
            onClick={() => setToastMessage(null)}
            className="text-emerald-600 hover:text-emerald-900 font-bold"
          >
            ✕
          </button>
        </div>
      )}

      {/* Ground Cards Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {grounds.map((ground) => (
          <div
            key={ground.id}
            className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 p-5 flex flex-col justify-between space-y-4"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="inline-block px-2.5 py-0.5 rounded-md text-[11px] font-extrabold uppercase bg-slate-100 text-slate-800 border border-slate-200">
                    {ground.code}
                  </span>
                  <h2 className="text-base font-bold text-slate-900 mt-1.5">{ground.name}</h2>
                  <p className="text-xs text-slate-500">
                    Sport: <strong className="text-slate-700">{ground.sportType}</strong> &bull; Slot:{' '}
                    <strong className="text-slate-700">{ground.slotDurationMinutes} mins</strong>
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => handleToggleActive(ground.id)}
                  className={`px-3 py-1 rounded-full text-[11px] font-bold border transition ${
                    ground.isActive
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100'
                      : 'bg-rose-50 text-rose-700 border-rose-200 hover:bg-rose-100'
                  }`}
                >
                  {ground.isActive ? '● Active' : '○ Inactive'}
                </button>
              </div>

              {/* Operating Hours & Pricing */}
              <div className="mt-4 grid grid-cols-2 gap-2.5 bg-slate-50 p-3 rounded-xl border border-slate-200/80 text-xs">
                <div>
                  <span className="text-[10px] font-bold uppercase text-slate-400 block">
                    Daytime (06:00-18:00)
                  </span>
                  <span className="text-sm font-extrabold text-slate-900">
                    ₹{ground.daytimeRate.toLocaleString('en-IN')}/hr
                  </span>
                </div>
                <div>
                  <span className="text-[10px] font-bold uppercase text-amber-600 block">
                    Floodlight Prime
                  </span>
                  <span className="text-sm font-extrabold text-teal-700">
                    ₹{ground.floodlightRate.toLocaleString('en-IN')}/hr
                  </span>
                </div>
                <div className="col-span-2 pt-1.5 border-t border-slate-200/70 flex items-center justify-between text-[11px] text-slate-600">
                  <span>
                    {ground.is24Hours ? (
                      <strong>Open 24 Hours (12:00 AM – 11:59 PM)</strong>
                    ) : (
                      <>
                        Hours: <strong>{format24To12Hour(ground.openTime)}</strong> to{' '}
                        <strong>{format24To12Hour(ground.closeTime)}</strong>
                      </>
                    )}
                  </span>
                  {ground.is24Hours ? (
                    <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-semibold text-[10px]">
                      24 Hours Open
                    </span>
                  ) : ground.crossMidnight ? (
                    <span className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-semibold text-[10px]">
                      Cross-Midnight (+1d)
                    </span>
                  ) : null}
                </div>
              </div>

              {/* Facilities Chips */}
              <div className="mt-4">
                <span className="text-[10px] font-bold uppercase text-slate-400 block mb-1.5">
                  Equipped Facilities ({ground.facilities.length})
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {ground.facilities.map((fac) => (
                    <span
                      key={fac}
                      className="px-2 py-0.5 rounded-lg bg-slate-100 text-slate-700 border border-slate-200 text-[11px] font-medium"
                    >
                      {fac}
                    </span>
                  ))}
                </div>
              </div>
            </div>

            <div className="pt-3 border-t border-slate-100 flex items-center justify-between">
              <span className="text-[11px] text-slate-500">
                Weekend Surge: <strong className="text-slate-700">+{ground.weekendSurgePct}%</strong>
              </span>
              <button
                type="button"
                onClick={() => handleOpenEdit(ground)}
                className="px-3.5 py-1.5 rounded-xl bg-slate-100 hover:bg-teal-50 text-slate-700 hover:text-teal-700 border border-slate-200 font-semibold text-xs transition"
              >
                Edit Ground &amp; Tariffs
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Summary Table */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-800">Master Pitch Tariff &amp; Slot Matrix</h3>
          <span className="text-xs text-slate-500">{grounds.length} Configured Grounds</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full bg-white divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase">
              <tr>
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3">Ground Name</th>
                <th className="px-4 py-3">Sport</th>
                <th className="px-4 py-3">Slot Interval</th>
                <th className="px-4 py-3">Operating Window</th>
                <th className="px-4 py-3">Day Rate</th>
                <th className="px-4 py-3">Prime Floodlight</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {grounds.map((g) => (
                <tr key={g.id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3 font-bold text-slate-900">{g.code}</td>
                  <td className="px-4 py-3 font-medium text-slate-800">{g.name}</td>
                  <td className="px-4 py-3 text-slate-600">{g.sportType}</td>
                  <td className="px-4 py-3 text-slate-600">{g.slotDurationMinutes} mins</td>
                  <td className="px-4 py-3 text-slate-600">
                    {g.is24Hours
                      ? '24 Hours Open (12:00 AM – 11:59 PM)'
                      : `${format24To12Hour(g.openTime)} – ${format24To12Hour(g.closeTime)}${g.crossMidnight ? ' (+1d)' : ''}`}
                  </td>
                  <td className="px-4 py-3 font-semibold text-slate-800">₹{g.daytimeRate}</td>
                  <td className="px-4 py-3 font-bold text-teal-700">₹{g.floodlightRate}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        g.isActive
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          : 'bg-slate-100 text-slate-500 border border-slate-200'
                      }`}
                    >
                      {g.isActive ? 'ACTIVE' : 'INACTIVE'}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => handleOpenEdit(g)}
                      className="text-teal-600 hover:text-teal-800 font-semibold"
                    >
                      Configure
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add/Edit Ground Modal */}
      {isModalOpen && editingGround && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-slate-200 shadow-xl rounded-2xl text-slate-800 w-full max-w-2xl overflow-hidden">
            <div className="px-6 py-4 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  {editingGround.code ? `Configure ${editingGround.code}` : 'Add New Turf Ground'}
                </h3>
                <p className="text-xs text-slate-500">
                  Set slot intervals, cross-midnight operating hours, and floodlight tariffs.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setIsModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 text-sm font-bold"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleSaveGround} className="p-6 space-y-4 max-h-[80vh] overflow-y-auto">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Ground Code *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g., MCGA"
                    value={editingGround.code}
                    onChange={(e) =>
                      setEditingGround({ ...editingGround, code: e.target.value.toUpperCase() })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Ground Display Name *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g., MCGA - 7s Football"
                    value={editingGround.name}
                    onChange={(e) => setEditingGround({ ...editingGround, name: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Sport Type
                  </label>
                  <select
                    value={editingGround.sportType}
                    onChange={(e) =>
                      setEditingGround({
                        ...editingGround,
                        sportType: e.target.value as GroundFacilityConfig['sportType'],
                      })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  >
                    <option value="Football">Football</option>
                    <option value="Cricket">Cricket</option>
                    <option value="Multi-Sport">Multi-Sport</option>
                  </select>
                </div>

                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Slot Duration
                  </label>
                  <select
                    value={editingGround.slotDurationMinutes}
                    onChange={(e) =>
                      setEditingGround({
                        ...editingGround,
                        slotDurationMinutes: Number(e.target.value) as 30 | 60,
                      })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  >
                    <option value={30}>30 Minutes</option>
                    <option value={60}>60 Minutes</option>
                  </select>
                </div>

                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Weekend Surge (%)
                  </label>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    value={editingGround.weekendSurgePct}
                    onChange={(e) =>
                      setEditingGround({
                        ...editingGround,
                        weekendSurgePct: Number(e.target.value),
                      })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>
              </div>

              <div className="bg-slate-50 p-3.5 rounded-xl border border-slate-200 space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                      Opening Time (AM / PM)
                    </label>
                    <select
                      disabled={Boolean(editingGround.is24Hours)}
                      value={editingGround.openTime}
                      onChange={(e) =>
                        setEditingGround({ ...editingGround, openTime: e.target.value })
                      }
                      className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-semibold disabled:bg-slate-100 disabled:text-slate-400 focus:outline-none focus:ring-2 focus:ring-teal-500"
                    >
                      {TIME_SLOTS_12H.map((t) => (
                        <option key={`open-${t.value}`} value={t.value}>
                          {t.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                      Closing Time (AM / PM)
                    </label>
                    <select
                      disabled={Boolean(editingGround.is24Hours)}
                      value={editingGround.closeTime}
                      onChange={(e) =>
                        setEditingGround({ ...editingGround, closeTime: e.target.value })
                      }
                      className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-semibold disabled:bg-slate-100 disabled:text-slate-400 focus:outline-none focus:ring-2 focus:ring-teal-500"
                    >
                      {TIME_SLOTS_12H.map((t) => (
                        <option key={`close-${t.value}`} value={t.value}>
                          {t.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-5 pt-1">
                  <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
                    <input
                      type="checkbox"
                      disabled={Boolean(editingGround.is24Hours)}
                      checked={editingGround.crossMidnight && !editingGround.is24Hours}
                      onChange={(e) =>
                        setEditingGround({
                          ...editingGround,
                          crossMidnight: e.target.checked,
                          is24Hours: false,
                        })
                      }
                      className="rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                    />
                    <span>Cross-Midnight (e.g. 02:00 AM)</span>
                  </label>

                  <label className="inline-flex items-center gap-2 text-xs font-bold text-emerald-700 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={Boolean(editingGround.is24Hours)}
                      onChange={(e) => {
                        const checked = e.target.checked;
                        setEditingGround({
                          ...editingGround,
                          is24Hours: checked,
                          crossMidnight: checked ? false : editingGround.crossMidnight,
                          openTime: checked ? '00:00' : '06:00',
                          closeTime: checked ? '23:59' : '23:00',
                        });
                      }}
                      className="rounded border-emerald-400 text-emerald-600 focus:ring-emerald-500"
                    />
                    <span>24 Hours Open (12:00 AM – 11:59 PM)</span>
                  </label>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Default Daytime Price (₹/hr)
                  </label>
                  <input
                    type="number"
                    min={100}
                    step={50}
                    required
                    value={editingGround.daytimeRate}
                    onChange={(e) =>
                      setEditingGround({ ...editingGround, daytimeRate: Number(e.target.value) })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Prime Floodlight Price (₹/hr)
                  </label>
                  <input
                    type="number"
                    min={100}
                    step={50}
                    required
                    value={editingGround.floodlightRate}
                    onChange={(e) =>
                      setEditingGround({ ...editingGround, floodlightRate: Number(e.target.value) })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-bold uppercase text-slate-600 mb-2">
                  Pitch Facilities &amp; Amenities
                </label>
                <div className="flex flex-wrap gap-2">
                  {AVAILABLE_FACILITY_TAGS.map((tag) => {
                    const active = editingGround.facilities.includes(tag);
                    return (
                      <button
                        key={tag}
                        type="button"
                        onClick={() => handleToggleFacility(tag)}
                        className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
                          active
                            ? 'bg-teal-50 text-teal-800 border-teal-300'
                            : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                        }`}
                      >
                        {active ? '✓ ' : '+ '}
                        {tag}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="pt-4 border-t border-slate-200 flex items-center justify-between">
                <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={editingGround.isActive}
                    onChange={(e) =>
                      setEditingGround({ ...editingGround, isActive: e.target.checked })
                    }
                    className="rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                  <span>Ground Active for Public Bookings</span>
                </label>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setIsModalOpen(false)}
                    className="px-4 py-2 rounded-xl border border-slate-300 text-slate-700 text-xs font-semibold hover:bg-slate-100"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-5 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold shadow-sm"
                  >
                    Save Ground Config
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default TurfBoxGroundSettingsView;
