import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  ChevronDown,
  Clock,
  CreditCard,
  Lock,
  MessageCircle,
  Play,
  QrCode,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Ticket,
  Zap,
  ArrowRight,
  Building2,
} from 'lucide-react';
import { SITE_CONFIG } from '../lib/config';

interface HomePageProps {
  onOpenDemo: () => void;
}

const TRUST_ITEMS = [
  {
    icon: MessageCircle,
    label: 'Official WhatsApp Cloud API',
  },
  {
    icon: CreditCard,
    label: 'Cashfree Easy Split UPI Settlement',
  },
  {
    icon: Lock,
    label: '5-Min Real-Time Slot Locking',
  },
  {
    icon: Building2,
    label: 'Built for Indian Turfs & Box Cricket',
  },
] as const;

const HOW_IT_WORKS = [
  {
    step: '01',
    title: 'Player Messages Your Turf on WhatsApp',
    description:
      'Players send a message to your WhatsApp number, pick their preferred pitch, date, and duration, and see real-time available slots instantly — no app download needed.',
  },
  {
    step: '02',
    title: '5-Minute Lock & Instant UPI Advance',
    description:
      'BoxMyPitch places a 5-minute atomic slot hold and sends a Cashfree UPI payment link. Zero double-bookings, zero unpaid holds, and zero manual screenshot verification.',
  },
  {
    step: '03',
    title: 'Match Pass PNG Sent & POS Synced',
    description:
      'The moment UPI payment clears, the player receives a branded Match Pass PNG on WhatsApp while your Caretaker POS highlights the confirmed slot and balance due.',
  },
] as const;

const CORE_FEATURES = [
  {
    icon: MessageCircle,
    title: '24/7 WhatsApp Automated Booking Bot',
    description:
      'Capture midnight and early-morning bookings automatically while you sleep. Built on Meta’s official WhatsApp Cloud API for reliable, fast slot discovery.',
    badge: 'Zero Missed Calls',
  },
  {
    icon: Lock,
    title: '5-Min Atomic Slot Lock & Caretaker POS',
    description:
      'WhatsApp bookings and offline walk-in entries share one live calendar. When a slot is held or booked, double-bookings become mathematically impossible.',
    badge: 'Real-Time Sync',
  },
  {
    icon: CreditCard,
    title: 'Cashfree Easy Split UPI Advances',
    description:
      'Collect verified UPI booking advances automatically. Cashfree Easy Split settles ₹80/hr directly to your turf bank account and routes ₹20/hr to BoxMyPitch.',
    badge: 'Direct Bank Payouts',
  },
  {
    icon: Ticket,
    title: 'Branded Match Pass PNG & Voucher Engine',
    description:
      'Every confirmed booking generates a crisp Match Pass PNG ticket with booking ID and balance due. Automated Match Credit Vouchers protect your revenue on cancellations.',
    badge: 'Zero No-Shows',
  },
] as const;

