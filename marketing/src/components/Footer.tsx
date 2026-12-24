import { Link } from 'react-router-dom';
import { Mail, Phone, MapPin, Instagram, MessageCircle, ArrowUpRight } from 'lucide-react';
import { SITE_CONFIG } from '../lib/config';

export function Footer() {
  const year = new Date().getFullYear();

  return (
    <footer className="border-t border-slate-200/80 bg-white">
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-8 lg:py-16">
        <div className="grid grid-cols-1 gap-10 md:grid-cols-2 lg:grid-cols-4">
          {/* Brand & Legal Entity */}
          <div className="lg:col-span-2">
            <Link to="/" className="inline-flex items-center py-1" aria-label="BoxMyPitch Home">
              <img
                src="/boxmypitch-wordmark.png"
                alt="BoxMyPitch"
                className="h-10 w-auto min-w-[152px] object-contain"
              />
            </Link>

            <p className="mt-4 max-w-md text-sm leading-relaxed text-slate-600">
              24/7 WhatsApp turf booking automation, Cashfree Easy Split UPI advance
              collection, Match Pass PNG tickets, and synchronized Caretaker POS built
              for sports venues across India.
            </p>

            <div className="mt-5 rounded-xl border border-slate-200/80 bg-slate-50/80 p-4 text-xs leading-relaxed text-slate-600">
              <p className="font-semibold text-slate-900">
                Legal Entity: {SITE_CONFIG.legalName}
              </p>
              <p className="mt-1 text-slate-500">({SITE_CONFIG.entityType})</p>
              <p className="mt-2 flex items-start gap-2 text-slate-600">
                <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
                <span>{SITE_CONFIG.physicalAddress}</span>
              </p>
            </div>
          </div>

          {/* Company & Compliance */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-900">
              Company &amp; Policies
            </h3>
            <ul className="mt-4 space-y-2.5 text-sm text-slate-600">
              <li>
                <Link
                  to="/about"
                  className="transition-colors duration-150 hover:text-emerald-700"
                >
                  About BoxMyPitch
                </Link>
              </li>
              <li>
                <Link
                  to="/contact"
                  className="transition-colors duration-150 hover:text-emerald-700"
                >
                  Contact &amp; Support
                </Link>
              </li>
              <li>
                <Link
                  to="/terms"
                  className="transition-colors duration-150 hover:text-emerald-700"
                >
                  Terms of Service
                </Link>
              </li>
              <li>
                <Link
                  to="/privacy"
                  className="transition-colors duration-150 hover:text-emerald-700"
                >
                  Privacy Policy (DPDP)
                </Link>
              </li>
              <li>
                <Link
                  to="/refund-policy"
                  className="transition-colors duration-150 hover:text-emerald-700"
                >
                  Refund &amp; Cancellation Policy
                </Link>
              </li>
              <li>
                <a
                  href={SITE_CONFIG.appUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-medium text-emerald-700 transition-colors duration-150 hover:text-emerald-800"
                >
                  Owner &amp; Caretaker Portal
                  <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                </a>
              </li>
            </ul>
          </div>

          {/* Direct Support */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-900">
              Support &amp; Channels
            </h3>
            <ul className="mt-4 space-y-3 text-sm text-slate-600">
              <li>
                <a
                  href={SITE_CONFIG.whatsappBaseUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-2 transition-colors duration-150 hover:text-emerald-700"
                >
                  <MessageCircle className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  <span>WhatsApp: {SITE_CONFIG.supportPhone}</span>
                </a>
              </li>
              <li>
                <a
                  href={SITE_CONFIG.telHref}
                  className="inline-flex items-center gap-2 transition-colors duration-150 hover:text-emerald-700"
                >
                  <Phone className="h-4 w-4 text-slate-400" aria-hidden="true" />
                  <span>Call: {SITE_CONFIG.supportPhone}</span>
                </a>
              </li>
              <li>
                <a
                  href={`mailto:${SITE_CONFIG.supportEmail}`}
                  className="inline-flex items-center gap-2 transition-colors duration-150 hover:text-emerald-700"
                >
                  <Mail className="h-4 w-4 text-slate-400" aria-hidden="true" />
                  <span>{SITE_CONFIG.supportEmail}</span>
                </a>
              </li>
              <li>
                <a
                  href={SITE_CONFIG.instagramUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-2 transition-colors duration-150 hover:text-emerald-700"
                >
                  <Instagram className="h-4 w-4 text-slate-400" aria-hidden="true" />
                  <span>Instagram: {SITE_CONFIG.instagramHandle}</span>
                </a>
              </li>
            </ul>
            <p className="mt-4 text-xs text-slate-500">
              Support Hours: {SITE_CONFIG.supportHours}
            </p>
          </div>
        </div>

        {/* Bottom Copyright Bar */}
        <div className="mt-12 flex flex-col items-start justify-between gap-4 border-t border-slate-200/80 pt-6 text-xs text-slate-500 sm:flex-row sm:items-center">
          <p>
            © {year} {SITE_CONFIG.legalName}. All rights reserved.
          </p>
          <p>
            Jurisdiction: Kasaragod, Kerala, India · Payments powered by Cashfree
          </p>
        </div>
      </div>
    </footer>
  );
}
