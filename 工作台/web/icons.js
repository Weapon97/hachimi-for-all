const shapes = {
  panel: '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  wave: '<path d="M2 10v4m4-7v10m4-14v18m4-14v10m4-12v14m4-9v4"/>',
  search: '<circle cx="10.8" cy="10.8" r="7"/><path d="m16 16 5 5"/>',
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  right: '<path d="m9 6 6 6-6 6"/>',
  play: '<path stroke="none" fill="currentColor" d="M6.2 4.5Q6.2 2.6 8 3.7l12.2 7.4q1.5.9 0 1.8L8 20.3q-1.8 1.1-1.8-.8Z"/>',
  pause: '<path stroke-width="4.5" d="M8 5.5v13m8-13v13"/>',
  prev: '<path fill="currentColor" stroke-width="1.5" d="M18.5 5 8 12l10.5 7z"/><path d="M5.5 5v14" stroke-width="2.5"/>',
  next: '<path fill="currentColor" stroke-width="1.5" d="m5.5 5 10.5 7-10.5 7z"/><path d="M18.5 5v14" stroke-width="2.5"/>',
  loop: '<path d="M3 12V9a3 3 0 0 1 3-3h14l-3-3m3 3-3 3m4 3v3a3 3 0 0 1-3 3H4l3 3m-3-3 3-3"/>',
  volume: '<path d="M11 4 6 8H3v8h3l5 4ZM15 9q3 3 0 6m3-9q6 6 0 12"/>',
  mute: '<path d="M11 4 6 8H3v8h3l5 4Zm5 5 6 6m0-6-6 6"/>',
  undo: '<path d="M9 5 3 11l6 6M3 11h11q7 0 7 8"/>',
  redo: '<path d="m15 5 6 6-6 6m6-6H10q-7 0-7 8"/>',
  refresh: '<path d="M3 10a9 9 0 1 1 1 7M3 4v6h6"/>',
  download: '<path d="M12 3v12m-5-5 5 5 5-5M4 16v3q0 2 2 2h12q2 0 2-2v-3"/>',
  upload: '<path d="M12 16V4m-5 5 5-5 5 5M3 16v3q0 2 2 2h14q2 0 2-2v-3"/>',
  saved: '<path d="M6 18a5 5 0 0 1-.6-10A7 7 0 0 1 19 9a4.6 4.6 0 0 1-.5 9M8 15l3 3 5-5"/>',
  check: '<path d="m5 12 5 5L20 7"/>',
  rename: '<path d="m4 16-1 5 5-1L21 7l-4-4ZM14 6l4 4"/>',
  lock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 4v3"/>',
  unlock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0m-4 7v3"/>',
  keys: '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M9 15.5h6"/>',
  help: '<circle cx="12" cy="12" r="9.5"/><path d="M9 9a3 3 0 0 1 6 0c0 2-3 2-3 5m0 3h.1"/>',
  arrow: '<path d="M6 18 18 6M7 6h11v11"/>',
  note: '<path d="M9 17V6l12-3v12M9 10l12-3"/><ellipse cx="6" cy="17" rx="3" ry="2.5"/><ellipse cx="18" cy="15" rx="3" ry="2.5"/>',
  beat: '<path d="m3 20 5-16h8l5 16H3Zm9-5 7-11M8 16h8"/>',
  sliders:
    '<path d="M3 6h6m4 0h8M3 12h11m4 0h3M3 18h2m4 0h12"/><circle cx="11" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="7" cy="18" r="2"/>',
  headphone:
    '<path d="M3 16v-4a9 9 0 0 1 18 0v4"/><rect x="3" y="12" width="5" height="9" rx="2"/><rect x="16" y="12" width="5" height="9" rx="2"/>',
  music: '<path d="M3 6h18M3 12h10M3 18h8M20 18v-8l2 1"/><circle cx="17.4" cy="18" r="2.6"/>',
  spin: '<path d="M3 12a9 9 0 1 1 9 9"/>',
  github:
    '<path fill="currentColor" stroke="none" d="M12 1a11 11 0 0 0-3.48 21.44c.55.1.75-.24.75-.53v-2.06c-3.06.66-3.7-1.29-3.7-1.29-.5-1.27-1.22-1.6-1.22-1.6-1-.68.08-.67.08-.67 1.1.08 1.68 1.13 1.68 1.13.98 1.68 2.57 1.19 3.2.91.1-.72.38-1.2.7-1.48-2.44-.28-5.01-1.22-5.01-5.44 0-1.2.43-2.18 1.13-2.95-.11-.28-.49-1.4.11-2.92 0 0 .93-.3 3.03 1.12a10.5 10.5 0 0 1 5.52 0c2.1-1.42 3.03-1.12 3.03-1.12.6 1.52.22 2.64.11 2.92a4.24 4.24 0 0 1 1.13 2.95c0 4.23-2.58 5.16-5.03 5.43.4.35.75 1.01.75 2.04v3.03c0 .29.2.64.76.53A11 11 0 0 0 12 1Z"/>',
}
export function icon(key, size = 18) {
  return (
    '<svg class="ic ' +
    key +
    '" aria-hidden="true" width="' +
    size +
    '" height="' +
    size +
    '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
    shapes[key] +
    '</svg>'
  )
}