const FAQ_ITEMS = [
  {
    question:
      'How does BoxMyPitch prevent double-bookings between WhatsApp and walk-ins?',
    answer:
      'BoxMyPitch enforces a real-time 5-minute atomic slot lock synchronized across your WhatsApp Booking Bot and Caretaker POS. The second a player starts UPI checkout or your caretaker reserves a walk-in slot, that exact pitch and time window is blocked everywhere.',
  },
  {
    question: 'How does pricing work after the first 100 free bookings?',
    answer:
      'Your first 100 confirmed bookings are 100% free with ₹0 setup cost and ₹0 monthly fee. Once you cross 100 bookings, BoxMyPitch switches to a simple Pay-As-You-Grow model of ₹20 per booked hour. If your turf has zero bookings on a rainy day, you pay ₹0.',
  },
  {
    question:
      'How do turf owners receive UPI booking advances via Cashfree Easy Split?',
    answer:
      'When a player pays a ₹100/hr booking advance via UPI, Cashfree Easy Split automatically routes ₹80/hr straight to your verified turf bank account and deducts ₹20/hr as the BoxMyPitch platform fee. No monthly invoices to chase and zero manual reconciliation.',
  },
  {
    question: 'Do players need to install a separate mobile app to book our turf?',
    answer:
      'No. Players already use WhatsApp every day. They select their slot, pay via any UPI app (GPay, PhonePe, Paytm), and receive a branded Match Pass PNG ticket directly inside their WhatsApp chat in under 45 seconds.',
  },
  {
    question: 'What happens when a player cancels or does not show up?',
    answer:
      'Our built-in 3-tier player policy protects turf revenue automatically: cancellations over 24 hours before kickoff issue a 100% venue-specific Match Credit Voucher; 12–24 hours prior issue a 50% Match Credit Voucher; under 12 hours or no-shows forfeit the advance directly to the turf owner.',
  },
  {
    question:
      'Can our turf caretaker manage walk-ins and balance cash collection?',
    answer:
      'Yes. Caretakers log into app.boxmypitch.in from any smartphone or tablet to add walk-in bookings, verify incoming Match Pass PNGs, mark remaining cash or UPI turf balances as paid, and close out daily shifts cleanly.',
  },
  {
    question:
      'How fast can we launch BoxMyPitch for our football turf or box cricket arena?',
    answer:
      'Most venues go live within 24 to 48 hours after sharing pitch hours, slot pricing, and Cashfree KYC verification details. Our Kasaragod-based onboarding team handles configuration and walks your caretakers through the POS.',
  },
] as const;

