import { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Menu, X, ArrowUpRight, Play } from 'lucide-react';
import { SITE_CONFIG } from '../lib/config';

interface NavbarProps {
  onOpenDemo: () => void;
}

const SECTION_LINKS = [
  { label: 'Features', href: '/#features' },
  { label: 'How It Works', href: '/#how-it-works' },
  { label: 'Pricing', href: '/#pricing' },
  { label: 'FAQ', href: '/#faq' },
] as const;

const PAGE_LINKS = [
  { label: 'Book a Turf', to: '/turfs' },
  { label: 'About', to: '/about' },
  { label: 'Contact', to: '/contact' },
] as const;

export function Navbar({ onOpenDemo }: NavbarProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname, location.hash]);

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/85 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-8">
        {/* Brand Logo */}
        <Link
          to="/"
          className="group inline-flex items-center rounded-lg py-1.5 focus-visible:outline-none"
          aria-label="BoxMyPitch Home"
        >
          <img
            src="/boxmypitch-wordmark.png"
            alt="BoxMyPitch"
            className="h-9 sm:h-10 w-auto min-w-[152px] object-contain"
          />
        </Link>

        {/* Desktop Navigation */}
        <nav
          className="hidden items-center gap-1 lg:flex"
          aria-label="Primary Navigation"
        >
          {SECTION_LINKS.map((item) => (
            <Link
              key={item.label}
              to={item.href}
              className="rounded-lg px-3 py-2 text-sm font-medium text-slate-600 transition-colors duration-150 hover:bg-slate-100 hover:text-slate-900"
            >
              {item.label}
            </Link>
          ))}
          {PAGE_LINKS.map((item) => {
            const isActive = location.pathname === item.to;
            return (
              <Link
                key={item.label}
                to={item.to}
                className={`rounded-lg px-3 py-2 text-sm font-medium transition-colors duration-150 ${
                  isActive
                    ? 'bg-brand-frost text-brand-brunswick'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-brand-obsidian'
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        {/* Desktop Actions */}
        <div className="hidden items-center gap-2.5 lg:flex">
          <a
            href={SITE_CONFIG.appUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-tactile inline-flex items-center gap-1 rounded-xl border border-slate-200/90 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 shadow-apple-sm hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
          >
            Owner Login
            <ArrowUpRight className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
          </a>
          <button
            type="button"
            onClick={onOpenDemo}
            className="btn-tactile btn-lift inline-flex items-center gap-1.5 rounded-xl bg-brand-forest px-4 py-2 text-sm font-semibold text-white shadow-apple-sm hover:bg-brand-brunswick"
          >
            <Play className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
            Try Live Demo
          </button>
        </div>

        {/* Mobile Menu Toggle */}
        <div className="flex items-center gap-2 lg:hidden">
          <button
            type="button"
            onClick={onOpenDemo}
            className="btn-tactile inline-flex items-center gap-1 rounded-lg bg-brand-forest px-3 py-1.5 text-xs font-semibold text-white shadow-apple-sm hover:bg-brand-brunswick"
          >
            Live Demo
          </button>
          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="btn-tactile inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            aria-expanded={mobileOpen}
            aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="animate-panel-in border-t border-slate-200/80 bg-white px-4 pb-5 pt-3 shadow-apple-md lg:hidden">
          <nav className="flex flex-col gap-1" aria-label="Mobile Navigation">
            {SECTION_LINKS.map((item) => (
              <Link
                key={item.label}
                to={item.href}
                className="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 hover:text-slate-900"
              >
                {item.label}
              </Link>
            ))}
            {PAGE_LINKS.map((item) => (
              <Link
                key={item.label}
                to={item.to}
                className="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 hover:text-slate-900"
              >
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="mt-4 grid grid-cols-1 gap-2.5 border-t border-slate-100 pt-4 sm:grid-cols-2">
            <a
              href={SITE_CONFIG.appUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-tactile inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              Owner Login
              <ArrowUpRight className="h-4 w-4 text-slate-400" aria-hidden="true" />
            </a>
            <button
              type="button"
              onClick={() => {
                setMobileOpen(false);
                onOpenDemo();
              }}
              className="btn-tactile inline-flex items-center justify-center gap-1.5 rounded-xl bg-brand-forest px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-brunswick"
            >
              <Play className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
              Try Live Demo
            </button>
          </div>
        </div>
      )}
    </header>
  );
}
