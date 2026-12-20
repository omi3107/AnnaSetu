import { useCallback, useEffect, useRef, useState } from 'react';

/** Minimal Web Speech API types (not in lib.dom for every TS version). */
interface SpeechResult {
  isFinal: boolean;
  0: { transcript: string };
}
interface SpeechEvent {
  resultIndex: number;
  results: ArrayLike<SpeechResult>;
}
interface Recognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((e: SpeechEvent) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
}
type RecognitionCtor = new () => Recognition;

export type SpeechState = 'idle' | 'denied' | 'recording' | 'unsupported';

function recognitionClass(): RecognitionCtor | undefined {
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
}

/**
 * Speech to text in the browser (D111): Hindi or English by app language, words shown
 * as they are heard, stops itself at `maxSeconds`; hands the final text to `onDone`.
 */
export function useSpeech(lang: 'hi' | 'en', maxSeconds: number, onDone: (text: string) => void) {
  const supported = Boolean(recognitionClass());
  const [state, setState] = useState<SpeechState>(supported ? 'idle' : 'unsupported');
  const [seconds, setSeconds] = useState(0);
  const [interim, setInterim] = useState('');
  const rec = useRef<Recognition | null>(null);
  const finalText = useRef('');
  const tick = useRef<ReturnType<typeof setInterval> | null>(null);
  const done = useRef(onDone);
  done.current = onDone;

  const stop = useCallback(() => {
    if (tick.current) clearInterval(tick.current);
    tick.current = null;
    rec.current?.stop();
  }, []);

  const start = useCallback(() => {
    const Ctor = recognitionClass();
    if (!Ctor) return setState('unsupported');
    const r = new Ctor();
    r.lang = lang === 'hi' ? 'hi-IN' : 'en-IN';
    r.continuous = true;
    r.interimResults = true;
    finalText.current = '';
    let denied = false;
    r.onresult = (e) => {
      let live = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const res = e.results[i];
        if (!res) continue;
        if (res.isFinal) finalText.current += `${res[0].transcript} `;
        else live += res[0].transcript;
      }
      setInterim(`${finalText.current}${live}`.trim());
    };
    r.onerror = (e) => {
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed') denied = true;
    };
    r.onend = () => {
      if (tick.current) clearInterval(tick.current);
      tick.current = null;
      rec.current = null;
      const text = (finalText.current || '').trim();
      setInterim('');
      setState(denied ? 'denied' : 'idle');
      if (!denied && text) done.current(text);
    };
    rec.current = r;
    r.start();
    setSeconds(0);
    setState('recording');
    tick.current = setInterval(() => {
      setSeconds((s) => {
        if (s + 1 >= maxSeconds) stop();
        return s + 1;
      });
    }, 1000);
  }, [lang, maxSeconds, stop]);

  useEffect(() => stop, [stop]);
  return { state, seconds, interim, level: 0, start, stop };
}
