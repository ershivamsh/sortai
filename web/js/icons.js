/**
 * Inline icon set. One family, 24px grid, 1.75 stroke, currentColor.
 * Every colour-coded crate pairs its swatch with one of these icons plus text.
 */

const PATHS = {
  logo:
    '<path d="M4 9.5 12 4l8 5.5V19a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1Z"/><path d="M9 20v-5h6v5"/><path d="M12 4v4"/>',
  home: '<path d="M4 11.2 12 4l8 7.2"/><path d="M6 10v9a1 1 0 0 0 1 1h10a1 1 0 0 0 1-1v-9"/><path d="M10 20v-5h4v5"/>',
  scan: '<path d="M4 8.5A2.5 2.5 0 0 1 6.5 6h1L9 4.5h6L16.5 6h1A2.5 2.5 0 0 1 20 8.5v8A2.5 2.5 0 0 1 17.5 19h-11A2.5 2.5 0 0 1 4 16.5Z"/><circle cx="12" cy="12.5" r="3.2"/>',
  crates: '<path d="M3.5 8 12 3.5 20.5 8v8L12 20.5 3.5 16Z"/><path d="M3.5 8 12 12.5 20.5 8"/><path d="M12 12.5v8"/>',
  settings: '<path d="M4 7h10"/><path d="M18 7h2"/><circle cx="16" cy="7" r="2"/><path d="M4 17h2"/><path d="M10 17h10"/><circle cx="8" cy="17" r="2"/>',
  dashboard: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/>',
  board: '<rect x="6.5" y="6.5" width="11" height="11" rx="2"/><path d="M10 3.5v3M14 3.5v3M10 17.5v3M14 17.5v3M3.5 10h3M3.5 14h3M17.5 10h3M17.5 14h3"/><rect x="10" y="10" width="4" height="4" rx="1"/>',
  battery: '<rect x="3" y="7" width="15" height="10" rx="2"/><path d="M21 10.5v3"/><path d="M6.5 10.5v3M10 10.5v3M13.5 10.5v3"/>',
  motor: '<circle cx="12" cy="12" r="7.5"/><circle cx="12" cy="12" r="2.6"/><path d="M12 4.5v3M12 16.5v3M4.5 12h3M16.5 12h3"/>',
  cable: '<path d="M4 6.5h4a4 4 0 0 1 4 4v3a4 4 0 0 0 4 4h4"/><path d="M4 6.5v3M20 17.5v-3"/>',
  display: '<rect x="3" y="4.5" width="18" height="12" rx="2"/><path d="M12 16.5v3M8.5 20h7"/>',
  glass: '<path d="M9 3.5h6"/><path d="M10 3.5v4.2L7.6 13a4.5 4.5 0 0 0 4 6.5h.8a4.5 4.5 0 0 0 4-6.5L14 7.7V3.5"/><path d="M8.8 13h6.4"/>',
  question: '<circle cx="12" cy="12" r="8.5"/><path d="M9.8 9.4a2.4 2.4 0 1 1 3.4 2.2c-.8.5-1.2 1-1.2 1.9"/><path d="M12 17.2v.1"/>',
  alert: '<path d="M12 4 2.8 20h18.4Z"/><path d="M12 9.5v4.5"/><path d="M12 17.4v.1"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7"/>',
  x: '<path d="m6 6 12 12M18 6 6 18"/>',
  chevron: '<path d="m9.5 5.5 7 6.5-7 6.5"/>',
  back: '<path d="M19 12H5"/><path d="m11 6-6 6 6 6"/>',
  user: '<circle cx="12" cy="8.5" r="3.8"/><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0"/>',
  users: '<circle cx="9" cy="8.5" r="3.4"/><path d="M2.8 20a6.2 6.2 0 0 1 12.4 0"/><path d="M16.4 5.4a3.4 3.4 0 0 1 0 6.2"/><path d="M18 14.4a6.2 6.2 0 0 1 3.2 5.6"/>',
  inbox: '<path d="M3.5 12.5h4l1.5 2.5h6l1.5-2.5h4"/><path d="M4.8 5.5h14.4l1.3 7v5a1.5 1.5 0 0 1-1.5 1.5H5a1.5 1.5 0 0 1-1.5-1.5v-5Z"/>',
  market: '<path d="M4 9.5V19a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1V9.5"/><path d="M4 9.5 5.4 4.5h13.2L20 9.5"/><path d="M4 9.5a2 2 0 0 0 4 0 2 2 0 0 0 4 0 2 2 0 0 0 4 0 2 2 0 0 0 4 0"/><path d="M9.5 20v-5h5v5"/>',
  rupee: '<path d="M7 4.5h10"/><path d="M7 9h10"/><path d="M13.5 4.5c2.6 0 3.5 1.6 3.5 3.2s-1.2 3.3-4 3.3H7l7.5 9"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5v5l3 1.8"/>',
  shield: '<path d="M12 3.5 19 6v5.5c0 4.4-3 7.3-7 9-4-1.7-7-4.6-7-9V6Z"/><path d="m9 12 2.2 2.2L15.4 10"/>',
  refresh: '<path d="M20 11.5a8 8 0 1 0-2.3 5.6"/><path d="M20 5.5v6h-6"/>',
  gallery: '<rect x="3" y="4.5" width="18" height="15" rx="2"/><circle cx="8.5" cy="10" r="1.6"/><path d="m4.5 17.5 5-5 4 4 2.5-2.5 3.5 3.5"/>',
  trash: '<path d="M4 7h16"/><path d="M9.5 7V4.8h5V7"/><path d="M6.5 7l.9 12.2a1.5 1.5 0 0 0 1.5 1.3h6.2a1.5 1.5 0 0 0 1.5-1.3L17.5 7"/><path d="M10 11v6M14 11v6"/>',
  speaker: '<path d="M4 9.5h3L12 5.5v13L7 14.5H4Z"/><path d="M15.5 9a4 4 0 0 1 0 6"/><path d="M18 6.5a7.5 7.5 0 0 1 0 11"/>',
  logout: '<path d="M14 4.5H6.5A1.5 1.5 0 0 0 5 6v12a1.5 1.5 0 0 0 1.5 1.5H14"/><path d="M11 12h9"/><path d="m16.5 8 4 4-4 4"/>',
  globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17"/><path d="M12 3.5c2.4 2.3 3.6 5.2 3.6 8.5S14.4 18.2 12 20.5c-2.4-2.3-3.6-5.2-3.6-8.5S9.6 5.8 12 3.5Z"/>',
  building: '<path d="M4.5 20.5V5a1.5 1.5 0 0 1 1.5-1.5h8A1.5 1.5 0 0 1 15.5 5v15.5"/><path d="M15.5 9h3.2a1.3 1.3 0 0 1 1.3 1.3v10.2"/><path d="M8 7.5h1M11 7.5h1M8 11h1M11 11h1M8 14.5h1M11 14.5h1"/><path d="M10 20.5v-3h2v3"/>',
  activity: '<path d="M3 12h4l2.5-6.5L14 18l2.5-6H21"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  wifi_off: '<path d="m3 3 18 18"/><path d="M8.6 15.5a5 5 0 0 1 6.8 0"/><path d="M5.4 12.1a10 10 0 0 1 3-1.8"/><path d="M12 19.4v.1"/><path d="M15.6 8.4a10 10 0 0 0-9.2-1.2"/><path d="M18.6 12.1a10 10 0 0 0-1.4-1"/>',
  camera_off: '<path d="m3 3 18 18"/><path d="M10.5 5.5h5L17 7h.5A2.5 2.5 0 0 1 20 9.5v8"/><path d="M16.7 16.7A3.2 3.2 0 0 1 12 15.7a3.2 3.2 0 0 1-3.2-3.2"/><path d="M6.2 6.4 5 7H4.5A2.5 2.5 0 0 0 2 9.5v7A2.5 2.5 0 0 0 4.5 19h11"/>',
  scale: '<path d="M12 4v16"/><path d="M6 20h12"/><path d="M4 8h16"/><path d="M7 8l-3 6h6Z"/><path d="M17 8l-3 6h6Z"/>',
};

export function icon(name, size = 20) {
  const path = PATHS[name] || PATHS.question;
  return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${path}</svg>`;
}

export const CATEGORY_ICONS = {
  board: "board",
  battery: "battery",
  motor: "motor",
  cable: "cable",
  display: "display",
  glass: "glass",
  question: "question",
};

export function categoryIcon(category, size = 20) {
  return icon(CATEGORY_ICONS[category?.icon_key] || "question", size);
}
