import React from 'react';
import { PhoneCall, AlertOctagon, Unlock, Truck } from 'lucide-react';
import { TurfSlot } from '../types/slot';

interface SosAlertProps {
  overdueSlots: TurfSlot[];
  onCallCaptain: (slot: TurfSlot) => void;
  onMarkInTransit: (slot: TurfSlot) => void;
  onReleaseNoShow: (slot: TurfSlot) => void;
}

export const SosAlert: React.FC<SosAlertProps> = ({
  overdueSlots,
  onCallCaptain,
  onMarkInTransit,
  onReleaseNoShow,
}) => {
  if (overdueSlots.length === 0) {
    return null;
  }

  return (
    <div
      role="region"
      aria-label="Late Arrival SOS Alerts"
      className="space-y-3 mb-5"
    >
      {overdueSlots.map((slot) => {
        if (!slot.booking) return null;
        const attempts = slot.booking.call_attempts || 0;

        return (
          <div
            key={slot.slot_id}
            data-testid={`sos-card-${slot.slot_id}`}
            className="rounded-2xl bg-red-950 border-4 border-red-500 p-4 text-white outdoor-shadow space-y-3"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <AlertOctagon className="w-7 h-7 text-red-400 shrink-0 animate-bounce" />
                <div>
                  <span className="px-2 py-0.5 rounded bg-red-600 text-white font-black text-xs uppercase">
                    LATE OVERDUE • KICKOFF +5M SOS
                  </span>
                  <h3 className="text-lg font-black mt-1">
                    {slot.pitch_type} • Captain: {slot.booking.captain_name}
                  </h3>
                  <p className="text-xs font-bold text-red-200">
                    Booking #{slot.booking.booking_ref} • Call Attempts: {attempts}/2
                    {slot.booking.in_transit ? ' • Marked In-Transit (T+15m Grace)' : ''}
                  </p>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-1">
              <a
                href={`tel:${slot.booking.captain_phone}`}
                onClick={() => onCallCaptain(slot)}
                data-testid={`sos-call-btn-${slot.slot_id}`}
                className="flex items-center justify-center gap-2 py-3 px-4 rounded-xl bg-amber-400 text-black font-black text-sm uppercase border-2 border-white shadow"
              >
                <PhoneCall className="w-4 h-4" />
                📞 Call Captain ({slot.booking.captain_phone})
              </a>

              <button
                type="button"
                onClick={() => onMarkInTransit(slot)}
                data-testid={`sos-transit-btn-${slot.slot_id}`}
                className="flex items-center justify-center gap-2 py-3 px-4 rounded-xl bg-blue-600 text-white font-black text-sm uppercase border-2 border-white shadow"
              >
                <Truck className="w-4 h-4" />
                Mark In-Transit
              </button>

              <button
                type="button"
                onClick={() => onReleaseNoShow(slot)}
                data-testid={`sos-release-btn-${slot.slot_id}`}
                className="flex items-center justify-center gap-2 py-3 px-4 rounded-xl bg-red-600 text-white font-black text-sm uppercase border-2 border-white shadow hover:bg-red-500"
              >
                <Unlock className="w-4 h-4" />
                Release Slot to Walk-in
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
};
