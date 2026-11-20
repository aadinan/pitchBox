/**
 * Date utilities for PitchBox / TurfBox operations.
 */

export function getTodayDateString(): string {
  const today = new Date();
  const y = today.getFullYear();
  const m = String(today.getMonth() + 1).padStart(2, '0');
  const d = String(today.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function formatDisplayDate(dateStr: string): string {
  if (!dateStr) return '';
  const parts = dateStr.split('-');
  if (parts.length !== 3) return dateStr;
  const [y, m, d] = parts.map(Number);
  const date = new Date(y, m - 1, d);
  const dayName = date.toLocaleDateString('en-US', { weekday: 'long' });
  const monthName = date.toLocaleDateString('en-US', { month: 'short' });
  return `${d} ${monthName} ${y}, ${dayName}`;
}

export interface DynamicDateRibbonItem {
  date: string;
  dayShort: string;
  dayNum: string;
  isToday?: boolean;
}

export function generateDateRibbon(centerDateStr?: string): DynamicDateRibbonItem[] {
  const todayStr = getTodayDateString();
  const targetDateStr = centerDateStr || todayStr;
  const [y, m, d] = targetDateStr.split('-').map(Number);
  const target = new Date(y, m - 1, d);

  // Generate 8 days starting from 2 days prior to target
  const start = new Date(target);
  start.setDate(target.getDate() - 2);

  const items: DynamicDateRibbonItem[] = [];
  for (let i = 0; i < 8; i++) {
    const cur = new Date(start);
    cur.setDate(start.getDate() + i);
    const cy = cur.getFullYear();
    const cm = String(cur.getMonth() + 1).padStart(2, '0');
    const cd = String(cur.getDate()).padStart(2, '0');
    const curIso = `${cy}-${cm}-${cd}`;
    const dayShort = cur.toLocaleDateString('en-US', { weekday: 'short' }).toUpperCase();

    items.push({
      date: curIso,
      dayShort: dayShort,
      dayNum: cd,
      isToday: curIso === todayStr,
    });
  }
  return items;
}

export function toIsoDateTimeRange(
  dateStr: string,
  startStr: string,
  endStr: string
): { startIso: string; endIso: string } {
  const parseHM = (tStr: string) => {
    if (tStr.includes('T')) {
      const timePart = tStr.split('T')[1];
      const [hhStr, mmStr] = timePart.split(':');
      const hh = parseInt(hhStr, 10) || 0;
      const mm = parseInt(mmStr, 10) || 0;
      return { hh, mm, totalMins: hh * 60 + mm };
    }
    const upper = tStr.trim().toUpperCase();
    const isPM = upper.includes('PM');
    const isAM = upper.includes('AM');
    const clean = upper.replace('AM', '').replace('PM', '').trim();
    const [hhStr, mmStr] = clean.split(':');
    let hh = parseInt(hhStr, 10) || 0;
    const mm = parseInt(mmStr, 10) || 0;
    if (isPM && hh < 12) hh += 12;
    if (isAM && hh === 12) hh = 0;
    return { hh, mm, totalMins: hh * 60 + mm };
  };

  const s = parseHM(startStr);
  const e = parseHM(endStr);
  const [y, m, d] = dateStr.split('-').map(Number);

  const startDt = new Date(Date.UTC(y, m - 1, d, s.hh, s.mm, 0));
  const endDay = e.totalMins <= s.totalMins ? d + 1 : d;
  const endDt = new Date(Date.UTC(y, m - 1, endDay, e.hh, e.mm, 0));

  return { startIso: startDt.toISOString(), endIso: endDt.toISOString() };
}
