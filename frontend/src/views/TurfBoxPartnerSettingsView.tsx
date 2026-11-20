import React, { useState, useEffect } from 'react';
import { DEFAULT_TURF_ID } from '../types/turfbox';

export interface EquityPartnerRecord {
  id: string;
  name: string;
  mobile: string;
  email: string;
  sharePct: number;
  status: 'Active' | 'Inactive';
}

const INITIAL_PARTNERS: EquityPartnerRecord[] = [
  {
    id: 'ptr-1',
    name: 'Mohammed Riyas',
    mobile: '+91 89210 75089',
    email: 'riyas@turfboxarena.in',
    sharePct: 50,
    status: 'Active',
  },
  {
    id: 'ptr-2',
    name: 'Nikhil Menon',
    mobile: '+91 98460 44210',
    email: 'nikhil@turfboxarena.in',
    sharePct: 30,
    status: 'Active',
  },
  {
    id: 'ptr-3',
    name: 'Faizal Rahman',
    mobile: '+91 94472 19002',
    email: 'faizal@turfboxarena.in',
    sharePct: 20,
    status: 'Active',
  },
];

export const TurfBoxPartnerSettingsView: React.FC = () => {
  const [partners, setPartners] = useState<EquityPartnerRecord[]>(INITIAL_PARTNERS);
  const [editingPartner, setEditingPartner] = useState<EquityPartnerRecord | null>(null);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [sampleDistributableNet, setSampleDistributableNet] = useState<number>(185000);

  const loadPartners = async () => {
    try {
      const res = await fetch(`/api/v1/admin/partners?turf_id=${DEFAULT_TURF_ID}`);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data) && data.length > 0) {
          const mapped: EquityPartnerRecord[] = data.map((p: any, idx: number) => ({
            id: p.id || `ptr-${idx + 1}`,
            name: p.partner_name || p.name || 'Partner',
            mobile: p.mobile || '+91 89210 75089',
            email:
              p.email ||
              `${(p.partner_name || p.name || 'partner')
                .toLowerCase()
                .replace(/[^a-z0-9]/g, '')}@turfboxarena.in`,
            sharePct: Number(p.ownership_pct ?? p.equity_pct ?? p.share_pct ?? 0),
            status: (p.status || 'Active') as 'Active' | 'Inactive',
          }));
          setPartners(mapped);
        }
      }
    } catch {
      // keep fallback
    }
  };

  useEffect(() => {
    loadPartners();
  }, []);

  const savePartnersToBackend = async (partnerList: EquityPartnerRecord[]) => {
    try {
      await fetch(`/api/v1/admin/partners?turf_id=${DEFAULT_TURF_ID}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          turf_id: DEFAULT_TURF_ID,
          partners: partnerList.map((p) => ({
            partner_name: p.name,
            ownership_pct: p.sharePct,
            holding_cash: 0.0,
            status: p.status,
          })),
        }),
      });
    } catch {
      // optimistic update
    }
  };

  const activeShareSum = partners
    .filter((p) => p.status === 'Active')
    .reduce((acc, p) => acc + p.sharePct, 0);

  const isCapTableValid = activeShareSum === 100;

  const handleOpenAdd = () => {
    setValidationError(null);
    setEditingPartner({
      id: `ptr-${Date.now()}`,
      name: '',
      mobile: '',
      email: '',
      sharePct: Math.max(0, 100 - activeShareSum),
      status: 'Active',
    });
    setIsModalOpen(true);
  };

  const handleOpenEdit = (partner: EquityPartnerRecord) => {
    setValidationError(null);
    setEditingPartner({ ...partner });
    setIsModalOpen(true);
  };

  const computeProjectedSum = (candidate: EquityPartnerRecord): number => {
    const others = partners.filter((p) => p.id !== candidate.id);
    const candidateActiveShare = candidate.status === 'Active' ? candidate.sharePct : 0;
    const othersActiveShare = others
      .filter((p) => p.status === 'Active')
      .reduce((sum, p) => sum + p.sharePct, 0);
    return othersActiveShare + candidateActiveShare;
  };

  const handleSavePartner = (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingPartner) return;

    const projectedTotal = computeProjectedSum(editingPartner);
    if (projectedTotal !== 100) {
      setValidationError(
        `Strict Validation Error: Active partner shares must sum to exactly 100%. Projected sum with this change is ${projectedTotal}%. Please adjust share percentages.`
      );
      return;
    }

    const updatedList = (() => {
      const exists = partners.some((p) => p.id === editingPartner.id);
      if (exists) {
        return partners.map((p) => (p.id === editingPartner.id ? editingPartner : p));
      }
      return [...partners, editingPartner];
    })();

    setPartners(updatedList);
    savePartnersToBackend(updatedList);
    setValidationError(null);
    setIsModalOpen(false);
    setEditingPartner(null);
  };

  const handleEqualizeShares = () => {
    const activeCount = partners.filter((p) => p.status === 'Active').length;
    if (activeCount === 0) return;
    const baseShare = Math.floor(100 / activeCount);
    const remainder = 100 - baseShare * activeCount;

    let activeIdx = 0;
    const updatedList = partners.map((p) => {
      if (p.status !== 'Active') return { ...p, sharePct: 0 };
      const bonus = activeIdx === 0 ? remainder : 0;
      activeIdx++;
      return { ...p, sharePct: baseShare + bonus };
    });
    setPartners(updatedList);
    savePartnersToBackend(updatedList);
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 p-4 md:p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-white border border-slate-200 shadow-sm rounded-2xl p-5">
        <div>
          <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-teal-50 text-teal-700 border border-teal-200">
            partner_settings.php &bull; Equity Cap Table
          </span>
          <h1 className="text-xl font-bold text-slate-900 mt-1">
            Equity Partner &amp; Profit Share Settings
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Configure partner equity percentages for automated monthly net revenue distribution.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={handleEqualizeShares}
            className="px-3.5 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold text-xs border border-slate-200 transition"
          >
            Rebalance 100%
          </button>
          <button
            type="button"
            onClick={handleOpenAdd}
            className="px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-semibold text-xs shadow-sm transition"
          >
            + Add Equity Partner
          </button>
        </div>
      </div>

      {/* Cap Table Validation Banner */}
      <div
        className={`p-4 rounded-2xl border flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 ${
          isCapTableValid
            ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
            : 'bg-rose-50 border-rose-200 text-rose-900'
        }`}
      >
        <div>
          <div className="text-xs font-extrabold uppercase tracking-wide">
            {isCapTableValid
              ? '✓ Active Partner Equity Sum Verified (100%)'
              : `⚠ Cap Table Mismatch: Active Shares Sum to ${activeShareSum}% (Must equal 100%)`}
          </div>
          <p className="text-xs opacity-80 mt-0.5">
            All active partner shares must strictly total 100% before monthly profit payouts can be locked.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold">Simulate Monthly Net Surplus (₹):</span>
          <input
            type="number"
            step={5000}
            value={sampleDistributableNet}
            onChange={(e) => setSampleDistributableNet(Number(e.target.value))}
            className="w-32 px-3 py-1.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-bold focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
        </div>
      </div>

      {/* Partners Table */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full bg-white divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase">
              <tr>
                <th className="px-5 py-3.5">Partner Name</th>
                <th className="px-5 py-3.5">Mobile</th>
                <th className="px-5 py-3.5">Email</th>
                <th className="px-5 py-3.5">Profit Share %</th>
                <th className="px-5 py-3.5">Projected Payout</th>
                <th className="px-5 py-3.5">Status</th>
                <th className="px-5 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {partners.map((partner) => {
                const payout =
                  partner.status === 'Active'
                    ? Math.round((sampleDistributableNet * partner.sharePct) / 100)
                    : 0;
                return (
                  <tr key={partner.id} className="hover:bg-slate-50/80">
                    <td className="px-5 py-3.5 font-bold text-slate-900">{partner.name}</td>
                    <td className="px-5 py-3.5 text-slate-600">{partner.mobile}</td>
                    <td className="px-5 py-3.5 text-slate-600">{partner.email}</td>
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-2">
                        <span className="font-extrabold text-slate-900 text-sm">
                          {partner.sharePct}%
                        </span>
                        <div className="w-24 h-2 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-teal-600 rounded-full"
                            style={{ width: `${Math.min(100, partner.sharePct)}%` }}
                          />
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-3.5 font-bold text-teal-700">
                      ₹{payout.toLocaleString('en-IN')}
                    </td>
                    <td className="px-5 py-3.5">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold border ${
                          partner.status === 'Active'
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : 'bg-slate-100 text-slate-500 border-slate-200'
                        }`}
                      >
                        {partner.status}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => handleOpenEdit(partner)}
                        className="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-teal-50 text-slate-700 hover:text-teal-700 font-semibold text-xs border border-slate-200 transition"
                      >
                        Edit Share
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add/Edit Partner Modal */}
      {isModalOpen && editingPartner && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-slate-200 shadow-xl rounded-2xl text-slate-800 w-full max-w-md overflow-hidden">
            <div className="px-6 py-4 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  {editingPartner.name ? `Edit Partner: ${editingPartner.name}` : 'Add Equity Partner'}
                </h3>
                <p className="text-xs text-slate-500">
                  Active partner shares must strictly sum to 100%.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setIsModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 font-bold"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleSavePartner} className="p-6 space-y-4">
              {validationError && (
                <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold">
                  {validationError}
                </div>
              )}

              <div>
                <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                  Partner Full Name *
                </label>
                <input
                  type="text"
                  required
                  value={editingPartner.name}
                  onChange={(e) =>
                    setEditingPartner({ ...editingPartner, name: e.target.value })
                  }
                  className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Mobile Number *
                  </label>
                  <input
                    type="text"
                    required
                    value={editingPartner.mobile}
                    onChange={(e) =>
                      setEditingPartner({ ...editingPartner, mobile: e.target.value })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Email Address *
                  </label>
                  <input
                    type="email"
                    required
                    value={editingPartner.email}
                    onChange={(e) =>
                      setEditingPartner({ ...editingPartner, email: e.target.value })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Profit Share (%) *
                  </label>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    required
                    value={editingPartner.sharePct}
                    onChange={(e) =>
                      setEditingPartner({
                        ...editingPartner,
                        sharePct: Number(e.target.value),
                      })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-bold focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Status
                  </label>
                  <select
                    value={editingPartner.status}
                    onChange={(e) =>
                      setEditingPartner({
                        ...editingPartner,
                        status: e.target.value as 'Active' | 'Inactive',
                      })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  >
                    <option value="Active">Active</option>
                    <option value="Inactive">Inactive</option>
                  </select>
                </div>
              </div>

              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between text-xs">
                <span className="text-slate-600">Projected Total Active Shares:</span>
                <span
                  className={`font-extrabold ${
                    computeProjectedSum(editingPartner) === 100
                      ? 'text-emerald-700'
                      : 'text-rose-600'
                  }`}
                >
                  {computeProjectedSum(editingPartner)}% / 100%
                </span>
              </div>

              <div className="pt-3 border-t border-slate-200 flex items-center justify-end gap-2">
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
                  Validate &amp; Save
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default TurfBoxPartnerSettingsView;
