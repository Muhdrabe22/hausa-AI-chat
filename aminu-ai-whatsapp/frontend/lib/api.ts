import axios from 'axios';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE,
  timeout: 120_000,
});

export interface Message {
  id: string;
  session_id: string;
  role: 'user' | 'assistant';
  content: string;
  message_type: 'text' | 'voice';
  audio_url?: string;
  tts_url?: string;
  language_detected?: string;
  created_at: string;
}

export interface ChatResponse {
  session_id: string;
  user_message: Message;
  assistant_message: Message;
}

export interface Session {
  id: string;
  title?: string;
  language: string;
  created_at: string;
}

// ─── Text chat ───────────────────────────────────────────────

export async function sendTextMessage(
  message: string,
  sessionId?: string,
  generateTts = false
): Promise<ChatResponse> {
  const { data } = await api.post<ChatResponse>('/api/chat', {
    message,
    session_id: sessionId || null,
    generate_tts: generateTts,
  });
  return data;
}

// ─── Voice chat ──────────────────────────────────────────────

export async function sendVoiceMessage(
  audioBlob: Blob,
  sessionId?: string,
  languageHint?: string
): Promise<ChatResponse> {
  const form = new FormData();
  form.append('audio', audioBlob, 'voice.webm');
  if (sessionId) form.append('session_id', sessionId);
  if (languageHint) form.append('language_hint', languageHint);
  form.append('generate_tts', 'true');

  const { data } = await api.post<ChatResponse>('/api/voice', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

// ─── Sessions ────────────────────────────────────────────────

export async function getSessions(): Promise<Session[]> {
  const { data } = await api.get<Session[]>('/api/sessions');
  return data;
}

export async function getSession(id: string): Promise<{ session: Session; messages: Message[] }> {
  const { data } = await api.get(`/api/sessions/${id}`);
  return data;
}

export async function deleteSession(id: string): Promise<void> {
  await api.delete(`/api/sessions/${id}`);
}

// ─── Health ──────────────────────────────────────────────────

export async function checkHealth() {
  const { data } = await api.get('/api/health');
  return data;
}

export default api;
