import { useState, useEffect, useCallback, useMemo } from 'react';
import {
  TurfSlot,
  Ground,
  CalendarDay,
  PitchType,
  SlotStatus,
} from '../types/slot';

const DEFAULT_GROUNDS: Ground[] = [
  {
    ground_id: 'ground-a',
    name: 'Ground A',
    pitch_types: ['5s Football', '7s Football'],
    is_active: true,
  },
  {
    ground_id: 'ground-b',
    name: 'Ground B',
    pitch_types: ['11s Football', 'Box Cricket'],
    is_active: true,
  },
];

function toDateKey(d: Date): string {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function buildSevenDayHeaders(baseDate: Date = new Date()): Array<{
  date: string;
  display_label: string;
}> {
  const headers: Array<{ date: string; display_label: string }> = [];
  for (let i = 0; i < 7; i += 1) {
    const d = new Date(baseDate);
    d.setHours(0, 0, 0, 0);
    d.setDate(d.getDate() + i);
    const dateStr = toDateKey(d);
    let label = '';
    if (i === 0) {
      label = 'Today';
    } else if (i === 1) {
      label = 'Tomorrow';
    } else {
      label = d.toLocaleDateString('en-GB', {
        weekday: 'short',
        day: '2-digit',
        month: 'short',
      });
    }
    headers.push({ date: dateStr, display_label: label });
  }
  return headers;
}

export function normalizeSlotWithCrossMidnight(
  rawSlot: Partial<TurfSlot> & {
    slot_id: string;
    start_time: string;
    end_time: string;
    status: SlotStatus;
    hourly_rate: number;
  },
  fallbackTurfId: string,
  fallbackGroundId: string,
  fallbackGroundName: string
): TurfSlot {
  const startDateObj = new Date(rawSlot.start_time);
  const endDateObj = new Date(rawSlot.end_time);
  const startHour = startDateObj.getHours();
  const logicalDate = rawSlot.date || toDateKey(startDateObj);
  const endDateStr = toDateKey(endDateObj);
  const isCrossMidnight =
    typeof rawSlot.is_cross_midnight === 'boolean'
      ? rawSlot.is_cross_midnight
      : startHour >= 22 || endDateStr !== logicalDate;

  const nextDayDate = new Date(startDateObj);
  nextDayDate.setDate(nextDayDate.getDate() + 1);

  return {
    slot_id: rawSlot.slot_id,
    turf_id: rawSlot.turf_id || fallbackTurfId,
    pitch_type: (rawSlot.pitch_type as PitchType) || '7s Football',
    start_time: rawSlot.start_time,
    end_time: rawSlot.end_time,
    status: rawSlot.status,
    hourly_rate: rawSlot.hourly_rate,
    hold_expires_at: rawSlot.hold_expires_at,
    block_reason: rawSlot.block_reason,
    flash_discount_active: rawSlot.flash_discount_active,
    booking: rawSlot.booking,
    date: logicalDate,
    is_cross_midnight: isCrossMidnight,
    cross_midnight_end_date: isCrossMidnight
      ? rawSlot.cross_midnight_end_date || toDateKey(nextDayDate)
      : undefined,
    ground_id: rawSlot.ground_id || fallbackGroundId,
    ground_name: rawSlot.ground_name || fallbackGroundName,
  };
}

export interface UseMultiGroundSlotsResult {
  days: CalendarDay[];
  grounds: Ground[];
  selectedGroundId: string | null;
  setSelectedGroundId: (id: string | null) => void;
  selectedDate: string;
  setSelectedDate: (date: string) => void;
  isLoading: boolean;
  error: string | null;
  refetch: () => void;
}

const DEFAULT_GROUND_IDS = ['ground-a', 'ground-b'];

export function useMultiGroundSlots(
  turf_id: string,
  ground_ids: string[] = DEFAULT_GROUND_IDS,
  initialSlots?: TurfSlot[]
): UseMultiGroundSlotsResult {
  const dayHeaders = useMemo(() => buildSevenDayHeaders(new Date()), []);

  const grounds = useMemo<Ground[]>(() => {
    if (!ground_ids || ground_ids.length === 0) {
      return DEFAULT_GROUNDS;
    }
    return ground_ids.map((gid, idx) => {
      const preset = DEFAULT_GROUNDS.find((g) => g.ground_id === gid);
      if (preset) return preset;
      const letter = String.fromCharCode(65 + idx);
      return {
        ground_id: gid,
        name: `Ground ${letter}`,
        pitch_types:
          idx % 2 === 0
            ? ['5s Football', '7s Football']
            : ['11s Football', 'Box Cricket'],
        is_active: true,
      };
    });
  }, [ground_ids]);

  const normalizedInitialSlots = useMemo(() => {
    if (!initialSlots || initialSlots.length === 0) return [];
    const todayStr = dayHeaders[0]?.date || toDateKey(new Date());
    return initialSlots.map((slot, index) => {
      const assignedGround = grounds[index % grounds.length] || DEFAULT_GROUNDS[0];
      const norm = normalizeSlotWithCrossMidnight(
        slot,
        turf_id,
        slot.ground_id || assignedGround.ground_id,
        slot.ground_name || assignedGround.name
      );
      return {
        ...norm,
        date: slot.date || todayStr,
      };
    });
  }, [initialSlots, grounds, turf_id, dayHeaders]);

  const [fetchedSlots, setFetchedSlots] = useState<TurfSlot[]>([]);
  const liveSlots = (initialSlots && initialSlots.length > 0) ? normalizedInitialSlots : fetchedSlots;

  const [selectedGroundId, setSelectedGroundIdState] = useState<string | null>(
    grounds[0]?.ground_id ?? null
  );
  const [selectedDate, setSelectedDate] = useState<string>(
    dayHeaders[0]?.date ?? toDateKey(new Date())
  );
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const fetchAllGroundSlots = useCallback(async () => {
    if (typeof fetch === 'undefined') return;
    setIsLoading(true);
    setError(null);

    try {
      const requests = grounds.map(async (g) => {
        const res = await fetch(
          `/api/v1/crm/slots/${encodeURIComponent(
            turf_id
          )}?ground_id=${encodeURIComponent(g.ground_id)}&days=7`
        );
        if (!res.ok) {
          throw new Error(`Failed to fetch slots for ${g.name}`);
        }
        const data = await res.json();
        if (!Array.isArray(data)) {
          return [];
        }
        return data.map((raw) =>
          normalizeSlotWithCrossMidnight(raw, turf_id, g.ground_id, g.name)
        );
      });

      const results = await Promise.all(requests);
      const merged = results.flat();
      if (merged.length > 0) {
        // Deduplicate by slot_id
        const map = new Map<string, TurfSlot>();
        for (const s of merged) {
          map.set(s.slot_id, s);
        }
        setFetchedSlots(Array.from(map.values()));
      }
    } catch (err) {
      if (!initialSlots || initialSlots.length === 0) {
        setError(err instanceof Error ? err.message : 'Unable to load slots');
      }
    } finally {
      setIsLoading(false);
    }
  }, [grounds, turf_id, initialSlots]);

  useEffect(() => {
    if (initialSlots && initialSlots.length > 0) {
      return;
    }
    void fetchAllGroundSlots();
  }, [fetchAllGroundSlots, initialSlots]);

  const days = useMemo<CalendarDay[]>(() => {
    return dayHeaders.map((header) => {
      const slotsForDay = liveSlots.filter((slot) => {
        const logicalDate =
          slot.date || toDateKey(new Date(slot.start_time));
        return logicalDate === header.date;
      });
      return {
        date: header.date,
        display_label: header.display_label,
        slots: slotsForDay,
      };
    });
  }, [dayHeaders, liveSlots]);

  const setSelectedGroundId = useCallback((id: string | null) => {
    setSelectedGroundIdState(id);
  }, []);

  return {
    days,
    grounds,
    selectedGroundId,
    setSelectedGroundId,
    selectedDate,
    setSelectedDate,
    isLoading,
    error,
    refetch: () => {
      void fetchAllGroundSlots();
    },
  };
}
