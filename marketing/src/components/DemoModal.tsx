import { useEffect, useRef } from 'react';
import { X, MessageCircle, ArrowUpRight, ShieldCheck, Sparkles } from 'lucide-react';
import { SITE_CONFIG } from '../lib/config';

interface DemoModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export function DemoModal({ isOpen, onClose }: DemoModalProps) {
  const closeButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!isOpen) return;

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    closeButtonRef.current?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6"
      role="dialog"
      aria-modal="true"
      aria-labelledby="demo-modal-title"
      aria-describedby="demo-modal-description"
    >
      {/* Backdrop */}
      <div
        className="animate-backdrop-in fixed inset-0 bg-slate-900/45 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Modal Panel */}
      <div className="animate-panel-in relative z-10 w-full max-w-lg overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-apple-lg">
        {/* Top Accent Header */}
        <div className="flex items-start justify-between border-b border-slate-100 px-6 pb-4 pt-6">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-600/15">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Guided Live Experience
            </span>
            <h2
              id="demo-modal-title"
              className="mt-3 text-xl font-bold tracking-tight text-slate-900"
            >
              Experience BoxMyPitch Live
            </h2>
            <p
              id="demo-modal-description"
              className="mt-1 text-sm leading-relaxed text-slate-600"
            >
              Test the player booking flow on WhatsApp or sign in to your existing turf
              owner portal.
            </p>
          </div>
          <button
            ref={closeButtonRef}
            type="button"
            onClick={onClose}
            className="btn-tactile ml-4 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-slate-200/80 bg-white text-slate-500 hover:bg-slate-50 hover:text-slate-900"
            aria-label="Close live demo modal"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Action Cards */}
        <div className="space-y-3.5 p-6">
          {/* Option 1: WhatsApp Booking Bot & Guided CRM Access */}
          <a
            href={SITE_CONFIG.demoWhatsappUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-tactile group block rounded-2xl border border-emerald-200 bg-emerald-50/60 p-5 hover:border-emerald-300 hover:bg-emerald-50"
          >
            <div className="flex items-start justify-between gap-4">
              <div className="flex items-start gap-3.5">
                <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-apple-sm">
                  <MessageCircle className="h-5 w-5" aria-hidden="true" />
                </span>
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-base font-bold text-slate-900">
                      Test WhatsApp Booking Bot
                    </span>
                    <span className="rounded-md bg-emerald-600 px-2 py-0.5 text-[11px] font-semibold text-white">
                      Recommended
                    </span>
                  </div>
                  <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
                    Message our WhatsApp desk to try the live player booking bot and
                    receive your private, guided CRM &amp; Caretaker POS demo access
                    directly from our team.
                  </p>
                  <span className="mt-3 inline-flex items-center gap-1.5 text-sm font-semibold text-emerald-700">
                    Open WhatsApp ({SITE_CONFIG.supportPhone})
                    <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                  </span>
                </div>
              </div>
            </div>
          </a>

          {/* Option 2: Existing Owner Login */}
          <a
            href={SITE_CONFIG.appUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-tactile group block rounded-2xl border border-slate-200/90 bg-white p-5 hover:border-slate-300 hover:bg-slate-50/70"
          >
            <div className="flex items-center justify-between gap-4">
              <div>
                <span className="text-base font-bold text-slate-900">
                  Existing Owner Login
                </span>
                <p className="mt-1 text-sm text-slate-600">
                  Already onboarded with BoxMyPitch? Sign in to your live turf CRM &amp;
                  Caretaker POS at <span className="font-medium text-slate-800">app.boxmypitch.in</span>.
                </p>
              </div>
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-slate-600">
                <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
              </span>
            </div>
          </a>
        </div>

        {/* Footer Security Note */}
        <div className="flex items-center gap-2 border-t border-slate-100 bg-slate-50/80 px-6 py-3.5 text-xs text-slate-500">
          <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
          <span>
            For account security, guided CRM sandbox access is provisioned individually
            via WhatsApp support.
          </span>
        </div>
      </div>
    </div>
  );
}
