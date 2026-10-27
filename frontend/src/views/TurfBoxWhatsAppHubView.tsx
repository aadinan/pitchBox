import React, { useState } from 'react';
import {
  MessageSquare,
  Cpu,
  Mic,
  Image as ImageIcon,
  CheckCircle2,
  Zap,
  RefreshCw,
  Send,
  Sparkles,
  Volume2,
  Terminal,
  Lock,
} from 'lucide-react';
import { GroundTab } from '../types/turfbox';

export type JevTriageCategory =
  | 'NEW_BOOKING'
  | 'SLOT_QUERY'
  | 'DISCOUNT_ATTEMPT'
  | 'FAQ'
  | 'AGENT_HANDOFF';

interface TriageEventLog {
  id: string;
  timestamp: string;
  captain_phone: string;
  raw_message: string;
  category: JevTriageCategory;
  latency_ms: number;
  automated_response: string;
}

const INITIAL_TRIAGE_LOGS: TriageEventLog[] = [
  {
    id: 'JEV-8821',
    timestamp: '19:42:11',
    captain_phone: '+91 98765 41200',
    raw_message: 'Bro book MCGA tomorrow 8pm to 10pm for Royal Strikers',
    category: 'NEW_BOOKING',
    latency_ms: 42,
    automated_response:
      'Locked MCGA (20:00–22:00) for 10 mins [Redis SET NX EX 600]. Dispatched ₹200 UPI Advance link (2h × ₹100/hr).',
  },
  {
    id: 'JEV-8820',
    timestamp: '19:39:04',
    captain_phone: '+91 98140 22910',
    raw_message: 'Show me free evening slots for this weekend on Ground B',
    category: 'SLOT_QUERY',
    latency_ms: 28,
    automated_response:
      'Rendered 7-Day Availability PNG via Pillow (<30ms) for MCGB and dispatched via Meta Cloud API.',
  },
  {
    id: 'JEV-8819',
    timestamp: '19:35:49',
    captain_phone: '+91 99155 77123',
    raw_message: 'Bhai 1200 jyada hai, 900/hr kar lo 2 ghante khelenge pakka',
    category: 'DISCOUNT_ATTEMPT',
    latency_ms: 36,
    automated_response:
      'Triggered Zero-Bargaining Guardrail: Shared fixed floodlight tariff + offered morning ₹600/hr alternative.',
  },
  {
    id: 'JEV-8818',
    timestamp: '19:31:15',
    captain_phone: '+91 98722 11904',
    raw_message: 'Is parking and washroom open for late night 11pm slot?',
    category: 'FAQ',
    latency_ms: 19,
    automated_response:
      'Answered via FAQ vector cache: Floodlights, Flooded Parking & Changing Rooms open till 01:30 AM.',
  },
  {
    id: 'JEV-8817',
    timestamp: '19:24:02',
    captain_phone: '+91 97790 12844',
    raw_message: 'We want to organize a 16-team corporate tournament next Sunday',
    category: 'AGENT_HANDOFF',
    latency_ms: 31,
    automated_response:
      'Escalated to Turf Manager Ramesh with tournament lead summary card.',
  },
];

const VOICE_SAMPLES = [
  {
    label: 'Punjabi/Hinglish Evening Booking',
    transcript:
      '"Veere kal shaam nu 7 ton 9 waje tak Ground A book kar deo Vikram de naam te, 2 ghante di..."',
    parsed: {
      intent: 'NEW_BOOKING' as JevTriageCategory,
      ground_id: 'MCGA' as GroundTab,
      date: '2025-05-15 (Tomorrow)',
      time_window: '19:00 – 21:00 (2 Hours)',
      captain_name: 'Vikramjit Gill',
      advance_required_inr: 200,
      confidence: 0.98,
    },
  },
  {
    label: 'Bargaining / Discount Request Voice Note',
    transcript:
      '"Bhaiya hum har hafte aate hain, raat ke 8 baje wale slot mein thoda discount kar do..."',
    parsed: {
      intent: 'DISCOUNT_ATTEMPT' as JevTriageCategory,
      ground_id: 'MCGB' as GroundTab,
      date: '2025-05-15',
      time_window: '20:00 – 22:00',
      captain_name: 'Repeat Squad Captain',
      advance_required_inr: 200,
      confidence: 0.96,
    },
  },
  {
    label: 'Weekend Schedule Availability Query',
    transcript:
      '"Hello MCG Turf, Saturday aur Sunday shaam ko kaun-kaun se slots khali hain bhejna zara..."',
    parsed: {
      intent: 'SLOT_QUERY' as JevTriageCategory,
      ground_id: 'MCGA' as GroundTab,
      date: 'Weekend 7-Day Window',
      time_window: '18:00 – 23:00',
      captain_name: 'Incoming Lead',
      advance_required_inr: 0,
      confidence: 0.99,
    },
  },
];

