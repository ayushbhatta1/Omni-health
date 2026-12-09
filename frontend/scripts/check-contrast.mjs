// Checks WCAG 2.x contrast for the colour pairs the UI uses, in both themes.
// Text pairs need 4.5:1, UI pairs (borders, focus rings, button fills) 3:1.
// Usage: node scripts/check-contrast.mjs  (exits 1 on any failure)
import { readFileSync } from 'node:fs';

const css = readFileSync(new URL('../src/styles/tokens.css', import.meta.url), 'utf8');

function block(selector) {
  const start = css.indexOf(selector + ' {');
  if (start < 0) throw new Error(`Missing ${selector} block in tokens.css`);
  const body = css.slice(start, css.indexOf('}', start));
  return Object.fromEntries([...body.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)].map(m => [m[1], m[2]]));
}

const themes = { light: block(':root'), dark: { ...block(':root'), ...block(":root[data-theme='dark']") } };

const TEXT = [
  ['text', 'bg'], ['text', 'surface'], ['text', 'surface-2'],
  ['text-muted', 'bg'], ['text-muted', 'surface'], ['text-muted', 'surface-2'],
  ['primary', 'bg'], ['primary', 'surface'], ['primary-hover', 'surface'],
  ['on-primary', 'primary'], ['on-primary', 'primary-hover'],
  ['notice-text', 'notice-surface'], ['danger', 'surface'], ['danger', 'bg'],
  ['on-danger', 'danger-surface'], ['info-text', 'info-surface'],
];
const UI = [
  ['border-strong', 'surface'], ['border-strong', 'bg'],
  ['focus', 'bg'], ['focus', 'surface'], ['focus', 'surface-2'],
  ['primary', 'surface'], ['primary', 'bg'], ['notice-border', 'notice-surface'],
  ['danger', 'surface'],
];

const luminance = hex => {
  const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map(c => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const ratio = (a, b) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};

let failures = 0;
for (const [theme, tokens] of Object.entries(themes)) {
  for (const [pairs, min, kind] of [[TEXT, 4.5, 'text'], [UI, 3, 'ui']]) {
    for (const [fg, bg] of pairs) {
      if (!tokens[fg] || !tokens[bg]) throw new Error(`${theme}: missing --${fg} or --${bg}`);
      const value = ratio(tokens[fg], tokens[bg]);
      const ok = value >= min;
      if (!ok) failures++;
      console.log(`${ok ? 'ok  ' : 'FAIL'} ${theme.padEnd(5)} ${kind.padEnd(4)} --${fg} on --${bg}: ${value.toFixed(2)}:1 (min ${min})`);
    }
  }
}
console.log(failures ? `\n${failures} pair(s) below the minimum.` : '\nAll pairs meet WCAG AA.');
process.exit(failures ? 1 : 0);
