import { useCallback, useEffect, useRef, useState } from 'react';

export type RecorderState = 'idle' | 'denied' | 'recording';

/** Tap-to-record (no holding) up to `maxSeconds`; stops itself and hands over the Blob (D66, criterion 12). */
export function useRecorder(maxSeconds: number, onDone: (blob: Blob) => void) {
  const [state, setState] = useState<RecorderState>('idle');
  const [seconds, setSeconds] = useState(0);
  const [level, setLevel] = useState(0);
  const meter = useRef<{ ctx: AudioContext; raf: number } | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const tick = useRef<ReturnType<typeof setInterval> | null>(null);
  const done = useRef(onDone);
  done.current = onDone;

  const stop = useCallback(() => {
    if (tick.current) clearInterval(tick.current);
    tick.current = null;
    if (meter.current) {
      cancelAnimationFrame(meter.current.raf);
      void meter.current.ctx.close();
      meter.current = null;
    }
    setLevel(0);
    if (recorder.current?.state === 'recording') recorder.current.stop();
  }, []);

  const start = useCallback(async () => {
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setState('denied');
      return;
    }
    const chunks: Blob[] = [];
    const rec = new MediaRecorder(stream);
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    rec.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      setState('idle');
      done.current(new Blob(chunks, { type: rec.mimeType || 'audio/webm' }));
    };
    recorder.current = rec;
    rec.start();
    startMeter(stream);
    setSeconds(0);
    setState('recording');
    tick.current = setInterval(() => {
      setSeconds((s) => {
        if (s + 1 >= maxSeconds) stop();
        return s + 1;
      });
    }, 1000);
  }, [maxSeconds, stop]);

  /** Sound level 0–1 from an AnalyserNode, so the Donor sees it is hearing them (D66). */
  function startMeter(stream: MediaStream) {
    if (typeof AudioContext === 'undefined') return;
    const ctx = new AudioContext();
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 256;
    ctx.createMediaStreamSource(stream).connect(analyser);
    const data = new Uint8Array(analyser.fftSize);
    const read = () => {
      analyser.getByteTimeDomainData(data);
      let peak = 0;
      for (const v of data) peak = Math.max(peak, Math.abs(v - 128) / 128);
      setLevel(peak);
      if (meter.current) meter.current.raf = requestAnimationFrame(read);
    };
    meter.current = { ctx, raf: requestAnimationFrame(read) };
  }

  useEffect(() => stop, [stop]);
  return { state, seconds, level, start, stop };
}
