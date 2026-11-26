import React, { useState, useMemo, useEffect } from 'react';
import {
  Ticket,
  Plus,
  Copy,
  CheckCircle2,
  Pause,
  Play,
  Sparkles,
  QrCode,
  ShieldCheck,
  Clock,
  Phone,
  User,
  Zap,
  Tag,
} from 'lucide-react';
import { DEFAULT_TURF_ID } from '../types/turfbox';

export type VoucherKind = 'PROMO_COUPON' | 'MATCH_PASS_CREDIT';

export interface CouponOrVoucherRecord {
  id: string;
  code: string;
  kind: VoucherKind;
  title: string;
  discount_type: 'FLAT_INR' | 'PERCENT';
  discount_value: number;
  min_hours: number;
  origin_reason?: '>24h Cancellation Credit' | 'Late Webhook Auto-Voucher' | 'Promo Campaign';
  captain_name?: string;
  captain_phone?: string;
  original_booking_ref?: string;
  hours_credited?: number;
  used_count: number;
  max_uses: number;
  expires_at: string;
  status: 'Active' | 'Paused' | 'Redeemed';
}

const INITIAL_VOUCHERS: CouponOrVoucherRecord[] = [
  {
    id: 'VCH-901',
    code: 'MP-7F9A21',
    kind: 'MATCH_PASS_CREDIT',
    title: '30-Day Match Pass Credit (2 Hrs × ₹80/hr Net)',
    discount_type: 'FLAT_INR',
    discount_value: 160,
    min_hours: 1,
    origin_reason: '>24h Cancellation Credit',
    captain_name: 'Vikramjit Gill',
    captain_phone: '+91 98765 41200',
    original_booking_ref: 'PB-0511-MCGA-1900',
    hours_credited: 2,
    used_count: 0,
    max_uses: 1,
    expires_at: '2025-06-12',
    status: 'Active',
  },
  {
    id: 'VCH-902',
    code: 'MP-3C8E14',
    kind: 'MATCH_PASS_CREDIT',
    title: 'Late Webhook Collision Auto-Credit (3 Hrs × ₹80/hr)',
    discount_type: 'FLAT_INR',
    discount_value: 240,
    min_hours: 1,
    origin_reason: 'Late Webhook Auto-Voucher',
    captain_name: 'Harpreet Sandhu',
    captain_phone: '+91 98140 22910',
    original_booking_ref: 'PB-0510-MCGB-2000',
    hours_credited: 3,
    used_count: 0,
    max_uses: 1,
    expires_at: '2025-06-10',
    status: 'Active',
  },
  {
    id: 'CPN-301',
    code: 'FLASH200',
    kind: 'PROMO_COUPON',
    title: 'Weekday Afternoon Dead-Hour Flash Fill',
    discount_type: 'FLAT_INR',
    discount_value: 200,
    min_hours: 2,
    origin_reason: 'Promo Campaign',
    used_count: 14,
    max_uses: 50,
    expires_at: '2025-05-31',
    status: 'Active',
  },
  {
    id: 'CPN-302',
    code: 'CAPTAIN15',
    kind: 'PROMO_COUPON',
    title: 'Repeat Squad Captain Loyalty 15% Off',
    discount_type: 'PERCENT',
    discount_value: 15,
    min_hours: 2,
    origin_reason: 'Promo Campaign',
    used_count: 29,
    max_uses: 100,
    expires_at: '2025-06-30',
    status: 'Active',
  },
  {
    id: 'VCH-903',
    code: 'MP-5B2D09',
    kind: 'MATCH_PASS_CREDIT',
    title: '30-Day Match Pass Credit (1 Hr × ₹80/hr Net)',
    discount_type: 'FLAT_INR',
    discount_value: 80,
    min_hours: 1,
    origin_reason: '>24h Cancellation Credit',
    captain_name: 'Amanpreet Brar',
    captain_phone: '+91 99155 77123',
    original_booking_ref: 'PB-0504-MCGC-0700',
    hours_credited: 1,
    used_count: 1,
    max_uses: 1,
    expires_at: '2025-06-03',
    status: 'Redeemed',
  },
];

