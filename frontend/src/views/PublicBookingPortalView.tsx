import React, { useState, useEffect, useMemo } from 'react';
import { MapPin, Clock, MessageCircle, ExternalLink, Calendar } from 'lucide-react';
import { PublicSlot } from '../types/public';

export interface PublicBookingPortalViewProps {
  turf_id: string;
  turf_name: string;
  turf_city: string;
  whatsapp_number: string;
  maps_url?: string;
  initialSlots?: PublicSlot[];
}

const PITCH_TYPES = ['7s Football', '5s Football', '11s Football', 'Box Cricket'] as const;

function getTodayDateString(): string {
  const d = new Date();
  return d.toISOString().slice(0, 10);
}

function buildNext7Days(baseDateStr: string): { dateStr: string; label: string; dayShort: string }[] {
  const base = new Date(`${baseDateStr}T00:00:00`);
  const days: { dateStr: string; label: string; dayShort: string }[] = [];
  for (let i = 0; i < 7; i++) {
    const dt = new Date(base);
    dt.setDate(base.getDate() + i);
    const yyyy = dt.getFullYear();
    const mm = String(dt.getMonth() + 1).padStart(2, '0');
    const dd = String(dt.getDate()).padStart(2, '0');
    const dateStr = `${yyyy}-${mm}-${dd}`;
    const dayShort = dt.toLocaleDateString('en-US', { weekday: 'short' });
    const monthDay = dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    days.push({
      dateStr,
      label: i === 0 ? 'Today' : i === 1 ? 'Tomorrow' : monthDay,
      dayShort,
    });
  }
  return days;
}

function createDefaultPublicSlots(): PublicSlot[] {
  const today = getTodayDateString();
  return [
    {
      slot_id: 'pub-slot-1',
      pitch_type: '7s Football',
      date: today,
      start_time: '18:00',
      end_time: '19:00',
      status: 'AVAILABLE',
      hourly_rate: 1200,
      is_cross_midnight: false,
    },
    {
      slot_id: 'pub-slot-2',
      pitch_type: '7s Football',
      date: today,
      start_time: '19:00',
      end_time: '20:00',
      status: 'BOOKED',
      hourly_rate: 1200,
      is_cross_midnight: false,
    },
    {
      slot_id: 'pub-slot-3',
      pitch_type: '7s Football',
      date: today,
      start_time: '20:00',
      end_time: '21:00',
      status: 'HELD',
      hourly_rate: 1200,
      is_cross_midnight: false,
    },
    {
      slot_id: 'pub-slot-4',
      pitch_type: '7s Football',
      date: today,
      start_time: '21:00',
      end_time: '22:00',
      status: 'BLOCKED',
      hourly_rate: 1200,
      is_cross_midnight: false,
    },
    {
      slot_id: 'pub-slot-5',
      pitch_type: '5s Football',
      date: today,
      start_time: '18:00',
      end_time: '19:00',
      status: 'AVAILABLE',
      hourly_rate: 800,
      is_cross_midnight: false,
    },
    {
      slot_id: 'pub-slot-6',
      pitch_type: '11s Football',
      date: today,
      start_time: '20:00',
      end_time: '21:00',
      status: 'AVAILABLE',
      hourly_rate: 2200,
      is_cross_midnight: false,
    },
    {
      slot_id: 'pub-slot-7',
      pitch_type: 'Box Cricket',
      date: today,
      start_time: '19:00',
      end_time: '20:00',
      status: 'AVAILABLE',
      hourly_rate: 1000,
      is_cross_midnight: false,
    },
  ];
}

function formatSlotTimeLabel(timeValue: string): string {
  if (!timeValue) return '';
  if (/^\d{2}:\d{2}$/.test(timeValue)) {
    return timeValue;
  }
  const dt = new Date(timeValue);
  if (Number.isNaN(dt.getTime())) {
    return timeValue;
  }
  return dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false });
}

