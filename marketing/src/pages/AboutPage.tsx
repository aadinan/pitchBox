import { Link } from 'react-router-dom';
import {
  Building2,
  MapPin,
  Mail,
  Phone,
  Instagram,
  ShieldCheck,
  MessageCircle,
  CreditCard,
  Smartphone,
} from 'lucide-react';
import { SITE_CONFIG } from '../lib/config';

export function AboutPage() {
  return (
    <div className="py-12 sm:py-16 lg:py-20">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        {/* Page Header */}
        <div className="animate-rise-in">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-600/15">
            About BoxMyPitch
          </span>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
            Purpose-Built Booking &amp; POS Software for India’s Sports Turfs
          </h1>
          <p className="mt-4 text-base leading-relaxed text-slate-600 sm:text-lg">
            <strong>{SITE_CONFIG.brandName}</strong> is operated by{' '}
            <strong>{SITE_CONFIG.legalName}</strong> ({SITE_CONFIG.entityType}), based in
            Kasaragod, Kerala, India. We build reliable WhatsApp booking automation and
            point-of-sale software that eliminates double-bookings, no-shows, and manual
            payment chasing for sports venue owners.
          </p>
        </div>

        {/* Business Overview Cards */}
        <div className="mt-10 grid grid-cols-1 gap-5 sm:grid-cols-3">
          <div className="surface-card rounded-2xl p-5">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
              <MessageCircle className="h-5 w-5" aria-hidden="true" />
            </span>
            <h2 className="mt-4 text-base font-bold text-slate-900">
              WhatsApp Automation
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
              Official WhatsApp Cloud API booking flows that allow players to check live
              turf availability and confirm slots 24/7.
            </p>
          </div>

          <div className="surface-card rounded-2xl p-5">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-50 text-teal-700">
              <CreditCard className="h-5 w-5" aria-hidden="true" />
            </span>
            <h2 className="mt-4 text-base font-bold text-slate-900">
              Automated Advance Splits
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
              Integrated with Cashfree Easy Split so player UPI booking advances settle
              directly to participating turf owners with transparent platform fee splits.
            </p>
          </div>

          <div className="surface-card rounded-2xl p-5">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-800">
              <Smartphone className="h-5 w-5" aria-hidden="true" />
            </span>
            <h2 className="mt-4 text-base font-bold text-slate-900">
              Caretaker POS &amp; CRM
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
              Synchronized web application at{' '}
              <span className="font-medium text-slate-800">app.boxmypitch.in</span> for
              walk-in management, Match Pass verification, and daily shift accounting.
            </p>
          </div>
        </div>

        {/* Business Nature & Compliance Disclosure (Cashfree Onboarding Ready) */}
        <div className="surface-card mt-10 rounded-2xl p-6 sm:p-8">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="h-5 w-5 text-emerald-600" aria-hidden="true" />
            <h2 className="text-xl font-bold tracking-tight text-slate-900">
              Registered Business &amp; Merchant Disclosure
            </h2>
          </div>

          <p className="mt-3 text-sm leading-relaxed text-slate-600">
            BoxMyPitch is a B2B Software-as-a-Service (SaaS) technology platform and
            intermediary software provider for independent sports turfs, box cricket
            arenas, and recreational courts across India. BoxMyPitch does not own, lease,
            or physically operate third-party turf venues listed by independent merchant
            owners on our software.
          </p>

          <dl className="mt-6 grid grid-cols-1 gap-4 border-t border-slate-100 pt-6 text-sm sm:grid-cols-2">
            <div className="rounded-xl bg-slate-50 p-4">
              <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <Building2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                Registered / Legal Name
              </dt>
              <dd className="mt-1.5 font-semibold text-slate-900">
                {SITE_CONFIG.legalName}
              </dd>
              <dd className="text-xs text-slate-500">{SITE_CONFIG.entityType}</dd>
            </div>

            <div className="rounded-xl bg-slate-50 p-4">
              <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <MapPin className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                Registered Physical Address
              </dt>
              <dd className="mt-1.5 font-semibold text-slate-900">
                {SITE_CONFIG.physicalAddress}
              </dd>
            </div>

            <div className="rounded-xl bg-slate-50 p-4">
              <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <Mail className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                Official Support Email
              </dt>
              <dd className="mt-1.5">
                <a
                  href={`mailto:${SITE_CONFIG.supportEmail}`}
                  className="font-semibold text-emerald-700 hover:underline"
                >
                  {SITE_CONFIG.supportEmail}
                </a>
              </dd>
            </div>

            <div className="rounded-xl bg-slate-50 p-4">
              <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <Phone className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                Public Support Phone &amp; WhatsApp
              </dt>
              <dd className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1">
                <a
                  href={SITE_CONFIG.telHref}
                  className="font-semibold text-slate-900 hover:text-emerald-700"
                >
                  {SITE_CONFIG.supportPhone}
                </a>
                <a
                  href={SITE_CONFIG.instagramUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 hover:underline"
                >
                  <Instagram className="h-3.5 w-3.5" aria-hidden="true" />
                  {SITE_CONFIG.instagramHandle}
                </a>
              </dd>
            </div>
          </dl>

          <div className="mt-6 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-6">
            <Link
              to="/contact"
              className="btn-tactile inline-flex items-center justify-center rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700"
            >
              Contact Support
            </Link>
            <Link
              to="/terms"
              className="btn-tactile inline-flex items-center justify-center rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Terms of Service
            </Link>
            <Link
              to="/privacy"
              className="btn-tactile inline-flex items-center justify-center rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Privacy Policy
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
