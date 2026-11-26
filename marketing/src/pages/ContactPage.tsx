import { useState, type FormEvent } from 'react';
import {
  MapPin,
  Mail,
  Phone,
  Clock,
  Instagram,
  MessageCircle,
  Send,
  Building2,
  ArrowUpRight,
} from 'lucide-react';
import { SITE_CONFIG } from '../lib/config';

export function ContactPage() {
  const [name, setName] = useState('');
  const [turfName, setTurfName] = useState('');
  const [phone, setPhone] = useState('');
  const [topic, setTopic] = useState('Claim 100 Free Bookings (Onboarding)');
  const [message, setMessage] = useState('');

  const buildSummaryText = () => {
    const lines = [
      `Hi BoxMyPitch Team,`,
      `Topic: ${topic}`,
      name.trim() ? `Name: ${name.trim()}` : '',
      turfName.trim() ? `Turf / Venue: ${turfName.trim()}` : '',
      phone.trim() ? `Phone: ${phone.trim()}` : '',
      message.trim() ? `Message: ${message.trim()}` : '',
    ].filter(Boolean);
    return lines.join('\n');
  };

  const handleWhatsAppSubmit = (event: FormEvent) => {
    event.preventDefault();
    const url = `${SITE_CONFIG.whatsappBaseUrl}?text=${encodeURIComponent(
      buildSummaryText()
    )}`;
    window.open(url, '_blank', 'noopener,noreferrer');
  };

  const handleEmailFallback = () => {
    const subject = encodeURIComponent(`[BoxMyPitch] ${topic}`);
    const body = encodeURIComponent(buildSummaryText());
    window.location.href = `mailto:${SITE_CONFIG.supportEmail}?subject=${subject}&body=${body}`;
  };

  return (
    <div className="py-12 sm:py-16 lg:py-20">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <span className="inline-flex rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-600/15">
            Contact &amp; Support
          </span>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
            Talk Directly With the BoxMyPitch Team
          </h1>
          <p className="mt-3 text-base leading-relaxed text-slate-600">
            Whether you want to onboard your football turf, box cricket arena, request a
            guided live demo, or resolve a booking support query, we respond quickly on
            WhatsApp and email.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-8 lg:grid-cols-12">
          {/* Left Column: Direct Details & Compliance Info */}
          <div className="space-y-5 lg:col-span-5">
            <div className="surface-card rounded-2xl p-6">
              <h2 className="text-base font-bold text-slate-900">
                Registered Business &amp; Support Desk
              </h2>

              <ul className="mt-5 space-y-4 text-sm text-slate-600">
                <li className="flex items-start gap-3">
                  <Building2
                    className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="font-semibold text-slate-900">
                      {SITE_CONFIG.legalName}
                    </p>
                    <p className="text-xs text-slate-500">{SITE_CONFIG.entityType}</p>
                  </div>
                </li>

                <li className="flex items-start gap-3">
                  <MapPin
                    className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="font-medium text-slate-900">Physical Address</p>
                    <p className="text-slate-600">{SITE_CONFIG.physicalAddress}</p>
                  </div>
                </li>

                <li className="flex items-start gap-3">
                  <Mail
                    className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="font-medium text-slate-900">Support Email</p>
                    <a
                      href={`mailto:${SITE_CONFIG.supportEmail}`}
                      className="font-semibold text-emerald-700 hover:underline"
                    >
                      {SITE_CONFIG.supportEmail}
                    </a>
                  </div>
                </li>

                <li className="flex items-start gap-3">
                  <Phone
                    className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="font-medium text-slate-900">
                      Phone &amp; WhatsApp Support
                    </p>
                    <div className="mt-0.5 flex flex-wrap items-center gap-3">
                      <a
                        href={SITE_CONFIG.telHref}
                        className="font-semibold text-slate-900 hover:text-emerald-700"
                      >
                        {SITE_CONFIG.supportPhone}
                      </a>
                      <a
                        href={SITE_CONFIG.whatsappBaseUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 hover:underline"
                      >
                        Chat on WhatsApp
                        <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </a>
                    </div>
                  </div>
                </li>

                <li className="flex items-start gap-3">
                  <Clock
                    className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="font-medium text-slate-900">Support Hours</p>
                    <p className="text-slate-600">{SITE_CONFIG.supportHours}</p>
                  </div>
                </li>
              </ul>
            </div>

            {/* Instagram + WhatsApp Quick Card */}
            <div className="surface-card rounded-2xl p-6">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-800">
                    <Instagram className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <div>
                    <p className="text-sm font-bold text-slate-900">
                      Follow {SITE_CONFIG.instagramHandle}
                    </p>
                    <p className="text-xs text-slate-500">
                      Product updates &amp; turf reels
                    </p>
                  </div>
                </div>
                <a
                  href={SITE_CONFIG.instagramUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-tactile rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Open Instagram
                </a>
              </div>
              <p className="mt-3 text-xs leading-relaxed text-slate-500">
                Found us on Instagram? For instant onboarding, live demo credentials, or
                booking support, message us directly on WhatsApp.
              </p>
              <a
                href={SITE_CONFIG.demoWhatsappUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="btn-tactile mt-3 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-50 px-4 py-2.5 text-xs font-semibold text-emerald-800 ring-1 ring-inset ring-emerald-600/20 hover:bg-emerald-100/70"
              >
                <MessageCircle className="h-4 w-4 text-emerald-700" aria-hidden="true" />
                Jump to WhatsApp Desk ({SITE_CONFIG.supportPhone})
              </a>
            </div>
          </div>

          {/* Right Column: Lead / Support Form */}
          <div className="lg:col-span-7">
            <form
              onSubmit={handleWhatsAppSubmit}
              className="surface-card rounded-2xl p-6 sm:p-8"
            >
              <h2 className="text-xl font-bold tracking-tight text-slate-900">
                Send an Inquiry or Support Request
              </h2>
              <p className="mt-1.5 text-sm text-slate-600">
                Fill in your details below and open a pre-filled WhatsApp chat or email
                straight to our team.
              </p>

              <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="contact-name"
                    className="block text-xs font-semibold uppercase tracking-wider text-slate-700"
                  >
                    Your Name *
                  </label>
                  <input
                    id="contact-name"
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g., Salman K."
                    className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-500 focus:bg-white focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="contact-phone"
                    className="block text-xs font-semibold uppercase tracking-wider text-slate-700"
                  >
                    WhatsApp / Mobile Number *
                  </label>
                  <input
                    id="contact-phone"
                    type="tel"
                    required
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="e.g., +91 98765 43210"
                    className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-500 focus:bg-white focus:outline-none"
                  />
                </div>
              </div>

              <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="contact-turf"
                    className="block text-xs font-semibold uppercase tracking-wider text-slate-700"
                  >
                    Turf / Arena Name &amp; City
                  </label>
                  <input
                    id="contact-turf"
                    type="text"
                    value={turfName}
                    onChange={(e) => setTurfName(e.target.value)}
                    placeholder="e.g., Kickoff Arena, Kozhikode"
                    className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-500 focus:bg-white focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="contact-topic"
                    className="block text-xs font-semibold uppercase tracking-wider text-slate-700"
                  >
                    Inquiry Type
                  </label>
                  <select
                    id="contact-topic"
                    value={topic}
                    onChange={(e) => setTopic(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-sm text-slate-900 focus:border-emerald-500 focus:bg-white focus:outline-none"
                  >
                    <option>Claim 100 Free Bookings (Onboarding)</option>
                    <option>Request Live WhatsApp &amp; CRM Demo</option>
                    <option>Cashfree Easy Split / Settlement Query</option>
                    <option>Player Booking / Voucher Support</option>
                    <option>General Support / Partnership</option>
                  </select>
                </div>
              </div>

              <div className="mt-4">
                <label
                  htmlFor="contact-message"
                  className="block text-xs font-semibold uppercase tracking-wider text-slate-700"
                >
                  Message *
                </label>
                <textarea
                  id="contact-message"
                  rows={4}
                  required
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  placeholder="Tell us how many pitches you manage or how we can help..."
                  className="mt-1.5 w-full resize-y rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-500 focus:bg-white focus:outline-none"
                />
              </div>

              <div className="mt-6 flex flex-col gap-3 sm:flex-row">
                <button
                  type="submit"
                  className="btn-tactile btn-lift inline-flex flex-1 items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-3 text-sm font-semibold text-white shadow-apple-sm hover:bg-emerald-700"
                >
                  <MessageCircle className="h-4 w-4" aria-hidden="true" />
                  Send via WhatsApp
                </button>
                <button
                  type="button"
                  onClick={handleEmailFallback}
                  className="btn-tactile btn-lift inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-3 text-sm font-semibold text-slate-800 shadow-apple-sm hover:bg-slate-50"
                >
                  <Send className="h-4 w-4 text-slate-500" aria-hidden="true" />
                  Send via Email
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
