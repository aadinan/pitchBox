import { Link } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Clock, RefreshCw } from 'lucide-react';
import { SITE_CONFIG } from '../lib/config';

const TIERS = [
  {
    window: 'More than 24 Hours Before Kickoff',
    badge: '> 24h Prior',
    outcome: '100% Store Credit Voucher (90-Day Validity)',
    badgeClass: 'bg-brand-frost text-brand-brunswick ring-brand-forest/20',
    icon: CheckCircle2,
    iconColor: 'text-brand-forest',
    details:
      'Eligible for a 100% Store Credit Voucher / Coupon Code with 90-day validity from date of issue (auto-generated and sent directly on WhatsApp), redeemable toward a future booking at the same turf venue.',
  },
  {
    window: 'Between 12 and 24 Hours Before Kickoff',
    badge: '12–24h Prior',
    outcome: 'Up to 2 Reschedules Allowed · No Refund',
    badgeClass: 'bg-amber-50 text-amber-800 ring-amber-600/20',
    icon: Clock,
    iconColor: 'text-amber-600',
    details:
      'No cash refund or Store Credit Voucher is issued. However, players may reschedule or modify their booking date or time slot up to a maximum of 2 times, subject to pitch availability.',
  },
  {
    window: 'Less than 12 Hours Before Kickoff or No-Show',
    badge: '< 12h / No-Show',
    outcome: 'Forfeited · No Refund & No Reschedule',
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
          <span className="inline-flex rounded-full bg-brand-frost px-3 py-1 text-xs font-semibold text-brand-brunswick">
            Cancellation &amp; Refund Policy · Version 2026-12-v2
          </span>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-brand-obsidian sm:text-4xl">
            Refund &amp; Cancellation Policy
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            Effective Date: December 24, 2026 · Entity: {SITE_CONFIG.legalName}
          </p>

          <p className="mt-6 text-sm leading-relaxed text-slate-600">
            Sports turf time slots are perishable inventory. To keep turf booking fair for
            both players and independent turf owners, all bookings confirmed through{' '}
            <strong>BoxMyPitch</strong> follow the transparent 3-tier player cancellation
            and reschedule policy below.
          </p>

          {/* 3-Tier Visual Cards */}
          <div className="mt-8 grid grid-cols-1 gap-4">
            {TIERS.map((tier) => {
              const Icon = tier.icon;
              return (
                <div
                  key={tier.window}
                  className="rounded-2xl border border-surface-border bg-brand-chalk/70 p-5 sm:p-6"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <Icon className={`h-5 w-5 ${tier.iconColor}`} aria-hidden="true" />
                      <h2 className="text-base font-bold text-brand-obsidian">
                        {tier.window}
                      </h2>
                    </div>
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-bold tabular-nums ring-1 ring-inset ${tier.badgeClass}`}
                    >
                      {tier.badge}
                    </span>
                  </div>
                  <p className="mt-2 text-sm font-bold text-brand-obsidian">{tier.outcome}</p>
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
              <h2 className="text-lg font-bold text-brand-obsidian">
                1. Non-Cash &amp; Venue-Specific Store Credit Vouchers (90-Day Validity)
              </h2>
              <p className="mt-2">
                Store Credit Vouchers issued for eligible cancellations (&gt;24 hours
                before kickoff) are{' '}
                <strong>non-cash, non-transferable to bank/UPI</strong>, valid for{' '}
                <strong>90 days</strong> from issuance, and{' '}
                <strong>strictly venue-specific</strong>. Vouchers can only be redeemed
                toward a future booking at the exact same turf venue where the original
                booking was placed, using the same WhatsApp phone number, subject to slot
                availability.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-brand-obsidian">
                2. Late UPI Payments After 5-Minute Slot Hold Expiry
              </h2>
              <p className="mt-2">
                When a player initiates checkout via WhatsApp or the Consumer Web Portal,
                BoxMyPitch locks the chosen slot for <strong>5 minutes</strong>. If a
                player completes a UPI payment after the 5-minute hold has expired and
                another player has already booked that slot:
              </p>
              <ul className="mt-2 list-disc space-y-1.5 pl-5">
                <li>
                  By default, the received amount is automatically converted into a{' '}
                  <strong>100% Store Credit Voucher (90-day validity)</strong> for
                  immediate rebooking of an alternate open slot at that venue; or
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
              <h2 className="text-lg font-bold text-brand-obsidian">
                3. Weather / Venue-Initiated Cancellations
              </h2>
              <p className="mt-2">
                In the event a turf owner closes a pitch due to unsafe playing conditions,
                heavy rainout, or maintenance, the Venue Operator may reschedule the slot
                or authorize a Store Credit Voucher or refund directly per their venue
                policy. Players should coordinate venue-level weather reschedules directly
                with the turf caretaker or venue owner listed on their Match Pass PNG.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-brand-obsidian">
                4. B2B Universal Platform Fee Policy (For Turf Owners &amp; Partners)
              </h2>
              <p className="mt-2">
                BoxMyPitch applies a universal Platform Fee of{' '}
                <strong className="tabular-nums text-brand-obsidian">
                  INR 20 + applicable GST per booked hour
                </strong>{' '}
                across <strong>all booking channels</strong>—including{' '}
                <strong>WhatsApp, Walk-In, Caretaker POS, CRM, and Bulk bookings</strong>.
                Platform Fees are non-refundable once the booking record, slot lock, or
                Match Pass service has been processed. BoxMyPitch reserves the unilateral
                right to revise or increase Platform Fees at any time without prior
                partner approval, effective upon publication or email/WhatsApp intimation,
                as detailed in our{' '}
                <Link
                  to="/terms"
                  className="font-semibold text-brand-forest hover:text-brand-brunswick hover:underline"
                >
                  Terms &amp; Partner Agreement
                </Link>
                .
              </p>
            </section>

            <section className="rounded-2xl border border-surface-border bg-brand-chalk p-5">
              <div className="flex items-start gap-3">
                <RefreshCw
                  className="mt-0.5 h-5 w-5 shrink-0 text-brand-forest"
                  aria-hidden="true"
                />
                <div>
                  <h2 className="text-base font-bold text-brand-obsidian">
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
                      className="font-semibold text-brand-forest hover:text-brand-brunswick hover:underline tabular-nums"
                    >
                      {SITE_CONFIG.supportPhone}
                    </a>{' '}
                    · Email:{' '}
                    <a
                      href={`mailto:${SITE_CONFIG.supportEmail}`}
                      className="font-semibold text-brand-forest hover:text-brand-brunswick hover:underline"
                    >
                      {SITE_CONFIG.supportEmail}
                    </a>
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Support Hours: {SITE_CONFIG.supportHours} ·{' '}
                    {SITE_CONFIG.physicalAddress}
                  </p>
                  <div className="mt-4 flex flex-wrap gap-2.5 border-t border-surface-border pt-4">
                    <Link
                      to="/turfs"
                      className="inline-flex min-h-[44px] items-center rounded-brand-md bg-brand-forest px-4 py-2 text-xs font-semibold text-white hover:bg-brand-brunswick"
                    >
                      Browse Open Turfs
                    </Link>
                    <Link
                      to="/terms"
                      className="inline-flex min-h-[44px] items-center rounded-brand-md border border-surface-border bg-white px-4 py-2 text-xs font-semibold text-brand-obsidian hover:bg-surface-cardMuted"
                    >
                      Terms &amp; Partner Agreement
                    </Link>
                  </div>
                </div>
              </div>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
