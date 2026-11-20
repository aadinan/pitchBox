import React, { useState, useEffect } from 'react';
import { GroundTab } from '../types/turfbox';

export type StaffRole = 'Super Admin' | 'Manager' | 'Caretaker';

export interface StaffPermissions {
  checkIn: boolean;
  settleBalance: boolean;
  approvePayments: boolean;
  viewFinance: boolean;
}

export interface StaffUserRecord {
  id: string;
  name: string;
  phone: string;
  role: StaffRole;
  assignedGrounds: GroundTab[];
  status: 'Active' | 'Suspended';
  permissions: StaffPermissions;
  lastActive: string;
}

const INITIAL_STAFF: StaffUserRecord[] = [
  {
    id: 'usr-1',
    name: 'Arjun Nair',
    phone: '+91 89210 75089',
    role: 'Super Admin',
    assignedGrounds: ['MCGA', 'MCGB', 'MCGC'],
    status: 'Active',
    permissions: {
      checkIn: true,
      settleBalance: true,
      approvePayments: true,
      viewFinance: true,
    },
    lastActive: 'Just now',
  },
  {
    id: 'usr-2',
    name: 'Salim Mohammed',
    phone: '+91 98470 11223',
    role: 'Manager',
    assignedGrounds: ['MCGA', 'MCGB', 'MCGC'],
    status: 'Active',
    permissions: {
      checkIn: true,
      settleBalance: true,
      approvePayments: true,
      viewFinance: false,
    },
    lastActive: '14 mins ago',
  },
  {
    id: 'usr-3',
    name: 'Ramesh Kumar',
    phone: '+91 94471 88901',
    role: 'Caretaker',
    assignedGrounds: ['MCGA', 'MCGB'],
    status: 'Active',
    permissions: {
      checkIn: true,
      settleBalance: true,
      approvePayments: false,
      viewFinance: false,
    },
    lastActive: '1 hour ago',
  },
  {
    id: 'usr-4',
    name: 'Vignesh K',
    phone: '+91 97452 33410',
    role: 'Caretaker',
    assignedGrounds: ['MCGC'],
    status: 'Suspended',
    permissions: {
      checkIn: true,
      settleBalance: false,
      approvePayments: false,
      viewFinance: false,
    },
    lastActive: '3 days ago',
  },
];

const ALL_GROUNDS: GroundTab[] = ['MCGA', 'MCGB', 'MCGC'];

