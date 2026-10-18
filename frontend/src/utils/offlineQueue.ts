import { OfflineSettlementItem, OfflineSettlementBatch } from '../types/slot';

const STORAGE_KEY = 'pitchbox_offline_settlement_queue_v1';

export function getOfflineQueue(): OfflineSettlementItem[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function enqueueOfflineSettlement(item: OfflineSettlementItem): OfflineSettlementItem[] {
  const current = getOfflineQueue();
  const deduplicated = current.filter((existing) => existing.booking_id !== item.booking_id);
  const updated = [...deduplicated, item];
  localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
  return updated;
}

export function clearOfflineQueue(): void {
  localStorage.removeItem(STORAGE_KEY);
}

export function generateSwipeToken(bookingId: string, amount: number): string {
  const timestamp = Date.now();
  return `SWIPE_VERIFIED_${bookingId}_${amount.toFixed(2)}_${timestamp}`;
}

export async function flushOfflineSettlements(
  turfId: string
): Promise<{ drained: boolean; reconciledCount: number }> {
  const queue = getOfflineQueue();
  if (queue.length === 0) {
    return { drained: true, reconciledCount: 0 };
  }

  const batchPayload: OfflineSettlementBatch = {
    turf_id: turfId,
    settlements: queue,
  };

  const response = await fetch('/api/v1/crm/settle-offline', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(batchPayload),
  });

  if (!response.ok) {
    throw new Error(`Failed to drain offline queue: HTTP ${response.status}`);
  }

  const data = await response.json();
  clearOfflineQueue();
  return {
    drained: true,
    reconciledCount: typeof data.reconciled_count === 'number' ? data.reconciled_count : queue.length,
  };
}
