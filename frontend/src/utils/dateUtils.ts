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
