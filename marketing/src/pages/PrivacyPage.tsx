import { ShieldCheck } from 'lucide-react';
import { SITE_CONFIG } from '../lib/config';

export function PrivacyPage() {
  return (
    <div className="py-12 sm:py-16 lg:py-20">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <div className="surface-card rounded-3xl p-6 sm:p-10 lg:p-12">
          <span className="inline-flex rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
            IT Rules &amp; DPDP Act Compliance
          </span>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
            Privacy Policy
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            Effective Date: January 1, 2025 · Data Fiduciary: {SITE_CONFIG.legalName}
          </p>

          <div className="mt-8 space-y-8 text-sm leading-relaxed text-slate-600">
            <section>
              <h2 className="text-lg font-bold text-slate-900">
                1. Introduction &amp; Statutory Compliance
              </h2>
              <p className="mt-2">
                <strong>{SITE_CONFIG.legalName}</strong> (“BoxMyPitch”, “we”, “us”, or
                “our”), operating from <strong>{SITE_CONFIG.physicalAddress}</strong>, is
                committed to protecting the personal data of players, turf owners, and
                caretakers who use <strong>https://boxmypitch.in</strong>,{' '}
                <strong>https://app.boxmypitch.in</strong>, and our WhatsApp Booking Bot.
                This Privacy Policy is published in compliance with the Information
                Technology Act, 2000, the Information Technology (Reasonable Security
                Practices and Procedures and Sensitive Personal Data or Information)
                Rules, 2011, and the Digital Personal Data Protection (DPDP) Act, 2023 and
                DPDP Rules, 2025.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
                2. Itemized Personal Data We Collect
              </h2>
              <p className="mt-2">
                We collect only the minimum personal data strictly necessary to provide
                booking automation, payment reconciliation, and POS services:
              </p>
              <ul className="mt-2 list-disc space-y-2 pl-5">
                <li>
                  <strong>Player Booking Data:</strong> Name (or WhatsApp display name),
                  WhatsApp mobile phone number, selected venue/pitch, booking date and
                  time slot, Match Pass booking ID, cancellation voucher balance, and
                  payment confirmation reference IDs.
                </li>
                <li>
                  <strong>Turf Owner &amp; Caretaker Data:</strong> Business/turf name,
                  owner full name, phone number, email address, venue address, slot
                  pricing schedules, caretaker login identifiers, and settlement reference
                  IDs linked to Cashfree Easy Split onboarding.
                </li>
                <li>
                  <strong>Technical &amp; Session Metadata:</strong> Timestamps of slot
                  holds (5-minute lock tracking), WhatsApp message delivery webhooks, and
                  essential security audit logs for fraud prevention.
                </li>
              </ul>

              <div className="mt-4 rounded-xl border border-emerald-200/80 bg-emerald-50/70 p-4 text-emerald-950">
                <p className="flex items-start gap-2 font-semibold">
                  <ShieldCheck
                    className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700"
                    aria-hidden="true"
                  />
                  <span>
                    Zero Financial Credential Storage: BoxMyPitch NEVER collects, views,
                    or stores your debit/credit card numbers, CVV codes, net-banking
                    passwords, or UPI PINs. All payment checkout flows occur exclusively
                    on PCI-DSS compliant payment rails operated by Cashfree Payments India
                    Pvt. Ltd.
                  </span>
                </p>
              </div>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
                3. Purpose of Processing
              </h2>
              <ul className="mt-2 list-disc space-y-1.5 pl-5">
                <li>
                  Processing real-time turf availability queries and enforcing 5-minute
                  atomic slot locks;
                </li>
                <li>
                  Generating Cashfree payment links, reconciling UPI advance splits, and
                  issuing Match Pass PNG tickets via WhatsApp;
                </li>
                <li>
                  Synchronizing confirmed bookings, walk-ins, and Match Credit Vouchers
                  inside the Venue Operator’s Caretaker POS;
                </li>
                <li>
                  Providing customer support, grievance redressal, and meeting statutory
                  accounting, GST/tax, and law enforcement obligations under Indian law.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
                4. Third-Party Processor Disclosure
              </h2>
              <p className="mt-2">
                We never sell or rent your personal data to third-party advertisers or data
                brokers. To operate the Platform reliably, we share strictly required data
                with the following trusted third-party data processors:
              </p>
              <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-slate-200/80 bg-slate-50 p-4">
                  <p className="font-bold text-slate-900">
                    Meta Platforms (WhatsApp Cloud API)
                  </p>
                  <p className="mt-1 text-xs text-slate-600">
                    Processes player WhatsApp phone numbers and interactive booking
                    messages to deliver slot menus, payment links, and Match Pass PNGs.
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200/80 bg-slate-50 p-4">
                  <p className="font-bold text-slate-900">
                    Cashfree Payments India Pvt. Ltd.
                  </p>
                  <p className="mt-1 text-xs text-slate-600">
                    Processes UPI/digital payment checkouts, merchant KYC onboarding, and
                    Easy Split bank settlements between turf owners and BoxMyPitch.
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200/80 bg-slate-50 p-4">
                  <p className="font-bold text-slate-900">Google Cloud</p>
                  <p className="mt-1 text-xs text-slate-600">
                    Provides secure cloud hosting, encrypted database storage, and
                    real-time application infrastructure for BoxMyPitch services.
                  </p>
                </div>
              </div>
              <p className="mt-3 text-xs text-slate-500">
                Additionally, player booking details (name, phone number, slot time, and
                payment status) are shared with the specific Venue Operator whose turf the
                player chooses to book.
              </p>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
                5. Data Retention Schedule &amp; Security Practices
              </h2>
              <ul className="mt-2 list-disc space-y-2 pl-5">
                <li>
                  <strong>Booking &amp; Financial Ledger Records:</strong> Retained for
                  the statutory tax, accounting, and audit retention periods mandated
                  under Indian law (typically up to 8 financial years under Income Tax and
                  commercial record-keeping norms).
                </li>
                <li>
                  <strong>Inactive WhatsApp Chat Sessions:</strong> Temporary
                  conversational state and inactive WhatsApp booking chat sessions are
                  automatically purged after <strong>30 days</strong> of inactivity.
                </li>
                <li>
                  <strong>Security Controls:</strong> All data in transit is encrypted via
                  TLS/HTTPS. Access to administrative dashboards and databases is
                  role-restricted and logged.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-lg font-bold text-slate-900">
                6. Your Rights Under the DPDP Act, 2023
              </h2>
              <p className="mt-2">
                As a Data Principal, you have the right to request:
              </p>
              <ul className="mt-2 list-disc space-y-1.5 pl-5">
                <li>
                  <strong>Right to Access:</strong> Summary of personal data processed by
                  BoxMyPitch and identities of processors with whom it is shared;
                </li>
                <li>
                  <strong>Right to Correction &amp; Updating:</strong> Correction of
                  inaccurate or outdated contact and venue details;
                </li>
                <li>
                  <strong>Right to Erasure &amp; Consent Withdrawal:</strong> Deletion of
                  personal data once no longer required for active bookings or statutory
                  tax/audit retention obligations;
                </li>
                <li>
                  <strong>Right to Grievance Redressal:</strong> Timely resolution of any
                  privacy or data handling concern via our designated Grievance Officer.
                </li>
              </ul>
            </section>

            {/* Mandatory Grievance Officer Block */}
            <section className="rounded-2xl border border-emerald-200/90 bg-emerald-50/50 p-6">
              <h2 className="text-lg font-bold text-slate-900">
                7. Grievance Officer &amp; Data Protection Contact
              </h2>
              <p className="mt-2 text-slate-700">
                In accordance with the Information Technology Act, 2000, IT Rules, and the
                DPDP Act, 2023, the contact details of our Grievance Officer are provided
                below:
              </p>
              <dl className="mt-4 grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Name &amp; Designation
                  </dt>
                  <dd className="mt-0.5 font-bold text-slate-900">
                    Moosa Adnan, Founder &amp; Grievance Officer
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Organization
                  </dt>
                  <dd className="mt-0.5 font-semibold text-slate-900">
                    {SITE_CONFIG.legalName}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Address
                  </dt>
                  <dd className="mt-0.5 text-slate-800">{SITE_CONFIG.physicalAddress}</dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Email &amp; Phone
                  </dt>
                  <dd className="mt-0.5">
                    <a
                      href={`mailto:${SITE_CONFIG.supportEmail}`}
                      className="font-semibold text-emerald-700 hover:underline"
                    >
                      {SITE_CONFIG.supportEmail}
                    </a>{' '}
                    ·{' '}
                    <a
                      href={SITE_CONFIG.telHref}
                      className="font-semibold text-slate-900 hover:text-emerald-700"
                    >
                      {SITE_CONFIG.supportPhone}
                    </a>
                  </dd>
                </div>
              </dl>
              <p className="mt-4 text-xs font-medium text-slate-600">
                Grievance Acknowledgment SLA: All written grievances are acknowledged
                within <strong>24–72 hours</strong> and resolved in accordance with
                applicable statutory timelines.
              </p>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
