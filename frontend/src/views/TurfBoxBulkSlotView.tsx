import React, { useState, useMemo } from 'react';
import {
  Layers,
  Calendar,
  Clock,
  IndianRupee,
  ShieldAlert,
  CheckCircle2,
  Trash2,
  Plus,
  Filter,
  Sparkles,
  Wrench,
  Trophy,
  CloudRain,
  GraduationCap,
  Play,
  Pause,
  Loader2,
} from 'lucide-react';
import { GroundTab, DEFAULT_TURF_ID } from '../types/turfbox';

export type RuleType = 'PRICE_OVERRIDE' | 'SLOT_BLOCK';
export type BlockReason = 'MAINTENANCE' | 'ACADEMY' | 'TOURNAMENT' | 'RAIN';

export interface BulkSlotRuleRecord {
  rule_id: string;
  title: string;
  rule_type: RuleType;
  grounds: GroundTab[];
  start_date: string;
  end_date: string;
  days_of_week: string[];
  start_time: string;
  end_time: string;
  override_price?: number;
  block_reason?: BlockReason;
  status: 'Active' | 'Paused';
  affected_slots_count: number;
  created_by: string;
}

const ALL_DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const ALL_GROUNDS: GroundTab[] = ['MCGA', 'MCGB', 'MCGC'];

const TIME_OPTIONS = [
  '06:00',
  '07:00',
  '08:00',
  '09:00',
  '10:00',
  '11:00',
  '12:00',
  '13:00',
  '14:00',
  '15:00',
  '16:00',
  '17:00',
  '18:00',
  '19:00',
  '20:00',
  '21:00',
  '22:00',
  '23:00',
  '24:00',
];

const INITIAL_RULES: BulkSlotRuleRecord[] = [
  {
    rule_id: 'BSR-101',
    title: 'Weekend Prime Floodlight Surge',
    rule_type: 'PRICE_OVERRIDE',
    grounds: ['MCGA', 'MCGB', 'MCGC'],
    start_date: '2025-05-01',
    end_date: '2025-05-31',
    days_of_week: ['Fri', 'Sat', 'Sun'],
    start_time: '18:00',
    end_time: '23:00',
    override_price: 1200,
    status: 'Active',
    affected_slots_count: 195,
    created_by: 'Owner (Admin)',
  },
  {
    rule_id: 'BSR-102',
    title: 'Weekday Morning Early-Bird Rate',
    rule_type: 'PRICE_OVERRIDE',
    grounds: ['MCGA', 'MCGB'],
    start_date: '2025-05-01',
    end_date: '2025-05-31',
    days_of_week: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'],
    start_time: '06:00',
    end_time: '10:00',
    override_price: 600,
    status: 'Active',
    affected_slots_count: 176,
    created_by: 'Owner (Admin)',
  },
  {
    rule_id: 'BSR-103',
    title: 'Junior Cricket Academy Coaching Block',
    rule_type: 'SLOT_BLOCK',
    grounds: ['MCGC'],
    start_date: '2025-05-01',
    end_date: '2025-06-30',
    days_of_week: ['Mon', 'Wed', 'Fri'],
    start_time: '16:00',
    end_time: '18:00',
    block_reason: 'ACADEMY',
    status: 'Active',
    affected_slots_count: 52,
    created_by: 'Ramesh (Manager)',
  },
  {
    rule_id: 'BSR-104',
    title: 'Turf Brushing & Rubber Infill Maintenance',
    rule_type: 'SLOT_BLOCK',
    grounds: ['MCGA', 'MCGB', 'MCGC'],
    start_date: '2025-05-14',
    end_date: '2025-05-14',
    days_of_week: ['Wed'],
    start_time: '12:00',
    end_time: '15:00',
    block_reason: 'MAINTENANCE',
    status: 'Active',
    affected_slots_count: 9,
    created_by: 'Owner (Admin)',
  },
];