function buildWhatsAppBookingHref(
  whatsappNumber: string,
  pitchType: string,
  date: string,
  startTime: string
): string {
  const envNumber =
    (import.meta.env && import.meta.env.VITE_WHATSAPP_NUMBER) || whatsappNumber || '919876543210';
  const cleanNumber = String(envNumber).replace(/[^0-9]/g, '');
  const timeFormatted = formatSlotTimeLabel(startTime);
  const queryText = `Book ${pitchType} on ${date} at ${timeFormatted}`
    .trim()
    .replace(/\s+/g, '+');
  return `https://wa.me/${cleanNumber}?text=${queryText}`;
}

export const PublicBookingPortalView: React.FC<PublicBookingPortalViewProps> = ({
  turf_id,
  turf_name,
  turf_city,
  whatsapp_number,
  maps_url = 'https://maps.google.com',
  initialSlots,
}) => {
  const [slots, setSlots] = useState<PublicSlot[]>(
    () => initialSlots ?? createDefaultPublicSlots()
  );

  const initialDate = useMemo(() => {
    if (initialSlots && initialSlots.length > 0) {
      return initialSlots[0].date;
    }
    return getTodayDateString();
  }, [initialSlots]);

  const [selectedDate, setSelectedDate] = useState<string>(initialDate);
  const [selectedPitch, setSelectedPitch] = useState<string>('7s Football');

  useEffect(() => {
    if (initialSlots) {
      setSlots(initialSlots);
      return;
    }

    let isMounted = true;
    fetch(`/api/v1/public/availability?turf_id=${encodeURIComponent(turf_id)}&days=7`)
      .then((res) => {
        if (!res.ok) throw new Error('Failed to load public availability');
        return res.json();
      })
      .then((data: PublicSlot[]) => {
        if (isMounted && Array.isArray(data) && data.length > 0) {
          setSlots(data);
          setSelectedDate(data[0].date);
        }
      })
      .catch(() => {
        // Keep fallback slots in demo / offline test environments
      });

    return () => {
      isMounted = false;
    };
  }, [turf_id, initialSlots]);

  const datePills = useMemo(() => buildNext7Days(initialDate), [initialDate]);

  const pitchTypesList = useMemo(() => {
    const dynamicTypes = Array.from(new Set(slots.map((s) => s.pitch_type)));
    const combined = Array.from(new Set([...PITCH_TYPES, ...dynamicTypes]));
    return combined;
  }, [slots]);

  const filteredSlots = useMemo(() => {
    return slots.filter(
      (slot) => slot.date === selectedDate && slot.pitch_type === selectedPitch
    );
  }, [slots, selectedDate, selectedPitch]);

  const effectiveWhatsAppNumber =
    (import.meta.env && import.meta.env.VITE_WHATSAPP_NUMBER) || whatsapp_number;

  return (
    <div
      data-testid="public-booking-portal"
      className="min-h-screen bg-[#090D16] text-white flex flex-col justify-between font-sans"
    >
      <div>
        {/* 1. Header Bar */}
        <header className="bg-brand-obsidian border-b border-surface-borderDark px-4 py-4">
          <div className="max-w-5xl mx-auto flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <img
                src="/boxmypitch-icon.png"
                alt="BoxMyPitch"
                className="h-8 w-8 rounded-lg object-cover shrink-0"
              />
              <span className="text-2xl font-bold tracking-tight text-brand-frost">
                BoxMyPitch
              </span>
            </div>
            <p className="text-sm font-semibold text-gray-300">
              Book your pitch in seconds via WhatsApp
            </p>
          </div>
        </header>

        <main className="max-w-5xl mx-auto px-4 py-6 space-y-6">
          {/* 2. Turf Info Card */}
          <section
            aria-label="Turf Information"
            className="rounded-2xl bg-[#0D1322] border-2 border-gray-800 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-lg"
          >
            <div className="space-y-1.5">
              <div className="flex items-center gap-2">
                <h1 className="text-xl sm:text-2xl font-black text-white">{turf_name}</h1>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-black uppercase bg-[#10B981]/15 text-[#10B981] border border-[#10B981]/40">
                  {turf_city}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-4 text-xs font-bold text-gray-400">
                <span className="flex items-center gap-1.5">
                  <Clock className="w-4 h-4 text-[#06B6D4]" />
                  Operating Hours: 6:00 AM – 2:00 AM
                </span>
                <span className="flex items-center gap-1.5">
                  <MapPin className="w-4 h-4 text-[#10B981]" />
                  {turf_city}
                </span>
              </div>
            </div>

            {maps_url && (
              <a
                href={maps_url}
                target="_blank"
                rel="noopener noreferrer"
                data-testid="google-maps-link"
                className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-gray-900 hover:bg-gray-800 text-[#06B6D4] border border-[#06B6D4]/50 text-xs font-black uppercase tracking-wide transition"
              >
                <MapPin className="w-4 h-4" />
                Google Maps
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            )}
          </section>

          {/* 3. 7-Day Availability Grid Controls */}
          <section className="space-y-4">
            {/* Date Pills (DayPicker) */}
            <div>
              <div className="flex items-center gap-2 mb-2 text-xs font-black uppercase text-gray-400">
                <Calendar className="w-4 h-4 text-[#10B981]" />
                <span>7-Day Availability Schedule</span>
              </div>
              <div
                role="tablist"
                aria-label="Select Date"
                className="flex items-center gap-2 overflow-x-auto pb-2"
              >
                {datePills.map((d) => {
                  const isSelected = d.dateStr === selectedDate;
                  return (
                    <button
                      key={d.dateStr}
                      type="button"
                      role="tab"
                      aria-selected={isSelected}
                      data-testid={`date-pill-${d.dateStr}`}
                      onClick={() => setSelectedDate(d.dateStr)}
                      className={`px-3.5 py-2 rounded-xl border text-left shrink-0 transition ${
                        isSelected
                          ? 'bg-[#10B981] text-black border-[#10B981] font-black shadow-[0_0_15px_rgba(16,185,129,0.3)]'
                          : 'bg-[#0D1322] text-gray-300 border-gray-800 hover:border-gray-600 font-bold'
                      }`}
                    >
                      <div className="text-[10px] uppercase opacity-80">{d.dayShort}</div>
                      <div className="text-xs font-mono">{d.label}</div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Pitch Type Selector Tabs */}
            <div
              role="tablist"
              aria-label="Select Pitch Type"
              className="flex flex-wrap items-center gap-2"
            >
              {pitchTypesList.map((pitch) => {
                const isSelected = pitch === selectedPitch;
                return (
                  <button
                    key={pitch}
                    type="button"
                    role="tab"
                    aria-selected={isSelected}
                    data-testid={`pitch-tab-${pitch}`}
                    onClick={() => setSelectedPitch(pitch)}
                    className={`px-4 py-2 rounded-xl text-xs font-black uppercase tracking-wide border transition ${
                      isSelected
                        ? 'bg-[#06B6D4] text-black border-[#06B6D4] shadow-[0_0_12px_rgba(6,182,212,0.35)]'
                        : 'bg-[#0D1322] text-gray-300 border-gray-800 hover:border-gray-600'
                    }`}
                  >
                    {pitch}
                  </button>
                );
              })}
            </div>

            {/* Slot Cards Grid */}
            <div
              data-testid="public-slots-grid"
              className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 pt-2"
            >
              {filteredSlots.map((slot) => {
                const startLabel = formatSlotTimeLabel(slot.start_time);
                const endLabel = formatSlotTimeLabel(slot.end_time);

                if (slot.status === 'AVAILABLE') {
                  const waHref = buildWhatsAppBookingHref(
                    effectiveWhatsAppNumber,
                    slot.pitch_type,
                    slot.date,
                    slot.start_time
                  );

                  return (
                    <div
                      key={slot.slot_id}
                      data-testid={`public-slot-${slot.slot_id}`}
                      className="rounded-2xl bg-[#0D1322] border-2 border-[#10B981] p-4 flex flex-col justify-between gap-4 shadow-[0_0_20px_rgba(16,185,129,0.1)]"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <span className="text-xs font-black uppercase text-[#10B981]">
                            Available
                          </span>
                          <div className="text-lg font-black font-mono text-white mt-0.5">
                            {startLabel} – {endLabel}
                          </div>
                          {slot.is_cross_midnight && (
                            <span className="inline-block mt-1 text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-[#06B6D4]/20 text-[#06B6D4]">
                              Late Night Owl
                            </span>
                          )}
                        </div>
                        <div className="text-right font-mono">
                          <div className="text-sm font-black text-white">
                            ₹{slot.hourly_rate}
                          </div>
                          <div className="text-[10px] text-gray-400 font-bold">/ hour</div>
                        </div>
                      </div>

                      <a
                        href={waHref}
                        target="_blank"
                        rel="noopener noreferrer"
                        data-testid={`wa-book-btn-${slot.slot_id}`}
                        className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-[#10B981] hover:bg-emerald-400 text-black font-black text-xs uppercase tracking-wide transition"
                      >
                        <MessageCircle className="w-4 h-4" />
                        WhatsApp to Book
                      </a>
                    </div>
                  );
                }

                if (slot.status === 'BOOKED' || slot.status === 'HELD') {
                  const isHeld = slot.status === 'HELD';
                  return (
                    <div
                      key={slot.slot_id}
                      data-testid={`public-slot-${slot.slot_id}`}
                      className={`rounded-2xl bg-[#0D1322]/70 border-2 p-4 flex flex-col justify-between gap-4 ${
                        isHeld ? 'border-[#F59E0B]/60' : 'border-gray-700'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <span
                            className={`text-xs font-black uppercase ${
                              isHeld ? 'text-[#F59E0B]' : 'text-gray-400'
                            }`}
                          >
                            Taken
                          </span>
                          <div className="text-lg font-black font-mono text-gray-300 mt-0.5">
                            {startLabel} – {endLabel}
                          </div>
                        </div>
                        <div className="text-right font-mono">
                          <div className="text-sm font-black text-gray-400">
                            ₹{slot.hourly_rate}
                          </div>
                          <div className="text-[10px] text-gray-500 font-bold">/ hour</div>
                        </div>
                      </div>

                      <div className="w-full py-2 px-3 rounded-xl bg-gray-900 text-gray-400 font-black text-xs uppercase text-center border border-gray-800">
                        Taken
                      </div>
                    </div>
                  );
                }

                // BLOCKED status
                return (
                  <div
                    key={slot.slot_id}
                    data-testid={`public-slot-${slot.slot_id}`}
                    className="rounded-2xl bg-[#0D1322]/40 border-2 border-gray-800 p-4 flex flex-col justify-between gap-4 opacity-60"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="text-xs font-black uppercase text-gray-500">
                          Unavailable
                        </span>
                        <div className="text-lg font-black font-mono text-gray-500 line-through mt-0.5">
                          {startLabel} – {endLabel}
                        </div>
                      </div>
                      <div className="text-right font-mono">
                        <div className="text-sm font-black text-gray-500 line-through">
                          ₹{slot.hourly_rate}
                        </div>
                      </div>
                    </div>

                    <div className="w-full py-2 px-3 rounded-xl bg-gray-950 text-gray-500 font-bold text-xs uppercase text-center line-through">
                      Blocked
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        </main>
      </div>

      {/* 5. Footer */}
      <footer className="border-t border-gray-800 bg-[#0D1322] px-4 py-4 mt-12">
        <div className="max-w-5xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2 text-xs font-bold text-gray-400">
          <span>Powered by BoxMyPitch</span>
          <a
            href={`https://wa.me/${String(effectiveWhatsAppNumber).replace(/[^0-9]/g, '')}`}
            target="_blank"
            rel="noopener noreferrer"
            className="text-[#10B981] hover:underline flex items-center gap-1.5"
          >
            <MessageCircle className="w-4 h-4" />
            WhatsApp Concierge Support
          </a>
        </div>
      </footer>
    </div>
  );
};

export default PublicBookingPortalView;
