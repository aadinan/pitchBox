import { Link } from 'react-router-dom';
import { SITE_CONFIG } from '../lib/config';

export function TermsPage() {
  return (
    <div className="py-12 sm:py-16 lg:py-20">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <div className="surface-card rounded-3xl p-6 sm:p-10 lg:p-12">
          <span className="inline-flex rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
            Legal &amp; Compliance
          </span>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
            Terms of Service
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            Effective Date: January 1, 2025 · Entity: {SITE_CONFIG.legalName} (
            {SITE_CONFIG.entityType})
          </p>

          <div className="mt-8 space-y-8 text-sm leading-relaxed text-slate-600">
            <section>
              <h2 className="text-lg font-bold text-slate-900">
                1. Acceptance &amp; Scope of Agreement
              </h2>
              <p className="mt-2">
                These Terms of Service (“Terms”) govern your access to and use of the
                website <strong>https://boxmypitch.in</strong>, the web application{' '}
                <strong>https://app.boxmypitch.in</strong>, the WhatsApp Booking Bot, and
                all related booking automation, Match Pass generation, and Caretaker POS
                services (collectively, the “Platform”) operated by{' '}
                <strong>{SITE_CONFIG.legalName}</strong>, having its principal place of
                business at <strong>{SITE_CONFIG.physicalAddress}</strong> (“BoxMyPitch”,
                “we”, “us”, or “our”). By accessing the Platform as a turf owner,
                caretaker, or player (“User”), you unconditionally agree to be bound by
                these Terms.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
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
              <h2 className="text-lg font-bold text-slate-900">
                3. Pricing, Platform Fees &amp; Cashfree Easy Split Settlement
              </h2>
              <ul className="mt-2 list-disc space-y-2 pl-5">
                <li>
                  <strong>Starter Launch Offer:</strong> Newly onboarded Venue Operators
                  receive their first 100 confirmed bookings completely free of BoxMyPitch
                  platform fees (₹0 setup fee, ₹0 monthly SaaS fee).
                </li>
                <li>
                  <strong>Standard Pay-As-You-Grow Pricing:</strong> After completion of
                  the first 100 bookings, BoxMyPitch charges a platform fee of{' '}
                  <strong>₹20 per booked hour</strong> on each confirmed booking processed
                  through the Platform.
                </li>
                <li>
                  <strong>Payment Split Authorization:</strong> Venue Operators expressly
                  authorize BoxMyPitch and our payment gateway partner, Cashfree Payments
                  India Pvt. Ltd. (“Cashfree”), to collect player UPI booking advances and
                  automatically split settlements via Cashfree Easy Split (for example,
                  routing ₹80/hr to the Venue Operator’s bank account and ₹20/hr to
                  BoxMyPitch out of a ₹100/hr advance, subject to applicable gateway
                  charges and statutory taxes).
                </li>
                <li>
                  <strong>Balance Collection:</strong> Any remaining turf rental balance
                  payable at the venue is collected directly by the Venue Operator or
                  their caretaker. BoxMyPitch has no responsibility for unpaid on-site
                  balances or cash discrepancies at the venue.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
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
              <h2 className="text-lg font-bold text-slate-900">
                5. Cancellations, Vouchers &amp; Refund Policy
              </h2>
              <p className="mt-2">
                All player cancellations, no-shows, and late-payment hold expiries are
                governed strictly by our{' '}
                <Link
                  to="/refund-policy"
                  className="font-semibold text-emerald-700 hover:underline"
                >
                  Refund &amp; Cancellation Policy
                </Link>
                , which is incorporated herein by reference. Venue Operators are solely
                responsible for honoring valid venue-specific Match Credit Vouchers issued
                through the Platform.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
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
                <strong>₹20 per booked hour platform fee</strong> actually earned and
                retained by BoxMyPitch for that specific disputed booking.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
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
              <h2 className="text-lg font-bold text-slate-900">
                8. Account Suspension &amp; Intellectual Property
              </h2>
              <p className="mt-2">
                All software code, UI designs, Match Pass templates, logos, and workflows
                belong exclusively to {SITE_CONFIG.legalName}. We reserve the right to
                suspend or terminate access to the Platform without prior notice if we
                detect fraudulent transactions, excessive chargebacks, misuse of the
                WhatsApp Cloud API, or conduct harmful to users or payment partners.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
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

            <section className="rounded-2xl border border-slate-200/80 bg-slate-50 p-5">
              <h2 className="text-base font-bold text-slate-900">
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
                  className="font-semibold text-emerald-700 hover:underline"
                >
                  {SITE_CONFIG.supportEmail}
                </a>{' '}
                · Phone / WhatsApp:{' '}
                <a
                  href={SITE_CONFIG.telHref}
                  className="font-semibold text-slate-900 hover:text-emerald-700"
                >
                  {SITE_CONFIG.supportPhone}
                </a>
              </p>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
