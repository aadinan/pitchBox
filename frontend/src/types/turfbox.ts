import { PitchType } from './slot';

export const DEFAULT_TURF_ID = '11111111-2222-3333-4444-555555555555';

export type GroundTab = 'MCGA' | 'MCGB' | 'MCGC';

export type PaymentStatus = 'Unpaid' | 'Partially Paid' | 'Fully Paid';

export type BookingRecordStatus = 'Confirmed' | 'In-Play' | 'Completed' | 'Cancelled' | 'Held';

export type DayPart = 'Morning' | 'Afternoon' | 'Evening';

export type NavigationTab =
  | 'dashboard'
  | 'calendar'
  | 'bookings'
  | 'payments'
  | 'offline_payment'
  | 'daily_register'
  | 'handover'
  | 'expenses'
  | 'partner_profit'
  | 'reports'
  | 'bulk_rules'
  | 'coupons'
  | 'growth'
  | 'whatsapp_hub'
  | 'grounds'
  | 'users'
  | 'partners'
  | 'settings'
  | 'pos'
  | 'finance'
  | 'vouchers'
  | 'owner';

export interface BookingRecord {
  booking_id: string;
  booking_ref: string;
  customer_name: string;
  customer_phone: string;
  date: string;
  slot_label: string;
  start_time?: string;
  end_time?: string;
  duration_hours: number;
  ground_id: GroundTab;
  pitch_type: PitchType;
  total_amount: number;
  advance_paid: number;
  due_balance: number;
  payment_status: PaymentStatus;
  status: BookingRecordStatus;
  notes?: string;
  voucher_code?: string;
  source?: 'WHATSAPP' | 'WALK_IN' | string;
  match_pass_url?: string;
}

export interface GroundRevenueBreakdown {
  ground_id: GroundTab;
  ground_label: string;
  revenue: number;
  bookings_count: number;
}

export interface StaffHoldingBalance {
  staff_name: string;
  role: string;
  cash_in_hand: number;
  pending_handover: number;
}

export interface ExpenseRecord {
  expense_id: string;
  category: string;
  amount: number;
  payment_mode: 'CASH' | 'ONLINE';
  notes: string;
  created_at: string;
}

export interface PartnerSplitRecord {
  partner_name: string;
  share_pct: number;
  payout_amount: number;
}

export interface FinancialSnapshot {
  revenue_approved: number;
  cash_collected: number;
  online_collected_net: number;
  online_gross_collection: number;
  online_expenses: number;
  physical_cash_with_staff: number;
  pending_approval: number;
  total_expenses: number;
  net_revenue: number;
  current_holding_cash: number;
  revenue_by_ground: GroundRevenueBreakdown[];
  cash_vs_online: {
    cash_amount: number;
    online_amount: number;
    cash_pct: number;
    online_pct: number;
  };
  staff_holdings: StaffHoldingBalance[];
}

export interface NewBookingFormPayload {
  customer_name: string;
  customer_phone: string;
  ground_id: GroundTab | string;
  date: string;
  start_time: string;
  end_time: string;
  hourly_rate: number;
  discount: number;
  advance_paid: number;
  total_amount: number;
  due_balance: number;
  notes: string;
}

export interface CalendarSlotCell {
  slot_id: string;
  time_range: string;
  start_time: string;
  end_time: string;
  day_part: DayPart;
  ground_id: GroundTab;
  status: 'Available' | 'Booked' | 'Held';
  price: number;
  booking_ref?: string;
  customer_name?: string;
}

export interface AuthUser {
  id: string;
  name: string;
  mobile: string;
  role: 'SUPER_ADMIN' | 'OWNER' | 'MANAGER' | 'CARETAKER' | string;
  customer_id?: string | null;
  turf_id?: string | null;
  is_demo?: boolean;
  assigned_grounds?: string[];
  permissions?: Record<string, boolean>;
  status?: string;
  last_active?: string;
}
