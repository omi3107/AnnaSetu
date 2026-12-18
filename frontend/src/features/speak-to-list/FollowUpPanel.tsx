import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { Intake } from './types';

interface Props {
  question: NonNullable<Intake['question']>;
  maxRounds: number;
  busy: boolean;
  micDenied?: boolean;
  onAnswer: (text: string) => void;
  onRecord: () => void;
  onSkip: () => void;
}

/** One Follow-up Question as text and voice; autoplays once, replay and mute (D32, D66). */
export function FollowUpPanel({ question, maxRounds, busy, micDenied, onAnswer, onRecord, onSkip }: Props) {
  const { t } = useTranslation();
  const audio = useRef<HTMLAudioElement>(null);
  const [blocked, setBlocked] = useState(false);
  const [muted, setMuted] = useState(false);
  const [answer, setAnswer] = useState('');
  const [progress, setProgress] = useState<number | null>(null);

  useEffect(() => {
    setBlocked(false);
    const el = audio.current;
    if (!el || !question.audioUrl) return;
    el.play()?.catch(() => setBlocked(true));
  }, [question.audioUrl, question.round]);

  function play() {
    setBlocked(false);
    void audio.current?.play()?.catch(() => setBlocked(true));
  }

  return (
    <section className="stl-followup" aria-live="polite">
      <p className="stl-round">{t('voice.round', { n: question.round, max: maxRounds })}</p>
      <p className="stl-question">{question.text}</p>
      {question.audioUrl && (
        <div className="stl-audio">
          <audio
            ref={audio}
            src={question.audioUrl}
            muted={muted}
            onTimeUpdate={(e) => {
              const el = e.currentTarget;
              setProgress(el.duration ? el.currentTime / el.duration : null);
            }}
            onEnded={() => setProgress(null)}
          />
          {progress !== null && <progress max={1} value={progress} aria-label={t('voice.playing')} />}
          <button type="button" onClick={play}>
            {blocked ? t('voice.play') : t('voice.replay')}
          </button>
          <button type="button" aria-pressed={muted} onClick={() => setMuted((m) => !m)}>
            {muted ? t('voice.unmute') : t('voice.mute')}
          </button>
        </div>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (answer.trim()) onAnswer(answer.trim());
        }}
      >
        <label>
          {t('voice.answer')}
          <input value={answer} maxLength={1000} onChange={(e) => setAnswer(e.target.value)} />
        </label>
        <button type="submit" disabled={busy || !answer.trim()}>
          {t('voice.send')}
        </button>
      </form>
      <button type="button" disabled={busy || micDenied} onClick={onRecord}>
        {t('voice.speakAnswer')}
      </button>
      {micDenied && <p role="alert">{t('voice.micDenied')}</p>}
      <button type="button" disabled={busy} onClick={onSkip}>
        {t('voice.skip')}
      </button>
    </section>
  );
}
