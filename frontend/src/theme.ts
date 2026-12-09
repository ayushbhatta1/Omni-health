// Light/dark theme: follows prefers-color-scheme until the user picks one,
// then the choice is kept in localStorage. index.html applies it before first paint.
export type Theme = 'light' | 'dark';
const KEY = 'omni-theme';
const query = () => window.matchMedia('(prefers-color-scheme: dark)');

export function storedTheme(): Theme | null {
  try {
    const value = localStorage.getItem(KEY);
    return value === 'light' || value === 'dark' ? value : null;
  } catch {
    return null;
  }
}

export function currentTheme(): Theme {
  return storedTheme() ?? (query().matches ? 'dark' : 'light');
}

export function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
}

export function saveTheme(theme: Theme) {
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    // Storage can be unavailable (private mode); the choice then lasts for this page only
  }
  applyTheme(theme);
}

/** Follow system changes while the user hasn't chosen a theme. */
export function watchSystemTheme(onChange: (theme: Theme) => void) {
  const media = query();
  const listener = () => {
    if (!storedTheme()) {
      const theme = media.matches ? 'dark' : 'light';
      applyTheme(theme);
      onChange(theme);
    }
  };
  media.addEventListener('change', listener);
  return () => media.removeEventListener('change', listener);
}
