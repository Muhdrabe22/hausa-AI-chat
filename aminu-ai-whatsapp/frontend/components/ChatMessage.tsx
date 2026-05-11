'use client';
import { Message } from '@/lib/api';
import { AudioPlayer } from './AudioPlayer';
import { Mic } from 'lucide-react';

interface Props {
  message: Message;
}

function formatTime(dateStr: string) {
  return new Date(dateStr).toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
}

export function ChatMessage({ message }: Props) {
  const isUser = message.role === 'user';
  const isVoice = message.message_type === 'voice';

  return (
    <div className={`msg-enter flex flex-col ${isUser ? 'items-end' : 'items-start'}`}>
      
      {/* Sender label */}
      <div className="flex items-center gap-2 mb-1 px-1">
        {!isUser && (
          <div className="w-5 h-5 rounded-full flex items-center justify-center text-xs"
            style={{ background: 'linear-gradient(135deg, #c8a96e, #8b6914)' }}>
            🌙
          </div>
        )}
        <span className="text-xs" style={{ color: 'rgba(255,255,255,0.3)', fontFamily: 'JetBrains Mono, monospace' }}>
          {isUser ? 'Ka / You' : 'Aminu AI'}
        </span>
        {isVoice && (
          <span className="flex items-center gap-1 text-xs" style={{ color: 'rgba(200,169,110,0.5)' }}>
            <Mic size={10} /> Voice
          </span>
        )}
        {message.language_detected && (
          <span className="text-xs px-1.5 py-0.5 rounded-full"
            style={{ background: 'rgba(200,169,110,0.1)', color: 'rgba(200,169,110,0.6)', fontSize: '10px' }}>
            {message.language_detected?.toUpperCase()}
          </span>
        )}
      </div>

      {/* Bubble */}
      <div
        className="max-w-[82%] px-4 py-3 rounded-2xl"
        style={{
          borderRadius: isUser ? '18px 4px 18px 18px' : '4px 18px 18px 18px',
          background: isUser
            ? 'linear-gradient(135deg, rgba(200,169,110,0.2) 0%, rgba(139,105,20,0.15) 100%)'
            : 'rgba(255,255,255,0.04)',
          border: isUser
            ? '1px solid rgba(200,169,110,0.3)'
            : '1px solid rgba(255,255,255,0.06)',
          color: isUser ? '#f0d898' : 'rgba(255,255,255,0.88)',
          fontSize: '15px',
          lineHeight: '1.65',
          whiteSpace: 'pre-wrap',
          wordBreak: 'break-word',
        }}
      >
        {message.content}

        {/* TTS audio player for assistant responses */}
        {!isUser && message.tts_url && (
          <AudioPlayer src={message.tts_url} label="Listen" />
        )}

        {/* Uploaded voice message player */}
        {isUser && isVoice && message.audio_url && (
          <AudioPlayer src={message.audio_url} label="Your recording" />
        )}
      </div>

      <span className="text-xs mt-1 px-1"
        style={{ color: 'rgba(255,255,255,0.2)', fontFamily: 'JetBrains Mono, monospace' }}>
        {formatTime(message.created_at)}
      </span>
    </div>
  );
}