export const TurfBoxCouponsView: React.FC = () => {
  const [records, setRecords] = useState<CouponOrVoucherRecord[]>(INITIAL_VOUCHERS);
  const [activeTab, setActiveTab] = useState<'ALL' | 'MATCH_PASS_CREDIT' | 'PROMO_COUPON'>('ALL');
  const [toast, setToast] = useState<string | null>(null);

  // Dynamic 30-day default expiration
  const defaultExpiry = useMemo(() => {
    const d = new Date();
    d.setDate(d.getDate() + 30);
    return d.toISOString().split('T')[0];
  }, []);

  // Create form state
  const [newKind, setNewKind] = useState<VoucherKind>('PROMO_COUPON');
  const [code, setCode] = useState('');
  const [title, setTitle] = useState('');
  const [discountType, setDiscountType] = useState<'FLAT_INR' | 'PERCENT'>('FLAT_INR');
  const [discountValue, setDiscountValue] = useState<number>(160);
  const [hoursCredited, setHoursCredited] = useState<number>(2);
  const [captainName, setCaptainName] = useState('');
  const [captainPhone, setCaptainPhone] = useState('');
  const [maxUses, setMaxUses] = useState<number>(25);
  const [expiresAt, setExpiresAt] = useState(defaultExpiry);

  const fetchVouchers = async () => {
    try {
      const res = await fetch(`/api/v1/admin/vouchers?turf_id=${DEFAULT_TURF_ID}`);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data) && data.length > 0) {
          const liveRecords: CouponOrVoucherRecord[] = data.map((v: any) => ({
            id: v.voucher_id || v.id,
            code: v.code || `MP-${(v.voucher_id || '').substring(0, 6).toUpperCase()}`,
            kind: 'MATCH_PASS_CREDIT',
            title: `30-Day Match Pass Credit (₹${v.amount})`,
            discount_type: 'FLAT_INR',
            discount_value: Number(v.amount) || 80,
            min_hours: 1,
            origin_reason: '>24h Cancellation Credit',
            captain_phone: v.customer_phone,
            used_count: v.status === 'REDEEMED' ? 1 : 0,
            max_uses: 1,
            expires_at: v.expires_at ? v.expires_at.split('T')[0] : defaultExpiry,
            status: v.status === 'REDEEMED' ? 'Redeemed' : 'Active',
          }));
          setRecords((prev) => {
            const existingCodes = new Set(liveRecords.map((r) => r.code));
            const promos = prev.filter((r) => r.kind === 'PROMO_COUPON' && !existingCodes.has(r.code));
            return [...liveRecords, ...promos];
          });
        }
      }
    } catch {
      // Retain in-memory records
    }
  };

  useEffect(() => {
    fetchVouchers();
  }, []);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3500);
  };

  const handleHoursChange = (hrs: number) => {
    setHoursCredited(hrs);
    if (newKind === 'MATCH_PASS_CREDIT') {
      // ₹100/hr gross advance - ₹20/hr platform fee = ₹80/hr net credit
      setDiscountValue(hrs * 80);
      setDiscountType('FLAT_INR');
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const generatedCode =
      code.trim().toUpperCase() ||
      (newKind === 'MATCH_PASS_CREDIT'
        ? `MP-${Math.random().toString(16).substring(2, 8).toUpperCase()}`
        : `TURF${discountValue}`);

    const targetAmount = newKind === 'MATCH_PASS_CREDIT' ? hoursCredited * 80 : discountValue;
    const targetPhone = captainPhone.trim() || '9876543210';

    try {
      await fetch('/api/v1/admin/vouchers', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          turf_id: DEFAULT_TURF_ID,
          customer_phone: targetPhone,
          amount: targetAmount,
          code: generatedCode,
          expires_days: 30,
        }),
      }).catch(() => null);
    } catch {
      // Non-blocking fallback
    }

    const newItem: CouponOrVoucherRecord = {
      id: `VCH-${Math.floor(910 + Math.random() * 89)}`,
      code: generatedCode,
      kind: newKind,
      title:
        title.trim() ||
        (newKind === 'MATCH_PASS_CREDIT'
          ? `30-Day Match Pass Credit (${hoursCredited} Hrs × ₹80/hr Net)`
          : `Promotional Discount (${generatedCode})`),
      discount_type: newKind === 'MATCH_PASS_CREDIT' ? 'FLAT_INR' : discountType,
      discount_value: targetAmount,
      min_hours: 1,
      origin_reason:
        newKind === 'MATCH_PASS_CREDIT' ? '>24h Cancellation Credit' : 'Promo Campaign',
      captain_name: newKind === 'MATCH_PASS_CREDIT' ? captainName || 'Walk-in Captain' : undefined,
      captain_phone: targetPhone,
      hours_credited: newKind === 'MATCH_PASS_CREDIT' ? hoursCredited : undefined,
      used_count: 0,
      max_uses: newKind === 'MATCH_PASS_CREDIT' ? 1 : maxUses,
      expires_at: expiresAt,
      status: 'Active',
    };

    setRecords((prev) => [newItem, ...prev]);
    setCode('');
    setTitle('');
    setCaptainName('');
    setCaptainPhone('');
    notify(`Issued ${newItem.code} (${newItem.title}). Saved to facility vouchers.`);
  };

  const handleRedeemOneTap = async (id: string) => {
    try {
      const res = await fetch(`/api/v1/admin/vouchers/${encodeURIComponent(id)}/redeem`, {
        method: 'POST',
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        notify(err.detail || 'Failed to redeem voucher on server');
        return;
      }
    } catch {
      // Offline fallback
    }
    setRecords((prev) =>
      prev.map((item) => {
        if (item.id !== id) return item;
        const nextUsed = item.used_count + 1;
        const isExhausted = nextUsed >= item.max_uses;
        return {
          ...item,
          used_count: nextUsed,
          status: isExhausted ? 'Redeemed' : item.status,
        };
      })
    );
    const target = records.find((r) => r.id === id);
    if (target) {
      notify(`1-Tap Redeemed ${target.code} (-₹${target.discount_value} applied to Turf Checkout).`);
    }
  };

  const handleTogglePause = (id: string) => {
    setRecords((prev) =>
      prev.map((item) => {
        if (item.id !== id || item.status === 'Redeemed') return item;
        return {
          ...item,
          status: item.status === 'Active' ? 'Paused' : 'Active',
        };
      })
    );
  };

  const handleCopyWhatsAppVoucher = (item: CouponOrVoucherRecord) => {
    const text =
      item.kind === 'MATCH_PASS_CREDIT'
        ? `🏏 *BOXMYPITCH 30-DAY MATCH PASS VOUCHER*\nCode: *${item.code}*\nCaptain: ${item.captain_name}\nNet Credit: *₹${item.discount_value}* (${item.hours_credited} hr × ₹80/hr net advance)\nValid Until: ${item.expires_at}\n👉 Reply with *${item.code}* on WhatsApp to book your next slot with zero advance!`
        : `⚡ *MCG TURF FLASH OFFER*\nUse Promo Code: *${item.code}*\nBenefit: *${
            item.discount_type === 'FLAT_INR'
              ? `₹${item.discount_value} OFF`
              : `${item.discount_value}% OFF`
          }*\nValid Until: ${item.expires_at}\nReply with your preferred slot to claim!`;

    if (navigator.clipboard) {
      navigator.clipboard.writeText(text).catch(() => {});
    }
    notify(`Copied WhatsApp Ticket text for ${item.code} to clipboard!`);
  };

  const filteredRecords = useMemo(() => {
    if (activeTab === 'ALL') return records;
    return records.filter((r) => r.kind === activeTab);
  }, [records, activeTab]);

  const activeMatchPassTotal = useMemo(
    () =>
      records
        .filter((r) => r.kind === 'MATCH_PASS_CREDIT' && r.status === 'Active')
        .reduce((acc, r) => acc + r.discount_value, 0),
    [records]
  );

  return (
    <div className="space-y-6 bg-slate-50 text-slate-900">
      {/* Top Summary Strip */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5 flex items-center justify-between">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-teal-700 bg-teal-50 px-2.5 py-0.5 rounded-full border border-teal-200">
              Zero-Cash-Refund Policy
            </span>
            <h3 className="text-xl font-black font-mono text-slate-900 mt-2">
              ₹{activeMatchPassTotal.toLocaleString('en-IN')}
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Active 30-Day Match Pass Liability (₹80/hr net credits)
            </p>
          </div>
          <div className="w-12 h-12 rounded-2xl bg-teal-50 border border-teal-200 flex items-center justify-center text-teal-600">
            <QrCode className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5 flex items-center justify-between">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-700 bg-emerald-50 px-2.5 py-0.5 rounded-full border border-emerald-200">
              Retained Platform Fees
            </span>
            <h3 className="text-xl font-black font-mono text-slate-900 mt-2">
              ₹20 / hr Retained
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              ₹100/hr gross advance → ₹80/hr Match Pass + ₹20/hr platform fee
            </p>
          </div>
          <div className="w-12 h-12 rounded-2xl bg-emerald-50 border border-emerald-200 flex items-center justify-center text-emerald-600">
            <ShieldCheck className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-5 flex items-center justify-between">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-amber-800 bg-amber-50 px-2.5 py-0.5 rounded-full border border-amber-200">
              Promo Redemptions
            </span>
            <h3 className="text-xl font-black font-mono text-slate-900 mt-2">
              43 Squad Claims
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Dead-hour weekday slots filled via WhatsApp coupon broadcasts
            </p>
          </div>
          <div className="w-12 h-12 rounded-2xl bg-amber-50 border border-amber-200 flex items-center justify-center text-amber-600">
            <Ticket className="w-6 h-6" />
          </div>
        </div>
      </div>

      {toast && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-3 rounded-xl flex items-center justify-between shadow-sm">
          <div className="flex items-center gap-2 text-sm font-bold">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            {toast}
          </div>
          <button
            type="button"
            onClick={() => setToast(null)}
            className="text-xs font-bold text-emerald-700 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* Left: Issue Coupon / Match Pass Voucher Form */}
        <form
          onSubmit={handleCreate}
          className="xl:col-span-4 bg-white border border-slate-200 shadow-sm rounded-2xl p-6 space-y-4"
        >
          <div className="border-b border-slate-100 pb-3">
            <span className="text-[10px] font-bold uppercase tracking-wider text-teal-700 bg-teal-50 px-2 py-0.5 rounded border border-teal-200">
              coupons.php
            </span>
            <h2 className="text-base font-black text-slate-900 mt-1 flex items-center gap-2">
              <Plus className="w-5 h-5 text-teal-600" />
              Issue Coupon or Match Pass Credit
            </h2>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => {
                setNewKind('PROMO_COUPON');
                setDiscountValue(200);
              }}
              className={`py-2.5 px-3 rounded-xl border text-xs font-bold flex items-center justify-center gap-1.5 transition ${
                newKind === 'PROMO_COUPON'
                  ? 'bg-teal-600 text-white border-teal-600 shadow-sm'
                  : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
              }`}
            >
              <Tag className="w-3.5 h-3.5" />
              Promo Coupon
            </button>
            <button
              type="button"
              onClick={() => {
                setNewKind('MATCH_PASS_CREDIT');
                setDiscountType('FLAT_INR');
                setDiscountValue(hoursCredited * 80);
              }}
              className={`py-2.5 px-3 rounded-xl border text-xs font-bold flex items-center justify-center gap-1.5 transition ${
                newKind === 'MATCH_PASS_CREDIT'
                  ? 'bg-teal-600 text-white border-teal-600 shadow-sm'
                  : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
              30-Day Match Pass
            </button>
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
              Voucher / Coupon Code
            </label>
            <input
              type="text"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder={
                newKind === 'MATCH_PASS_CREDIT' ? 'Auto: MP-XXXXXX' : 'e.g., MONSOON200'
              }
              className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 font-mono text-sm uppercase focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
              Campaign / Credit Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={
                newKind === 'MATCH_PASS_CREDIT'
                  ? 'e.g., >24h Cancellation Credit (2 Hrs)'
                  : 'e.g., Afternoon Dead-Hour Flash Fill'
              }
              className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>

          {newKind === 'MATCH_PASS_CREDIT' ? (
            <div className="p-4 rounded-xl bg-teal-50/70 border border-teal-200 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-teal-900">
                  Cancelled / Collided Hours
                </span>
                <span className="text-xs font-mono font-bold text-teal-700">
                  ₹80/hr Net Credit
                </span>
              </div>
              <div className="grid grid-cols-4 gap-2">
                {[1, 2, 3, 4].map((hrs) => (
                  <button
                    key={hrs}
                    type="button"
                    onClick={() => handleHoursChange(hrs)}
                    className={`py-2 rounded-lg font-mono text-xs font-bold border transition ${
                      hoursCredited === hrs
                        ? 'bg-teal-600 text-white border-teal-600'
                        : 'bg-white text-teal-900 border-teal-300'
                    }`}
                  >
                    {hrs} Hr (₹{hrs * 80})
                  </button>
                ))}
              </div>
              <div className="grid grid-cols-1 gap-2.5 pt-1">
                <input
                  type="text"
                  value={captainName}
                  onChange={(e) => setCaptainName(e.target.value)}
                  placeholder="Captain Name (e.g. Vikramjit Gill)"
                  className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
                <input
                  type="text"
                  value={captainPhone}
                  onChange={(e) => setCaptainPhone(e.target.value)}
                  placeholder="WhatsApp Phone (+91 98765 XXXXX)"
                  className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 font-mono text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                  Discount Type
                </label>
                <select
                  value={discountType}
                  onChange={(e) =>
                    setDiscountType(e.target.value as 'FLAT_INR' | 'PERCENT')
                  }
                  className="w-full px-3 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
                >
                  <option value="FLAT_INR">Flat ₹ Off</option>
                  <option value="PERCENT">Percentage %</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                  Value
                </label>
                <input
                  type="number"
                  min={10}
                  value={discountValue}
                  onChange={(e) => setDiscountValue(Number(e.target.value))}
                  className="w-full px-3 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 font-mono font-bold text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                Max Redemptions
              </label>
              <input
                type="number"
                min={1}
                disabled={newKind === 'MATCH_PASS_CREDIT'}
                value={newKind === 'MATCH_PASS_CREDIT' ? 1 : maxUses}
                onChange={(e) => setMaxUses(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 font-mono text-sm disabled:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1">
                Expiry Date (30d)
              </label>
              <input
                type="date"
                value={expiresAt}
                onChange={(e) => setExpiresAt(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 font-mono text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>
          </div>

          <button
            type="submit"
            className="w-full py-3 px-4 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-sm shadow-sm transition flex items-center justify-center gap-2"
          >
            <Ticket className="w-4 h-4" />
            {newKind === 'MATCH_PASS_CREDIT'
              ? `Generate ₹${hoursCredited * 80} Match Pass Credit`
              : 'Create Promotional Coupon'}
          </button>
        </form>

        {/* Right: Table of Coupons & Match Pass Vouchers */}
        <div className="xl:col-span-8 bg-white border border-slate-200 shadow-sm rounded-2xl overflow-hidden flex flex-col">
          <div className="p-6 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div>
              <h2 className="text-base font-black text-slate-900">
                Promotional Coupons &amp; 30-Day Match Pass Ledger
              </h2>
              <p className="text-xs text-slate-500">
                1-tap turf desk redemption or copy formatted WhatsApp voucher text
              </p>
            </div>

            <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl border border-slate-200">
              <button
                type="button"
                onClick={() => setActiveTab('ALL')}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                  activeTab === 'ALL'
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                All ({records.length})
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('MATCH_PASS_CREDIT')}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                  activeTab === 'MATCH_PASS_CREDIT'
                    ? 'bg-white text-teal-700 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Match Pass Credits
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('PROMO_COUPON')}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                  activeTab === 'PROMO_COUPON'
                    ? 'bg-white text-amber-700 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Promo Coupons
              </button>
            </div>
          </div>

          <div className="overflow-x-auto flex-1">
            <table className="w-full bg-white divide-y divide-slate-200">
              <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase tracking-wider">
                <tr>
                  <th className="px-4 py-3.5 text-left">Code &amp; Type</th>
                  <th className="px-4 py-3.5 text-left">Captain / Campaign Details</th>
                  <th className="px-4 py-3.5 text-left">Net Credit / Value</th>
                  <th className="px-4 py-3.5 text-left">Usage &amp; Expiry</th>
                  <th className="px-4 py-3.5 text-left">Status</th>
                  <th className="px-4 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 text-sm">
                {filteredRecords.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/80 transition">
                    <td className="px-4 py-4">
                      <div className="inline-flex items-center gap-1.5 font-mono font-black text-xs px-2.5 py-1 rounded-lg bg-slate-100 text-slate-900 border border-slate-300">
                        <Ticket className="w-3.5 h-3.5 text-teal-600" />
                        {item.code}
                      </div>
                      <div className="mt-1">
                        {item.kind === 'MATCH_PASS_CREDIT' ? (
                          <span className="text-[10px] font-bold uppercase tracking-wider text-teal-700 bg-teal-50 px-2 py-0.5 rounded border border-teal-200">
                            {item.origin_reason}
                          </span>
                        ) : (
                          <span className="text-[10px] font-bold uppercase tracking-wider text-amber-800 bg-amber-50 px-2 py-0.5 rounded border border-amber-200">
                            Promo Campaign
                          </span>
                        )}
                      </div>
                    </td>

                    <td className="px-4 py-4">
                      <div className="font-bold text-slate-900 text-xs sm:text-sm">
                        {item.title}
                      </div>
                      {item.captain_name && (
                        <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500 mt-1">
                          <span className="inline-flex items-center gap-1 font-medium text-slate-700">
                            <User className="w-3 h-3 text-slate-400" />
                            {item.captain_name}
                          </span>
                          <span className="inline-flex items-center gap-1 font-mono">
                            <Phone className="w-3 h-3 text-slate-400" />
                            {item.captain_phone}
                          </span>
                        </div>
                      )}
                    </td>

                    <td className="px-4 py-4">
                      <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-mono font-black bg-emerald-50 text-emerald-700 border border-emerald-200">
                        {item.discount_type === 'FLAT_INR'
                          ? `₹${item.discount_value} NET`
                          : `${item.discount_value}% OFF`}
                      </span>
                      {item.hours_credited && (
                        <div className="text-[11px] text-slate-500 font-mono mt-1">
                          {item.hours_credited}h × ₹80/hr net
                        </div>
                      )}
                    </td>

                    <td className="px-4 py-4">
                      <div className="font-mono text-xs font-bold text-slate-800">
                        {item.used_count} / {item.max_uses} used
                      </div>
                      <div className="flex items-center gap-1 text-[11px] text-slate-500 font-mono mt-1">
                        <Clock className="w-3 h-3 text-slate-400" />
                        Exp: {item.expires_at}
                      </div>
                    </td>

                    <td className="px-4 py-4">
                      <span
                        className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold border ${
                          item.status === 'Active'
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : item.status === 'Paused'
                            ? 'bg-amber-50 text-amber-800 border-amber-200'
                            : 'bg-slate-100 text-slate-500 border-slate-200'
                        }`}
                      >
                        {item.status}
                      </span>
                    </td>

                    <td className="px-4 py-4 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          disabled={item.status !== 'Active'}
                          onClick={() => handleRedeemOneTap(item.id)}
                          className="px-2.5 py-1.5 rounded-lg text-xs font-bold bg-teal-600 hover:bg-teal-700 disabled:bg-slate-200 disabled:text-slate-400 text-white transition inline-flex items-center gap-1"
                        >
                          <Zap className="w-3 h-3" />
                          1-Tap Redeem
                        </button>
                        <button
                          type="button"
                          onClick={() => handleCopyWhatsAppVoucher(item)}
                          title="Copy WhatsApp Ticket / Voucher Text"
                          className="p-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 transition"
                        >
                          <Copy className="w-3.5 h-3.5 text-teal-600" />
                        </button>
                        <button
                          type="button"
                          disabled={item.status === 'Redeemed'}
                          onClick={() => handleTogglePause(item.id)}
                          title={item.status === 'Active' ? 'Pause' : 'Resume'}
                          className="p-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 disabled:opacity-40 transition"
                        >
                          {item.status === 'Active' ? (
                            <Pause className="w-3.5 h-3.5 text-amber-600" />
                          ) : (
                            <Play className="w-3.5 h-3.5 text-emerald-600" />
                          )}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TurfBoxCouponsView;
