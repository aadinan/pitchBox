export type Role = 'caretaker' | 'manager' | 'owner';

export interface LedgerSummary {
  turf_id: string;
  advances_count: number;
  advances_total: number;
  owner_net_share: number;
  platform_fee_total: number;
  monthly_platform_fee: number;
  monthly_fee_cap?: number | null;
  is_cap_reached?: boolean;
  fee_cap_progress?: number;
  soundbox_upi_total: number;
  cash_total: number;
  split_total: number;
  auto_offset_balance: number;
  today_total_revenue: number;
  completed_matches_count: number;
  confirmed_booked_hours?: number;
  advance_per_hour?: number;
}

export interface ShiftCloseRequest {
  turf_id: string;
  caretaker_name: string;
  shift_start: string;
  shift_end: string;
  expected_cash: number;
  actual_cash_counted: number;
  notes?: string;
}

export interface ShiftCloseRecord extends ShiftCloseRequest {
  handover_id: string;
  variance: number;
  variance_status: 'BALANCED' | 'SHORTFALL' | 'SURPLUS';
  shortfall_alert: boolean;
  closed_at: string;
}

export interface BulkSlotBlockRequest {
  turf_id: string;
  pitch_type: string;
  date: string;
  start_hour: string;
  end_hour: string;
  reason: 'MAINTENANCE' | 'TOURNAMENT' | 'RAIN';
}

export interface VoucherRecord {
  voucher_id: string;
  turf_id: string;
  customer_phone: string;
  customer_name?: string;
  amount: number;
  status: 'ACTIVE' | 'REDEEMED' | 'EXPIRED';
  voucher_type: 'GOLDEN_PASS_90D' | 'TIER1_CREDIT_30D';
  expires_at: string;
  created_at: string;
}

export interface FlashFillRequest {
  turf_id: string;
  slot_id: string;
  discount_rate: number;
}
