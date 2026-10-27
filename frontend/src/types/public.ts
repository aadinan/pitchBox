export interface PublicSlot {
  slot_id: string;
  pitch_type: string;
  date: string;
  start_time: string;
  end_time: string;
  status: 'AVAILABLE' | 'BOOKED' | 'HELD' | 'BLOCKED';
  hourly_rate: number;
  is_cross_midnight: boolean;
}
