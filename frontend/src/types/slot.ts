export type SlotStatus =
  | 'AVAILABLE'
  | 'HELD'
  | 'BOOKED'
  | 'CANCELLED_CREDITED'
  | 'CANCELLED_PARTIAL'
  | 'FORFEITED'
  | 'IN_PLAY'
  | 'LATE_OVERDUE'
  | 'NO_SHOW_RELEASED'
  | 'COMPLETED'
  | 'BLOCKED';

export type PitchType = '5s Football' | '7s Football' | '11s Football' | 'Box Cricket';

export type PaymentMode = 'UPI_SOUNDBOX' | 'CASH' | 'SPLIT';

export interface BookingDetails {
  booking_id: string;
  booking_ref: string;
  captain_name: string;
  captain_phone: string;
  total_fee: number;
  advance_paid: number;
  balance_due: number;
  checked_in_at?: string;
  settled_at?: string;
  settlement_mode?: PaymentMode;
  settled_amount?: number;
  checked_in_by?: string;
  call_attempts: number;
  in_transit?: boolean;
}

export interface TurfSlot {
  slot_id: string;
  turf_id: string;
  pitch_type: PitchType;
  start_time: string;
  end_time: string;
  status: SlotStatus;
  hourly_rate: number;
  hold_expires_at?: string;
  block_reason?: string;
  flash_discount_active?: boolean;
  booking?: BookingDetails;
  date?: string;
  is_cross_midnight?: boolean;
  cross_midnight_end_date?: string;
  ground_name?: string;
  ground_id?: string;
  court_name?: string;
}

export interface Ground {
  ground_id: string;
  name: string; // e.g. "Ground A", "Ground B"
  pitch_types: PitchType[];
  is_active: boolean;
}

export interface CalendarDay {
  date: string; // YYYY-MM-DD
  display_label: string; // e.g. "Today", "Mon 28 Oct"
  slots: TurfSlot[];
}

export interface OfflineSettlementItem {
  booking_id: string;
  payment_mode: PaymentMode;
  settled_amount: number;
  cash_component: number;
  upi_component: number;
  local_timestamp: string;
  swipe_token: string;
}

export interface OfflineSettlementBatch {
  turf_id: string;
  settlements: OfflineSettlementItem[];
}

export interface WebSocketSlotEvent {
  event_type:
    | 'SLOT_HELD'
    | 'SLOT_BOOKED'
    | 'SLOT_AVAILABLE'
    | 'SLOT_IN_PLAY'
    | 'SLOT_LATE_OVERDUE'
    | 'SLOT_COMPLETED'
    | 'SLOT_NO_SHOW_RELEASED'
    | 'SLOTS_BULK_BLOCKED'
    | 'FLASH_FILL_ACTIVE'
    | 'BOOKING_CREATED'
    | 'BOOKING_CONFIRMED'
    | 'BOOKING_HELD'
    | 'BOOKING_CANCELLED'
    | 'BOOKING_DELETED'
    | string;
  turf_id: string;
  data: {
    slot_id?: string;
    booking_id?: string;
    booking_ref?: string;
    status?: string;
    hold_expires_at?: string;
    captain_name?: string;
    captain_phone?: string;
    advance_paid?: number;
    balance_due?: number;
    discount_rate?: number;
    slot_ids?: string[];
    reason?: string;
  };
}
