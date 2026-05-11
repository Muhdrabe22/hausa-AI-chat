'use client';
import { useState, useRef, useEffect } from 'react';
import { Play, Pause, Volume2 } from 'lucide-react';

interface AudioPlayerProps {
  src: string;
  label?: string;
}

export function AudioPlayer({ src, label }: AudioPlayerProps) {
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [duration, setDuration] = useState(0);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

  const fullSrc = src.startsWith('http') ? src : `${API}${src}`;

  useEffect(() => {
    const audio = new Audio(fullSrc);
    audioRef.current = audio;

    audio.onloadedmetadata = () => setDuration(audio.duration);
    audio.ontimeupdate = () => setProgress((audio.currentTime / audio.duration) * 100);
    audio.onended = () => { setPlaying(false); setProgress(0); };

    return () => { audio.pause(); audio.src = ''; };
  }, [fullSrc]);

  const toggle = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (playing) { audio.pause(); setPlaying(false); }
    else          { audio.play(); setPlaying(true); }
  };

  const fmt = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

  return (
    <div className="flex items-center gap-3 mt-2 p-2 rounded-xl"
      style={{ background: 'rgba(200,169,110,0.08)', border: '1px solid rgba(200,169,110,0.2)' }}>
      
      <button onClick={toggle}
        className="w-8 h-8 rounded-full flex items-center justify-center transition-all"
        style={{ background: 'linear-gradient(135deg, #c8a96e, #8b6914)', flexShrink: 0 }}>
        {playing
          ? <Pause size={14} color="#0d0a07" />
          : <Play  size={14} color="#0d0a07" />}
      </button>

      {/* Waveform bars */}
      <div className="flex items-center gap-[2px]" style={{ opacity: playing ? 1 : 0.4 }}>
        {Array.from({ length: 16 }).map((_, i) => (
          <div key={i}
            className="w-[2px] rounded-full"
            style={{
              height: `${8 + Math.sin(i * 0.8) * 8}px`,
              background: '#c8a96e',
              animation: playing ? `wave ${0.8 + (i % 3) * 0.2}s ease-in-out infinite` : 'none',
              animationDelay: `${i * 0.06}s`,
            }} />
        ))}
      </div>

      {/* Progress bar */}
      <div className="flex-1 h-1 rounded-full" style={{ background: 'rgba(200,169,110,0.2)' }}>
        <div className="h-full rounded-full transition-all"
          style={{ width: `${progress}%`, background: '#c8a96e' }} />
      </div>

      <span className="text-xs" style={{ color: 'rgba(200,169,110,0.6)', fontFamily: 'JetBrains Mono, monospace' }}>
        {fmt(duration)}
      </span>

      <Volume2 size={14} style={{ color: 'rgba(200,169,110,0.5)', flexShrink: 0 }} />
    </div>
  );
}
