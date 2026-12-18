import 'i18next';
import type en from './locales/en.json';

// Typed keys: a misspelt key fails `tsc`. English is the reference locale.
declare module 'i18next' {
  interface CustomTypeOptions {
    defaultNS: 'translation';
    resources: { translation: typeof en };
    returnNull: false;
  }
}
