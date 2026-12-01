/**
 * Browser speech synthesis. Optional by design: when the device has no voice,
 * the written guidance stays the only source of truth and the UI says so.
 */

import { speechLang } from "./i18n.js";
import { store } from "./api.js";

export const voiceSupport = {
  get supported() {
    return typeof window !== "undefined" && "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
  },
  get hasVoice() {
    if (!this.supported) return false;
    return (window.speechSynthesis.getVoices() || []).length > 0;
  },
};

export function speak(text, lang = store.lang, { force = false } = {}) {
  if (!voiceSupport.supported || !text) return false;
  if (!force && !store.voiceOn) return false;
  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = speechLang(lang);
    utterance.rate = 0.92;
    const voices = window.speechSynthesis.getVoices() || [];
    const exact = voices.find((v) => v.lang && v.lang.toLowerCase() === utterance.lang.toLowerCase());
    if (exact) utterance.voice = exact;
    window.speechSynthesis.speak(utterance);
    return true;
  } catch {
    return false;
  }
}

export function stopSpeaking() {
  if (voiceSupport.supported) {
    try {
      window.speechSynthesis.cancel();
    } catch {
      /* nothing to cancel */
    }
  }
}
