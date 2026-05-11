'use client';
import { useState, useRef, useEffect, useCallback } from 'react';
import { Send, Plus, Trash2, MessageSquare, Loader2 } from 'lucide-react';
import { ChatMessage } from '@/components/ChatMessage';
import { VoiceButton } from '@/components/VoiceButton';
import {
  Message, Session,
  sendTextMessage, sendVoiceMessage,
  getSessions, getSession, deleteSession,
} from '@/lib/api';

const SUGGESTIONS = [
  'Sannu! Menene zaka iya yi?',
  'Tell me a Hausa proverb',
  'Tarihin Daular Sokoto',
  'What is kilishi?',
  'Yadda ake girki tuwo shinkafa',
];

function TypingDots() {
  return (
    <div className="msg-enter flex items-start">
      <div className="px-4 py-3 rounded-2xl" style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.06)' }}>
        <div className="flex items-center gap-1.5 py-1">
          {[0,1,2].map(i => (
            <div key={i} className="w-2 h-2 rounded-full"
              style={{ background: '#c8a96e', animation: `bounce 1.2s infinite`, animationDelay: `${i*0.2}s` }} />
          ))}
        </div>
      </div>
    </div>
  );
}

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [generateTts, setGenerateTts] = useState(true);

  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef  = useRef<HTMLTextAreaElement>(null);

  // Load sessions on mount
  useEffect(() => { loadSessions(); }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const loadSessions = async () => {
    try { setSessions(await getSessions()); } catch {}
  };

  const loadSession = async (id: string) => {
    try {
      const data = await getSession(id);
      setSessionId(id);
      setMessages(data.messages);
      setSidebarOpen(false);
    } catch {}
  };

  const newChat = () => {
    setSessionId(null);
    setMessages([]);
    setSidebarOpen(false);
    inputRef.current?.focus();
  };

  const handleDeleteSession = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    await deleteSession(id);
    if (sessionId === id) newChat();
    loadSessions();
  };

  const sendText = useCallback(async (text?: string) => {
    const msg = text ?? input.trim();
    if (!msg || loading) return;
    setInput('');
    setLoading(true);
    try {
      const res = await sendTextMessage(msg, sessionId ?? undefined, generateTts);
      setSessionId(res.session_id);
      setMessages(prev => [...prev, res.user_message, res.assistant_message]);
      loadSessions();
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  }, [input, sessionId, loading, generateTts]);

  const sendVoice = useCallback(async (blob: Blob) => {
    if (loading) return;
    setLoading(true);
    try {
      const res = await sendVoiceMessage(blob, sessionId ?? undefined);
      setSessionId(res.session_id);
      setMessages(prev => [...prev, res.user_message, res.assistant_message]);
      loadSessions();
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, [sessionId, loading]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendText(); }
  };

  const isBlank = messages.length === 0;

  return (
    <div className="flex h-screen overflow-hidden" style={{ background: '#0d0a07' }}>

      {/* ── Ambient glow ── */}
      <div className="fixed pointer-events-none" style={{
        top: 0, left: '50%', transform: 'translateX(-50%)',
        width: '800px', height: '400px',
        background: 'radial-gradient(ellipse, rgba(200,169,110,0.05) 0%, transparent 70%)',
      }} />

      {/* ═══ SIDEBAR ═══════════════════════════════════════════ */}
      <aside className={`fixed inset-y-0 left-0 z-40 w-72 flex flex-col transition-transform duration-300
        ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'} lg:relative lg:translate-x-0`}
        style={{ background: 'rgba(12,9,6,0.96)', borderRight: '1px solid rgba(200,169,110,0.12)' }}>

        {/* Brand */}
        <div className="p-6 pb-4" style={{ borderBottom: '1px solid rgba(200,169,110,0.1)' }}>
          <div className="text-2xl mb-1" style={{ fontFamily: 'Cinzel, serif', fontWeight: 600 }}>
            <span className="gold-shimmer">AMINU AI</span>
          </div>
          <div className="text-xs tracking-widest" style={{ color: 'rgba(200,169,110,0.4)' }}>
            HAUSA INTELLIGENT ASSISTANT
          </div>
        </div>

        {/* New chat */}
        <div className="p-4">
          <button onClick={newChat}
            className="w-full flex items-center gap-3 px-4 py-3 rounded-xl transition-all text-sm"
            style={{ background: 'rgba(200,169,110,0.1)', border: '1px solid rgba(200,169,110,0.2)', color: '#c8a96e' }}>
            <Plus size={16} />
            Sabon Tattaunawa / New Chat
          </button>
        </div>

        {/* Session list */}
        <div className="flex-1 overflow-y-auto px-4 pb-4 space-y-1">
          {sessions.length === 0 && (
            <p className="text-xs text-center py-8" style={{ color: 'rgba(255,255,255,0.2)' }}>
              Babu tattaunawa tukuna
            </p>
          )}
          {sessions.map(s => (
            <div key={s.id}
              onClick={() => loadSession(s.id)}
              className="group flex items-center gap-3 px-3 py-2.5 rounded-lg cursor-pointer transition-all"
              style={{
                background: sessionId === s.id ? 'rgba(200,169,110,0.12)' : 'transparent',
                border: `1px solid ${sessionId === s.id ? 'rgba(200,169,110,0.2)' : 'transparent'}`,
              }}>
              <MessageSquare size={13} style={{ color: 'rgba(200,169,110,0.5)', flexShrink: 0 }} />
              <span className="flex-1 text-sm truncate" style={{ color: 'rgba(255,255,255,0.7)' }}>
                {s.title || 'Tattaunawa'}
              </span>
              <button onClick={(e) => handleDeleteSession(s.id, e)}
                className="opacity-0 group-hover:opacity-100 transition-opacity p-1 rounded"
                style={{ color: 'rgba(239,68,68,0.6)' }}>
                <Trash2 size={12} />
              </button>
            </div>
          ))}
        </div>

        {/* TTS toggle */}
        <div className="p-4" style={{ borderTop: '1px solid rgba(200,169,110,0.1)' }}>
          <label className="flex items-center gap-3 cursor-pointer">
            <div onClick={() => setGenerateTts(v => !v)}
              className="relative w-9 h-5 rounded-full transition-colors"
              style={{ background: generateTts ? '#c8a96e' : 'rgba(255,255,255,0.1)' }}>
              <div className="absolute top-0.5 w-4 h-4 bg-white rounded-full shadow transition-all"
                style={{ left: generateTts ? '18px' : '2px' }} />
            </div>
            <span className="text-xs" style={{ color: 'rgba(255,255,255,0.5)' }}>
              Voice replies (TTS)
            </span>
          </label>
        </div>
      </aside>

      {/* Sidebar overlay */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-30 lg:hidden" style={{ background: 'rgba(0,0,0,0.6)' }}
          onClick={() => setSidebarOpen(false)} />
      )}

      {/* ═══ MAIN CHAT ══════════════════════════════════════════ */}
      <main className="flex-1 flex flex-col min-w-0">

        {/* Header */}
        <header className="flex items-center gap-4 px-4 py-4"
          style={{ borderBottom: '1px solid rgba(200,169,110,0.1)', background: 'rgba(13,10,7,0.8)', backdropFilter: 'blur(12px)' }}>
          {/* Hamburger (mobile) */}
          <button onClick={() => setSidebarOpen(v => !v)} className="lg:hidden p-2 rounded-lg"
            style={{ color: '#c8a96e' }}>
            <div className="space-y-1">
              {[0,1,2].map(i => <div key={i} className="w-4 h-0.5" style={{ background: '#c8a96e' }} />)}
            </div>
          </button>

          <div className="flex items-center gap-3 flex-1">
            <div className="w-8 h-8 rounded-full flex items-center justify-center text-base"
              style={{ background: 'linear-gradient(135deg, #c8a96e, #8b6914)', boxShadow: '0 0 16px rgba(200,169,110,0.3)' }}>
              🌙
            </div>
            <div>
              <div className="font-semibold text-sm" style={{ color: '#f0d898', fontFamily: 'Cinzel, serif' }}>Aminu AI</div>
              <div className="flex items-center gap-1.5">
                <div className="w-1.5 h-1.5 rounded-full" style={{ background: '#4ade80', boxShadow: '0 0 6px #4ade80' }} />
                <span className="text-xs" style={{ color: 'rgba(255,255,255,0.3)' }}>Online · Qwen2.5-7B</span>
              </div>
            </div>
          </div>
        </header>

        {/* Messages area */}
        <div className="flex-1 overflow-y-auto px-4 py-6 space-y-5">

          {/* Welcome screen */}
          {isBlank && (
            <div className="flex flex-col items-center justify-center min-h-[50vh] text-center px-4 space-y-8">
              <div>
                <div className="text-6xl mb-4">🌙</div>
                <h1 className="text-3xl mb-2 gold-shimmer" style={{ fontFamily: 'Cinzel, serif', fontWeight: 600 }}>
                  Sannu da zuwa
                </h1>
                <p className="text-lg" style={{ color: 'rgba(255,255,255,0.5)' }}>
                  Ni ne Aminu — mai taimako na AI. Tambaya komai.
                </p>
                <p className="text-sm mt-1" style={{ color: 'rgba(255,255,255,0.3)' }}>
                  I speak Hausa, English, and more. Try voice too!
                </p>
              </div>

              {/* Suggestion chips */}
              <div className="flex flex-wrap justify-center gap-2 max-w-lg">
                {SUGGESTIONS.map((s, i) => (
                  <button key={i} onClick={() => sendText(s)}
                    className="px-4 py-2 rounded-full text-sm transition-all"
                    style={{
                      background: 'rgba(200,169,110,0.08)',
                      border: '1px solid rgba(200,169,110,0.25)',
                      color: '#c8a96e',
                      fontFamily: 'Crimson Pro, serif',
                    }}
                    onMouseEnter={e => (e.currentTarget.style.background = 'rgba(200,169,110,0.18)')}
                    onMouseLeave={e => (e.currentTarget.style.background = 'rgba(200,169,110,0.08)')}>
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Message bubbles */}
          {messages.map(m => <ChatMessage key={m.id} message={m} />)}
          {loading && <TypingDots />}
          <div ref={bottomRef} />
        </div>

        {/* ── Input bar ── */}
        <div className="px-4 pb-5 pt-3" style={{ borderTop: '1px solid rgba(200,169,110,0.08)' }}>
          <div className="flex items-end gap-3 max-w-4xl mx-auto rounded-2xl p-3"
            style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(200,169,110,0.18)' }}>

            {/* Voice button */}
            <VoiceButton onAudioReady={sendVoice} disabled={loading} />

            {/* Text input */}
            <textarea
              ref={inputRef}
              rows={1}
              value={input}
              placeholder="Rubuta saƙon ka... / Type your message..."
              onChange={e => {
                setInput(e.target.value);
                e.target.style.height = 'auto';
                e.target.style.height = Math.min(e.target.scrollHeight, 140) + 'px';
              }}
              onKeyDown={handleKeyDown}
              disabled={loading}
              style={{
                flex: 1,
                background: 'transparent',
                border: 'none',
                outline: 'none',
                resize: 'none',
                color: 'rgba(255,255,255,0.88)',
                fontSize: '15px',
                fontFamily: 'Crimson Pro, Georgia, serif',
                lineHeight: '1.6',
                minHeight: '38px',
                maxHeight: '140px',
              }}
            />

            {/* Send */}
            <button
              onClick={() => sendText()}
              disabled={!input.trim() || loading}
              className="w-10 h-10 rounded-xl flex items-center justify-center transition-all flex-shrink-0"
              style={{
                background: input.trim() && !loading
                  ? 'linear-gradient(135deg, #c8a96e, #8b6914)'
                  : 'rgba(255,255,255,0.06)',
                cursor: input.trim() && !loading ? 'pointer' : 'not-allowed',
                boxShadow: input.trim() && !loading ? '0 4px 16px rgba(200,169,110,0.3)' : 'none',
              }}>
              {loading
                ? <Loader2 size={16} color="rgba(255,255,255,0.4)" className="animate-spin" />
                : <Send size={16} color={input.trim() ? '#0d0a07' : 'rgba(255,255,255,0.3)'} />}
            </button>
          </div>

          <p className="text-center text-xs mt-2" style={{ color: 'rgba(255,255,255,0.15)' }}>
            Powered by Qwen2.5-7B · RunPod GPU · Whisper STT
          </p>
        </div>
      </main>
    </div>
  );
}
