/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_WS_URL?: string;
  readonly VITE_COGNITO_CLIENT_ID?: string;
  readonly VITE_COGNITO_REGION?: string;
  readonly VITE_MAP_STYLE_URL?: string;
  /** 'on' = record audio + server Transcribe; default is browser speech-to-text (D111). */
  readonly VITE_VOICE_UPLOAD?: string;
  /** Web Push VAPID public key (base64url); unset = push off (D90). */
  readonly VITE_VAPID_PUBLIC_KEY?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