const DAYS_HEADER = ['Thu 15', 'Fri 16', 'Sat 17', 'Sun 18', 'Mon 19', 'Tue 20', 'Wed 21'];
const GRID_HOURS = [
  '06:00',
  '08:00',
  '10:00',
  '16:00',
  '18:00',
  '19:00',
  '20:00',
  '21:00',
  '22:00',
];

export const TurfBoxWhatsAppHubView: React.FC = () => {
  const [triageLogs, setTriageLogs] = useState<TriageEventLog[]>(INITIAL_TRIAGE_LOGS);
  const [testInput, setTestInput] = useState('');
  const [selectedVoiceIdx, setSelectedVoiceIdx] = useState(0);
  const [selectedGroundPng, setSelectedGroundPng] = useState<GroundTab>('MCGA');
  const [renderLatencyMs, setRenderLatencyMs] = useState<number>(21);
  const [toast, setToast] = useState<string | null>(null);

  const classifyMessage = (msg: string): JevTriageCategory => {
    const lower = msg.toLowerCase();
    if (
      lower.includes('discount') ||
      lower.includes('kam kar') ||
      lower.includes('bargain') ||
      lower.includes('sasta')
    ) {
      return 'DISCOUNT_ATTEMPT';
    }
    if (
      lower.includes('free') ||
      lower.includes('available') ||
      lower.includes('khali') ||
      lower.includes('schedule') ||
      lower.includes('slots')
    ) {
      return 'SLOT_QUERY';
    }
    if (
      lower.includes('tournament') ||
      lower.includes('manager') ||
      lower.includes('call me') ||
      lower.includes('corporate')
    ) {
      return 'AGENT_HANDOFF';
    }
    if (
      lower.includes('parking') ||
      lower.includes('washroom') ||
      lower.includes('rain') ||
      lower.includes('location')
    ) {
      return 'FAQ';
    }
    return 'NEW_BOOKING';
  };

  const handleSimulateWebhook = (e: React.FormEvent) => {
    e.preventDefault();
    if (!testInput.trim()) return;

    const category = classifyMessage(testInput);
    const simulatedLatency = Math.floor(18 + Math.random() * 45);

    const responseMap: Record<JevTriageCategory, string> = {
      NEW_BOOKING:
        'Acquired 10-min Redis lock [SET NX EX 600] & sent ₹100/hr Razorpay UPI Advance link.',
      SLOT_QUERY:
        'Generated 7-Day Availability PNG via Pillow (<30ms) & sent to Captain on WhatsApp.',
      DISCOUNT_ATTEMPT:
        'Enforced Zero-Bargaining Guardrail: Politely declined haggling & shared off-peak ₹600/hr slots.',
      FAQ: 'Answered instantly from Turf Knowledge Base without waking human staff.',
      AGENT_HANDOFF: 'Flagged Turf Manager desk + paused bot for 30 mins on this thread.',
    };

    const newLog: TriageEventLog = {
      id: `JEV-${Math.floor(8822 + Math.random() * 100)}`,
      timestamp: new Date().toTimeString().split(' ')[0],
      captain_phone: '+91 98765 00112',
      raw_message: testInput,
      category,
      latency_ms: simulatedLatency,
      automated_response: responseMap[category],
    };

    setTriageLogs((prev) => [newLog, ...prev.slice(0, 6)]);
    setTestInput('');
    setToast(`Jev Triage classified as [${category}] in ${simulatedLatency}ms!`);
    setTimeout(() => setToast(null), 3500);
  };

  const handleRefreshPillowGrid = (g: GroundTab) => {
    setSelectedGroundPng(g);
    setRenderLatencyMs(Math.floor(16 + Math.random() * 11));
  };

  const getCategoryBadge = (cat: JevTriageCategory) => {
    switch (cat) {
      case 'NEW_BOOKING':
        return 'bg-emerald-50 text-emerald-700 border-emerald-200';
      case 'SLOT_QUERY':
        return 'bg-teal-50 text-teal-700 border-teal-200';
      case 'DISCOUNT_ATTEMPT':
        return 'bg-amber-50 text-amber-800 border-amber-200';
      case 'FAQ':
        return 'bg-sky-50 text-sky-700 border-sky-200';
      case 'AGENT_HANDOFF':
        return 'bg-rose-50 text-rose-700 border-rose-200';
    }
  };

  return (
    <div className="space-y-6 bg-slate-50 text-slate-900">
      {/* Top Status Bar: Meta WhatsApp Cloud API Live Webhook Status */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-6 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider bg-emerald-50 text-emerald-700 border border-emerald-200">
              <span className="w-2 h-2 rounded-full bg-emerald-600 animate-pulse" />
              Meta Cloud API v20.0 Connected
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-slate-100 text-slate-700 border border-slate-200">
              Redis SET NX EX 600 Active
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-teal-50 text-teal-700 border border-teal-200">
              Zero-Bargaining Guardrail ON
            </span>
          </div>
          <h1 className="text-2xl font-black text-slate-900 mt-1.5 flex items-center gap-2.5">
            <MessageSquare className="w-6 h-6 text-teal-600" />
            WhatsApp Booking Concierge Hub
          </h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Live Jev Sub-200ms Triage Monitor, Gemini 1.5 Flash Voice-Note Parser, and &lt;30ms Pillow 7-Day Schedule PNG Renderer.
          </p>
        </div>

        <div className="grid grid-cols-3 gap-3 shrink-0">
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
            <div className="text-[10px] font-bold uppercase text-slate-500">
              Avg Triage
            </div>
            <div className="text-base font-black font-mono text-emerald-600 mt-0.5">
              31 ms
            </div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
            <div className="text-[10px] font-bold uppercase text-slate-500">
              Pillow PNG
            </div>
            <div className="text-base font-black font-mono text-teal-700 mt-0.5">
              {renderLatencyMs} ms
            </div>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
            <div className="text-[10px] font-bold uppercase text-slate-500">
              Redis Locks
            </div>
            <div className="text-base font-black font-mono text-slate-900 mt-0.5">
              2 Held
            </div>
          </div>
        </div>
      </div>

      {toast && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-3 rounded-xl flex items-center justify-between shadow-sm">
          <div className="flex items-center gap-2 text-sm font-bold">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            {toast}
          </div>
          <button
            type="button"
            onClick={() => setToast(null)}
            className="text-xs font-bold text-emerald-700 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Row 1: Jev Sub-200ms Triage Monitor + Gemini 1.5 Flash Voice-Note Parser */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* Jev Sub-200ms Triage Monitor */}
        <div className="xl:col-span-7 bg-white border border-slate-200 shadow-sm rounded-2xl p-6 space-y-4 flex flex-col">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-base font-black text-slate-900 flex items-center gap-2">
                <Cpu className="w-5 h-5 text-teal-600" />
                Jev Sub-200ms Intent Triage Monitor
              </h2>
              <p className="text-xs text-slate-500">
                Classifies incoming WhatsApp messages into 5 deterministic states
              </p>
            </div>
            <span className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200 font-mono text-xs font-bold">
              SLA &lt; 200ms
            </span>
          </div>

          {/* Interactive Test Webhook Simulator */}
          <form onSubmit={handleSimulateWebhook} className="flex gap-2">
            <input
              type="text"
              value={testInput}
              onChange={(e) => setTestInput(e.target.value)}
              placeholder="Test incoming WhatsApp message (e.g. 'Bhai thoda discount kar do' or 'Book MCGA 8pm')..."
              className="flex-1 px-3.5 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs sm:text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
            <button
              type="submit"
              className="px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-xs sm:text-sm shadow-sm transition flex items-center gap-1.5 shrink-0"
            >
              <Send className="w-3.5 h-3.5" />
              Test Triage
            </button>
          </form>

          {/* Live Triage Stream */}
          <div className="space-y-2.5 flex-1">
            {triageLogs.map((log) => (
              <div
                key={log.id}
                className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/70 space-y-1.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-slate-800">
                      {log.captain_phone}
                    </span>
                    <span className="text-[11px] font-mono text-slate-400">
                      {log.timestamp}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-black uppercase border ${getCategoryBadge(
                        log.category
                      )}`}
                    >
                      {log.category}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-white border border-slate-200 font-mono text-[11px] font-bold text-teal-700">
                      {log.latency_ms}ms
                    </span>
                  </div>
                </div>
                <p className="text-xs font-semibold text-slate-900">
                  &ldquo;{log.raw_message}&rdquo;
                </p>
                <p className="text-[11px] text-slate-600 flex items-center gap-1.5">
                  <Zap className="w-3.5 h-3.5 text-teal-600 shrink-0" />
                  {log.automated_response}
                </p>
              </div>
            ))}
          </div>
        </div>

        {/* Right: Gemini 1.5 Flash Voice-Note Parser Test Runner */}
        <div className="xl:col-span-5 bg-white border border-slate-200 shadow-sm rounded-2xl p-6 space-y-4 flex flex-col justify-between">
          <div className="space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h2 className="text-base font-black text-slate-900 flex items-center gap-2">
                  <Mic className="w-5 h-5 text-teal-600" />
                  Gemini 1.5 Flash Voice-Note Parser
                </h2>
                <p className="text-xs text-slate-500">
                  Extracts structured slot JSON from Punjabi, Hindi &amp; Hinglish voice notes
                </p>
              </div>
              <span className="px-2.5 py-1 rounded-lg bg-teal-50 text-teal-700 border border-teal-200 text-xs font-bold">
                Audio → JSON
              </span>
            </div>

            <div className="space-y-2">
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600">
                Select Sample WhatsApp OGG Voice Note
              </label>
              <div className="grid grid-cols-1 gap-2">
                {VOICE_SAMPLES.map((sample, idx) => (
                  <button
                    key={sample.label}
                    type="button"
                    onClick={() => setSelectedVoiceIdx(idx)}
                    className={`p-3 rounded-xl border text-left transition flex items-center justify-between ${
                      selectedVoiceIdx === idx
                        ? 'bg-teal-50/80 border-teal-600 text-teal-950 ring-1 ring-teal-500'
                        : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center gap-2.5">
                      <Volume2 className="w-4 h-4 text-teal-600 shrink-0" />
                      <span className="text-xs font-bold">{sample.label}</span>
                    </div>
                    <span className="text-[10px] font-mono font-bold text-slate-500">
                      0:06 OGG
                    </span>
                  </button>
                ))}
              </div>
            </div>

            {/* Transcript Box */}
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
              <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                Transcribed Utterance
              </div>
              <p className="text-xs italic font-medium text-slate-800">
                {VOICE_SAMPLES[selectedVoiceIdx].transcript}
              </p>
            </div>

            {/* Parsed Structured Output */}
            <div className="p-4 rounded-xl bg-slate-100 border border-slate-200 font-mono text-xs space-y-1.5 text-slate-800">
              <div className="flex items-center justify-between text-[11px] font-bold text-teal-700 border-b border-slate-200 pb-1.5 mb-2">
                <span className="flex items-center gap-1">
                  <Terminal className="w-3.5 h-3.5" />
                  Structured Extraction Output
                </span>
                <span>
                  Confidence: {(VOICE_SAMPLES[selectedVoiceIdx].parsed.confidence * 100).toFixed(0)}%
                </span>
              </div>
              <div>
                <span className="text-slate-500">intent:</span>{' '}
                <span className="font-bold text-teal-700">
                  &quot;{VOICE_SAMPLES[selectedVoiceIdx].parsed.intent}&quot;
                </span>
              </div>
              <div>
                <span className="text-slate-500">ground_id:</span>{' '}
                <span className="font-bold text-slate-900">
                  &quot;{VOICE_SAMPLES[selectedVoiceIdx].parsed.ground_id}&quot;
                </span>
              </div>
              <div>
                <span className="text-slate-500">date:</span>{' '}
                <span className="font-bold text-slate-900">
                  &quot;{VOICE_SAMPLES[selectedVoiceIdx].parsed.date}&quot;
                </span>
              </div>
              <div>
                <span className="text-slate-500">window:</span>{' '}
                <span className="font-bold text-slate-900">
                  &quot;{VOICE_SAMPLES[selectedVoiceIdx].parsed.time_window}&quot;
                </span>
              </div>
              <div>
                <span className="text-slate-500">advance_upi_inr:</span>{' '}
                <span className="font-bold text-emerald-700">
                  ₹{VOICE_SAMPLES[selectedVoiceIdx].parsed.advance_required_inr}
                </span>
              </div>
            </div>
          </div>

          <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
            <span className="flex items-center gap-1">
              <Lock className="w-3.5 h-3.5 text-teal-600" />
              Auto-acquires 10m Redis Lock on NEW_BOOKING
            </span>
            <span className="font-mono font-bold text-slate-700">₹100/hr Advance</span>
          </div>
        </div>
      </div>

      {/* Row 2: Pillow 7-Day Schedule Grid PNG Live Preview (<30ms VPS Renderer) */}
      <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-slate-100 pb-4">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-black text-slate-900 flex items-center gap-2">
                <ImageIcon className="w-5 h-5 text-teal-600" />
                Pillow 7-Day Schedule Grid PNG Live Preview (&lt;30ms VPS Renderer)
              </h2>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                Rendered in {renderLatencyMs}ms (Zero Headless Browser)
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Generated natively via Python Pillow on the 2GB RAM VPS and sent directly into WhatsApp chat threads on SLOT_QUERY.
            </p>
          </div>

          <div className="flex items-center gap-2">
            {(['MCGA', 'MCGB', 'MCGC'] as GroundTab[]).map((g) => (
              <button
                key={g}
                type="button"
                onClick={() => handleRefreshPillowGrid(g)}
                className={`px-3 py-1.5 rounded-xl text-xs font-black border transition flex items-center gap-1.5 ${
                  selectedGroundPng === g
                    ? 'bg-teal-600 text-white border-teal-600 shadow-sm'
                    : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
                }`}
              >
                <RefreshCw className="w-3 h-3" />
                {g} PNG
              </button>
            ))}
          </div>
        </div>

        {/* Simulated Pillow PNG Canvas Card (Light Theme High-Contrast) */}
        <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 overflow-x-auto">
          <div className="min-w-[680px] space-y-3">
            <div className="flex items-center justify-between bg-white px-4 py-2.5 rounded-xl border border-slate-200">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-teal-600" />
                <span className="font-mono font-black text-xs text-slate-900">
                  PITCHBOX_7DAY_{selectedGroundPng}.PNG (1200×675px)
                </span>
              </div>
              <div className="flex items-center gap-4 text-xs font-bold">
                <span className="inline-flex items-center gap-1.5 text-emerald-700">
                  <span className="w-2.5 h-2.5 rounded bg-emerald-500" /> Available
                </span>
                <span className="inline-flex items-center gap-1.5 text-amber-700">
                  <span className="w-2.5 h-2.5 rounded bg-amber-400" /> 10m Redis Hold
                </span>
                <span className="inline-flex items-center gap-1.5 text-rose-700">
                  <span className="w-2.5 h-2.5 rounded bg-rose-500" /> Booked
                </span>
              </div>
            </div>

            <table className="w-full bg-white border border-slate-200 rounded-xl overflow-hidden text-center">
              <thead className="bg-slate-100 text-slate-700 font-mono text-[11px] font-bold uppercase">
                <tr>
                  <th className="py-2.5 px-3 text-left border-r border-slate-200">
                    Slot ({selectedGroundPng})
                  </th>
                  {DAYS_HEADER.map((d) => (
                    <th key={d} className="py-2.5 px-2 border-r border-slate-200">
                      {d}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 font-mono text-xs">
                {GRID_HOURS.map((hr, rIdx) => (
                  <tr key={hr}>
                    <td className="py-2 px-3 text-left font-bold text-slate-800 bg-slate-50 border-r border-slate-200">
                      {hr}
                    </td>
                    {DAYS_HEADER.map((d, cIdx) => {
                      const seed = (rIdx * 7 + cIdx + selectedGroundPng.charCodeAt(3)) % 9;
                      const isBooked = seed === 0 || seed === 3 || (rIdx >= 5 && cIdx >= 2 && seed % 2 === 0);
                      const isHeld = seed === 4 && rIdx === 6;

                      return (
                        <td
                          key={`${hr}-${d}`}
                          className="p-1.5 border-r border-slate-100"
                        >
                          {isBooked ? (
                            <div className="py-1 px-1.5 rounded bg-rose-50 text-rose-700 border border-rose-200 font-bold text-[10px]">
                              BOOKED
                            </div>
                          ) : isHeld ? (
                            <div className="py-1 px-1.5 rounded bg-amber-50 text-amber-800 border border-amber-200 font-bold text-[10px]">
                              HOLD 10m
                            </div>
                          ) : (
                            <div className="py-1 px-1.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 font-bold text-[10px]">
                              ₹{rIdx >= 4 ? '1200' : '600'}
                            </div>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};

export default TurfBoxWhatsAppHubView;
