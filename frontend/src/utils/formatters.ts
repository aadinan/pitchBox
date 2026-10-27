/**
 * Formats a number into Indian Rupee currency string format (e.g. ₹1,200).
 */
export function formatINR(amount: number | null | undefined): string {
  if (amount == null || Number.isNaN(amount)) {
    return '₹0';
  }
  return `₹${Math.round(amount).toLocaleString('en-IN')}`;
}

export function formatCurrency(amount: number | null | undefined): string {
  return formatINR(amount);
}
