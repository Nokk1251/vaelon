import type { Strings } from "./i18n";

/** The errors mic.ts and live.ts raise in the browser are written in English (they are also log text). Show them in
 * the interface language (#69). Messages that come from the core are already translated there and pass through. */
const KEYS: Record<string, keyof Strings> = {
  "This window cannot use the microphone.": "errMicWindow",
  "Microphone access was blocked. Allow it in Windows Settings > Privacy & security > Microphone.": "errMicBlocked",
  "I did not hear anything.": "errMicSilence",
  "The live bridge could not prove it is Vaelon. Restart Vaelon.": "errLiveProof",
  "Live stopped.": "errLiveStopped",
  "Cannot reach the live bridge. Restart Vaelon.": "errLiveBridge",
  "The access key was rejected.": "errLiveKey",
};

export function clientError(msg: string, t: Strings): string {
  const key = Object.hasOwn(KEYS, msg) ? KEYS[msg] : undefined;
  return key ? String(t[key]) : msg;
}
