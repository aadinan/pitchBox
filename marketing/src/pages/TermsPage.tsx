import { Link } from 'react-router-dom';
import { SITE_CONFIG } from '../lib/config';

export function TermsPage() {
  return (
    <div className="py-12 sm:py-16 lg:py-20">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <div className="surface-card rounded-3xl p-6 sm:p-10 lg:p-12">
          <span className="inline-flex rounded-full bg-brand-frost px-3 py-1 text-xs font-semibold text-brand-brunswick">
            Legal &amp; Partner Agreement · Version 2026-12-v2
          </span>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-brand-obsidian sm:text-4xl">
            Terms of Service &amp; Partner Agreement
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            Effective Date: December 24, 2026 · Version: <span className="font-mono font-semibold text-brand-obsidian">2026-12-v2</span> · Entity:{' '}
            {SITE_CONFIG.legalName} ({SITE_CONFIG.entityType})
          </p>

          <div className="mt-8 space-y-8 text-sm leading-relaxed text-slate-600">
            <section>
              <h2 className="text-lg font-bold text-brand-obsidian">
                1. Acceptance, Deemed Consent &amp; Section 10A IT Act Electronic Telemetry
              </h2>
              <p className="mt-2">
                These Terms of Service &amp; Partner Agreement (“Terms”) govern your access
                to and use of the website <strong>https://boxmypitch.in</strong>, the web
                CRM and Owner HQ application <strong>https://app.boxmypitch.in</strong>,
                the Caretaker Mobile App, the WhatsApp Booking Bot, and all related booking
                automation, Match Pass generation, and POS services (collectively, the
                “Platform”) operated by <strong>{SITE_CONFIG.legalName}</strong>, having
                its principal place of business at{' '}
                <strong>{SITE_CONFIG.physicalAddress}</strong> (“BoxMyPitch”, “we”, “us”,
                or “our”).
              </p>
              <p className="mt-2">
                <strong>Automatic &amp; Deemed Acceptance:</strong> By signing in to any
                BoxMyPitch account, onboarding a turf facility, logging a booking, or
                continuing to access or use the Platform as a turf owner, partner, manager,
                caretaker, or player (“User”), you automatically and unconditionally accept
                and agree to be legally bound by these Terms, including all applicable
                Platform Fees and future fee revisions.
              </p>
              <div className="mt-3 rounded-2xl border border-brand-forest/20 bg-brand-frost/50 p-4 text-xs leading-relaxed text-brand-obsidian">
                <p className="font-bold text-brand-brunswick">
                  Electronic Contract Validity &amp; Audit Telemetry Notice (Section 10A, IT Act, 2000)
                </p>
                <p className="mt-1 text-slate-700">
                  This document is an electronic record under the Information Technology
                  Act, 2000 and does not require physical or wet-ink signatures. Pursuant
                  to <strong>Section 10A of the Information Technology Act, 2000</strong>{' '}
                  (validity of contracts formed through electronic means), each login or
                  continued session automatically records verifiable electronic acceptance
                  telemetry—including the exact UTC/IST acceptance timestamp, active Terms
                  version (<span className="font-mono font-semibold">2026-12-v2</span>),
                  originating client IP address, and browser/device User-Agent—which
                  constitutes conclusive, legally binding evidence of your consent.
                </p>
              </div>
            </section>

            <section>
              <h2 className="text-lg font-bold text-brand-obsidian">
                2. Intermediary Disclaimer (Section 79 of the IT Act, 2000 &amp; IT Rules,
                2021)
              </h2>
              <p className="mt-2">
                BoxMyPitch operates strictly as a B2B software technology provider and an
                “intermediary” within the meaning of Section 2(1)(w) and Section 79 of the
                Information Technology Act, 2000 read with the Information Technology
                (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021.
                BoxMyPitch solely provides digital booking automation, slot management
                tools, and payment facilitation interfaces to independent third-party
                sports turf owners (“Venue Operators”).
              </p>
              <p className="mt-2">
                BoxMyPitch does not own, manage, control, inspect, or operate any physical
                turf, box cricket ground, court, lighting equipment, or sporting facility.
                The contract for physical turf access and playing services exists strictly
                and exclusively between the player and the respective Venue Operator.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-brand-obsidian">
                3. Universal Platform Fees, Unilateral Fee Revisions &amp; Cashfree Settlement
              </h2>
              <ul className="mt-2 list-disc space-y-2.5 pl-5">
                <li>
                  <strong>Universal Per-Hour Platform Fee Across All Channels:</strong>{' '}
                  Unless covered by an active written promotional waiver, BoxMyPitch
                  charges a universal Platform Fee of{' '}
                  <strong className="tabular-nums text-brand-obsidian">
                    INR 20 + applicable GST per booked hour
                  </strong>{' '}
                  on every confirmed booking recorded or processed across{' '}
                  <strong>all booking channels</strong>, including{' '}
                  <strong>
                    WhatsApp Booking Bot, Walk-In, Caretaker POS, Web CRM, and Bulk
                    bookings
                  </strong>
                  .
                </li>
                <li>
                  <strong>Unilateral Fee Revision Right:</strong> BoxMyPitch expressly
                  reserves the unilateral right to revise, modify, or increase Platform
                  Fees, convenience charges, or commercial pricing tiers at any time{' '}
                  <strong>without requiring prior partner approval</strong>. Any revised
                  fee structure shall take immediate effect upon publication on{' '}
                  <strong>https://boxmypitch.in/terms</strong> or upon intimation to the
                  Venue Operator via email or WhatsApp. Continued login or use of the
                  Platform after publication or intimation constitutes automatic, deemed
                  acceptance of the revised fees.
                </li>
                <li>
                  <strong>Payment Split &amp; Auto-Offset Authorization:</strong> Venue
                  Operators expressly authorize BoxMyPitch and our payment gateway partner,
                  Cashfree Payments India Pvt. Ltd. (“Cashfree”), to collect online player
                  booking advances and automatically split settlements via Cashfree Easy
                  Split (deducting the applicable Platform Fee plus GST and routing the
                  partner’s net share directly to their verified bank account, subject to
                  gateway charges and statutory taxes). Platform Fees accrued on offline
                  channels (Walk-In, Caretaker POS, CRM, and Bulk) may be automatically
                  reconciled via the Partner Auto-Offset Ledger or periodic settlement
                  invoices.
                </li>
                <li>
                  <strong>Balance Collection:</strong> Any remaining turf rental balance
                  payable at the venue is collected directly by the Venue Operator or
                  their caretaker via cash or venue Soundbox UPI. BoxMyPitch has no
                  responsibility for unpaid on-site balances or cash discrepancies at the
                  venue.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-lg font-bold text-brand-obsidian">
                4. Explicit Disclaimer of Venue, Safety &amp; Force Majeure Liability
              </h2>
              <p className="mt-2">
                To the maximum extent permitted under Indian law,{' '}
                <strong>{SITE_CONFIG.legalName}</strong> expressly disclaims any and all
                liability, claims, damages, or losses arising out of or relating to:
              </p>
              <ul className="mt-2 list-disc space-y-1.5 pl-5">
                <li>
                  Physical injuries, sports accidents, medical emergencies, dehydration,
                  or property damage sustained by any player, spectator, or staff member
                  at a venue;
                </li>
                <li>
                  Inclement weather, heavy rain, lightning, waterlogging, or rainouts;
                </li>
                <li>
                  Electricity failures, power cuts, generator failures, or floodlight
                  outages at any turf facility;
                </li>
                <li>
                  Turf surface quality, netting defects, equipment condition, parking
                  safety, or cleanliness;
                </li>
                <li>
                  Disputes between players and Venue Operators, double-bookings caused by
                  a caretaker failing to log offline walk-ins into the POS, or refusal of
                  entry by a Venue Operator;
                </li>
                <li>
                  Temporary service interruptions of third-party infrastructure including
                  Meta WhatsApp Cloud API, Cashfree payment rails, UPI banks, or telecom
                  networks.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-lg font-bold text-brand-obsidian">
                5. 3-Tier Cancellation, Reschedule &amp; Voucher Policy
              </h2>
              <p className="mt-2">
                All player cancellations, reschedules, no-shows, and late-payment hold
                expiries are governed strictly by our 3-tier{' '}
                <Link
                  to="/refund-policy"
                  className="font-semibold text-brand-forest hover:text-brand-brunswick hover:underline"
                >
                  Refund &amp; Cancellation Policy
                </Link>
                , which is incorporated herein by reference:
              </p>
              <ul className="mt-2 list-disc space-y-1.5 pl-5">
                <li>
                  <strong>More than 24 hours before kickoff (&gt;24h):</strong> 100%
                  venue-specific Store Credit Voucher with <strong>90-day validity</strong>.
                </li>
                <li>
                  <strong>12 to 24 hours before kickoff (12–24h):</strong> Up to{' '}
                  <strong>2 reschedules</strong> permitted (subject to slot availability);
                  no cash refund or voucher.
                </li>
                <li>
                  <strong>Less than 12 hours before kickoff or No-Show (&lt;12h):</strong>{' '}
                  Advance is <strong>forfeited</strong> (no refund, no voucher, and no
                  reschedule).
                </li>
              </ul>
              <p className="mt-2">
                Venue Operators are solely responsible for honoring valid venue-specific
                Store Credit Vouchers issued through the Platform.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-brand-obsidian">
                6. Strict Limitation of Liability
              </h2>
              <p className="mt-2">
                Notwithstanding anything to the contrary contained in these Terms or any
                other agreement, in no event shall <strong>{SITE_CONFIG.legalName}</strong>{' '}
                be liable for any indirect, incidental, special, punitive, consequential,
                or exemplary damages, including lost profits, lost turf revenue, or loss
                of goodwill. In all circumstances, BoxMyPitch’s maximum aggregate
                liability arising out of or in connection with any disputed booking shall
                be strictly capped at the{' '}
                <strong className="tabular-nums">
                  INR 20 per booked hour platform fee
                </strong>{' '}
                (excluding statutory taxes) actually earned and retained by BoxMyPitch for
                that specific disputed booking.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-brand-obsidian">
                7. Venue Operator Responsibilities &amp; Indemnity
              </h2>
              <p className="mt-2">
                Venue Operators represent that they hold valid legal rights, local civic
                permissions, and bank/KYC documentation to operate their sports venue and
                receive digital payments. You agree to indemnify, defend, and hold
                harmless <strong>{SITE_CONFIG.legalName}</strong> from all third-party
                claims, player disputes, chargebacks, regulatory penalties, or legal costs
                arising from your venue operations, breach of these Terms, or violation of
                applicable Indian laws.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-brand-obsidian">
                8. Account Suspension &amp; Intellectual Property
              </h2>
              <p className="mt-2">
                All software code, UI designs, Match Pass templates, logos, and workflows
                belong exclusively to {SITE_CONFIG.legalName}. We reserve the right to
                suspend or terminate access to the Platform without prior notice if we
                detect fraudulent transactions, excessive chargebacks, unpaid Platform Fee
                dues, misuse of the WhatsApp Cloud API, or conduct harmful to users or
                payment partners.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-brand-obsidian">
                9. Governing Law &amp; Exclusive Jurisdiction
              </h2>
              <p className="mt-2">
                These Terms shall be governed by and construed in accordance with the laws
                of India. Any dispute, claim, or legal proceeding arising out of or
                relating to the Platform or these Terms shall be subject to the{' '}
                <strong>
                  exclusive jurisdiction of the competent courts located in Kasaragod,
                  Kerala, India
                </strong>
                .
              </p>
            </section>

            <section className="rounded-2xl border border-surface-border bg-brand-chalk p-5">
              <h2 className="text-base font-bold text-brand-obsidian">
                Legal &amp; Support Contact
              </h2>
              <p className="mt-2">
                <strong>{SITE_CONFIG.legalName}</strong>
                <br />
                {SITE_CONFIG.physicalAddress}
                <br />
                Email:{' '}
                <a
                  href={`mailto:${SITE_CONFIG.supportEmail}`}
                  className="font-semibold text-brand-forest hover:text-brand-brunswick hover:underline"
                >
                  {SITE_CONFIG.supportEmail}
                </a>{' '}
                · Phone / WhatsApp:{' '}
                <a
                  href={SITE_CONFIG.telHref}
                  className="font-semibold text-brand-obsidian hover:text-brand-forest tabular-nums"
                >
                  {SITE_CONFIG.supportPhone}
                </a>
              </p>
              <div className="mt-4 flex flex-wrap gap-2.5 border-t border-surface-border pt-4">
                <Link
                  to="/turfs"
                  className="inline-flex min-h-[44px] items-center rounded-brand-md bg-brand-forest px-4 py-2 text-xs font-semibold text-white hover:bg-brand-brunswick"
                >
                  Browse Open Turfs
                </Link>
                <Link
                  to="/refund-policy"
                  className="inline-flex min-h-[44px] items-center rounded-brand-md border border-surface-border bg-white px-4 py-2 text-xs font-semibold text-brand-obsidian hover:bg-surface-cardMuted"
                >
                  View Refund Policy
                </Link>
              </div>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