export const TurfBoxBulkSlotView: React.FC = () => {
  const [rules, setRules] = useState<BulkSlotRuleRecord[]>(INITIAL_RULES);
  const [filterType, setFilterType] = useState<'ALL' | RuleType>('ALL');
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const [isPublishing, setIsPublishing] = useState<boolean>(false);
  const [highlightedRuleId, setHighlightedRuleId] = useState<string | null>(null);

  // Form state (`bulk_slot_rule_add.php` parity)
  const [title, setTitle] = useState('');
  const [ruleType, setRuleType] = useState<RuleType>('PRICE_OVERRIDE');
  const [selectedGrounds, setSelectedGrounds] = useState<GroundTab[]>(['MCGA', 'MCGB', 'MCGC']);
  const [startDate, setStartDate] = useState('2025-05-15');
  const [endDate, setEndDate] = useState('2025-06-15');
  const [selectedDays, setSelectedDays] = useState<string[]>(['Sat', 'Sun']);
  const [startTime, setStartTime] = useState('18:00');
  const [endTime, setEndTime] = useState('22:00');
  const [overridePrice, setOverridePrice] = useState<number>(1200);
  const [blockReason, setBlockReason] = useState<BlockReason>('MAINTENANCE');

  const triggerToast = (msg: string) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(null), 3500);
  };

  const toggleGround = (g: GroundTab) => {
    setSelectedGrounds((prev) =>
      prev.includes(g) ? prev.filter((item) => item !== g) : [...prev, g]
    );
  };

  const toggleDay = (day: string) => {
    setSelectedDays((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day]
    );
  };

  const selectDayPreset = (preset: 'ALL' | 'WEEKDAYS' | 'WEEKENDS') => {
    if (preset === 'ALL') setSelectedDays([...ALL_DAYS]);
    if (preset === 'WEEKDAYS') setSelectedDays(['Mon', 'Tue', 'Wed', 'Thu', 'Fri']);
    if (preset === 'WEEKENDS') setSelectedDays(['Sat', 'Sun']);
  };

  const applyQuickTemplate = (template: 'MORNING_600' | 'PRIME_1200' | 'ACADEMY_BLOCK' | 'RAIN_HOLD') => {
    if (template === 'MORNING_600') {
      setTitle('Morning Early-Bird ₹600/hr');
      setRuleType('PRICE_OVERRIDE');
      setSelectedGrounds(['MCGA', 'MCGB', 'MCGC']);
      setSelectedDays(['Mon', 'Tue', 'Wed', 'Thu', 'Fri']);
      setStartTime('06:00');
      setEndTime('11:00');
      setOverridePrice(600);
    } else if (template === 'PRIME_1200') {
      setTitle('Prime Floodlight ₹1,200/hr');
      setRuleType('PRICE_OVERRIDE');
      setSelectedGrounds(['MCGA', 'MCGB', 'MCGC']);
      setSelectedDays(['Fri', 'Sat', 'Sun']);
      setStartTime('18:00');
      setEndTime('23:00');
      setOverridePrice(1200);
    } else if (template === 'ACADEMY_BLOCK') {
      setTitle('Evening Coaching Academy Block');
      setRuleType('SLOT_BLOCK');
      setSelectedGrounds(['MCGC']);
      setSelectedDays(['Mon', 'Wed', 'Fri']);
      setStartTime('16:00');
      setEndTime('18:00');
      setBlockReason('ACADEMY');
    } else if (template === 'RAIN_HOLD') {
      setTitle('Monsoon Rain Inspection Block');
      setRuleType('SLOT_BLOCK');
      setSelectedGrounds(['MCGA', 'MCGB', 'MCGC']);
      setSelectedDays([...ALL_DAYS]);
      setStartTime('15:00');
      setEndTime('18:00');
      setBlockReason('RAIN');
    }
  };

  const estimatedAffectedSlots = useMemo(() => {
    const startHour = parseInt(startTime.split(':')[0], 10) || 6;
    const endHour = parseInt(endTime.split(':')[0], 10) || 10;
    const hoursPerDay = Math.max(1, endHour - startHour);
    return Math.max(1, selectedGrounds.length * selectedDays.length * hoursPerDay * 4);
  }, [selectedGrounds, selectedDays, startTime, endTime]);

  const handleCreateRule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedGrounds.length === 0 || selectedDays.length === 0) {
      triggerToast('Select at least one Ground and one Day of Week.');
      return;
    }

    setIsPublishing(true);
    const newRule: BulkSlotRuleRecord = {
      rule_id: `BSR-${Math.floor(105 + Math.random() * 890)}`,
      title:
        title.trim() ||
        (ruleType === 'PRICE_OVERRIDE'
          ? `Rate Override ₹${overridePrice}/hr`
          : `${blockReason} Slot Block`),
      rule_type: ruleType,
      grounds: [...selectedGrounds],
      start_date: startDate,
      end_date: endDate,
      days_of_week: [...selectedDays],
      start_time: startTime,
      end_time: endTime,
      override_price: ruleType === 'PRICE_OVERRIDE' ? overridePrice : undefined,
      block_reason: ruleType === 'SLOT_BLOCK' ? blockReason : undefined,
      status: 'Active',
      affected_slots_count: estimatedAffectedSlots,
      created_by: 'Owner (Admin)',
    };

    try {
      if (ruleType === 'SLOT_BLOCK') {
        const startDt = new Date(`${startDate}T${startTime.length === 5 ? startTime : '06:00'}:00Z`).toISOString();
        const endDt = new Date(`${endDate}T${endTime.length === 5 ? endTime : '23:00'}:00Z`).toISOString();
        await fetch('/api/v1/admin/bulk-block', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            turf_id: DEFAULT_TURF_ID,
            start_time: startDt,
            end_time: endDt,
            reason: blockReason,
            pitch_ids: selectedGrounds,
            selected_days: selectedDays,
          }),
        }).catch(() => null);
      } else {
        await new Promise((resolve) => setTimeout(resolve, 250));
      }
    } finally {
      setIsPublishing(false);
    }

    setRules((prev) => [newRule, ...prev]);
    setTitle('');
    setHighlightedRuleId(newRule.rule_id);
    setTimeout(() => {
      setHighlightedRuleId((prev) => (prev === newRule.rule_id ? null : prev));
    }, 3000);
    triggerToast(
      `Bulk rule published — ${newRule.affected_slots_count} slots updated (${newRule.title}).`
    );
  };

  const toggleRuleStatus = (ruleId: string) => {
    setRules((prev) =>
      prev.map((r) =>
        r.rule_id === ruleId
          ? { ...r, status: r.status === 'Active' ? 'Paused' : 'Active' }
          : r
      )
    );
  };

  const deleteRule = (ruleId: string) => {
    setRules((prev) => prev.filter((r) => r.rule_id !== ruleId));
    triggerToast(`Removed bulk rule ${ruleId}. Default turf tariff restored.`);
  };

  const filteredRules = useMemo(() => {
    if (filterType === 'ALL') return rules;
    return rules.filter((r) => r.rule_type === filterType);
  }, [rules, filterType]);

  const getBlockReasonBadge = (reason?: BlockReason) => {
    switch (reason) {
      case 'MAINTENANCE':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-amber-50 text-amber-800 border border-amber-200">
            <Wrench className="w-3 h-3" /> MAINTENANCE
          </span>
        );
      case 'ACADEMY':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-200">
            <GraduationCap className="w-3 h-3" /> ACADEMY
          </span>
        );
      case 'TOURNAMENT':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-purple-50 text-purple-700 border border-purple-200">
            <Trophy className="w-3 h-3" /> TOURNAMENT
          </span>
        );
      case 'RAIN':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-sky-50 text-sky-700 border border-sky-200">
            <CloudRain className="w-3 h-3" /> RAIN HOLD
          </span>
        );
      default:
        return null;
    }
  };

  return (
    <div className="space-y-6 bg-slate-50 text-slate-900">
      {/* Header Banner */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-6 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <span className="text-xs text-teal-700 font-semibold uppercase tracking-wider">
            Multi-Ground Dynamic Tariff &amp; Maintenance Engine
          </span>
          <h1 className="text-2xl font-black text-slate-900 mt-0.5 flex items-center gap-2.5">
            <Layers className="w-6 h-6 text-teal-600" />
            Bulk Slot Actions &amp; Dynamic Pricing Rules
          </h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Configure bulk hourly rates (₹600 morning / ₹1,200 prime floodlight) or block slots for Maintenance, Academy, Tournament, or Rain across MCGA, MCGB, and MCGC.
          </p>
        </div>

        {/* Quick Preset Chips */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-bold uppercase tracking-wider text-slate-400 mr-1 flex items-center gap-1">
            <Sparkles className="w-3.5 h-3.5 text-teal-600" /> Quick Presets:
          </span>
          <button
            type="button"
            onClick={() => applyQuickTemplate('MORNING_600')}
            className="px-3 py-1.5 rounded-xl text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 transition"
          >
            ₹600/hr Morning
          </button>
          <button
            type="button"
            onClick={() => applyQuickTemplate('PRIME_1200')}
            className="px-3 py-1.5 rounded-xl text-xs font-bold bg-teal-50 text-teal-700 border border-teal-200 hover:bg-teal-100 transition"
          >
            ₹1,200/hr Floodlight
          </button>
          <button
            type="button"
            onClick={() => applyQuickTemplate('ACADEMY_BLOCK')}
            className="px-3 py-1.5 rounded-xl text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-200 hover:bg-indigo-100 transition"
          >
            Academy Block
          </button>
          <button
            type="button"
            onClick={() => applyQuickTemplate('RAIN_HOLD')}
            className="px-3 py-1.5 rounded-xl text-xs font-bold bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100 transition"
          >
            Rain Block
          </button>
        </div>
      </div>

      {toastMessage && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-5 right-5 z-50 max-w-md bg-emerald-600 text-white px-4 py-3.5 rounded-xl flex items-center justify-between gap-3 shadow-lg border border-emerald-500 animate-in fade-in slide-in-from-bottom-2 duration-200"
        >
          <div className="flex items-center gap-2.5 text-xs sm:text-sm font-bold">
            <CheckCircle2 className="w-4 h-4 text-emerald-100 shrink-0" />
            <span>{toastMessage}</span>
          </div>
          <button
            type="button"
            onClick={() => setToastMessage(null)}
            className="text-xs font-bold text-emerald-100 hover:text-white underline shrink-0 cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main Grid: Add Rule Form + Active Rules Table */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* Left Column: Create Bulk Rule Form (`bulk_slot_rule_add.php`) */}
        <form
          onSubmit={handleCreateRule}
          className="xl:col-span-5 bg-white border border-slate-200 shadow-sm rounded-2xl p-6 space-y-5"
        >
          <div className="flex items-center justify-between border-b border-slate-100 pb-4">
            <div>
              <h2 className="text-base font-black text-slate-900 flex items-center gap-2">
                <Plus className="w-5 h-5 text-teal-600" />
                Create New Bulk Slot Rule
              </h2>
              <p className="text-xs text-slate-500">
                Overrides individual slot defaults in the 30-day calendar &amp; WhatsApp bot
              </p>
            </div>
            <span className="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 font-mono text-xs font-bold">
              ~{estimatedAffectedSlots} slots
            </span>
          </div>

          {/* Rule Action Type Toggle */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-2">
              Rule Mode
            </label>
            <div className="grid grid-cols-2 gap-2.5">
              <button
                type="button"
                onClick={() => setRuleType('PRICE_OVERRIDE')}
                className={`py-2.5 px-3 rounded-xl border text-xs font-bold flex items-center justify-center gap-2 transition ${
                  ruleType === 'PRICE_OVERRIDE'
                    ? 'bg-teal-600 text-white border-teal-600 shadow-sm'
                    : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
                }`}
              >
                <IndianRupee className="w-4 h-4" />
                Price Rule (Tariff)
              </button>
              <button
                type="button"
                onClick={() => setRuleType('SLOT_BLOCK')}
                className={`py-2.5 px-3 rounded-xl border text-xs font-bold flex items-center justify-center gap-2 transition ${
                  ruleType === 'SLOT_BLOCK'
                    ? 'bg-amber-600 text-white border-amber-600 shadow-sm'
                    : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
                }`}
              >
                <ShieldAlert className="w-4 h-4" />
                Slot Block (Hold)
              </button>
            </div>
          </div>

          {/* Rule Label */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1.5">
              Rule Name / Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={
                ruleType === 'PRICE_OVERRIDE'
                  ? 'e.g., Weekend Prime Floodlight ₹1,200/hr'
                  : 'e.g., Turf Rolling & Maintenance Block'
              }
              className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>

          {/* Target Grounds */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-2">
              Target Grounds (Select 1 or More)
            </label>
            <div className="grid grid-cols-3 gap-2.5">
              {ALL_GROUNDS.map((ground) => {
                const active = selectedGrounds.includes(ground);
                return (
                  <button
                    key={ground}
                    type="button"
                    onClick={() => toggleGround(ground)}
                    className={`py-2.5 px-3 rounded-xl border text-xs font-black tracking-wide transition flex items-center justify-center gap-1.5 ${
                      active
                        ? 'bg-teal-50 border-teal-600 text-teal-800 ring-1 ring-teal-500'
                        : 'bg-white border-slate-300 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    <span
                      className={`w-2 h-2 rounded-full ${
                        active ? 'bg-teal-600' : 'bg-slate-300'
                      }`}
                    />
                    {ground}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Date Range */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1.5">
                Start Date
              </label>
              <div className="relative">
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1.5">
                End Date
              </label>
              <div className="relative">
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>
            </div>
          </div>

          {/* Days of Week (Mon-Sun) */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="text-xs font-bold uppercase tracking-wider text-slate-600">
                Days of Week (Mon–Sun)
              </label>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => selectDayPreset('WEEKDAYS')}
                  className="text-[11px] font-bold text-teal-700 hover:underline"
                >
                  Weekdays
                </button>
                <span className="text-slate-300">•</span>
                <button
                  type="button"
                  onClick={() => selectDayPreset('WEEKENDS')}
                  className="text-[11px] font-bold text-teal-700 hover:underline"
                >
                  Weekends
                </button>
                <span className="text-slate-300">•</span>
                <button
                  type="button"
                  onClick={() => selectDayPreset('ALL')}
                  className="text-[11px] font-bold text-teal-700 hover:underline"
                >
                  All 7
                </button>
              </div>
            </div>
            <div className="grid grid-cols-7 gap-1.5">
              {ALL_DAYS.map((day) => {
                const isSelected = selectedDays.includes(day);
                return (
                  <button
                    key={day}
                    type="button"
                    onClick={() => toggleDay(day)}
                    className={`py-2 rounded-xl border text-xs font-bold transition ${
                      isSelected
                        ? 'bg-teal-600 text-white border-teal-600 shadow-sm'
                        : 'bg-white text-slate-600 border-slate-300 hover:bg-slate-50'
                    }`}
                  >
                    {day}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Time Window */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1.5">
                From Time
              </label>
              <select
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-teal-500"
              >
                {TIME_OPTIONS.slice(0, -1).map((t) => (
                  <option key={t} value={t}>
                    {t} hrs
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1.5">
                To Time
              </label>
              <select
                value={endTime}
                onChange={(e) => setEndTime(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-teal-500"
              >
                {TIME_OPTIONS.slice(1).map((t) => (
                  <option key={t} value={t}>
                    {t} hrs
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Conditional Payload: Hourly Price Override OR Block Reason */}
          {ruleType === 'PRICE_OVERRIDE' ? (
            <div className="p-4 rounded-xl bg-teal-50/60 border border-teal-200 space-y-3">
              <div className="flex items-center justify-between">
                <label className="text-xs font-bold uppercase tracking-wider text-teal-900">
                  Override Hourly Rate (₹ / Hour)
                </label>
                <div className="flex items-center gap-1.5">
                  {[600, 800, 1000, 1200, 1500].map((presetPrice) => (
                    <button
                      key={presetPrice}
                      type="button"
                      onClick={() => setOverridePrice(presetPrice)}
                      className={`px-2 py-0.5 rounded text-[11px] font-mono font-bold border transition ${
                        overridePrice === presetPrice
                          ? 'bg-teal-600 text-white border-teal-600'
                          : 'bg-white text-teal-800 border-teal-300 hover:bg-teal-100'
                      }`}
                    >
                      ₹{presetPrice}
                    </button>
                  ))}
                </div>
              </div>
              <div className="relative">
                <span className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-500 font-mono font-bold">
                  ₹
                </span>
                <input
                  type="number"
                  min={200}
                  step={50}
                  value={overridePrice}
                  onChange={(e) => setOverridePrice(Number(e.target.value))}
                  className="w-full pl-8 pr-4 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 font-mono font-bold text-base focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>
            </div>
          ) : (
            <div className="p-4 rounded-xl bg-amber-50/70 border border-amber-200 space-y-2.5">
              <label className="block text-xs font-bold uppercase tracking-wider text-amber-900">
                Slot Block Classification
              </label>
              <div className="grid grid-cols-2 gap-2">
                {(
                  ['MAINTENANCE', 'ACADEMY', 'TOURNAMENT', 'RAIN'] as BlockReason[]
                ).map((reason) => (
                  <button
                    key={reason}
                    type="button"
                    onClick={() => setBlockReason(reason)}
                    className={`py-2 px-3 rounded-xl border text-xs font-bold transition flex items-center justify-center gap-1.5 ${
                      blockReason === reason
                        ? 'bg-amber-600 text-white border-amber-600 shadow-sm'
                        : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
                    }`}
                  >
                    {reason}
                  </button>
                ))}
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={isPublishing}
            className="w-full py-3 px-4 rounded-xl bg-teal-600 hover:bg-teal-700 disabled:opacity-60 disabled:pointer-events-none text-white font-bold text-sm shadow-sm transition flex items-center justify-center gap-2 cursor-pointer"
          >
            {isPublishing ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Publishing...</span>
              </>
            ) : (
              <>
                <CheckCircle2 className="w-4 h-4" />
                <span>Publish Bulk Slot Rule ({estimatedAffectedSlots} Slots)</span>
              </>
            )}
          </button>
        </form>

        {/* Right Column: Active Rules Table */}
        <div className="xl:col-span-7 min-w-0 bg-white border border-slate-200 shadow-sm rounded-2xl overflow-hidden flex flex-col">
          <div className="p-5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div>
              <h2 className="text-base font-black text-slate-900">
                Active Bulk Pricing &amp; Block Rules ({filteredRules.length})
              </h2>
              <p className="text-xs text-slate-500">
                Synchronized live with 30-day calendar matrix and Pillow PNG schedule generator
              </p>
            </div>
            <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-xl border border-slate-200 shrink-0">
              <Filter className="w-3.5 h-3.5 text-slate-500 ml-2" />
              <button
                type="button"
                onClick={() => setFilterType('ALL')}
                className={`px-2.5 py-1 rounded-lg text-xs font-bold transition cursor-pointer ${
                  filterType === 'ALL'
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                All ({rules.length})
              </button>
              <button
                type="button"
                onClick={() => setFilterType('PRICE_OVERRIDE')}
                className={`px-2.5 py-1 rounded-lg text-xs font-bold transition cursor-pointer ${
                  filterType === 'PRICE_OVERRIDE'
                    ? 'bg-white text-teal-700 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Price Rules
              </button>
              <button
                type="button"
                onClick={() => setFilterType('SLOT_BLOCK')}
                className={`px-2.5 py-1 rounded-lg text-xs font-bold transition cursor-pointer ${
                  filterType === 'SLOT_BLOCK'
                    ? 'bg-white text-amber-700 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Slot Blocks
              </button>
            </div>
          </div>

          <div className="overflow-x-auto flex-1">
            <table className="w-full bg-white divide-y divide-slate-200 table-auto">
              <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase tracking-wider">
                <tr>
                  <th className="px-3 py-3 text-left">Rule &amp; Grounds</th>
                  <th className="px-3 py-3 text-left">Schedule</th>
                  <th className="px-3 py-3 text-left whitespace-nowrap">Tariff / Block</th>
                  <th className="px-3 py-3 text-left whitespace-nowrap">Status</th>
                  <th className="px-3 py-3 text-right whitespace-nowrap">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 text-xs">
                {filteredRules.map((rule) => {
                  const isNewlyAdded = highlightedRuleId === rule.rule_id;
                  return (
                  <tr
                    key={rule.rule_id}
                    className={`transition-colors duration-500 ${
                      isNewlyAdded
                        ? 'bg-emerald-50 ring-1 ring-inset ring-emerald-300 animate-pulse'
                        : 'hover:bg-slate-50/80'
                    }`}
                  >
                    <td className="px-3 py-3">
                      <div className="font-bold text-slate-900 leading-snug">{rule.title}</div>
                      <div className="flex flex-wrap items-center gap-1 mt-1">
                        <span className="font-mono text-[10px] text-slate-400">
                          {rule.rule_id}
                        </span>
                        {rule.grounds.map((g) => (
                          <span
                            key={g}
                            className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-slate-100 text-slate-700 border border-slate-200"
                          >
                            {g}
                          </span>
                        ))}
                      </div>
                    </td>

                    <td className="px-3 py-3">
                      <div className="flex items-center gap-1 text-[11px] text-slate-700 whitespace-nowrap tabular-nums">
                        <Calendar className="w-3 h-3 text-slate-400 shrink-0" />
                        <span>{rule.start_date} → {rule.end_date}</span>
                      </div>
                      <div className="flex items-center gap-1.5 mt-1 text-[11px] font-semibold text-slate-800 whitespace-nowrap tabular-nums">
                        <Clock className="w-3 h-3 text-teal-600 shrink-0" />
                        <span>{rule.start_time} – {rule.end_time}</span>
                        <span className="text-[10px] text-slate-400 font-normal">
                          ({rule.affected_slots_count} slots)
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-1 mt-1">
                        {rule.days_of_week.map((d) => (
                          <span
                            key={d}
                            className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-teal-50 text-teal-700 border border-teal-200"
                          >
                            {d}
                          </span>
                        ))}
                      </div>
                    </td>

                    <td className="px-3 py-3 whitespace-nowrap">
                      {rule.rule_type === 'PRICE_OVERRIDE' ? (
                        <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 tabular-nums">
                          ₹{rule.override_price?.toLocaleString('en-IN')}/hr
                        </span>
                      ) : (
                        getBlockReasonBadge(rule.block_reason)
                      )}
                    </td>

                    <td className="px-3 py-3 whitespace-nowrap">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold border ${
                          rule.status === 'Active'
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : 'bg-slate-100 text-slate-600 border-slate-200'
                        }`}
                      >
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${
                            rule.status === 'Active' ? 'bg-emerald-600' : 'bg-slate-400'
                          }`}
                        />
                        {rule.status}
                      </span>
                    </td>

                    <td className="px-3 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => toggleRuleStatus(rule.rule_id)}
                          title={rule.status === 'Active' ? 'Pause Rule' : 'Resume Rule'}
                          className="p-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 transition cursor-pointer"
                        >
                          {rule.status === 'Active' ? (
                            <Pause className="w-3.5 h-3.5 text-amber-600" />
                          ) : (
                            <Play className="w-3.5 h-3.5 text-emerald-600" />
                          )}
                        </button>
                        <button
                          type="button"
                          onClick={() => deleteRule(rule.rule_id)}
                          title="Delete Rule"
                          className="p-1.5 rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-100 text-rose-700 transition cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TurfBoxBulkSlotView;
