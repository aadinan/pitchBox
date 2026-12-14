import { AlertCircle, CheckCircle2, Clock, RefreshCw } from 'lucide-react';
import { SITE_CONFIG } from '../lib/config';

const TIERS = [
  {
    window: 'More than 24 Hours Before Kickoff',
    badge: '> 24h Prior',
    outcome: '100% Store Credit Voucher / Coupon Code',
    badgeClass: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
    icon: CheckCircle2,
    iconColor: 'text-emerald-600',
    details:
      'Eligible for a 100% refund issued as a Store Credit Voucher / Coupon Code (auto-generated and sent directly on WhatsApp), redeemable toward a future booking at the same turf venue.',
  },
  {
    window: 'Between 12 and 24 Hours Before Kickoff',
    badge: '12–24h Prior',
    outcome: 'No Refund · Reschedule Allowed (Max 2 Times)',
    badgeClass: 'bg-amber-50 text-amber-800 ring-amber-600/20',
    icon: Clock,
    iconColor: 'text-amber-600',
    details:
      'No refund or voucher is issued. However, players may reschedule or modify their booking date or time slot up to a maximum of 2 times, subject to pitch availability.',
  },
  {
    window: 'Less than 12 Hours Before Kickoff or No-Show',
    badge: '< 12h / No-Show',
    outcome: 'No Refund & No Reschedule',
    badgeClass: 'bg-rose-50 text-rose-700 ring-rose-600/20',
    icon: AlertCircle,
    iconColor: 'text-rose-600',
    details:
      'No refund, no Store Credit Voucher, and no reschedule under any condition. 100% of the booking advance is forfeited to the turf owner to cover blocked prime-time slot inventory.',
  },
] as const;

export function RefundPolicyPage() {
  return (
    <div className="py-12 sm:py-16 lg:py-20">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <div className="surface-card rounded-3xl p-6 sm:p-10 lg:p-12">
          <span className="inline-flex rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
            Cancellation &amp; Refund Policy
          </span>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
            Refund &amp; Cancellation Policy
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            Effective Date: January 1, 2025 · Entity: {SITE_CONFIG.legalName}
          </p>

          <p className="mt-6 text-sm leading-relaxed text-slate-600">
            Sports turf time slots are perishable inventory. To keep turf booking fair for
            both players and independent turf owners, all bookings confirmed through{' '}
            <strong>BoxMyPitch</strong> follow the transparent 3-tier player cancellation
            policy below.
          </p>

          {/* 3-Tier Visual Cards */}
          <div className="mt-8 grid grid-cols-1 gap-4">
            {TIERS.map((tier) => {
              const Icon = tier.icon;
              return (
                <div
                  key={tier.window}
                  className="rounded-2xl border border-slate-200/80 bg-slate-50/70 p-5 sm:p-6"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <Icon className={`h-5 w-5 ${tier.iconColor}`} aria-hidden="true" />
                      <h2 className="text-base font-bold text-slate-900">
                        {tier.window}
                      </h2>
                    </div>
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-bold ring-1 ring-inset ${tier.badgeClass}`}
                    >
                      {tier.badge}
                    </span>
                  </div>
                  <p className="mt-2 text-sm font-bold text-slate-900">{tier.outcome}</p>
                  <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
                    {tier.details}
                  </p>
                </div>
              );
            })}
          </div>

          {/* Detailed Policy Clauses */}
          <div className="mt-10 space-y-7 text-sm leading-relaxed text-slate-600">
            <section>
              <h2 className="text-lg font-bold text-slate-900">
                1. Non-Cash &amp; Venue-Specific Match Credit Vouchers
              </h2>
              <p className="mt-2">
                Match Credit Vouchers issued for eligible cancellations are{' '}
                <strong>non-cash, non-transferable to bank/UPI</strong>, and{' '}
                <strong>strictly venue-specific</strong>. Vouchers can only be redeemed
                toward a future booking at the exact same turf venue where the original
                booking was placed, using the same WhatsApp phone number, subject to slot
                availability.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
                2. Late UPI Payments After 5-Minute Slot Hold Expiry
              </h2>
              <p className="mt-2">
                When a player initiates checkout on WhatsApp, BoxMyPitch locks the chosen
                slot for <strong>5 minutes</strong>. If a player completes a UPI payment
                after the 5-minute hold has expired and another player has already booked
                that slot:
              </p>
              <ul className="mt-2 list-disc space-y-1.5 pl-5">
                <li>
                  By default, the received amount is automatically converted into a{' '}
                  <strong>100% Match Credit Voucher</strong> for immediate rebooking of an
                  alternate open slot at that venue; or
                </li>
                <li>
                  If the turf venue is closed, permanently unavailable, or unable to offer
                  an alternate slot, a refund to the original payment source will be
                  initiated in accordance with Cashfree payment gateway timelines
                  (typically <strong>5–7 business days</strong> depending on the issuing
                  bank).
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
                3. Weather / Venue-Initiated Cancellations
              </h2>
              <p className="mt-2">
                In the event a turf owner closes a pitch due to unsafe playing conditions,
                heavy rainout, or maintenance, the Venue Operator may reschedule the slot
                or authorize a Match Credit Voucher or refund directly per their venue
                policy. Players should coordinate venue-level weather reschedules directly
                with the turf caretaker or venue owner listed on their Match Pass PNG.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
                4. B2B Platform Fee Policy (For Turf Owners)
              </h2>
              <p className="mt-2">
                BoxMyPitch does not charge monthly retainers or upfront subscription fees.
                The ₹20/hr platform fee applies strictly on confirmed bookings after the
                first 100 free bookings and is non-refundable once the booking automation,
                WhatsApp messaging, and Match Pass generation service has been delivered.
              </p>
            </section>

            <section className="rounded-2xl border border-slate-200/80 bg-slate-50 p-5">
              <div className="flex items-start gap-3">
                <RefreshCw
                  className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600"
                  aria-hidden="true"
                />
                <div>
                  <h2 className="text-base font-bold text-slate-900">
                    Need Help With a Booking Payment or Voucher?
                  </h2>
                  <p className="mt-1">
                    Contact <strong>{SITE_CONFIG.legalName}</strong> with your Match Pass
                    Booking ID and UPI transaction reference:
                  </p>
                  <p className="mt-2">
                    WhatsApp / Phone:{' '}
                    <a
                      href={SITE_CONFIG.whatsappBaseUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-semibold text-emerald-700 hover:underline"
                    >
                      {SITE_CONFIG.supportPhone}
                    </a>{' '}
                    · Email:{' '}
                    <a
                      href={`mailto:${SITE_CONFIG.supportEmail}`}
                      className="font-semibold text-emerald-700 hover:underline"
                    >
                      {SITE_CONFIG.supportEmail}
                    </a>
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Support Hours: {SITE_CONFIG.supportHours} ·{' '}
                    {SITE_CONFIG.physicalAddress}
                  </p>
                </div>
              </div>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
