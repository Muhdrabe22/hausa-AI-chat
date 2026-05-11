'use client';
import { Mic, MicOff, X } from 'lucide-react';
import { useVoiceRecorder } from '@/lib/useVoiceRecorder';

interface Props {
  onAudioReady: (blob: Blob) => void;
  disabled?: boolean;
}

export function VoiceButton({ onAudioReady, disabled }: Props) {
  const { state, duration, error, start, stop, cancel, audioBlob } = useVoiceRecorder();

  const handleStop = () => {
    stop();
    // audioBlob is set asynchronously after stop, use a small wait
    setTimeout(() => {
      if (audioBlob) onAudioReady(audioBlob);
    }, 300);
  };

  // When audioBlob becomes available, fire callback
  const handleToggle = async () => {
    if (state === 'recording') {
      stop();
      // Poll for blob
      let tries = 0;
      const wait = setInterval(() => {
        tries++;
        if (audioBlob) {
          clearInterval(wait);
          onAudioReady(audioBlob);
        } else if (tries > 20) clearInterval(wait);
      }, 100);
    } else {
      await start();
    }
  };

  const fmt = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

  return (
    <div className="flex items-center gap-2">
      {state === 'recording' && (
        <>
          {/* Duration */}
          <span className="text-sm tabular-nums"
            style={{ color: '#ef4444', fontFamily: 'JetBrains Mono, monospace', minWidth: '32px' }}>
            {fmt(duration)}
          </span>

          {/* Waveform indicator */}
          <div className="flex items-center gap-[2px]">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="w-[3px] rounded-full"
                style={{
                  height: '16px',
                  background: '#ef4444',
                  animation: `wave ${0.6 + i * 0.15}s ease-in-out infinite`,
                  animationDelay: `${i * 0.1}s`,
                }} />
            ))}
          </div>

          {/* Cancel */}
          <button onClick={cancel}
            className="w-8 h-8 rounded-full flex items-center justify-center transition-all"
            style={{ background: 'rgba(239,68,68,0.15)', border: '1px solid rgba(239,68,68,0.3)' }}>
            <X size={14} color="#ef4444" />
          </button>
        </>
      )}

      {/* Main mic button */}
      <button
        onClick={handleToggle}
        disabled={disabled}
        className="w-10 h-10 rounded-full flex items-center justify-center transition-all"
        style={{
          background: state === 'recording'
            ? 'linear-gradient(135deg, #ef4444, #b91c1c)'
            : 'rgba(200,169,110,0.12)',
          border: state === 'recording'
            ? '1px solid rgba(239,68,68,0.5)'
            : '1px solid rgba(200,169,110,0.25)',
          cursor: disabled ? 'not-allowed' : 'pointer',
          opacity: disabled ? 0.5 : 1,
        }}
        title={state === 'recording' ? 'Stop recording' : 'Start voice message'}
      >
        {state === 'recording'
          ? <MicOff size={16} color="#fff" />
          : <Mic    size={16} color="#c8a96e" />}
      </button>

      {error && (
        <span className="text-xs" style={{ color: '#ef4444' }}>{error}</span>
      )}
    </div>
  );
}
