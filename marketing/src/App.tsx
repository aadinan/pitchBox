import { useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { Navbar } from './components/Navbar';
import { Footer } from './components/Footer';
import { DemoModal } from './components/DemoModal';
import { HomePage } from './pages/HomePage';
import { AboutPage } from './pages/AboutPage';
import { TermsPage } from './pages/TermsPage';
import { PrivacyPage } from './pages/PrivacyPage';
import { RefundPolicyPage } from './pages/RefundPolicyPage';
import { ContactPage } from './pages/ContactPage';
import { TurfDiscoveryPage } from './pages/portal/TurfDiscoveryPage';
import { VenueDetailPage } from './pages/portal/VenueDetailPage';
import { MatchPassPage } from './pages/portal/MatchPassPage';

const ROUTE_TITLES: Record<string, string> = {
  '/': 'BoxMyPitch — 24/7 WhatsApp Turf Booking Software & Caretaker POS for India',
  '/turfs': 'Book a Turf or Box Cricket Pitch — BoxMyPitch',
  '/about': 'About Us — Moosa Adnan, trading as BoxMyPitch',
  '/terms': 'Terms of Service — BoxMyPitch',
  '/privacy': 'Privacy Policy (DPDP Compliant) — BoxMyPitch',
  '/refund-policy': 'Refund & Cancellation Policy — BoxMyPitch',
  '/contact': 'Contact & Support — BoxMyPitch',
};

function ScrollAndTitleManager() {
  const { pathname, hash } = useLocation();

  useEffect(() => {
    if (ROUTE_TITLES[pathname]) {
      document.title = ROUTE_TITLES[pathname];
    } else if (pathname.startsWith('/turfs/')) {
      document.title = 'Live Turf Slots & Booking — BoxMyPitch';
    } else if (pathname.startsWith('/bookings/')) {
      document.title = 'Match Pass Confirmed — BoxMyPitch';
    } else {
      document.title = ROUTE_TITLES['/'];
    }

    if (hash) {
      const targetId = hash.replace('#', '');
      const el = document.getElementById(targetId);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth' });
        return;
      }
    }

    window.scrollTo({ top: 0, left: 0, behavior: 'auto' });
  }, [pathname, hash]);

  return null;
}

export function App() {
  const [isDemoModalOpen, setIsDemoModalOpen] = useState(false);

  return (
    <BrowserRouter>
      <ScrollAndTitleManager />
      <div className="flex min-h-screen flex-col bg-brand-chalk text-brand-obsidian font-sans">
        <Navbar onOpenDemo={() => setIsDemoModalOpen(true)} />

        <main className="flex-1">
          <Routes>
            <Route
              path="/"
              element={<HomePage onOpenDemo={() => setIsDemoModalOpen(true)} />}
            />
            <Route path="/turfs" element={<TurfDiscoveryPage />} />
            <Route path="/turfs/:slug" element={<VenueDetailPage />} />
            <Route path="/bookings/:id" element={<MatchPassPage />} />
            <Route path="/about" element={<AboutPage />} />
            <Route path="/terms" element={<TermsPage />} />
            <Route path="/privacy" element={<PrivacyPage />} />
            <Route path="/refund-policy" element={<RefundPolicyPage />} />
            <Route path="/contact" element={<ContactPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>

        <Footer />

        <DemoModal
          isOpen={isDemoModalOpen}
          onClose={() => setIsDemoModalOpen(false)}
        />
      </div>
    </BrowserRouter>
  );
}

export default App;
