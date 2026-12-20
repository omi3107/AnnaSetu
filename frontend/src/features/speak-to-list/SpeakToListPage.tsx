import { useContext, useEffect, useRef, useState } from 'react';
import { MAX_PHOTOS } from './types';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { Icon } from '../../design';
import { FollowUpPanel } from './FollowUpPanel';
import { ListingsApiContext } from './listingsApi';
import type { Intake } from './types';
import { useRecorder } from './useRecorder';
import { useSpeech } from './useSpeech';
import './speakToList.css';

const SPEECH_LANG_KEY = 'as.speechLang';

const MAX_SECONDS = 120; // backend config intake.json maxRecordingSeconds
/** D111: speech is turned into text in the browser; audio upload + Transcribe only if switched on. */
const voiceUpload = () => import.meta.env.VITE_VOICE_UPLOAD === 'on';
const MAX_ROUNDS = 5; // backend config intake.json maxRounds (D100)
const POLL_MS = 1500;

type Phase = 'idle' | 'uploading' | 'uploadFailed' | 'processing' | 'asking' | 'error';

function mmss(s: number) {
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

/** Spec: docs/specs/speak-to-list.md. Speak or type → AI fills the form; "Fill in myself" always works. */
export function SpeakToListPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const listings = useContext(ListingsApiContext);
  const [listingId, setListingId] = useState<string | null>(null);
  const [phase, setPhase] = useState<Phase>('idle');
  const [intake, setIntake] = useState<Intake | null>(null);
  const [typing, setTyping] = useState(false);
  const [text, setText] = useState('');
  const [creating, setCreating] = useState(false);
  const [createFailed, setCreateFailed] = useState(false);
  const lastBlob = useRef<Blob | null>(null);
  const lastText = useRef<string | null>(null);
  const upload = useRef<AbortController | null>(null);
  const [photos, setPhotos] = useState<{ key: string; url: string }[]>([]);
  const [photoState, setPhotoState] = useState<'idle' | 'uploading' | 'failed'>('idle');

  async function draftId(): Promise<string> {
    if (listingId) return listingId;
    const listing = await listings.create();
    setListingId(listing.listingId);
    return listing.listingId;
  }

  async function sendText(words: string) {
    lastText.current = words;
    lastBlob.current = null;
    setPhase('processing');
    try {
      const id = await draftId();
      setIntake((await listings.turn(id, { text: words })).intake);
    } catch {
      setPhase('error');
    }
  }

  async function sendRecording(blob: Blob) {
    lastBlob.current = blob;
    setPhase('uploading');
    const controller = new AbortController();
    upload.current = controller;
    let key: string;
    try {
      const id = await draftId();
      key = await listings.uploadAudio(id, blob, controller.signal);
      if (controller.signal.aborted) return;
      setPhase('processing');
      setIntake((await listings.turn(id, { audioKey: key })).intake);
    } catch {
      if (controller.signal.aborted) return;
      setPhase((p) => (p === 'uploading' ? 'uploadFailed' : 'error'));
    }
  }

  /** Resend the last Turn (same words or same recording). */
  function tryAgain() {
    if (lastBlob.current) void sendRecording(lastBlob.current);
    else if (lastText.current) void sendText(lastText.current);
    else setPhase('idle');
  }

  function cancelUpload() {
    upload.current?.abort();
    setPhase('idle');
  }

  /** 1–5 photos for the AI and the Site; compressed and uploaded, then saved on the draft. */
  async function addPhotos(files: FileList | null) {
    const chosen = Array.from(files ?? []).slice(0, MAX_PHOTOS - photos.length);
    if (!chosen.length) return;
    setPhotoState('uploading');
    try {
      const id = await draftId();
      const added = [];
      for (const file of chosen) added.push({ key: await listings.uploadPhoto(id, file), url: URL.createObjectURL(file) });
      const next = [...photos, ...added];
      await listings.patch(id, { photoKeys: next.map((p) => p.key) });
      setPhotos(next);
      setPhotoState('idle');
    } catch {
      setPhotoState('failed');
    }
  }

  const audioRecorder = useRecorder(MAX_SECONDS, (blob) => void sendRecording(blob));
  // The language the donor speaks is separate from the app language: Hindi/Hinglish
  // speech through an English recogniser comes out garbled. Default Hindi (it also
  // understands English words); the choice is remembered on this device.
  const [speechLang, setSpeechLang] = useState<'hi' | 'en'>(() => (localStorage.getItem(SPEECH_LANG_KEY) === 'en' ? 'en' : 'hi'));
  const chooseSpeechLang = (l: 'hi' | 'en') => {
    setSpeechLang(l);
    localStorage.setItem(SPEECH_LANG_KEY, l);
  };
  const speech = useSpeech(speechLang, MAX_SECONDS, (words) => void sendText(words));
  const VOICE_UPLOAD = voiceUpload();
  const recorder = VOICE_UPLOAD ? audioRecorder : speech;
  const noMic = !VOICE_UPLOAD && speech.state === 'unsupported';

  useEffect(() => {
    if (phase !== 'processing' || !listingId) return;
    const timer = setInterval(async () => {
      try {
        const { listing } = await listings.get(listingId);
        const now = listing.intake;
        if (!now) return;
        setIntake(now);
        if (now.status === 'REVIEW') navigate(`/list/${listingId}`);
        else if (now.status === 'ASKING') setPhase('asking');
        else if (now.status === 'ERROR') setPhase('error');
      } catch {
        /* keep polling; a network blip is not an error */
      }
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [phase, listingId, listings, navigate]);

  async function fillInMyself() {
    setCreating(true);
    try {
      navigate(`/list/${await draftId()}`);
    } catch {
      setCreateFailed(true);
      setCreating(false);
    }
  }

  async function skip() {
    if (!listingId) return;
    await listings.skip(listingId).catch(() => undefined);
    navigate(`/list/${listingId}`);
  }

  const transcript = [...(intake?.turns ?? [])].reverse().find((x) => x.transcript)?.transcript;
  const busy = phase === 'processing' || phase === 'uploading' || recorder.state === 'recording';

  const typeBox = (
    <form
      className="stl-type"
      onSubmit={(e) => {
        e.preventDefault();
        if (text.trim()) void sendText(text.trim());
      }}
    >
      <label>
        {t('voice.typeLabel')}
        <textarea value={text} maxLength={1000} placeholder={t('voice.typeHint')} onChange={(e) => setText(e.target.value)} />
      </label>
      <button type="submit" className="stl-primary" disabled={busy || !text.trim()}>
        {t('voice.send')}
      </button>
    </form>
  );

  return (
    <section className="stl-page">
      <h1>{t('pages.speakToList.title')}</h1>

      <fieldset className="stl-photos" disabled={busy}>
        <legend>{t('voice.photos.label', { n: photos.length, max: MAX_PHOTOS })}</legend>
        {photos.map((p, i) => (
          <img key={p.key} src={p.url} alt={t('voice.photos.alt', { n: i + 1 })} width={72} height={72} />
        ))}
        {photos.length < MAX_PHOTOS && (
          <label className="stl-photo-add">
            <Icon name="camera" />
            {photoState === 'uploading' ? t('listing.photos.uploading') : t('voice.photos.add')}
            <input
              type="file"
              accept="image/*"
              capture="environment"
              multiple
              hidden
              disabled={photoState === 'uploading'}
              onChange={(e) => void addPhotos(e.target.files)}
            />
          </label>
        )}
        {photos.length === 0 && <p className="stl-gap">{t('voice.photos.required')}</p>}
        {photoState === 'failed' && <p role="alert">{t('voice.photos.failed')}</p>}
      </fieldset>

      {recorder.state === 'recording' ? (
        <div className="stl-recording" role="status">
          <span>{t('voice.recording', { time: mmss(recorder.seconds), max: mmss(MAX_SECONDS) })}</span>
          {VOICE_UPLOAD ? (
            <meter className="stl-level" min={0} max={1} value={recorder.level} aria-label={t('voice.level')} />
          ) : (
            <span className="stl-transcript" aria-live="polite">
              {speech.interim || t('voice.listening')}
            </span>
          )}
          <button type="button" className="stl-primary" onClick={recorder.stop}>
            {t('voice.stop')}
          </button>
        </div>
      ) : phase === 'asking' && intake?.question ? (
        <FollowUpPanel
          question={intake.question}
          maxRounds={MAX_ROUNDS}
          busy={busy}
          micDenied={recorder.state === 'denied' || noMic}
          onAnswer={(a) => void sendText(a)}
          onRecord={() => void recorder.start()}
          onSkip={() => void skip()}
        />
      ) : (
        (phase === 'idle' || phase === 'error') && (
          <>
            {!VOICE_UPLOAD && !noMic && (
              <div className="stl-langs" role="radiogroup" aria-label={t('voice.speechLang')}>
                {(['hi', 'en'] as const).map((l) => (
                  <button key={l} type="button" role="radio" aria-checked={speechLang === l} className={speechLang === l ? 'is-on' : ''} onClick={() => chooseSpeechLang(l)}>
                    {t(`voice.speechLangs.${l}`)}
                  </button>
                ))}
              </div>
            )}
            {noMic ? (
              <p role="status">{t('voice.noSpeech')}</p>
            ) : (
              <button type="button" className="stl-mic" disabled={busy} onClick={() => void recorder.start()}>
                <span className="stl-mic__dot">
                  <Icon name="mic" />
                </span>
                {t('voice.speak')}
              </button>
            )}
            {recorder.state === 'denied' && <p role="alert">{t('voice.micDenied')}</p>}
            {typing || noMic || recorder.state === 'denied' ? (
              typeBox
            ) : (
              <button type="button" onClick={() => setTyping(true)}>
                {t('voice.typeInstead')}
              </button>
            )}
          </>
        )
      )}

      {phase === 'uploading' && (
        <p role="status">
          {t('voice.step.uploading')}{' '}
          <button type="button" onClick={cancelUpload}>
            {t('voice.cancel')}
          </button>
        </p>
      )}
      {phase === 'uploadFailed' && (
        <p role="alert">
          {t('voice.uploadFailed')}{' '}
          <button type="button" onClick={() => lastBlob.current && void sendRecording(lastBlob.current)}>
            {t('voice.retry')}
          </button>
        </p>
      )}
      {phase === 'processing' && (
        <p role="status">{intake?.stage === 'TRANSCRIBING' ? t('voice.step.transcribing') : t('voice.step.filling')}</p>
      )}
      {transcript && (
        <p className="stl-transcript">
          {t('voice.heard')} “{transcript}”
        </p>
      )}
      {phase === 'error' && (
        <p role="alert">
          {intake?.error?.stage === 'TRANSCRIBING' ? t('voice.error.transcribe') : t('voice.error.ai')}{' '}
          <button type="button" onClick={tryAgain}>
            {t('voice.tryAgain')}
          </button>
        </p>
      )}

      <button type="button" disabled={creating} onClick={() => void fillInMyself()}>
        {t('listing.fillInMyself')}
      </button>
      {createFailed && <p role="alert">{t('listing.createFailed')}</p>}
    </section>
  );
}
