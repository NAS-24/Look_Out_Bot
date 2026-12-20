import React, { useState, useRef, useEffect, useCallback } from 'react';
import {
  MessageSquare,
  Layers,
  Bell,
  Settings,
  Info,
  Zap,
  Brain,
  Send,
  Paperclip,
  Pause,
  Play,
  Trash2,
  RefreshCw,
  ExternalLink,
  CheckCircle2,
  AlertCircle,
  Clock,
  ShieldCheck,
  Menu,
  X,
  Plus,
  ChevronDown,
  ChevronUp,
  Sparkles,
  Globe,
  Terminal,
  LogOut,
  Link2,
  Lock,
  Copy,
  Check,
  Search,
  FileText,
  BookOpen,
  Bug
} from 'lucide-react';

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
).replace(/\/+$/, '');
const TOKEN_STORAGE_KEY = 'lookout_access_token';
const IS_PRODUCTION = Boolean(import.meta.env.PROD);

const WALKTHROUGH_VIDEO_ID = 'gPEYTpfqsz4';
const WALKTHROUGH_WATCH_URL = `https://www.youtube.com/watch?v=${WALKTHROUGH_VIDEO_ID}`;
const WALKTHROUGH_EMBED_URL = `https://www.youtube.com/embed/${WALKTHROUGH_VIDEO_ID}`;

const DEFAULT_BOT_BLOCK_NOTE =
  "This site blocks bots and our dev is broke (₹0 proxy budget) — we'll try, may fail sometimes.";

const BinocularsIcon = ({ className = 'w-6 h-6' }) => (
  <svg
    viewBox="0 0 64 64"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    className={className}
  >
    <path
      d="M32 7V13M21 10L24 15M43 10L40 15"
      stroke="currentColor"
      strokeWidth="3.5"
      strokeLinecap="round"
    />
    <path
      d="M26 27H38M27 35H37"
      stroke="currentColor"
      strokeWidth="3.5"
      strokeLinecap="round"
    />
    <path
      d="M15 24C15 21.7909 16.7909 20 19 20H24C26.2091 20 28 21.7909 28 24V39H12L15 24Z"
      stroke="currentColor"
      strokeWidth="3.5"
      strokeLinejoin="round"
    />
    <path
      d="M49 24C49 21.7909 47.2091 20 45 20H40C37.7909 20 36 21.7909 36 24V39H52L49 24Z"
      stroke="currentColor"
      strokeWidth="3.5"
      strokeLinejoin="round"
    />
    <circle
      cx="19"
      cy="44"
      r="9"
      fill="#111113"
      stroke="currentColor"
      strokeWidth="3.8"
    />
    <circle
      cx="45"
      cy="44"
      r="9"
      fill="#111113"
      stroke="currentColor"
      strokeWidth="3.8"
    />
    <path
      d="M15.5 41.5C16.2 40 17.5 39 19.2 39"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinecap="round"
    />
    <path
      d="M41.5 41.5C42.2 40 43.5 39 45.2 39"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinecap="round"
    />
  </svg>
);

const SCATTERED_BG_FIGURES = [
  { Icon: Search, top: '5%', left: '7%', size: 22, rotate: -14, opacity: 0.055 },
  { Icon: Globe, top: '8%', left: '24%', size: 18, rotate: 10, opacity: 0.04 },
  { Icon: BookOpen, top: '6%', left: '43%', size: 24, rotate: -8, opacity: 0.05 },
  { Icon: Bell, top: '9%', left: '63%', size: 19, rotate: 16, opacity: 0.045 },
  { Icon: FileText, top: '6%', left: '82%', size: 22, rotate: -12, opacity: 0.055 },
  { Icon: Layers, top: '14%', left: '93%', size: 20, rotate: 8, opacity: 0.04 },

  { Icon: FileText, top: '20%', left: '4%', size: 20, rotate: 12, opacity: 0.045 },
  { Icon: Search, top: '22%', left: '18%', size: 26, rotate: -18, opacity: 0.05 },
  { Icon: Terminal, top: '19%', left: '36%', size: 18, rotate: -6, opacity: 0.04 },
  { Icon: Globe, top: '23%', left: '55%', size: 24, rotate: 14, opacity: 0.05 },
  { Icon: BookOpen, top: '18%', left: '74%', size: 20, rotate: -15, opacity: 0.045 },
  { Icon: Clock, top: '24%', left: '89%', size: 22, rotate: 11, opacity: 0.05 },

  { Icon: Bell, top: '35%', left: '9%', size: 24, rotate: -10, opacity: 0.05 },
  { Icon: BookOpen, top: '38%', left: '28%', size: 20, rotate: 9, opacity: 0.04 },
  { Icon: Search, top: '34%', left: '48%', size: 18, rotate: 15, opacity: 0.04 },
  { Icon: Layers, top: '39%', left: '68%', size: 24, rotate: -14, opacity: 0.05 },
  { Icon: Globe, top: '36%', left: '85%', size: 20, rotate: 7, opacity: 0.045 },
  { Icon: Terminal, top: '42%', left: '95%', size: 18, rotate: -12, opacity: 0.04 },

  { Icon: Globe, top: '53%', left: '5%', size: 22, rotate: 14, opacity: 0.045 },
  { Icon: FileText, top: '56%', left: '21%', size: 24, rotate: -11, opacity: 0.05 },
  { Icon: Clock, top: '52%', left: '41%', size: 20, rotate: 6, opacity: 0.04 },
  { Icon: Search, top: '57%', left: '61%', size: 22, rotate: -16, opacity: 0.05 },
  { Icon: BookOpen, top: '54%', left: '79%', size: 24, rotate: 12, opacity: 0.05 },
  { Icon: Bell, top: '58%', left: '92%', size: 19, rotate: -9, opacity: 0.045 },

  { Icon: Terminal, top: '70%', left: '8%', size: 20, rotate: -13, opacity: 0.045 },
  { Icon: Bell, top: '73%', left: '26%', size: 22, rotate: 11, opacity: 0.05 },
  { Icon: Layers, top: '69%', left: '46%', size: 24, rotate: -7, opacity: 0.045 },
  { Icon: FileText, top: '74%', left: '66%', size: 20, rotate: 15, opacity: 0.045 },
  { Icon: Search, top: '71%', left: '84%', size: 25, rotate: -14, opacity: 0.055 },
  { Icon: Globe, top: '76%', left: '95%', size: 18, rotate: 9, opacity: 0.04 },

  { Icon: BookOpen, top: '85%', left: '4%', size: 22, rotate: 10, opacity: 0.05 },
  { Icon: Globe, top: '88%', left: '17%', size: 20, rotate: -15, opacity: 0.045 },
  { Icon: Search, top: '86%', left: '35%', size: 24, rotate: 8, opacity: 0.05 },
  { Icon: Clock, top: '89%', left: '54%', size: 19, rotate: -11, opacity: 0.04 },
  { Icon: Bell, top: '85%', left: '73%', size: 22, rotate: 14, opacity: 0.05 },
  { Icon: FileText, top: '88%', left: '88%', size: 24, rotate: -10, opacity: 0.055 }
];

const BackgroundWatermarks = () => (
  <div className="pointer-events-none fixed inset-0 overflow-hidden select-none z-0">
    <div
      className="absolute inset-0 opacity-[0.025]"
      style={{
        backgroundImage:
          'linear-gradient(to right, #9CA3AF 1px, transparent 1px), linear-gradient(to bottom, #9CA3AF 1px, transparent 1px)',
        backgroundSize: '48px 48px'
      }}
    />

    {SCATTERED_BG_FIGURES.map(({ Icon, top, left, size, rotate, opacity }, idx) => (
      <div
        key={idx}
        style={{
          top,
          left,
          opacity,
          transform: `rotate(${rotate}deg)`
        }}
        className="absolute text-[#D1D5DB]"
      >
        <Icon style={{ width: size, height: size }} strokeWidth={1.6} />
      </div>
    ))}
  </div>
);

const SAMPLE_PROMPTS = [
  {
    label: 'Price drop on Amazon',
    text: 'Watch https://www.amazon.in for price drops on headphones'
  },
  {
    label: 'Exam result declaration',
    text: 'Notify me when UPSC Prelims result PDF appears on https://upsc.gov.in'
  },
  {
    label: 'Python release watch',
    text: 'Let me know if Python 3.14 releases on https://www.python.org/'
  }
];

const HOW_TO_RECIPES = [
  {
    title: 'Registration & Cohort Drops',
    desc: 'Great for hackathons, fellowships, or waitlist openings.',
    prompt: 'Alert me when Flipkart GRiD registrations open on https://unstop.com/'
  },
  {
    title: 'Price & Stock Monitoring',
    desc: 'Tracks meaningful listing updates without reacting to ads.',
    prompt: 'Watch https://www.amazon.in for stock or price drops below ₹4,000'
  },
  {
    title: 'Official Notices & Releases',
    desc: 'Watches exam PDFs, changelogs, or policy edits.',
    prompt: 'Notify me if a new release note appears on https://www.python.org/'
  },
  {
    title: 'Time-Windowed Checks',
    desc: 'Include business hours or time zones when a portal updates on a schedule.',
    prompt: 'Check https://upsc.gov.in between 09:00 and 20:00 IST for new notices'
  }
];

function formatTimestamp(isoStr) {
  if (!isoStr) return '—';
  const dt = new Date(isoStr);
  if (Number.isNaN(dt.getTime())) return isoStr;
  return dt.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  });
}

function formatScheduleLabel(schedule) {
  if (!schedule) return 'Anytime';
  const start = schedule.active_window_start ? schedule.active_window_start.slice(0, 5) : 'Any';
  const end = schedule.active_window_end ? schedule.active_window_end.slice(0, 5) : 'Any';
  const tz = schedule.source_timezone ? ` ${schedule.source_timezone}` : '';
  return `${start} – ${end}${tz}`;
}

function formatDisplayUrl(rawUrl) {
  if (!rawUrl) return { domain: 'unknown', pathLabel: '' };
  try {
    const parsed = new URL(rawUrl);
    const domain = parsed.hostname.replace(/^www\./i, '');
    const cleanSegments = parsed.pathname
      .split('/')
      .filter(Boolean)
      .filter((seg) => !/^ref=/i.test(seg));

    if (cleanSegments.length === 0) {
      return { domain, pathLabel: '' };
    }

    const readable = decodeURIComponent(cleanSegments.join(' / ')).replace(/-/g, ' ');
    return {
      domain,
      pathLabel: readable.length > 56 ? `${readable.slice(0, 53)}...` : readable
    };
  } catch {
    return {
      domain: rawUrl.length > 48 ? `${rawUrl.slice(0, 45)}...` : rawUrl,
      pathLabel: ''
    };
  }
}