export function HomePage({ onOpenDemo }: HomePageProps) {
  const [openFaqIndex, setOpenFaqIndex] = useState<number | null>(0);

  return (
    <div>
      {/* HERO SECTION */}
      <section className="relative overflow-hidden border-b border-slate-200/70 bg-gradient-to-b from-white via-slate-50/70 to-slate-50 pb-16 pt-12 sm:pb-24 sm:pt-16 lg:pt-20">
        <div
          className="pointer-events-none absolute inset-x-0 top-0 h-80 bg-[radial-gradient(ellipse_at_top,rgba(16,185,129,0.09),transparent_65%)]"
          aria-hidden="true"
        />

        <div className="relative mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-3xl text-center">
            {/* Launch Offer Pill */}
            <div className="animate-rise-in inline-flex items-center gap-2 rounded-full border border-emerald-200/90 bg-emerald-50/90 px-3.5 py-1.5 text-xs font-semibold text-emerald-800 shadow-apple-sm sm:text-sm">
              <Sparkles className="h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
              <span>
                Launch Offer: Your First 100 Bookings Are 100% Free — ₹0 Setup, ₹0 Monthly
                Fee.
              </span>
            </div>

            {/* Single Semantic H1 */}
            <h1 className="animate-rise-in mt-6 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl lg:text-[3.5rem] lg:leading-[1.08]">
              24/7 WhatsApp Turf Booking &amp; POS. Zero Double-Bookings. Zero No-Shows.
            </h1>

            <p className="animate-rise-in mx-auto mt-6 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
              Turn your turf’s WhatsApp into an automated booking desk. Lock slots in real
              time, collect verified UPI advances via Cashfree Easy Split, send instant
              Match Pass PNG tickets, and sync every walk-in inside one Caretaker POS.
            </p>

            {/* Dual CTAs */}
            <div className="animate-rise-in mt-8 flex flex-col items-center justify-center gap-3.5 sm:flex-row">
              <button
                type="button"
                onClick={onOpenDemo}
                className="btn-tactile btn-lift inline-flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-6 py-3.5 text-base font-semibold text-white shadow-apple-md hover:bg-emerald-700 sm:w-auto"
              >
                <Play className="h-4 w-4 fill-current" aria-hidden="true" />
                Try Live Demo
              </button>

              <a
                href={SITE_CONFIG.claimOfferWhatsappUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="btn-tactile btn-lift inline-flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200/90 bg-white px-6 py-3.5 text-base font-semibold text-slate-900 shadow-apple-sm hover:border-emerald-300 hover:bg-emerald-50/40 sm:w-auto"
              >
                Claim 100 Free Bookings
                <ArrowRight className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              </a>
            </div>

            <p className="mt-4 text-xs font-medium text-slate-500">
              No credit card required · Pay only ₹20/hr after your first 100 free bookings
            </p>
          </div>

          {/* LIGHT-THEME UI PREVIEW CARD: WhatsApp -> Match Pass PNG -> Caretaker POS */}
          <div className="animate-rise-in mt-12 sm:mt-16">
            <div className="surface-card overflow-hidden rounded-3xl p-4 sm:p-6 lg:p-8">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
                <div className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    End-to-End Automated Booking Flow
                  </span>
                </div>
                <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
                  Avg. checkout time: 42 seconds
                </span>
              </div>

              <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
                {/* Step 1 Preview: WhatsApp Booking Chat */}
                <div className="flex flex-col rounded-2xl border border-slate-200/80 bg-slate-50/70 p-4">
                  <div className="flex items-center justify-between border-b border-slate-200/70 pb-3">
                    <div className="flex items-center gap-2.5">
                      <span className="flex h-8 w-8 items-center justify-center rounded-full bg-emerald-600 text-white">
                        <MessageCircle className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <div>
                        <p className="text-xs font-bold text-slate-900">
                          1. WhatsApp Booking Bot
                        </p>
                        <p className="text-[11px] text-emerald-700">Online · Instant Reply</p>
                      </div>
                    </div>
                    <span className="rounded-md bg-white px-2 py-0.5 text-[10px] font-semibold text-slate-500 ring-1 ring-slate-200/80">
                      5m Hold
                    </span>
                  </div>

                  <div className="mt-3.5 space-y-2.5 text-xs">
                    <div className="ml-auto max-w-[85%] rounded-2xl rounded-tr-sm bg-emerald-600 px-3 py-2 text-white">
                      Book 7s Turf A tonight 8:00 PM – 9:00 PM
                    </div>
                    <div className="max-w-[92%] rounded-2xl rounded-tl-sm border border-slate-200/80 bg-white p-3 text-slate-700 shadow-apple-sm">
                      <p className="font-semibold text-slate-900">
                        Slot Held for 5:00 mins
                      </p>
                      <p className="mt-1 text-[11px] text-slate-600">
                        Pitch A (7v7) · Tonight 8–9 PM · Total ₹1,200
                      </p>
                      <div className="mt-2.5 flex items-center justify-between rounded-lg bg-emerald-50 px-2.5 py-1.5 text-[11px] font-semibold text-emerald-800">
                        <span>Pay UPI Advance: ₹100</span>
                        <span>Cashfree →</span>
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      UPI Advance Paid · Verified Instantly
                    </div>
                  </div>
                </div>

                {/* Step 2 Preview: Confirmed Match Pass PNG */}
                <div className="flex flex-col rounded-2xl border border-emerald-200/90 bg-white p-4 shadow-apple-sm">
                  <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                    <div className="flex items-center gap-2">
                      <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-teal-50 text-teal-700">
                        <Ticket className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <div>
                        <p className="text-xs font-bold text-slate-900">
                          2. Confirmed Match Pass PNG
                        </p>
                        <p className="text-[11px] text-slate-500">
                          Auto-delivered to player WhatsApp
                        </p>
                      </div>
                    </div>
                    <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
                      PAID
                    </span>
                  </div>

                  <div className="mt-3.5 flex-1 rounded-xl border border-dashed border-emerald-300 bg-gradient-to-br from-emerald-50/80 via-white to-teal-50/60 p-3.5">
                    <div className="flex items-start justify-between">
                      <div>
                        <p className="text-[10px] font-bold uppercase tracking-wider text-emerald-700">
                          BoxMyPitch Verified Ticket
                        </p>
                        <p className="mt-0.5 text-sm font-extrabold text-slate-900">
                          GreenField Arena — Pitch A
                        </p>
                      </div>
                      <QrCode className="h-9 w-9 text-slate-800" aria-hidden="true" />
                    </div>

                    <div className="mt-3 grid grid-cols-2 gap-2 border-y border-slate-200/70 py-2.5 text-[11px]">
                      <div>
                        <span className="text-slate-500">Kickoff</span>
                        <p className="font-semibold text-slate-900">Today · 8:00 PM</p>
                      </div>
                      <div>
                        <span className="text-slate-500">Booking ID</span>
                        <p className="font-mono font-semibold text-slate-900">BMP-4829</p>
                      </div>
                      <div>
                        <span className="text-slate-500">Advance Paid</span>
                        <p className="font-semibold text-emerald-700">₹100 (UPI)</p>
                      </div>
                      <div>
                        <span className="text-slate-500">Balance at Turf</span>
                        <p className="font-semibold text-slate-900">₹1,100</p>
                      </div>
                    </div>

                    <p className="mt-2 text-[10px] text-slate-500">
                      Show this Match Pass PNG to the turf caretaker at entry.
                    </p>
                  </div>
                </div>

                {/* Step 3 Preview: Caretaker POS Slot */}
                <div className="flex flex-col rounded-2xl border border-slate-200/80 bg-slate-50/70 p-4">
                  <div className="flex items-center justify-between border-b border-slate-200/70 pb-3">
                    <div className="flex items-center gap-2">
                      <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-slate-900 text-white">
                        <Smartphone className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <div>
                        <p className="text-xs font-bold text-slate-900">
                          3. Caretaker POS Slot
                        </p>
                        <p className="text-[11px] text-slate-500">app.boxmypitch.in</p>
                      </div>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-md bg-emerald-100/80 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-600" />
                      Synced
                    </span>
                  </div>

                  <div className="mt-3.5 space-y-2 text-xs">
                    <div className="flex items-center justify-between rounded-xl border border-slate-200/80 bg-white px-3 py-2">
                      <div>
                        <p className="font-semibold text-slate-900">7:00 PM – 8:00 PM</p>
                        <p className="text-[11px] text-slate-500">Walk-in · Paid Cash</p>
                      </div>
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                        Completed
                      </span>
                    </div>

                    <div className="rounded-xl border border-emerald-300 bg-emerald-50/70 px-3 py-2.5">
                      <div className="flex items-center justify-between">
                        <p className="font-bold text-slate-900">8:00 PM – 9:00 PM</p>
                        <span className="rounded-md bg-emerald-600 px-2 py-0.5 text-[10px] font-semibold text-white">
                          WhatsApp Confirmed
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-700">
                        BMP-4829 · ₹100 Advance Verified
                      </p>
                      <div className="mt-2 flex items-center justify-between text-[11px]">
                        <span className="font-medium text-slate-600">
                          Collect Balance: ₹1,100
                        </span>
                        <span className="font-semibold text-emerald-700">
                          Mark Checked-In ✓
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center justify-between rounded-xl border border-dashed border-slate-300 bg-white/70 px-3 py-2">
                      <div>
                        <p className="font-semibold text-slate-700">9:00 PM – 10:00 PM</p>
                        <p className="text-[11px] text-slate-500">Open on WhatsApp &amp; POS</p>
                      </div>
                      <span className="text-[11px] font-semibold text-teal-700">
                        + Walk-in
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* TRUST STRIP */}
      <section className="border-b border-slate-200/80 bg-white py-6">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {TRUST_ITEMS.map(({ icon: Icon, label }) => (
              <div
                key={label}
                className="flex items-center gap-3 rounded-xl border border-slate-100 bg-slate-50/70 px-4 py-3"
              >
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
                <span className="text-xs font-semibold text-slate-700 sm:text-sm">
                  {label}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section id="how-it-works" className="scroll-mt-20 py-16 sm:py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <span className="text-xs font-bold uppercase tracking-wider text-emerald-700">
              How It Works
            </span>
            <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              From WhatsApp Hello to Locked Pitch in 3 Steps
            </h2>
            <p className="mt-3 text-base text-slate-600">
              Replace messy phone calls, WhatsApp screenshots, and paper registers with a
              fully automated booking workflow.
            </p>
          </div>

          <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-3">
            {HOW_IT_WORKS.map((item) => (
              <div
                key={item.step}
                className="surface-card surface-card-interactive rounded-2xl p-6 sm:p-7"
              >
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-sm font-extrabold text-emerald-700 ring-1 ring-inset ring-emerald-600/15">
                  {item.step}
                </span>
                <h3 className="mt-5 text-lg font-bold tracking-tight text-slate-900">
                  {item.title}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-slate-600">
                  {item.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CORE FEATURES */}
      <section
        id="features"
        className="scroll-mt-20 border-y border-slate-200/80 bg-white py-16 sm:py-24"
      >
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <span className="text-xs font-bold uppercase tracking-wider text-emerald-700">
              Built for Turf Revenue
            </span>
            <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              Everything Your Turf Needs. Nothing You Don’t.
            </h2>
            <p className="mt-3 text-base text-slate-600">
              Engineered specifically for high-volume football turfs, box cricket arenas,
              and multi-court sports venues across India.
            </p>
          </div>

          <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-2">
            {CORE_FEATURES.map(({ icon: Icon, title, description, badge }) => (
              <div
                key={title}
                className="surface-card surface-card-interactive rounded-2xl p-6 sm:p-8"
              >
                <div className="flex items-start justify-between gap-4">
                  <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-50 to-teal-50 text-emerald-700 ring-1 ring-inset ring-emerald-600/15">
                    <Icon className="h-6 w-6" aria-hidden="true" />
                  </span>
                  <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
                    {badge}
                  </span>
                </div>
                <h3 className="mt-5 text-xl font-bold tracking-tight text-slate-900">
                  {title}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-slate-600 sm:text-base">
                  {description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* TRANSPARENT PRICING */}
      <section id="pricing" className="scroll-mt-20 py-16 sm:py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <span className="text-xs font-bold uppercase tracking-wider text-emerald-700">
              Transparent Pricing
            </span>
            <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              Zero Monthly Subscription. Pay Only When You Get Booked.
            </h2>
            <p className="mt-3 text-base text-slate-600">
              Start completely free for your first 100 bookings, then switch seamlessly to
              our simple pay-per-booked-hour model powered by Cashfree Easy Split.
            </p>
          </div>

          <div className="mt-12 grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* Plan 1: Starter Launch Offer */}
            <div className="surface-card relative overflow-hidden rounded-3xl border-emerald-300/90 p-7 sm:p-9">
              <div className="flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-3 py-1 text-xs font-bold text-white">
                  <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                  Starter Launch Offer
                </span>
                <span className="text-xs font-semibold text-emerald-700">
                  Limited Launch Cohort
                </span>
              </div>

              <div className="mt-6 flex items-baseline gap-2">
                <span className="text-5xl font-extrabold tracking-tight text-slate-900">
                  ₹0
                </span>
                <span className="text-sm font-medium text-slate-600">
                  for your first 100 bookings
                </span>
              </div>

              <p className="mt-3 text-sm leading-relaxed text-slate-600">
                Test BoxMyPitch with real players and zero risk. ₹0 onboarding setup fee
                and ₹0 monthly retainer while we help you automate your first 100 turf
                bookings.
              </p>

              <ul className="mt-6 space-y-3 text-sm text-slate-700">
                {[
                  'First 100 confirmed bookings 100% platform-fee free',
                  '₹0 setup fee & ₹0 monthly fixed SaaS subscription',
                  'Full WhatsApp Booking Bot + Caretaker POS included',
                  'Branded Match Pass PNG tickets & 5-minute slot locking',
                  'Guided WhatsApp & caretaker onboarding support',
                ].map((point) => (
                  <li key={point} className="flex items-start gap-2.5">
                    <CheckCircle2
                      className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                      aria-hidden="true"
                    />
                    <span>{point}</span>
                  </li>
                ))}
              </ul>

              <div className="mt-8">
                <a
                  href={SITE_CONFIG.claimOfferWhatsappUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn-tactile btn-lift inline-flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-3.5 text-sm font-semibold text-white shadow-apple-sm hover:bg-emerald-700"
                >
                  Claim 100 Free Bookings on WhatsApp
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </a>
              </div>
            </div>

            {/* Plan 2: Standard Pay-As-You-Grow */}
            <div className="surface-card rounded-3xl p-7 sm:p-9">
              <div className="flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-bold text-slate-800">
                  <Zap className="h-3.5 w-3.5 text-teal-600" aria-hidden="true" />
                  Standard Pay-As-You-Grow
                </span>
                <span className="text-xs font-semibold text-slate-500">
                  After 100th booking
                </span>
              </div>

              <div className="mt-6 flex items-baseline gap-2">
                <span className="text-5xl font-extrabold tracking-tight text-slate-900">
                  ₹20
                </span>
                <span className="text-sm font-medium text-slate-600">
                  / booked hour · ₹0 monthly fee
                </span>
              </div>

              <p className="mt-3 text-sm leading-relaxed text-slate-600">
                Automatically handled inside the player’s UPI booking advance via Cashfree
                Easy Split. Keep 100% of your remaining turf balance at the venue.
              </p>

              {/* Cashfree Easy Split Visual Breakdown */}
              <div className="mt-6 rounded-2xl border border-slate-200/80 bg-slate-50 p-4">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-700">
                  Cashfree Easy Split Example (₹100/hr Advance)
                </p>
                <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  <div className="rounded-xl border border-emerald-200/80 bg-white p-3">
                    <p className="text-xs text-slate-500">Settled to Turf Owner</p>
                    <p className="mt-0.5 text-xl font-extrabold text-emerald-700">
                      ₹80 / hr
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      Direct to your bank account
                    </p>
                  </div>
                  <div className="rounded-xl border border-slate-200/80 bg-white p-3">
                    <p className="text-xs text-slate-500">BoxMyPitch Platform Fee</p>
                    <p className="mt-0.5 text-xl font-extrabold text-slate-900">
                      ₹20 / hr
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      Auto-deducted via Easy Split
                    </p>
                  </div>
                </div>
                <p className="mt-2.5 text-[11px] text-slate-500">
                  * Standard Cashfree payment gateway charges apply per gateway terms.
                  Remaining hourly match fee is collected directly by your caretaker at
                  the turf.
                </p>
              </div>

              <ul className="mt-6 space-y-2.5 text-sm text-slate-700">
                {[
                  'Unlimited pitches, staff logins, and walk-in POS entries',
                  'Automated 3-tier Match Credit Voucher engine',
                  'Priority WhatsApp & phone support (9 AM – 10 PM IST)',
                ].map((point) => (
                  <li key={point} className="flex items-start gap-2.5">
                    <CheckCircle2
                      className="mt-0.5 h-4 w-4 shrink-0 text-teal-600"
                      aria-hidden="true"
                    />
                    <span>{point}</span>
                  </li>
                ))}
              </ul>

              <div className="mt-8">
                <button
                  type="button"
                  onClick={onOpenDemo}
                  className="btn-tactile btn-lift inline-flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-3.5 text-sm font-semibold text-slate-900 shadow-apple-sm hover:border-slate-300 hover:bg-slate-50"
                >
                  Try Live Demo First
                </button>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ACCESSIBLE FAQ ACCORDION (7 AI-SEARCH & SEO QUESTIONS) */}
      <section
        id="faq"
        className="scroll-mt-20 border-t border-slate-200/80 bg-white py-16 sm:py-24"
      >
        <div className="mx-auto max-w-3xl px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <span className="text-xs font-bold uppercase tracking-wider text-emerald-700">
              Frequently Asked Questions
            </span>
            <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              Clear Answers for Turf Owners
            </h2>
            <p className="mt-3 text-base text-slate-600">
              Everything you need to know about WhatsApp slot locking, Cashfree Easy Split
              settlements, and Caretaker POS operations.
            </p>
          </div>

          <div className="mt-10 divide-y divide-slate-200/80 rounded-2xl border border-slate-200/80 bg-white shadow-apple-sm">
            {FAQ_ITEMS.map((item, idx) => {
              const isOpen = openFaqIndex === idx;
              const panelId = `faq-panel-${idx}`;
              const buttonId = `faq-button-${idx}`;

              return (
                <div key={item.question} className="px-5 py-4 sm:px-6 sm:py-5">
                  <h3>
                    <button
                      id={buttonId}
                      type="button"
                      onClick={() => setOpenFaqIndex(isOpen ? null : idx)}
                      aria-expanded={isOpen}
                      aria-controls={panelId}
                      className="flex w-full items-center justify-between gap-4 text-left"
                    >
                      <span className="text-sm font-semibold text-slate-900 sm:text-base">
                        {item.question}
                      </span>
                      <ChevronDown
                        className={`chevron-rotate h-5 w-5 shrink-0 text-slate-400 ${
                          isOpen ? 'rotate-180 text-emerald-600' : 'rotate-0'
                        }`}
                        aria-hidden="true"
                      />
                    </button>
                  </h3>
                  {isOpen && (
                    <div
                      id={panelId}
                      role="region"
                      aria-labelledby={buttonId}
                      className="animate-rise-in mt-3 pr-8 text-sm leading-relaxed text-slate-600"
                    >
                      {item.answer}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* BOTTOM CONVERSION CTA */}
      <section className="border-t border-slate-200/80 bg-slate-50 py-16 sm:py-20">
        <div className="mx-auto max-w-5xl px-4 sm:px-6 lg:px-8">
          <div className="surface-card relative overflow-hidden rounded-3xl bg-gradient-to-br from-white via-emerald-50/40 to-teal-50/50 p-8 text-center sm:p-12">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-600 text-white shadow-apple-sm">
              <ShieldCheck className="h-6 w-6" aria-hidden="true" />
            </div>
            <h2 className="mt-5 text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">
              Ready to Automate Your Turf Bookings Today?
            </h2>
            <p className="mx-auto mt-3 max-w-xl text-sm leading-relaxed text-slate-600 sm:text-base">
              Lock in your Launch Offer — first 100 bookings 100% free with ₹0 setup and
              ₹0 monthly fee. Go live on WhatsApp in 24–48 hours.
            </p>
            <div className="mt-7 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <button
                type="button"
                onClick={onOpenDemo}
                className="btn-tactile btn-lift inline-flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-6 py-3.5 text-sm font-semibold text-white shadow-apple-sm hover:bg-emerald-700 sm:w-auto"
              >
                <Play className="h-4 w-4 fill-current" aria-hidden="true" />
                Try Live Demo
              </button>
              <Link
                to="/contact"
                className="btn-tactile btn-lift inline-flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-6 py-3.5 text-sm font-semibold text-slate-800 shadow-apple-sm hover:bg-slate-50 sm:w-auto"
              >
                <Clock className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                Talk to Our Team
              </Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
