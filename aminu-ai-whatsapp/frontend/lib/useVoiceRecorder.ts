'use client';
import { useState, useRef, useCallback } from 'react';

export type RecordingState = 'idle' | 'recording' | 'processing';

export function useVoiceRecorder() {
  const [state, setState] = useState<RecordingState>('idle');
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [duration, setDuration] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const mediaRecorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const timer = useRef<NodeJS.Timeout | null>(null);
  const startTime = useRef<number>(0);

  const start = useCallback(async () => {
    setError(null);
    setAudioBlob(null);
    chunks.current = [];

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      
      // Prefer webm/opus, fallback to whatever is supported
      const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : MediaRecorder.isTypeSupported('audio/webm')
        ? 'audio/webm'
        : 'audio/ogg;codecs=opus';

      const recorder = new MediaRecorder(stream, { mimeType });
      mediaRecorder.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.current.push(e.data);
      };

      recorder.onstop = () => {
        const blob = new Blob(chunks.current, { type: mimeType });
        setAudioBlob(blob);
        // Stop all tracks
        stream.getTracks().forEach((t) => t.stop());
        setState('idle');
        if (timer.current) clearInterval(timer.current);
      };

      recorder.start(100); // collect every 100ms
      startTime.current = Date.now();
      setState('recording');

      // Update duration counter
      timer.current = setInterval(() => {
        setDuration(Math.floor((Date.now() - startTime.current) / 1000));
      }, 500);
    } catch (e: any) {
      setError('Microphone access denied. Please allow microphone access.');
      setState('idle');
    }
  }, []);

  const stop = useCallback(() => {
    if (mediaRecorder.current && mediaRecorder.current.state !== 'inactive') {
      mediaRecorder.current.stop();
      if (timer.current) clearInterval(timer.current);
      setDuration(0);
    }
  }, []);

  const cancel = useCallback(() => {
    if (mediaRecorder.current && mediaRecorder.current.state !== 'inactive') {
      mediaRecorder.current.stream.getTracks().forEach((t) => t.stop());
      mediaRecorder.current.stop();
    }
    chunks.current = [];
    setAudioBlob(null);
    setState('idle');
    setDuration(0);
    if (timer.current) clearInterval(timer.current);
  }, []);

  return { state, audioBlob, duration, error, start, stop, cancel };
}