const ProtectionWarningBanner = ({ warning, compact = false }) => {
  if (!warning?.protected) return null;
  const provider = warning.provider || 'WAF / Challenge';
  const statusCode = warning.status_code ? ` (${warning.status_code})` : '';
  const message = warning.message || DEFAULT_BOT_BLOCK_NOTE;

  return (
    <div
      className={`rounded-lg bg-[#F48225]/10 border border-[#F48225]/35 text-[#FDBA74] ${
        compact ? 'px-2.5 py-1.5 text-[11px]' : 'px-3 py-2 text-xs'
      }`}
    >
      <div className="flex items-start gap-2">
        <AlertCircle className="w-3.5 h-3.5 text-[#F48225] shrink-0 mt-0.5" />
        <div className="min-w-0">
          <span className="font-semibold text-[#F48225] mr-1.5">
            {provider}
            {statusCode}
          </span>
          <span className="break-words">{message}</span>
        </div>
      </div>
    </div>
  );
};

export default function App() {
  const [activeTab, setActiveTab] = useState('chat'); // 'chat' | 'watches' | 'alerts' | 'how-to-use' | 'settings' | 'about'
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Auth state
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_STORAGE_KEY) || '');
  const [currentUser, setCurrentUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authEmail, setAuthEmail] = useState('');
  const [authOtp, setAuthOtp] = useState('');
  const [otpStep, setOtpStep] = useState('email'); // 'email' | 'code'
  const [authMessage, setAuthMessage] = useState('');
  const [authError, setAuthError] = useState('');
  const [authSubmitting, setAuthSubmitting] = useState(false);

  // Watches state (shaped by GET /watches)
  const [watches, setWatches] = useState([]);
  const [maxActiveWatches, setMaxActiveWatches] = useState(2);
  const [activeWatchesCount, setActiveWatchesCount] = useState(0);
  const [loadingWatches, setLoadingWatches] = useState(false);
  const [watchBannerWarning, setWatchBannerWarning] = useState(null);
  const [scanningWatchIds, setScanningWatchIds] = useState({});
  const [queuedScanNoticeIds, setQueuedScanNoticeIds] = useState({});
  const [togglingWatchIds, setTogglingWatchIds] = useState({});
  const [checkinActionWatchIds, setCheckinActionWatchIds] = useState({});
  const [copiedWatchId, setCopiedWatchId] = useState(null);
  const [copiedRecipeIdx, setCopiedRecipeIdx] = useState(null);

  // Track in-flight mutations so stale/fast refetches never clobber optimistic state
  const pendingActionWatchIdsRef = useRef({});
  const deletedWatchIdsRef = useRef(new Set());

  // Issue box state
  const [issueBoxOpen, setIssueBoxOpen] = useState(false);
  const [issueEnv] = useState(IS_PRODUCTION ? 'production' : 'test');
  const [issueNote, setIssueNote] = useState('');
  const [issueCopied, setIssueCopied] = useState(false);
  const [submittingIssue, setSubmittingIssue] = useState(false);
  const [issueFeedback, setIssueFeedback] = useState(null);

  // History state (shaped by GET /watches/{watch_id}/history)
  const [expandedHistoryId, setExpandedHistoryId] = useState(null);
  const [historyByWatch, setHistoryByWatch] = useState({});
  const [loadingHistoryId, setLoadingHistoryId] = useState(null);

  // Alerts state (shaped by GET /alerts)
  const [alerts, setAlerts] = useState([]);
  const [loadingAlerts, setLoadingAlerts] = useState(false);

  // Chat state
  const [messages, setMessages] = useState([
    {
      id: 'm-welcome',
      sender: 'bot',
      text: 'What would you like to keep an eye on? Include a URL or paste it when prompted.',
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }
  ]);
  const [pendingIntent, setPendingIntent] = useState(null);
  const [inputText, setInputText] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const chatEndRef = useRef(null);

  // Notification settings state (shaped by GET / PATCH /settings/notifications)
  const [settings, setSettings] = useState(null);
  const [telegramLinkInfo, setTelegramLinkInfo] = useState(null);
  const [copiedTelegramCmd, setCopiedTelegramCmd] = useState(false);
  const [checkingTelegramLink, setCheckingTelegramLink] = useState(false);
  const [settingsStatus, setSettingsStatus] = useState('');
  const [settingsError, setSettingsError] = useState('');
  const [savingSettings, setSavingSettings] = useState(false);

  const apiFetch = useCallback(async (path, options = {}) => {
    const headers = new Headers(options.headers || {});
    if (options.body && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
    const storedToken = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (storedToken) {
      headers.set('Authorization', `Bearer ${storedToken}`);
    }

    const res = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
      credentials: 'include'
    });

    let data = null;
    const contentType = res.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      data = await res.json();
    } else {
      const text = await res.text();
      data = text ? { detail: text } : null;
    }

    if (!res.ok) {
      const detail =
        typeof data?.detail === 'string'
          ? data.detail
          : Array.isArray(data?.detail)
          ? data.detail.map((d) => d.msg || JSON.stringify(d)).join(', ')
          : `Request failed (${res.status})`;
      const err = new Error(detail);
      err.status = res.status;
      err.data = data;
      throw err;
    }

    return data;
  }, [token]);

  const fetchWatches = useCallback(async () => {
    setLoadingWatches(true);
    try {
      const data = await apiFetch('/watches');
      const serverWatches = data.watches || [];
      const filteredWatches = serverWatches.filter((w) => {
        const id = w.watch_id ?? w.id;
        return !deletedWatchIdsRef.current.has(id);
      });

      setWatches((prev) =>
        filteredWatches.map((sw) => {
          const id = sw.watch_id ?? sw.id;
          if (pendingActionWatchIdsRef.current[id] === 'toggle') {
            const localExisting = prev.find((lw) => (lw.watch_id ?? lw.id) === id);
            return localExisting
              ? {
                  ...sw,
                  status: localExisting.status,
                  is_active: localExisting.is_active,
                  is_paused: localExisting.is_paused
                }
              : sw;
          }
          return sw;
        })
      );

      const hasPendingToggle = Object.values(pendingActionWatchIdsRef.current).includes('toggle');
      if (!hasPendingToggle) {
        setActiveWatchesCount(data.active_count ?? 0);
      }
      setMaxActiveWatches(data.max_active_watches ?? 2);
      return filteredWatches;
    } catch (err) {
      if (err.status === 401) {
        setCurrentUser(null);
        setToken('');
        localStorage.removeItem(TOKEN_STORAGE_KEY);
      } else {
        setWatchBannerWarning(err.message);
      }
      return [];
    } finally {
      setLoadingWatches(false);
    }
  }, [apiFetch]);

  const fetchAlerts = useCallback(async () => {
    setLoadingAlerts(true);
    try {
      const data = await apiFetch('/alerts?limit=50');
      setAlerts(data.alerts || []);
    } catch {
      setAlerts([]);
    } finally {
      setLoadingAlerts(false);
    }
  }, [apiFetch]);

  const fetchSettings = useCallback(async () => {
    try {
      const data = await apiFetch('/settings/notifications');
      setSettings(data);
    } catch {
      setSettings(null);
    }
  }, [apiFetch]);

  useEffect(() => {
    let active = true;
    (async () => {
      setAuthLoading(true);
      try {
        const me = await apiFetch('/auth/me');
        if (!active) return;
        setCurrentUser(me.user);
        await Promise.all([fetchWatches(), fetchAlerts(), fetchSettings()]);
      } catch {
        if (!active) return;
        setCurrentUser(null);
      } finally {
        if (active) setAuthLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [apiFetch, fetchWatches, fetchAlerts, fetchSettings]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isProcessing]);

  const getUserWatchNumber = (backendWatchId) => {
    const idx = watches.findIndex((w) => (w.watch_id ?? w.id) === backendWatchId);
    return idx >= 0 ? idx + 1 : null;
  };

  const handleRequestOtp = async (e) => {
    e.preventDefault();
    setAuthError('');
    setAuthMessage('');
    setAuthSubmitting(true);
    try {
      const res = await apiFetch('/auth/request-otp', {
        method: 'POST',
        body: JSON.stringify({ email: authEmail.trim() })
      });
      setOtpStep('code');
      setAuthMessage(
        res.dev_otp
          ? `OTP sent to ${res.email}. Dev OTP: ${res.dev_otp}`
          : `Verification code sent to ${res.email}.`
      );
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setAuthSubmitting(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    setAuthError('');
    setAuthSubmitting(true);
    try {
      const res = await apiFetch('/auth/verify-otp', {
        method: 'POST',
        body: JSON.stringify({ email: authEmail.trim(), code: authOtp.trim() })
      });
      if (res.access_token) {
        localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
        setToken(res.access_token);
      }
      setCurrentUser(res.user);
      setAuthOtp('');
      setOtpStep('email');
      await Promise.all([fetchWatches(), fetchAlerts(), fetchSettings()]);
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setAuthSubmitting(false);
    }
  };

  const handleLogout = async () => {
    try {
      await apiFetch('/auth/logout', { method: 'POST' });
    } catch {
      // ignore network error on logout
    }
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken('');
    setCurrentUser(null);
    setWatches([]);
    setAlerts([]);
    setSettings(null);
  };

  const handleSendMessage = async (overrideText = null) => {
    const raw = (overrideText !== null ? overrideText : inputText).trim();
    if (!raw || isProcessing) return;

    const nowTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, sender: 'user', text: raw, timestamp: nowTime }]);
    if (overrideText === null) setInputText('');
    setIsProcessing(true);

    try {
      const urlOnlyMatch = raw.match(/^(https?:\/\/[^\s]+)$/i);
      if (pendingIntent && urlOnlyMatch) {
        const created = await apiFetch('/watches', {
          method: 'POST',
          body: JSON.stringify({
            intent: pendingIntent,
            target_url: urlOnlyMatch[1]
          })
        });
        setPendingIntent(null);
        const refreshed = await fetchWatches();
        const createdIdx = refreshed.findIndex(
          (w) => (w.watch_id ?? w.id) === created.watch_id
        );
        const personalNum = createdIdx >= 0 ? createdIdx + 1 : refreshed.length;
        setMessages((prev) => [
          ...prev,
          {
            id: `b-${Date.now()}`,
            sender: 'bot',
            type: 'watch_created',
            backendWatchId: created.watch_id,
            personalNum,
            protectionWarning: created.protection_warning || null,
            text: `Watch #${personalNum} created for "${pendingIntent}" on ${urlOnlyMatch[1]}. Initial baseline scan queued.`,
            timestamp: nowTime
          }
        ]);
        return;
      }

      const intake = await apiFetch('/chat/intake', {
        method: 'POST',
        body: JSON.stringify({ message: raw })
      });

      if (intake.status === 'rejected') {
        setMessages((prev) => [
          ...prev,
          {
            id: `b-${Date.now()}`,
            sender: 'bot',
            text: `Request rejected: ${intake.reason}`,
            timestamp: nowTime
          }
        ]);
      } else if (intake.status === 'needs_url') {
        setPendingIntent(intake.formatted_intent);
        setMessages((prev) => [
          ...prev,
          {
            id: `b-${Date.now()}`,
            sender: 'bot',
            text: `Intent approved: "${intake.formatted_intent}". Please reply with the exact URL (https://...) to monitor.`,
            timestamp: nowTime
          }
        ]);
      } else if (intake.status === 'created') {
        setPendingIntent(null);
        const refreshed = await fetchWatches();
        const createdIdx = refreshed.findIndex(
          (w) => (w.watch_id ?? w.id) === intake.watch_id
        );
        const personalNum = createdIdx >= 0 ? createdIdx + 1 : refreshed.length;
        setMessages((prev) => [
          ...prev,
          {
            id: `b-${Date.now()}`,
            sender: 'bot',
            type: 'watch_created',
            backendWatchId: intake.watch_id,
            personalNum,
            protectionWarning: intake.protection_warning || null,
            text: `Watch #${personalNum} created for "${intake.formatted_intent}" (${intake.target_url}).`,
            timestamp: nowTime
          }
        ]);
      }
    } catch (err) {
      const isLimit = err.status === 409;
      setMessages((prev) => [
        ...prev,
        {
          id: `b-${Date.now()}`,
          sender: 'bot',
          type: isLimit ? 'limit_reached' : undefined,
          text: err.message,
          timestamp: nowTime
        }
      ]);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleSubmitIssue = async () => {
    const trimmed = issueNote.trim();
    if (!trimmed || submittingIssue) return;

    setSubmittingIssue(true);
    setIssueFeedback(null);
    try {
      const res = await apiFetch('/issues', {
        method: 'POST',
        body: JSON.stringify({
          category: 'user_feedback',
          message: trimmed
        })
      });
      setIssueNote('');
      setIssueFeedback({
        ok: true,
        text: `Submitted (#${res?.issue?.id ?? 'logged'}) — sent to developer.`
      });
      setTimeout(() => {
        setIssueFeedback(null);
        setIssueBoxOpen(false);
      }, 2000);
    } catch (err) {
      setIssueFeedback({
        ok: false,
        text: err.message || 'Could not submit issue.'
      });
    } finally {
      setSubmittingIssue(false);
    }
  };

  const handleToggleWatchStatus = async (watch) => {
    const watchId = watch.watch_id ?? watch.id;
    if (togglingWatchIds[watchId]) return;

    setWatchBannerWarning(null);
    const wasPaused = Boolean(watch.is_paused ?? watch.status !== 'active');
    const nextPaused = !wasPaused;
    const prevSnapshot = {
      status: watch.status,
      is_active: watch.is_active,
      is_paused: watch.is_paused,
      health: watch.health
    };

    pendingActionWatchIdsRef.current[watchId] = 'toggle';
    setTogglingWatchIds((prev) => ({ ...prev, [watchId]: true }));
    setWatches((prev) =>
      prev.map((w) => {
        const id = w.watch_id ?? w.id;
        if (id !== watchId) return w;
        return {
          ...w,
          status: nextPaused ? 'paused' : 'active',
          is_active: nextPaused ? 0 : 1,
          is_paused: nextPaused,
          health: wasPaused
            ? {
                ...(w.health || {}),
                cooldown_12h: false,
                auto_paused_blocked: false,
                auto_paused_stale: false,
                last_status: 'manual_resumed'
              }
            : w.health
        };
      })
    );
    setActiveWatchesCount((prev) => Math.max(0, prev + (nextPaused ? -1 : 1)));

    try {
      await apiFetch(`/watches/${watchId}/${wasPaused ? 'resume' : 'pause'}`, {
        method: 'POST'
      });
      await fetchWatches();
    } catch (err) {
      setWatches((prev) =>
        prev.map((w) => ((w.watch_id ?? w.id) === watchId ? { ...w, ...prevSnapshot } : w))
      );
      setActiveWatchesCount((prev) => Math.max(0, prev + (nextPaused ? 1 : -1)));
      setWatchBannerWarning(err.message);
    } finally {
      delete pendingActionWatchIdsRef.current[watchId];
      setTogglingWatchIds((prev) => {
        const next = { ...prev };
        delete next[watchId];
        return next;
      });
    }
  };

  const handleConfirmWatchActive = async (watch) => {
    const watchId = watch.watch_id ?? watch.id;
    if (checkinActionWatchIds[watchId]) return;

    setWatchBannerWarning(null);
    setCheckinActionWatchIds((prev) => ({ ...prev, [watchId]: true }));
    try {
      await apiFetch(`/watches/${watchId}/confirm-active`, { method: 'POST' });
      await fetchWatches();
    } catch (err) {
      setWatchBannerWarning(err.message);
    } finally {
      setCheckinActionWatchIds((prev) => {
        const next = { ...prev };
        delete next[watchId];
        return next;
      });
    }
  };

  const handleDeleteWatch = async (watch) => {
    setWatchBannerWarning(null);
    const watchId = watch.watch_id ?? watch.id;
    const wasActive = watch.status === 'active' || watch.is_active === 1;
    const removedIndex = watches.findIndex((w) => (w.watch_id ?? w.id) === watchId);

    deletedWatchIdsRef.current.add(watchId);
    pendingActionWatchIdsRef.current[watchId] = 'delete';
    setWatches((prev) => prev.filter((w) => (w.watch_id ?? w.id) !== watchId));
    if (wasActive) {
      setActiveWatchesCount((prev) => Math.max(0, prev - 1));
    }
    if (expandedHistoryId === watchId) {
      setExpandedHistoryId(null);
    }

    try {
      await apiFetch(`/watches/${watchId}`, { method: 'DELETE' });
    } catch (err) {
      deletedWatchIdsRef.current.delete(watchId);
      setWatches((prev) => {
        const copy = [...prev];
        const insertAt = removedIndex >= 0 && removedIndex <= copy.length ? removedIndex : copy.length;
        copy.splice(insertAt, 0, watch);
        return copy;
      });
      if (wasActive) {
        setActiveWatchesCount((prev) => prev + 1);
      }
      setWatchBannerWarning(err.message);
    } finally {
      delete pendingActionWatchIdsRef.current[watchId];
    }
  };

  const handleManualScan = async (watch) => {
    const watchId = watch.watch_id ?? watch.id;
    if (scanningWatchIds[watchId]) return;

    setWatchBannerWarning(null);
    const prevLastStatus = watch.health?.last_status;

    setScanningWatchIds((prev) => ({ ...prev, [watchId]: true }));
    setWatches((prev) =>
      prev.map((w) => {
        if ((w.watch_id ?? w.id) !== watchId) return w;
        return {
          ...w,
          health: {
            ...(w.health || {}),
            last_status: 'queued'
          }
        };
      })
    );

    try {
      await apiFetch(`/watches/${watchId}/scan`, { method: 'POST' });
      setQueuedScanNoticeIds((prev) => ({ ...prev, [watchId]: true }));
      setTimeout(() => {
        setQueuedScanNoticeIds((prev) => {
          const next = { ...prev };
          delete next[watchId];
          return next;
        });
      }, 2400);
    } catch (err) {
      setWatches((prev) =>
        prev.map((w) => {
          if ((w.watch_id ?? w.id) !== watchId) return w;
          return {
            ...w,
            health: {
              ...(w.health || {}),
              last_status: prevLastStatus
            }
          };
        })
      );
      setWatchBannerWarning(err.message);
    } finally {
      setScanningWatchIds((prev) => {
        const next = { ...prev };
        delete next[watchId];
        return next;
      });
    }
  };

  const handleCopyWatchUrl = async (watchId, url) => {
    if (!url) return;
    try {
      await navigator.clipboard.writeText(url);
      setCopiedWatchId(watchId);
      setTimeout(() => {
        setCopiedWatchId((prev) => (prev === watchId ? null : prev));
      }, 1800);
    } catch {
      // ignore clipboard errors in restricted contexts
    }
  };

  const handleCopyRecipe = async (idx, promptText) => {
    try {
      await navigator.clipboard.writeText(promptText);
      setCopiedRecipeIdx(idx);
      setTimeout(() => {
        setCopiedRecipeIdx((prev) => (prev === idx ? null : prev));
      }, 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  const handleCopyIssueSummary = async () => {
    const summary = [
      `Env: ${issueEnv.toUpperCase()}`,
      `Tab: ${activeTab}`,
      `Active Watches: ${activeWatchesCount}/${maxActiveWatches}`,
      `Issue: ${issueNote.trim() || '(no details entered)'}`
    ].join(' | ');
    try {
      await navigator.clipboard.writeText(summary);
      setIssueCopied(true);
      setTimeout(() => setIssueCopied(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };

  const handleToggleHistory = async (watch) => {
    const watchId = watch.watch_id ?? watch.id;
    if (expandedHistoryId === watchId) {
      setExpandedHistoryId(null);
      return;
    }
    setExpandedHistoryId(watchId);
    setLoadingHistoryId(watchId);
    try {
      const data = await apiFetch(`/watches/${watchId}/history?limit=10`);
      setHistoryByWatch((prev) => ({ ...prev, [watchId]: data }));
    } catch (err) {
      setWatchBannerWarning(err.message);
    } finally {
      setLoadingHistoryId(null);
    }
  };

  const handleGenerateTelegramLink = async () => {
    setSettingsError('');
    setSettingsStatus('');
    setCopiedTelegramCmd(false);
    try {
      const info = await apiFetch('/auth/telegram/link', { method: 'POST' });
      setTelegramLinkInfo(info);
    } catch (err) {
      setSettingsError(err.message);
    }
  };

  const handleCopyTelegramCommand = async (cmdText) => {
    try {
      await navigator.clipboard.writeText(cmdText);
      setCopiedTelegramCmd(true);
      setTimeout(() => setCopiedTelegramCmd(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };

  const handleRefreshTelegramStatus = async () => {
    setCheckingTelegramLink(true);
    setSettingsError('');
    try {
      const data = await apiFetch('/settings/notifications');
      setSettings(data);
      if (data?.channels?.telegram?.linked) {
        setTelegramLinkInfo(null);
        setSettingsStatus('Telegram account linked and active.');
        setTimeout(() => setSettingsStatus(''), 3000);
      } else {
        setSettingsStatus('Not linked yet — send the /start command to your bot in Telegram first.');
        setTimeout(() => setSettingsStatus(''), 3500);
      }
    } catch (err) {
      setSettingsError(err.message);
    } finally {
      setCheckingTelegramLink(false);
    }
  };

  const handleToggleChannel = async (fieldName, nextChecked) => {
    if (!settings) return;
    if (fieldName === 'telegram_enabled' && nextChecked && !settings.channels?.telegram?.linked) {
      setSettingsError('');
      setSettingsStatus('Connect your Telegram account first — use "Connect Telegram" below to pair.');
      return;
    }

    const previousSettings = { ...settings };
    const optimisticSettings = { ...settings, [fieldName]: nextChecked };

    setSettings(optimisticSettings);
    setSettingsError('');
    setSettingsStatus('');

    try {
      const updated = await apiFetch('/settings/notifications', {
        method: 'PATCH',
        body: JSON.stringify({
          telegram_enabled: Boolean(optimisticSettings.telegram_enabled),
          email: optimisticSettings.email || null,
          email_enabled: Boolean(optimisticSettings.email_enabled)
        })
      });
      setSettings(updated);
      setSettingsStatus('Preference updated.');
      setTimeout(() => setSettingsStatus(''), 1800);
    } catch (err) {
      setSettings(previousSettings);
      setSettingsError(err.message);
    }
  };

  const handleSaveSettings = async (e) => {
    e.preventDefault();
    if (!settings) return;
    setSavingSettings(true);
    setSettingsError('');
    setSettingsStatus('');
    try {
      const updated = await apiFetch('/settings/notifications', {
        method: 'PATCH',
        body: JSON.stringify({
          telegram_enabled: Boolean(settings.telegram_enabled),
          email: settings.email || null,
          email_enabled: Boolean(settings.email_enabled)
        })
      });
      setSettings(updated);
      setSettingsStatus('Notification settings saved.');
      setTimeout(() => setSettingsStatus(''), 2500);
    } catch (err) {
      setSettingsError(err.message);
    } finally {
      setSavingSettings(false);
    }
  };

  const capacityPercent =
    maxActiveWatches > 0 ? Math.min(100, (activeWatchesCount / maxActiveWatches) * 100) : 0;

  const staleAttentionCount = watches.filter(
    (w) =>
      w.checkin_pending ||
      w.health?.auto_paused_stale ||
      w.health?.cooldown_12h ||
      w.health?.auto_paused_blocked ||
      w.blocked ||
      w.cooldown_12h ||
      w.status === 'stale_paused'
  ).length;

  if (authLoading) {
    return (
      <div className="min-h-screen bg-[#111113] text-[#F3F4F6] flex items-center justify-center px-4 relative overflow-hidden">
        <BackgroundWatermarks />
        <div className="relative z-10 bg-[#161619] border border-white/[0.08] rounded-xl px-6 py-5 flex items-center gap-3 text-sm text-[#D1D5DB]">
          <RefreshCw className="w-4 h-4 text-[#F48225] animate-spin shrink-0" />
          <span>Connecting to Look Out API...</span>
        </div>
      </div>
    );
  }

  if (!currentUser) {
    return (
      <div className="min-h-screen bg-[#111113] text-[#F3F4F6] flex items-center justify-center px-4 relative overflow-hidden">
        <BackgroundWatermarks />
        <div className="relative z-10 w-full max-w-md bg-[#161619] border border-white/[0.08] rounded-xl p-7">
          <div className="flex flex-col items-center text-center mb-6">
            <BinocularsIcon className="w-11 h-11 text-[#F48225] mb-2.5" />
            <h1 className="text-2xl font-bold tracking-wider">
              LOOK <span className="text-[#F48225]">OUT</span>
            </h1>
            <p className="text-xs text-[#9CA3AF] mt-1">
              Sign in with email OTP to manage watches, baselines, and alerts
            </p>
          </div>

          {authError && (
            <div className="mb-4 p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-xs text-red-300">
              {authError}
            </div>
          )}
          {authMessage && (
            <div className="mb-4 p-3 rounded-lg bg-[#F48225]/10 border border-[#F48225]/30 text-xs text-[#FDBA74]">
              {authMessage}
            </div>
          )}

          {otpStep === 'email' ? (
            <form onSubmit={handleRequestOtp} className="space-y-4">
              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#9CA3AF] mb-1.5">
                  Email Address
                </label>
                <input
                  type="email"
                  required
                  value={authEmail}
                  onChange={(e) => setAuthEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full bg-[#111113] border border-white/[0.09] focus:border-[#F48225] rounded-lg px-3.5 py-2.5 text-sm text-white focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={authSubmitting}
                className="w-full py-2.5 rounded-lg bg-[#F48225] hover:bg-[#FB923C] disabled:opacity-50 text-[#111113] text-sm font-semibold transition-colors"
              >
                {authSubmitting ? 'Sending Code...' : 'Send Login Code'}
              </button>
            </form>
          ) : (
            <form onSubmit={handleVerifyOtp} className="space-y-4">
              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#9CA3AF] mb-1.5">
                  One-Time Code ({authEmail})
                </label>
                <input
                  type="text"
                  required
                  value={authOtp}
                  onChange={(e) => setAuthOtp(e.target.value)}
                  placeholder="6-digit code"
                  className="w-full bg-[#111113] border border-white/[0.09] focus:border-[#F48225] rounded-lg px-3.5 py-2.5 text-sm text-white tabular-nums focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={authSubmitting}
                className="w-full py-2.5 rounded-lg bg-[#F48225] hover:bg-[#FB923C] disabled:opacity-50 text-[#111113] text-sm font-semibold transition-colors"
              >
                {authSubmitting ? 'Verifying...' : 'Verify & Sign In'}
              </button>
              <button
                type="button"
                onClick={() => {
                  setOtpStep('email');
                  setAuthOtp('');
                  setAuthError('');
                }}
                className="w-full text-xs text-[#9CA3AF] hover:text-white py-1"
              >
                Use a different email
              </button>
            </form>
          )}
        </div>
      </div>
    );
  }

  const navItems = [
    { id: 'chat', label: 'Chat', icon: MessageSquare },
    {
      id: 'watches',
      label: 'My Watches',
      icon: Layers,
      badge: staleAttentionCount > 0 ? staleAttentionCount : activeWatchesCount
    },
    {
      id: 'alerts',
      label: 'Alerts',
      icon: Bell,
      badge: alerts.length > 0 ? alerts.length : null
    },
    { id: 'how-to-use', label: 'How to Use', icon: BookOpen },
    { id: 'settings', label: 'Settings', icon: Settings },
    { id: 'about', label: 'About', icon: Info }
  ];

  return (
    <div className="min-h-screen bg-[#111113] text-[#F3F4F6] font-sans flex overflow-hidden selection:bg-[#F48225]/25 selection:text-[#FDBA74]">
      <BackgroundWatermarks />

      {/* Mobile Header */}
      <div className="lg:hidden fixed top-0 left-0 right-0 h-14 bg-[#151518] border-b border-white/[0.07] z-40 px-4 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <BinocularsIcon className="w-6 h-6 text-[#F48225]" />
          <span className="font-bold tracking-wider text-sm">
            LOOK <span className="text-[#F48225]">OUT</span>
          </span>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs font-medium tabular-nums px-2.5 py-1 rounded-md bg-[#F48225]/10 text-[#F48225] border border-[#F48225]/25">
            {activeWatchesCount} / {maxActiveWatches} Active
          </span>
          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="p-2 rounded-lg text-gray-300 hover:bg-white/5"
            aria-label="Toggle Menu"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {mobileMenuOpen && (
        <div
          className="lg:hidden fixed inset-0 bg-black/60 z-40"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      {/* Left Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-50 w-[256px] shrink-0 bg-[#151518] border-r border-white/[0.07] flex flex-col justify-between transition-transform duration-150 ease-out ${
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div>
          <div className="pt-7 pb-6 px-6 flex flex-col items-center text-center border-b border-white/[0.05]">
            <div className="mb-2.5 text-[#F48225]">
              <BinocularsIcon className="w-10 h-10" />
            </div>
            <h1 className="text-lg font-bold tracking-[0.08em] leading-none">
              <span className="text-white">LOOK </span>
              <span className="text-[#F48225]">OUT</span>
            </h1>
            <span className="text-xs text-[#7E828C] mt-1.5 font-normal truncate max-w-full">
              {currentUser.email || `User #${currentUser.id}`}
            </span>
          </div>

          <nav className="px-3 space-y-1 mt-3">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    setActiveTab(item.id);
                    setMobileMenuOpen(false);
                    if (item.id === 'watches') fetchWatches();
                    if (item.id === 'alerts') fetchAlerts();
                    if (item.id === 'settings') fetchSettings();
                  }}
                  className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? 'text-white bg-[#1F1F24] border border-[#F48225]/40'
                      : 'text-[#B5B9C3] hover:text-white hover:bg-white/[0.03] border border-transparent'
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <Icon className={`w-4 h-4 ${isActive ? 'text-[#F48225]' : 'text-[#8E929B]'}`} />
                    <span>{item.label}</span>
                  </div>
                  {typeof item.badge === 'number' && (
                    <span className="min-w-[20px] h-[20px] px-1.5 rounded-md bg-[#F48225] text-[#111113] text-xs font-semibold tabular-nums flex items-center justify-center">
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Bottom Capacity, Issue Box Trigger & Sign Out */}
        <div className="p-4 space-y-2.5 border-t border-white/[0.06]">
          <div className="bg-[#19191D] border border-white/[0.07] rounded-lg p-3.5">
            <div className="flex items-center justify-between text-xs text-[#9CA3AF] mb-1.5">
              <span className="flex items-center gap-1.5 font-medium text-[#D1D5DB]">
                <Layers className="w-3.5 h-3.5 text-[#F48225]" />
                Active Watches
              </span>
              <span className="tabular-nums font-semibold text-[#F48225]">
                {activeWatchesCount} / {maxActiveWatches}
              </span>
            </div>
            <div className="w-full h-1.5 bg-[#25252B] rounded-full overflow-hidden">
              <div
                className="h-full bg-[#F48225] rounded-full transition-all duration-200"
                style={{ width: `${capacityPercent}%` }}
              />
            </div>
          </div>

          <button
            type="button"
            onClick={() => setIssueBoxOpen((prev) => !prev)}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-medium text-[#D1D5DB] hover:text-white bg-[#19191D] hover:bg-[#202026] border border-white/[0.07] transition-colors"
          >
            <Bug className="w-3.5 h-3.5 text-[#F48225]" />
            <span>{issueBoxOpen ? 'Hide Issue Box' : 'Log an Issue/Feedback'}</span>
          </button>

          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-medium text-[#9CA3AF] hover:text-white hover:bg-white/[0.04] transition-colors"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      {/* Main Stage */}
      <main className="flex-1 min-w-0 relative z-10 flex flex-col h-screen pt-14 lg:pt-0 overflow-hidden">
        {issueBoxOpen && (
          <div className="mx-4 sm:mx-8 lg:mx-12 mt-4 bg-[#161619] border border-[#F48225]/35 rounded-xl p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-white">
                <Bug className="w-4 h-4 text-[#F48225]" />
                <span>Report an Issue or Feedback</span>
              </div>
              <button
                type="button"
                onClick={() => {
                  setIssueFeedback(null);
                  setIssueBoxOpen(false);
                }}
                className="p-1 text-[#8E929B] hover:text-white"
                aria-label="Close Issue Box"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <textarea
              rows={2}
              value={issueNote}
              onChange={(e) => setIssueNote(e.target.value)}
              placeholder="Describe a bug, broken watch, or feedback..."
              className="w-full bg-[#111113] border border-white/[0.08] focus:border-[#F48225] rounded-lg px-3 py-2 text-xs text-white placeholder-[#6E727D] focus:outline-none"
            />

            <div className="flex flex-wrap items-center justify-between gap-2">
              <span
                className={`text-[11px] ${
                  issueFeedback
                    ? issueFeedback.ok
                      ? 'text-emerald-400'
                      : 'text-red-400'
                    : 'text-[#8E929B]'
                }`}
              >
                {issueFeedback ? issueFeedback.text : 'Saved to Look Out and forwarded to the developer.'}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleCopyIssueSummary}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#222228] hover:bg-[#2C2C34] text-xs font-medium text-white border border-white/[0.08]"
                >
                  {issueCopied ? (
                    <>
                      <Check className="w-3.5 h-3.5 text-emerald-400" />
                      <span className="text-emerald-400">Copied</span>
                    </>
                  ) : (
                    <>
                      <Copy className="w-3.5 h-3.5 text-[#F48225]" />
                      <span>Copy</span>
                    </>
                  )}
                </button>
                <button
                  type="button"
                  disabled={!issueNote.trim() || submittingIssue}
                  onClick={handleSubmitIssue}
                  className="px-3 py-1.5 rounded-lg bg-[#F48225] hover:bg-[#FB923C] disabled:opacity-40 text-[#111113] text-xs font-semibold transition-colors"
                >
                  {submittingIssue ? 'Submitting...' : 'Submit Feedback'}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* ================= TAB 1: CHAT ================= */}
        {activeTab === 'chat' && (
          <div className="flex-1 flex flex-col h-full min-w-0 overflow-hidden">
            <div className="flex-1 min-w-0 overflow-y-auto overflow-x-hidden px-4 sm:px-8 lg:px-12 pt-8 pb-6 flex flex-col">
              <div
                className={`flex flex-col items-center text-center transition-all duration-200 ${
                  messages.length > 1 ? 'mt-0 mb-5' : 'mt-2 sm:mt-6 mb-7'
                }`}
              >
                <div className="text-[#F48225] mb-2.5">
                  <BinocularsIcon className="w-14 h-14 sm:w-16 sm:h-16" />
                </div>
                <h2 className="text-3xl sm:text-4xl font-bold tracking-[0.05em] mb-2">
                  <span className="text-white">LOOK </span>
                  <span className="text-[#F48225]">OUT</span>
                </h2>
                <p className="text-sm text-[#A1A5B0] max-w-xl mb-5">
                  Intent-aware background web monitoring with locked baselines and targeted alerts.
                </p>
                <div className="flex flex-wrap items-center justify-center gap-2">
                  {[
                    { icon: Zap, label: 'Proactive Monitoring' },
                    { icon: Brain, label: 'Intent-Aware' },
                    { icon: Bell, label: 'No Noise' },
                    { icon: Send, label: 'Telegram & Email Alerts' }
                  ].map((pill, idx) => {
                    const PillIcon = pill.icon;
                    return (
                      <div
                        key={idx}
                        className="flex items-center gap-1.5 px-3 py-1 rounded-md bg-[#161619] border border-white/[0.07] text-xs text-[#C4C7D0]"
                      >
                        <PillIcon className="w-3.5 h-3.5 text-[#F48225]" />
                        <span>{pill.label}</span>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="w-full max-w-4xl mx-auto min-w-0 flex-1 space-y-4 pb-4">
                {messages.map((msg) => {
                  const isBot = msg.sender === 'bot';
                  const livePersonalNum = msg.backendWatchId
                    ? getUserWatchNumber(msg.backendWatchId) ?? msg.personalNum
                    : null;
                  return (
                    <div
                      key={msg.id}
                      className={`flex items-start gap-3 min-w-0 ${isBot ? 'justify-start' : 'justify-end'}`}
                    >
                      {isBot && (
                        <div className="w-8 h-8 rounded-lg bg-[#161619] border border-white/[0.08] flex items-center justify-center text-[#F48225] shrink-0 mt-0.5">
                          <BinocularsIcon className="w-4 h-4" />
                        </div>
                      )}

                      <div
                        className={`min-w-0 max-w-2xl rounded-xl px-4 py-3 text-sm leading-relaxed break-words [overflow-wrap:anywhere] ${
                          isBot
                            ? 'bg-[#161619] border border-white/[0.08] text-[#F3F4F6]'
                            : 'bg-[#1F1F24] border border-white/[0.09] text-white'
                        }`}
                      >
                        <p className="break-words [overflow-wrap:anywhere]">{msg.text}</p>

                        {msg.type === 'watch_created' && (
                          <div className="mt-3 space-y-2.5">
                            <ProtectionWarningBanner warning={msg.protectionWarning} compact />
                            <div className="pt-2.5 border-t border-white/[0.07] flex flex-wrap items-center justify-between gap-3">
                              <span className="text-xs text-[#F48225] font-medium flex items-center gap-1.5 tabular-nums">
                                <CheckCircle2 className="w-3.5 h-3.5" />
                                <span>
                                  {livePersonalNum ? `Watch #${livePersonalNum} active` : 'Watch active'}
                                </span>
                              </span>
                              <button
                                onClick={() => {
                                  fetchWatches();
                                  setActiveTab('watches');
                                }}
                                className="px-3 py-1.5 rounded-lg bg-[#1E1E23] hover:bg-[#26262D] text-[#F48225] border border-[#F48225]/35 text-xs font-medium transition-colors"
                              >
                                View in My Watches →
                              </button>
                            </div>
                          </div>
                        )}

                        {msg.type === 'limit_reached' && (
                          <div className="mt-3 pt-2.5 border-t border-white/[0.07] flex flex-wrap items-center justify-between gap-3">
                            <span className="text-xs text-[#FDBA74] flex items-center gap-1.5 tabular-nums">
                              <AlertCircle className="w-3.5 h-3.5 text-[#F48225]" />
                              <span>
                                Slot limit: {activeWatchesCount} / {maxActiveWatches} active
                              </span>
                            </span>
                            <button
                              onClick={() => setActiveTab('watches')}
                              className="px-3 py-1.5 rounded-lg bg-[#F48225] hover:bg-[#FB923C] text-[#111113] text-xs font-semibold transition-colors"
                            >
                              Manage My Watches
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}

                {isProcessing && (
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-8 h-8 rounded-lg bg-[#161619] border border-white/[0.08] flex items-center justify-center text-[#F48225] shrink-0">
                      <BinocularsIcon className="w-4 h-4" />
                    </div>
                    <div className="min-w-0 px-3.5 py-2 rounded-xl bg-[#161619] border border-white/[0.08] text-xs text-[#9CA3AF] flex items-center gap-2">
                      <RefreshCw className="w-3.5 h-3.5 text-[#F48225] animate-spin shrink-0" />
                      <span>Validating intent & checking URL...</span>
                    </div>
                  </div>
                )}

                <div ref={chatEndRef} />
              </div>
            </div>

            <div className="min-w-0 px-4 sm:px-8 lg:px-10 pb-5 pt-2 bg-[#111113] border-t border-white/[0.06]">
              <div className="max-w-4xl mx-auto">
                <div className="flex items-center gap-2 overflow-x-auto pb-2.5">
                  <span className="text-[11px] uppercase tracking-wider text-[#6E727D] font-semibold shrink-0 flex items-center gap-1">
                    <Sparkles className="w-3 h-3 text-[#F48225]" /> Try:
                  </span>
                  {SAMPLE_PROMPTS.map((sample, i) => (
                    <button
                      key={i}
                      onClick={() => handleSendMessage(sample.text)}
                      className="text-xs px-3 py-1 rounded-md bg-[#161619] hover:bg-[#1E1E23] text-[#B5B9C3] hover:text-white border border-white/[0.07] transition-colors shrink-0"
                    >
                      {sample.label}
                    </button>
                  ))}
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleSendMessage();
                  }}
                  className="w-full min-w-0 bg-[#161619] border border-white/[0.09] focus-within:border-[#F48225] rounded-xl p-1.5 pl-3.5 flex items-center gap-2.5"
                >
                  <input
                    type="text"
                    value={inputText}
                    onChange={(e) => setInputText(e.target.value)}
                    placeholder={
                      pendingIntent
                        ? `Paste URL for "${pendingIntent}"...`
                        : 'Watch https://example.com for openings or price drops...'
                    }
                    className="flex-1 min-w-0 bg-transparent text-sm text-white placeholder-[#767A85] focus:outline-none py-1.5"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      setInputText((prev) =>
                        prev ? prev : 'Watch https://example.com for updates'
                      )
                    }
                    title="Insert URL starter"
                    className="p-2 text-[#8E929B] hover:text-[#F48225] transition-colors rounded-lg hover:bg-white/[0.04] shrink-0"
                  >
                    <Paperclip className="w-4 h-4" />
                  </button>
                  <button
                    type="submit"
                    disabled={!inputText.trim() || isProcessing}
                    aria-label="Send Watch Request"
                    className="w-10 h-9 rounded-lg bg-[#F48225] hover:bg-[#FB923C] disabled:opacity-40 text-[#111113] flex items-center justify-center transition-colors cursor-pointer shrink-0"
                  >
                    <Send className="w-4 h-4 stroke-[2.2]" />
                  </button>
                </form>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#7E828C]">
                  <span>
                    Tip: Be specific about what to watch (e.g., &ldquo;price drop under ₹4,000&rdquo; or &ldquo;PDF link&rdquo;) + a{' '}
                    <code className="text-[#D1D5DB]">https://</code> URL. Bot-protected sites may still block probes.
                  </span>
                  <button
                    type="button"
                    onClick={() => setActiveTab('how-to-use')}
                    className="text-[#F48225] hover:underline font-medium"
                  >
                    Prompt recipes & walkthrough →
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ================= TAB 2: MY WATCHES ================= */}
        {activeTab === 'watches' && (
          <div className="flex-1 min-w-0 overflow-y-auto overflow-x-hidden px-4 sm:px-8 lg:px-12 py-8">
            <div className="max-w-5xl mx-auto">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
                <div>
                  <h2 className="text-xl font-bold text-white flex items-center gap-2.5">
                    <Layers className="w-5 h-5 text-[#F48225]" />
                    <span>My Watches</span>
                  </h2>
                  <p className="text-xs sm:text-sm text-[#8E929B] mt-1 tabular-nums">
                    {activeWatchesCount} of {maxActiveWatches} active slots used • Locked Day Zero baseline vs. latest snapshot.
                  </p>
                </div>

                <div className="flex items-center gap-2.5">
                  <button
                    onClick={fetchWatches}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-[#161619] hover:bg-[#1F1F24] text-xs font-medium text-white border border-white/[0.08]"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 text-[#F48225] ${loadingWatches ? 'animate-spin' : ''}`} />
                    <span>Refresh</span>
                  </button>
                  <button
                    onClick={() => setActiveTab('chat')}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#F48225] hover:bg-[#FB923C] text-[#111113] text-xs sm:text-sm font-semibold"
                  >
                    <Plus className="w-4 h-4 stroke-[2.2]" />
                    <span>Create New Watch</span>
                  </button>
                </div>
              </div>

              {watchBannerWarning && (
                <div className="mb-5 p-3.5 rounded-lg bg-[#F48225]/10 border border-[#F48225]/35 text-xs sm:text-sm text-[#FDBA74] flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <AlertCircle className="w-4 h-4 text-[#F48225] shrink-0" />
                    <span>{watchBannerWarning}</span>
                  </div>
                  <button
                    onClick={() => setWatchBannerWarning(null)}
                    className="text-xs underline hover:text-white shrink-0"
                  >
                    Dismiss
                  </button>
                </div>
              )}

              {watches.length === 0 ? (
                <div className="bg-[#161619] border border-white/[0.08] rounded-xl p-12 text-center">
                  <BinocularsIcon className="w-11 h-11 text-[#F48225]/70 mx-auto mb-3" />
                  <h3 className="text-base font-semibold text-white mb-1">No watches configured</h3>
                  <p className="text-sm text-[#8E929B] mb-5">
                    Start a conversation in Chat to create your first watch and lock its baseline.
                  </p>
                  <button
                    onClick={() => setActiveTab('chat')}
                    className="px-4 py-2 rounded-lg bg-[#F48225] text-[#111113] text-sm font-semibold"
                  >
                    Go to Chat
                  </button>
                </div>
              ) : (
                <div className="space-y-3.5">
                  {watches.map((watch, index) => {
                    const watchId = watch.watch_id ?? watch.id;
                    const personalWatchNumber = index + 1;
                    const isActive = watch.status === 'active' || watch.is_active === 1;
                    const healthInfo = watch.health || {};
                    const isCooldown12h = Boolean(watch.cooldown_12h ?? healthInfo.cooldown_12h);
                    const isBlocked = Boolean(watch.blocked ?? healthInfo.auto_paused_blocked);
                    const isStalePaused =
                      Boolean(watch.stale_paused ?? healthInfo.auto_paused_stale) ||
                      watch.status === 'stale_paused';
                    const isCheckinPending = Boolean(watch.checkin_pending);
                    const isCheckinBusy = Boolean(checkinActionWatchIds[watchId]);
                    const isHistoryOpen = expandedHistoryId === watchId;
                    const isScanning = Boolean(scanningWatchIds[watchId]);
                    const isScanQueued = Boolean(queuedScanNoticeIds[watchId]);
                    const isToggling = Boolean(togglingWatchIds[watchId]);
                    const baselineInfo = watch.baseline || {};
                    const timingInfo = watch.timing || {};
                    const scheduleInfo = watch.schedule || {};
                    const historyPayload = historyByWatch[watchId];
                    const cleanUrl = formatDisplayUrl(watch.target_url);

                    const statusBadgeLabel = isActive
                      ? 'Active'
                      : isCooldown12h
                      ? '12h Cooldown'
                      : isBlocked
                      ? 'Blocked (Auto-Paused)'
                      : isStalePaused
                      ? 'Paused (Stale)'
                      : 'Paused';

                    const hasProtectionBadge = Boolean(
                      watch.protection_warning?.protected ||
                        healthInfo.protection_provider ||
                        (healthInfo.consecutive_failures ?? 0) > 0
                    );
                    const protectionLabel =
                      watch.protection_warning?.provider ||
                      healthInfo.protection_provider ||
                      'Bot / WAF';
                    const protectionCode =
                      watch.protection_warning?.status_code ?? healthInfo.protection_status_code;

                    return (
                      <div
                        key={watchId}
                        className={`bg-[#161619] border rounded-xl p-5 ${
                          isBlocked
                            ? 'border-red-500/40'
                            : isCooldown12h || isCheckinPending || isStalePaused
                            ? 'border-[#F48225]/45'
                            : isActive
                            ? 'border-white/[0.09]'
                            : 'border-white/[0.06] opacity-85'
                        }`}
                      >
                        <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
                          <div className="space-y-2.5 flex-1 min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-xs font-medium ${
                                  isActive
                                    ? 'bg-[#F48225]/10 text-[#F48225] border border-[#F48225]/30'
                                    : isBlocked
                                    ? 'bg-red-500/10 text-red-300 border border-red-500/35'
                                    : isCooldown12h || isStalePaused
                                    ? 'bg-amber-500/10 text-amber-300 border border-amber-500/35'
                                    : 'bg-white/[0.04] text-[#9CA3AF] border border-white/[0.08]'
                                }`}
                              >
                                <span
                                  className={`w-1.5 h-1.5 rounded-full ${
                                    isActive
                                      ? 'bg-[#F48225]'
                                      : isBlocked
                                      ? 'bg-red-400'
                                      : isCooldown12h || isStalePaused
                                      ? 'bg-amber-400'
                                      : 'bg-[#6B7280]'
                                  }`}
                                />
                                {statusBadgeLabel}
                              </span>

                              {hasProtectionBadge && (
                                <span className="px-2 py-0.5 rounded-md text-[11px] font-medium bg-[#F48225]/10 text-[#FDBA74] border border-[#F48225]/30">
                                  {protectionLabel}
                                  {protectionCode ? ` · ${protectionCode}` : ''}
                                  {(healthInfo.consecutive_failures ?? 0) > 0 && !isBlocked
                                    ? ` · ${healthInfo.consecutive_failures}/3`
                                    : ''}
                                </span>
                              )}

                              {isCheckinPending && (
                                <span className="px-2 py-0.5 rounded-md text-[11px] font-medium bg-[#F48225]/15 text-[#FDBA74] border border-[#F48225]/40">
                                  Check-In Due
                                </span>
                              )}

                              {healthInfo.circuit_breaker_tripped && !isCooldown12h && !isBlocked && (
                                <span className="px-2 py-0.5 rounded-md text-[11px] font-medium bg-red-500/10 text-red-300 border border-red-500/30">
                                  Circuit Breaker Tripped
                                </span>
                              )}

                              <h3 className="text-base font-semibold text-white tabular-nums">
                                #{personalWatchNumber} · {watch.intent}
                              </h3>
                            </div>

                            {isCooldown12h && (
                              <div className="rounded-lg bg-amber-500/10 border border-amber-500/35 px-3.5 py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                                <div className="text-xs text-amber-200">
                                  <span className="font-semibold text-amber-300">12-hour cooldown active.</span>{' '}
                                  Hit bot/fetch blocks 3 times; we&apos;ll run one probe around{' '}
                                  <span className="tabular-nums font-medium">
                                    {formatTimestamp(timingInfo.next_scrape_at)}
                                  </span>
                                  . You can also resume manually now.
                                </div>
                                <button
                                  type="button"
                                  disabled={isToggling}
                                  onClick={() => handleToggleWatchStatus(watch)}
                                  className="px-3 py-1.5 rounded-lg bg-[#F48225] hover:bg-[#FB923C] disabled:opacity-50 text-[#111113] text-xs font-semibold shrink-0 transition-colors"
                                >
                                  Resume Now
                                </button>
                              </div>
                            )}

                            {isBlocked && (
                              <div className="rounded-lg bg-red-500/10 border border-red-500/35 px-3.5 py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                                <div className="text-xs text-red-200">
                                  <span className="font-semibold text-red-300">Auto-paused after 12h probe.</span>{' '}
                                  The target is still blocking automated checks. Try a different URL or click Resume to re-test manually.
                                </div>
                                <button
                                  type="button"
                                  disabled={isToggling}
                                  onClick={() => handleToggleWatchStatus(watch)}
                                  className="px-3 py-1.5 rounded-lg bg-red-500/20 hover:bg-red-500/30 disabled:opacity-50 text-red-100 border border-red-400/40 text-xs font-semibold shrink-0 transition-colors"
                                >
                                  Resume Manually
                                </button>
                              </div>
                            )}

                            {(isCheckinPending || isStalePaused) && !isCooldown12h && !isBlocked && (
                              <div className="rounded-lg bg-[#F48225]/10 border border-[#F48225]/35 px-3.5 py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                                <div className="text-xs text-[#FDBA74]">
                                  {isCheckinPending ? (
                                    <>
                                      <span className="font-semibold text-[#F48225]">Still watching?</span>{' '}
                                      25-day check-in pending
                                      {watch.checkin_expires_at
                                        ? ` · auto-pauses ${formatTimestamp(watch.checkin_expires_at)}`
                                        : ''}.
                                    </>
                                  ) : (
                                    <>
                                      <span className="font-semibold text-[#F48225]">Auto-paused after 25-day check-in.</span>{' '}
                                      Confirm to keep watching and reset your 25-day window.
                                    </>
                                  )}
                                </div>
                                <div className="flex items-center gap-2 shrink-0">
                                  <button
                                    type="button"
                                    disabled={isCheckinBusy}
                                    onClick={() => handleConfirmWatchActive(watch)}
                                    className="px-3 py-1.5 rounded-lg bg-[#F48225] hover:bg-[#FB923C] disabled:opacity-50 text-[#111113] text-xs font-semibold transition-colors"
                                  >
                                    {isCheckinBusy ? 'Updating...' : 'Keep Watching'}
                                  </button>
                                  {isActive && (
                                    <button
                                      type="button"
                                      disabled={isToggling}
                                      onClick={() => handleToggleWatchStatus(watch)}
                                      className="px-3 py-1.5 rounded-lg bg-[#1C1C21] hover:bg-[#25252C] text-[#E5E7EB] border border-white/[0.1] text-xs font-medium transition-colors"
                                    >
                                      Pause
                                    </button>
                                  )}
                                </div>
                              </div>
                            )}

                            <div className="flex flex-wrap items-center gap-2 min-w-0">
                              <a
                                href={watch.target_url}
                                target="_blank"
                                rel="noreferrer"
                                title={watch.target_url}
                                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-[#111113] border border-white/[0.07] hover:border-[#F48225]/40 text-xs text-[#9CA3AF] hover:text-[#F48225] transition-colors max-w-full min-w-0"
                              >
                                <Globe className="w-3.5 h-3.5 text-[#F48225] shrink-0" />
                                <span className="font-medium text-[#E5E7EB] shrink-0">
                                  {cleanUrl.domain}
                                </span>
                                {cleanUrl.pathLabel && (
                                  <span className="text-[#8E929B] truncate">
                                    · {cleanUrl.pathLabel}
                                  </span>
                                )}
                                <ExternalLink className="w-3 h-3 shrink-0 opacity-75" />
                              </a>

                              <button
                                type="button"
                                onClick={() => handleCopyWatchUrl(watchId, watch.target_url)}
                                title="Copy full target URL"
                                className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-[#111113] hover:bg-[#1B1B20] border border-white/[0.07] text-[11px] text-[#8E929B] hover:text-white transition-colors shrink-0"
                              >
                                {copiedWatchId === watchId ? (
                                  <>
                                    <Check className="w-3 h-3 text-emerald-400" />
                                    <span className="text-emerald-400">Copied</span>
                                  </>
                                ) : (
                                  <>
                                    <Copy className="w-3 h-3" />
                                    <span>Copy URL</span>
                                  </>
                                )}
                              </button>
                            </div>

                            {watch.protection_warning?.protected && (
                              <ProtectionWarningBanner warning={watch.protection_warning} compact />
                            )}

                            <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5 pt-1">
                              <div className="bg-[#111113] border border-white/[0.06] rounded-lg px-3 py-2.5">
                                <div className="text-[11px] text-[#7E828C] flex items-center gap-1">
                                  <Lock className="w-3 h-3 text-[#F48225]" />
                                  <span>
                                    Locked Baseline ({baselineInfo.has_locked_baseline ? 'Locked' : 'Pending'})
                                  </span>
                                </div>
                                <div className="text-xs text-[#E5E7EB] mt-1 line-clamp-2">
                                  {baselineInfo.locked_baseline_text || 'Awaiting initial scrape'}
                                </div>
                              </div>

                              <div className="bg-[#111113] border border-white/[0.06] rounded-lg px-3 py-2.5">
                                <div className="text-[11px] text-[#7E828C] tabular-nums">
                                  Latest Snapshot ({baselineInfo.snapshot_count ?? 0} total)
                                </div>
                                <div className="text-xs text-[#FDBA74] mt-1 line-clamp-2">
                                  {baselineInfo.latest_snapshot_text || 'No snapshots captured yet'}
                                </div>
                              </div>

                              <div className="bg-[#111113] border border-white/[0.06] rounded-lg px-3 py-2.5">
                                <div className="text-[11px] text-[#7E828C]">
                                  {isCooldown12h ? 'Next Recovery Probe' : 'Next Scheduled Check'}
                                </div>
                                <div className="text-xs font-medium text-[#E5E7EB] mt-1 flex items-center gap-1.5 tabular-nums">
                                  <Clock className="w-3.5 h-3.5 text-[#F48225]" />
                                  <span>
                                    {isBlocked ? 'Paused (manual resume)' : formatTimestamp(timingInfo.next_scrape_at)}
                                  </span>
                                </div>
                              </div>
                            </div>
                          </div>

                          <div className="flex flex-wrap lg:flex-col items-center lg:items-end justify-end gap-2 shrink-0">
                            <button
                              onClick={() => handleManualScan(watch)}
                              disabled={isScanning}
                              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border transition-colors ${
                                isScanQueued
                                  ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                                  : 'bg-[#1C1C21] hover:bg-[#24242B] text-white border-white/[0.08]'
                              }`}
                            >
                              {isScanQueued ? (
                                <>
                                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                                  <span>Scan Queued</span>
                                </>
                              ) : (
                                <>
                                  <RefreshCw
                                    className={`w-3.5 h-3.5 text-[#F48225] ${isScanning ? 'animate-spin' : ''}`}
                                  />
                                  <span>{isScanning ? 'Queueing...' : 'Scan Now'}</span>
                                </>
                              )}
                            </button>

                            <button
                              onClick={() => handleToggleWatchStatus(watch)}
                              disabled={isToggling}
                              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border transition-colors disabled:opacity-70 ${
                                isActive
                                  ? 'bg-[#1A1A1E] hover:bg-[#222228] text-[#D1D5DB] border-white/[0.08]'
                                  : 'bg-[#F48225]/10 hover:bg-[#F48225]/20 text-[#F48225] border-[#F48225]/35'
                              }`}
                            >
                              {isActive ? (
                                <>
                                  <Pause className="w-3.5 h-3.5" />
                                  <span>Pause</span>
                                </>
                              ) : (
                                <>
                                  <Play className="w-3.5 h-3.5" />
                                  <span>Resume</span>
                                </>
                              )}
                            </button>

                            <button
                              onClick={() => handleDeleteWatch(watch)}
                              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-red-500/10 hover:bg-red-500/15 text-red-400 border border-red-500/20 text-xs font-medium"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                              <span>Delete</span>
                            </button>
                          </div>
                        </div>

                        <div className="mt-4 pt-3 border-t border-white/[0.06] flex flex-wrap items-center justify-between gap-2 text-xs text-[#8E929B] tabular-nums">
                          <span>
                            Window: {formatScheduleLabel(scheduleInfo)} • Status:{' '}
                            {healthInfo.last_status || 'pending'} • Last checked:{' '}
                            {formatTimestamp(timingInfo.last_checked_at)}
                          </span>
                          <button
                            onClick={() => handleToggleHistory(watch)}
                            className="inline-flex items-center gap-1 text-[#F48225] hover:underline font-medium"
                          >
                            <span>Scan History ({baselineInfo.snapshot_count ?? 0})</span>
                            {isHistoryOpen ? (
                              <ChevronUp className="w-3.5 h-3.5" />
                            ) : (
                              <ChevronDown className="w-3.5 h-3.5" />
                            )}
                          </button>
                        </div>

                        {isHistoryOpen && (
                          <div className="mt-3 bg-[#111113] border border-white/[0.06] rounded-lg p-3 space-y-2.5">
                            {loadingHistoryId === watchId ? (
                              <div className="text-xs text-[#8E929B] py-2">Loading history...</div>
                            ) : (historyPayload?.history || []).length === 0 ? (
                              <div className="text-xs text-[#8E929B] py-2">
                                No history snapshots recorded yet.
                              </div>
                            ) : (
                              (historyPayload?.history || []).map((entry) => (
                                <div
                                  key={entry.history_id ?? entry.id}
                                  className="flex flex-col sm:flex-row sm:items-start justify-between gap-1 text-xs border-b border-white/[0.05] last:border-0 pb-2 last:pb-0"
                                >
                                  <div className="min-w-0">
                                    <span className="font-mono text-[11px] text-[#F48225]">
                                      #{entry.short_hash || '—'}
                                    </span>
                                    <span className="text-[#7E828C] ml-2 tabular-nums">
                                      ({entry.char_count ?? 0} chars)
                                    </span>
                                    <p className="text-[#D1D5DB] mt-0.5 break-words">
                                      {entry.preview || entry.sanitized_text}
                                    </p>
                                  </div>
                                  <span className="text-[11px] text-[#6E727D] shrink-0 tabular-nums">
                                    {formatTimestamp(entry.scraped_at)}
                                  </span>
                                </div>
                              ))
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ================= TAB 3: ALERTS ================= */}
        {activeTab === 'alerts' && (
          <div className="flex-1 min-w-0 overflow-y-auto overflow-x-hidden px-4 sm:px-8 lg:px-12 py-8">
            <div className="max-w-4xl mx-auto">
              <div className="flex items-center justify-between gap-4 mb-6">
                <div>
                  <h2 className="text-xl font-bold text-white flex items-center gap-2.5">
                    <Bell className="w-5 h-5 text-[#F48225]" />
                    <span>Triggered Alerts</span>
                  </h2>
                  <p className="text-sm text-[#8E929B] mt-1">
                    Notifications dispatched across Telegram and email.
                  </p>
                </div>
                <button
                  onClick={fetchAlerts}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-[#161619] hover:bg-[#1F1F24] text-xs font-medium text-white border border-white/[0.08]"
                >
                  <RefreshCw className={`w-3.5 h-3.5 text-[#F48225] ${loadingAlerts ? 'animate-spin' : ''}`} />
                  <span>Refresh</span>
                </button>
              </div>

              {alerts.length === 0 ? (
                <div className="bg-[#161619] border border-white/[0.08] rounded-xl p-10 text-center text-sm text-[#8E929B]">
                  No triggered alerts yet. When a watch detects a meaningful change, alerts will appear here.
                </div>
              ) : (
                <div className="space-y-3">
                  {alerts.map((alert) => {
                    const cleanAlertUrl = formatDisplayUrl(alert.target_url);
                    const personalAlertWatchNum = alert.watch_id
                      ? getUserWatchNumber(alert.watch_id)
                      : null;
                    return (
                      <div
                        key={alert.alert_id}
                        className="bg-[#161619] border border-white/[0.08] rounded-xl p-4 flex flex-col sm:flex-row sm:items-start justify-between gap-3"
                      >
                        <div className="space-y-1 min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-xs font-semibold uppercase px-2 py-0.5 rounded bg-[#F48225]/10 text-[#F48225]">
                              {alert.channel}
                            </span>
                            <span
                              className={`text-xs font-medium px-2 py-0.5 rounded ${
                                alert.delivery_status === 'delivered'
                                  ? 'bg-emerald-500/10 text-emerald-300'
                                  : 'bg-red-500/10 text-red-300'
                              }`}
                            >
                              {alert.delivery_status}
                            </span>
                            {alert.watch_id && (
                              <span className="text-xs text-[#8E929B] tabular-nums">
                                {personalAlertWatchNum ? `Watch #${personalAlertWatchNum}` : 'Watch'}
                                {alert.intent ? ` · ${alert.intent}` : ''}
                              </span>
                            )}
                          </div>
                          <p className="text-sm text-white">{alert.summary}</p>
                          {alert.target_url && (
                            <a
                              href={alert.target_url}
                              target="_blank"
                              rel="noreferrer"
                              title={alert.target_url}
                              className="inline-flex items-center gap-1 text-xs text-[#8E929B] hover:text-[#F48225] truncate max-w-full"
                            >
                              <span>{cleanAlertUrl.domain}</span>
                              {cleanAlertUrl.pathLabel && (
                                <span className="truncate">· {cleanAlertUrl.pathLabel}</span>
                              )}
                            </a>
                          )}
                        </div>
                        <span className="text-xs text-[#7E828C] shrink-0 tabular-nums">
                          {formatTimestamp(alert.sent_at)}
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ================= TAB 4: HOW TO USE ================= */}
        {activeTab === 'how-to-use' && (
          <div className="flex-1 min-w-0 overflow-y-auto overflow-x-hidden px-4 sm:px-8 lg:px-12 py-8">
            <div className="max-w-4xl mx-auto space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <h2 className="text-xl font-bold text-white flex items-center gap-2.5">
                    <BookOpen className="w-5 h-5 text-[#F48225]" />
                    <span>How to Use Look Out</span>
                  </h2>
                  <p className="text-sm text-[#8E929B] mt-1">
                    Quick walkthrough, copyable prompt recipes, and alert channel setup.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    fetchSettings();
                    setActiveTab('settings');
                  }}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#161619] hover:bg-[#1F1F24] text-xs font-medium text-[#F48225] border border-[#F48225]/35 shrink-0"
                >
                  <Settings className="w-3.5 h-3.5" />
                  <span>Go to Settings →</span>
                </button>
              </div>

              {/* Embedded Walkthrough Video */}
              <div className="bg-[#161619] border border-white/[0.08] rounded-xl p-5 space-y-3">
                <div className="aspect-video w-full rounded-lg overflow-hidden bg-[#111113] border border-white/[0.08]">
                  <iframe
                    src={WALKTHROUGH_EMBED_URL}
                    title="Look Out: How it Works Walkthrough"
                    className="w-full h-full"
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                    allowFullScreen
                  />
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#9CA3AF]">
                  <span>
                    60-second walkthrough covering intent intake, baseline locking, and email/Telegram alerts.
                  </span>
                  <a
                    href={WALKTHROUGH_WATCH_URL}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-[#F48225] hover:underline font-medium"
                  >
                    <span>Watch on YouTube</span>
                    <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                </div>
              </div>

              {/* Prompt & Bot Protection Tips */}
              <div className="bg-[#161619] border border-white/[0.08] rounded-xl p-4 space-y-1.5 text-xs text-[#D1D5DB]">
                <div className="font-semibold text-white">Prompt &amp; Bot Protection Tips</div>
                <p className="text-[#9CA3AF]">
                  Include a specific condition (price threshold, PDF/notice keyword, or stock change) and an exact{' '}
                  <code className="text-[#E5E7EB]">https://</code> URL. After 3 bot/WAF blocks, Look Out enters a 12-hour cooldown, probes once, and pauses with a manual Resume button if still blocked.
                </p>
              </div>

              {/* Copyable Prompt Recipes */}
              <div className="space-y-3">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-[#9CA3AF]">
                  Copyable Prompt Recipes
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  {HOW_TO_RECIPES.map((recipe, idx) => (
                    <div
                      key={recipe.title}
                      className="bg-[#161619] border border-white/[0.08] rounded-xl p-4 flex flex-col justify-between gap-3"
                    >
                      <div className="space-y-1.5">
                        <div className="text-sm font-semibold text-white">{recipe.title}</div>
                        <p className="text-xs text-[#8E929B]">{recipe.desc}</p>
                        <code className="block text-xs font-mono text-[#FDBA74] bg-[#111113] border border-white/[0.06] rounded-lg p-2.5 mt-2 break-words">
                          {recipe.prompt}
                        </code>
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => handleCopyRecipe(idx, recipe.prompt)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#1C1C21] hover:bg-[#26262D] text-xs font-medium text-white border border-white/[0.08]"
                        >
                          {copiedRecipeIdx === idx ? (
                            <>
                              <Check className="w-3.5 h-3.5 text-emerald-400" />
                              <span className="text-emerald-400">Copied</span>
                            </>
                          ) : (
                            <>
                              <Copy className="w-3.5 h-3.5 text-[#F48225]" />
                              <span>Copy Prompt</span>
                            </>
                          )}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setInputText(recipe.prompt);
                            setActiveTab('chat');
                          }}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#F48225] hover:bg-[#FB923C] text-[#111113] text-xs font-semibold"
                        >
                          <span>Try in Chat</span>
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ================= TAB 5: SETTINGS ================= */}
        {activeTab === 'settings' && (
          <div className="flex-1 overflow-y-auto px-4 sm:px-8 lg:px-12 py-8">
            <div className="max-w-3xl mx-auto space-y-6">
              <div>
                <h2 className="text-xl font-bold text-white flex items-center gap-2.5">
                  <Settings className="w-5 h-5 text-[#F48225]" />
                  <span>Notification Settings</span>
                </h2>
                <p className="text-sm text-[#8E929B] mt-1">
                  Manage Telegram linking and opt-in alert channels.
                </p>
              </div>

              {settingsError && (
                <div className="p-3.5 rounded-lg bg-red-500/10 border border-red-500/30 text-xs text-red-300">
                  {settingsError}
                </div>
              )}
              {settingsStatus && (
                <div className="p-3.5 rounded-lg bg-[#F48225]/10 border border-[#F48225]/30 text-xs text-[#FDBA74]">
                  {settingsStatus}
                </div>
              )}

              {settings && (
                <form
                  onSubmit={handleSaveSettings}
                  className="bg-[#161619] border border-white/[0.08] rounded-xl p-6 space-y-5"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-white/[0.07]">
                    <div>
                      <div className="text-sm font-semibold text-white">
                        Telegram ({settings.channels?.telegram?.linked ? 'Linked' : 'Not Linked'})
                      </div>
                      <div className="text-xs text-[#8E929B]">
                        {settings.channels?.telegram?.telegram_id
                          ? `Connected to Telegram ID ${settings.channels.telegram.telegram_id}`
                          : 'Not linked yet — connect Telegram first to toggle Telegram alerts.'}
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      <button
                        type="button"
                        onClick={handleGenerateTelegramLink}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#1C1C21] hover:bg-[#25252C] text-xs font-medium text-white border border-white/[0.08]"
                      >
                        <Link2 className="w-3.5 h-3.5 text-[#F48225]" />
                        <span>{telegramLinkInfo ? 'Regenerate Code' : 'Connect Telegram'}</span>
                      </button>

                      <input
                        type="checkbox"
                        checked={Boolean(settings.telegram_enabled)}
                        disabled={!settings.channels?.telegram?.linked}
                        onChange={(e) => handleToggleChannel('telegram_enabled', e.target.checked)}
                        title={
                          settings.channels?.telegram?.linked
                            ? 'Toggle Telegram alerts'
                            : 'Link Telegram first to enable alerts'
                        }
                        className="w-4 h-4 accent-[#F48225] disabled:opacity-40 disabled:cursor-not-allowed"
                      />
                    </div>
                  </div>

                  {telegramLinkInfo && (() => {
                    const startCommand = `/start ${telegramLinkInfo.link_token}`;
                    return (
                      <div className="p-4 rounded-lg bg-[#111113] border border-white/[0.08] text-xs space-y-3">
                        <div>
                          <div className="text-[#F48225] font-semibold text-sm">
                            How to link your Telegram account
                          </div>
                          <p className="text-[#9CA3AF] mt-1 leading-relaxed">
                            This one-time pairing command connects your Look Out account to your
                            Telegram chat so the bot knows where to send your alerts.
                          </p>
                        </div>

                        <ol className="list-decimal list-inside space-y-1.5 text-[#D1D5DB]">
                          <li>
                            {telegramLinkInfo.deep_link ? (
                              <>
                                Tap{' '}
                                <a
                                  href={telegramLinkInfo.deep_link}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-[#F48225] underline font-medium"
                                >
                                  Open Look Out Bot in Telegram
                                </a>{' '}
                                and press <span className="font-semibold text-white">Start</span>.
                              </>
                            ) : (
                              <>
                                Open your Look Out bot chat in Telegram and paste the command below.
                              </>
                            )}
                          </li>
                          <li>
                            Send the message to the bot — it will reply confirming your account is linked.
                          </li>
                          <li>
                            Click <span className="font-semibold text-white">Check Link Status</span> below to verify.
                          </li>
                        </ol>

                        <div className="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-lg bg-[#161619] border border-white/[0.07]">
                          <code className="font-mono text-[#E5E7EB] break-all select-all">
                            {startCommand}
                          </code>
                          <button
                            type="button"
                            onClick={() => handleCopyTelegramCommand(startCommand)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#222228] hover:bg-[#2C2C34] text-[11px] font-medium text-white shrink-0"
                          >
                            {copiedTelegramCmd ? (
                              <>
                                <Check className="w-3 h-3 text-emerald-400" />
                                <span className="text-emerald-400">Copied</span>
                              </>
                            ) : (
                              <>
                                <Copy className="w-3 h-3 text-[#F48225]" />
                                <span>Copy Command</span>
                              </>
                            )}
                          </button>
                        </div>

                        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                          {telegramLinkInfo.deep_link ? (
                            <a
                              href={telegramLinkInfo.deep_link}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#F48225] hover:bg-[#FB923C] text-[#111113] font-semibold"
                            >
                              <span>Open Bot in Telegram</span>
                              <ExternalLink className="w-3.5 h-3.5" />
                            </a>
                          ) : !IS_PRODUCTION ? (
                            <span className="text-[11px] text-[#7E828C]">
                              Dev tip: Set TELEGRAM_BOT_USERNAME in backend .env to enable 1-click deep links.
                            </span>
                          ) : null}

                          <button
                            type="button"
                            onClick={handleRefreshTelegramStatus}
                            disabled={checkingTelegramLink}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#1C1C21] hover:bg-[#25252C] text-[#E5E7EB] border border-white/[0.08] font-medium"
                          >
                            <RefreshCw
                              className={`w-3 h-3 text-[#F48225] ${
                                checkingTelegramLink ? 'animate-spin' : ''
                              }`}
                            />
                            <span>{checkingTelegramLink ? 'Checking...' : 'Check Link Status'}</span>
                          </button>
                        </div>
                      </div>
                    );
                  })()}

                  <div className="space-y-3 pb-4 border-b border-white/[0.07]">
                    <div className="flex items-center justify-between">
                      <label className="text-sm font-semibold text-white">Email Alerts</label>
                      <input
                        type="checkbox"
                        checked={Boolean(settings.email_enabled)}
                        onChange={(e) => handleToggleChannel('email_enabled', e.target.checked)}
                        className="w-4 h-4 accent-[#F48225]"
                      />
                    </div>
                    <input
                      type="email"
                      value={settings.email || ''}
                      onChange={(e) => setSettings({ ...settings, email: e.target.value })}
                      placeholder="alerts@example.com"
                      className="w-full bg-[#111113] border border-white/[0.08] focus:border-[#F48225] rounded-lg px-3.5 py-2 text-sm text-white focus:outline-none"
                    />
                  </div>

                  <div className="flex justify-end">
                    <button
                      type="submit"
                      disabled={savingSettings}
                      className="px-4 py-2 rounded-lg bg-[#F48225] hover:bg-[#FB923C] disabled:opacity-50 text-[#111113] text-xs font-semibold"
                    >
                      {savingSettings ? 'Saving...' : 'Save Preferences'}
                    </button>
                  </div>
                </form>
              )}
            </div>
          </div>
        )}

        {/* ================= TAB 6: ABOUT ================= */}
        {activeTab === 'about' && (
          <div className="flex-1 overflow-y-auto px-4 sm:px-8 lg:px-12 py-8">
            <div className="max-w-3xl mx-auto">
              <div className="bg-[#161619] border border-white/[0.08] rounded-xl p-6 sm:p-8">
                <div className="flex items-center gap-3 mb-4">
                  <BinocularsIcon className="w-8 h-8 text-[#F48225]" />
                  <div>
                    <h2 className="text-lg font-bold tracking-wide">
                      LOOK <span className="text-[#F48225]">OUT</span>
                    </h2>
                    <p className="text-xs text-[#9CA3AF]">
                      Intent-Aware Background Web Monitoring Engine
                    </p>
                  </div>
                </div>
                <p className="text-sm text-[#D1D5DB] leading-relaxed mb-6">
                  LOOK OUT monitors web pages continuously in the background, locks your initial
                  baseline snapshot, filters out layout noise, and alerts you only when a meaningful
                  change matches your intent.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  {[
                    {
                      icon: Terminal,
                      title: 'DOM Sanitizer & Hash Gate',
                      desc: 'Strips scripts and noise; skips LLM inference when content hash matches.'
                    },
                    {
                      icon: Brain,
                      title: 'Semantic Diff Judge',
                      desc: 'Evaluates changes against your watch intent so minor noise does not spam alerts.'
                    },
                    {
                      icon: ShieldCheck,
                      title: 'Circuit Breaker Protection',
                      desc: 'Pauses failing targets after repeated fetch errors without corrupting baselines.'
                    },
                    {
                      icon: Layers,
                      title: 'Locked Baseline Tracking',
                      desc: 'Preserves your initial captured baseline alongside latest snapshots and history.'
                    }
                  ].map((item, i) => {
                    const CardIcon = item.icon;
                    return (
                      <div key={i} className="bg-[#111113] border border-white/[0.07] rounded-lg p-4">
                        <CardIcon className="w-4 h-4 text-[#F48225] mb-2" />
                        <h3 className="text-sm font-semibold text-white mb-1">{item.title}</h3>
                        <p className="text-xs text-[#8E929B] leading-relaxed">{item.desc}</p>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