export const TurfBoxUsersView: React.FC = () => {
  const [staffList, setStaffList] = useState<StaffUserRecord[]>(INITIAL_STAFF);
  const [roleFilter, setRoleFilter] = useState<string>('ALL');
  const [editingStaff, setEditingStaff] = useState<StaffUserRecord | null>(null);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [password, setPassword] = useState('');
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    const fetchUsers = async () => {
      try {
        const res = await fetch('/api/v1/admin/users');
        if (res.ok) {
          const data = await res.json();
          if (Array.isArray(data) && data.length > 0) {
            const mapped: StaffUserRecord[] = data.map((u: any) => ({
              id: u.id,
              name: u.name,
              phone: u.mobile,
              role:
                u.role === 'OWNER'
                  ? 'Super Admin'
                  : u.role === 'MANAGER'
                  ? 'Manager'
                  : 'Caretaker',
              assignedGrounds: (u.assigned_grounds || ['MCGA']) as GroundTab[],
              status: u.status || 'Active',
              permissions: {
                checkIn: u.permissions?.checkIn ?? true,
                settleBalance: u.permissions?.settleBalance ?? (u.role !== 'CARETAKER'),
                approvePayments: u.permissions?.approvePayments ?? (u.role === 'OWNER' || u.role === 'MANAGER'),
                viewFinance: u.permissions?.viewFinance ?? (u.role === 'OWNER'),
              },
              lastActive: u.last_active || 'Recently',
            }));
            setStaffList(mapped);
          }
        }
      } catch {
        // keep fallback
      }
    };
    fetchUsers();
  }, []);

  const filteredStaff = staffList.filter(
    (s) => roleFilter === 'ALL' || s.role === roleFilter
  );

  const handleOpenAdd = () => {
    setPassword('');
    setSaveError(null);
    setEditingStaff({
      id: `usr-${Date.now()}`,
      name: '',
      phone: '',
      role: 'Caretaker',
      assignedGrounds: ['MCGA', 'MCGB', 'MCGC'],
      status: 'Active',
      permissions: {
        checkIn: true,
        settleBalance: true,
        approvePayments: false,
        viewFinance: false,
      },
      lastActive: 'Never',
    });
    setIsModalOpen(true);
  };

  const handleOpenEdit = (staff: StaffUserRecord) => {
    setPassword('');
    setSaveError(null);
    setEditingStaff({
      ...staff,
      assignedGrounds: [...staff.assignedGrounds],
      permissions: { ...staff.permissions },
    });
    setIsModalOpen(true);
  };

  const handleRolePresetChange = (role: StaffRole) => {
    if (!editingStaff) return;
    let defaultPerms: StaffPermissions = {
      checkIn: true,
      settleBalance: false,
      approvePayments: false,
      viewFinance: false,
    };
    if (role === 'Super Admin') {
      defaultPerms = {
        checkIn: true,
        settleBalance: true,
        approvePayments: true,
        viewFinance: true,
      };
    } else if (role === 'Manager') {
      defaultPerms = {
        checkIn: true,
        settleBalance: true,
        approvePayments: true,
        viewFinance: false,
      };
    } else if (role === 'Caretaker') {
      defaultPerms = {
        checkIn: true,
        settleBalance: true,
        approvePayments: false,
        viewFinance: false,
      };
    }
    setEditingStaff({
      ...editingStaff,
      role,
      permissions: defaultPerms,
    });
  };

  const handleToggleGround = (g: GroundTab) => {
    if (!editingStaff) return;
    const exists = editingStaff.assignedGrounds.includes(g);
    const next = exists
      ? editingStaff.assignedGrounds.filter((item) => item !== g)
      : [...editingStaff.assignedGrounds, g];
    setEditingStaff({ ...editingStaff, assignedGrounds: next });
  };

  const handleToggleStatus = async (id: string) => {
    const target = staffList.find((s) => s.id === id);
    if (!target) return;
    const nextStatus = target.status === 'Active' ? 'Suspended' : 'Active';
    try {
      const backendRole =
        target.role === 'Super Admin' ? 'OWNER' : target.role === 'Manager' ? 'MANAGER' : 'CARETAKER';
      await fetch('/api/v1/admin/users', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: target.id,
          name: target.name,
          mobile: target.phone,
          role: backendRole,
          status: nextStatus,
          assigned_grounds: target.assignedGrounds,
          permissions: target.permissions,
        }),
      });
    } catch {
      // optimistic
    }
    setStaffList((prev) =>
      prev.map((s) => (s.id === id ? { ...s, status: nextStatus } : s))
    );
  };

  const handleSaveStaff = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingStaff || !editingStaff.name.trim() || !editingStaff.phone.trim()) return;

    setSaveError(null);
    const backendRole =
      editingStaff.role === 'Super Admin'
        ? 'OWNER'
        : editingStaff.role === 'Manager'
        ? 'MANAGER'
        : 'CARETAKER';

    const payload: any = {
      id: editingStaff.id && !editingStaff.id.startsWith('usr-') ? editingStaff.id : undefined,
      name: editingStaff.name.trim(),
      mobile: editingStaff.phone.trim(),
      role: backendRole,
      assigned_grounds: editingStaff.assignedGrounds,
      permissions: editingStaff.permissions,
      status: editingStaff.status,
    };
    if (password && password.length >= 6) {
      payload.password = password;
    }

    try {
      const res = await fetch('/api/v1/admin/users', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        const saved = await res.json();
        editingStaff.id = saved.id;
      } else {
        const errData = await res.json().catch(() => ({}));
        setSaveError(errData.detail || 'Failed to save staff user');
        return;
      }
    } catch {
      // optimistic update if offline
    }

    setStaffList((prev) => {
      const exists = prev.some((s) => s.id === editingStaff.id);
      if (exists) {
        return prev.map((s) => (s.id === editingStaff.id ? editingStaff : s));
      }
      return [...prev, editingStaff];
    });
    setIsModalOpen(false);
    setEditingStaff(null);
    setPassword('');
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 p-4 md:p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-white border border-slate-200 shadow-sm rounded-2xl p-5">
        <div>
          <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-teal-50 text-teal-700 border border-teal-200">
            users.php &bull; RBAC &amp; Shift Access
          </span>
          <h1 className="text-xl font-bold text-slate-900 mt-1">
            User &amp; Staff Access Management
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Assign pitch caretakers, shift managers, and granular cash/settlement permissions.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            className="px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-teal-500"
          >
            <option value="ALL">All Roles ({staffList.length})</option>
            <option value="Super Admin">Super Admin</option>
            <option value="Manager">Manager</option>
            <option value="Caretaker">Caretaker</option>
          </select>

          <button
            type="button"
            onClick={handleOpenAdd}
            className="px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-semibold text-xs shadow-sm transition"
          >
            + Add Staff Account
          </button>
        </div>
      </div>

      {/* Staff Table */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl text-slate-800 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full bg-white divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 font-bold text-[10px] uppercase">
              <tr>
                <th className="px-4 py-3.5">Staff Member</th>
                <th className="px-4 py-3.5">Role</th>
                <th className="px-4 py-3.5">Assigned Grounds</th>
                <th className="px-4 py-3.5">Granular Permissions</th>
                <th className="px-4 py-3.5">Status</th>
                <th className="px-4 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {filteredStaff.map((staff) => (
                <tr key={staff.id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3.5">
                    <div className="font-bold text-slate-900">{staff.name}</div>
                    <div className="text-[11px] text-slate-500">{staff.phone}</div>
                  </td>
                  <td className="px-4 py-3.5">
                    <span
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-bold border ${
                        staff.role === 'Super Admin'
                          ? 'bg-purple-50 text-purple-700 border-purple-200'
                          : staff.role === 'Manager'
                          ? 'bg-sky-50 text-sky-700 border-sky-200'
                          : 'bg-slate-100 text-slate-700 border-slate-200'
                      }`}
                    >
                      {staff.role}
                    </span>
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="flex flex-wrap gap-1">
                      {staff.assignedGrounds.map((g) => (
                        <span
                          key={g}
                          className="px-2 py-0.5 rounded bg-slate-100 text-slate-800 font-bold text-[10px] border border-slate-200"
                        >
                          {g}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="flex flex-wrap gap-1.5">
                      {staff.permissions.checkIn && (
                        <span className="px-2 py-0.5 rounded-md bg-teal-50 text-teal-700 border border-teal-200 text-[10px] font-semibold">
                          ✓ Check-In
                        </span>
                      )}
                      {staff.permissions.settleBalance && (
                        <span className="px-2 py-0.5 rounded-md bg-teal-50 text-teal-700 border border-teal-200 text-[10px] font-semibold">
                          ✓ Settle Balance
                        </span>
                      )}
                      {staff.permissions.approvePayments && (
                        <span className="px-2 py-0.5 rounded-md bg-amber-50 text-amber-800 border border-amber-200 text-[10px] font-semibold">
                          ✓ Approve Handover
                        </span>
                      )}
                      {staff.permissions.viewFinance && (
                        <span className="px-2 py-0.5 rounded-md bg-indigo-50 text-indigo-700 border border-indigo-200 text-[10px] font-semibold">
                          ✓ View Finance
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="px-4 py-3.5">
                    <button
                      type="button"
                      onClick={() => handleToggleStatus(staff.id)}
                      className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold border ${
                        staff.status === 'Active'
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          : 'bg-rose-50 text-rose-700 border-rose-200'
                      }`}
                    >
                      {staff.status}
                    </button>
                  </td>
                  <td className="px-4 py-3.5 text-right">
                    <button
                      type="button"
                      onClick={() => handleOpenEdit(staff)}
                      className="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-teal-50 text-slate-700 hover:text-teal-700 font-semibold text-xs border border-slate-200 transition"
                    >
                      Edit Access
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add/Edit Staff Modal */}
      {isModalOpen && editingStaff && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-slate-200 shadow-xl rounded-2xl text-slate-800 w-full max-w-lg overflow-hidden">
            <div className="px-6 py-4 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  {editingStaff.name ? `Edit Staff: ${editingStaff.name}` : 'Create Staff Account'}
                </h3>
                <p className="text-xs text-slate-500">
                  Configure role, ground assignments, and operational permissions.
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

            <form onSubmit={handleSaveStaff} className="p-6 space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Full Name *
                  </label>
                  <input
                    type="text"
                    required
                    value={editingStaff.name}
                    onChange={(e) => setEditingStaff({ ...editingStaff, name: e.target.value })}
                    placeholder="e.g., Salim Mohammed"
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Mobile / WhatsApp *
                  </label>
                  <input
                    type="text"
                    required
                    value={editingStaff.phone}
                    onChange={(e) => setEditingStaff({ ...editingStaff, phone: e.target.value })}
                    placeholder="+91 98470 00000"
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  />
                </div>
              </div>

              {saveError && (
                <div className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-medium">
                  {saveError}
                </div>
              )}

              <div>
                <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                  Login Password {!staffList.some((s) => s.id === editingStaff.id) ? '*' : '(Leave blank to keep unchanged)'}
                </label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={
                    staffList.some((s) => s.id === editingStaff.id)
                      ? '•••••••• (unchanged)'
                      : 'Enter login password (min 6 chars)'
                  }
                  minLength={6}
                  required={!staffList.some((s) => s.id === editingStaff.id)}
                  className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Role Preset
                  </label>
                  <select
                    value={editingStaff.role}
                    onChange={(e) => handleRolePresetChange(e.target.value as StaffRole)}
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  >
                    <option value="Super Admin">Super Admin</option>
                    <option value="Manager">Manager</option>
                    <option value="Caretaker">Caretaker</option>
                  </select>
                </div>

                <div>
                  <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
                    Account Status
                  </label>
                  <select
                    value={editingStaff.status}
                    onChange={(e) =>
                      setEditingStaff({
                        ...editingStaff,
                        status: e.target.value as 'Active' | 'Suspended',
                      })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-teal-500"
                  >
                    <option value="Active">Active</option>
                    <option value="Suspended">Suspended</option>
                  </select>
                </div>
              </div>

              {/* Assigned Grounds */}
              <div>
                <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1.5">
                  Assigned Grounds
                </label>
                <div className="flex gap-2">
                  {ALL_GROUNDS.map((g) => {
                    const active = editingStaff.assignedGrounds.includes(g);
                    return (
                      <button
                        key={g}
                        type="button"
                        onClick={() => handleToggleGround(g)}
                        className={`px-3.5 py-1.5 rounded-xl text-xs font-bold border transition ${
                          active
                            ? 'bg-teal-50 text-teal-800 border-teal-300'
                            : 'bg-white text-slate-500 border-slate-200'
                        }`}
                      >
                        {active ? '✓ ' : ''}
                        {g}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Granular Permissions */}
              <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 space-y-2.5">
                <span className="block text-[10px] font-bold uppercase text-slate-500">
                  Granular Operational Permissions
                </span>

                <label className="flex items-center justify-between text-xs font-medium text-slate-800 cursor-pointer">
                  <span>Check-In Squads &amp; Start Floodlight Timers</span>
                  <input
                    type="checkbox"
                    checked={editingStaff.permissions.checkIn}
                    onChange={(e) =>
                      setEditingStaff({
                        ...editingStaff,
                        permissions: { ...editingStaff.permissions, checkIn: e.target.checked },
                      })
                    }
                    className="rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                </label>

                <label className="flex items-center justify-between text-xs font-medium text-slate-800 cursor-pointer">
                  <span>Settle Due Balance &amp; Collect Cash/UPI at Pitch</span>
                  <input
                    type="checkbox"
                    checked={editingStaff.permissions.settleBalance}
                    onChange={(e) =>
                      setEditingStaff({
                        ...editingStaff,
                        permissions: {
                          ...editingStaff.permissions,
                          settleBalance: e.target.checked,
                        },
                      })
                    }
                    className="rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                </label>

                <label className="flex items-center justify-between text-xs font-medium text-slate-800 cursor-pointer">
                  <span>Approve Shift Cash Handovers &amp; Verify UTRs</span>
                  <input
                    type="checkbox"
                    checked={editingStaff.permissions.approvePayments}
                    onChange={(e) =>
                      setEditingStaff({
                        ...editingStaff,
                        permissions: {
                          ...editingStaff.permissions,
                          approvePayments: e.target.checked,
                        },
                      })
                    }
                    className="rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                </label>

                <label className="flex items-center justify-between text-xs font-medium text-slate-800 cursor-pointer">
                  <span>View Full Financial Ledger &amp; Partner Splits</span>
                  <input
                    type="checkbox"
                    checked={editingStaff.permissions.viewFinance}
                    onChange={(e) =>
                      setEditingStaff({
                        ...editingStaff,
                        permissions: {
                          ...editingStaff.permissions,
                          viewFinance: e.target.checked,
                        },
                      })
                    }
                    className="rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                </label>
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
                  Save Staff Account
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default TurfBoxUsersView;
