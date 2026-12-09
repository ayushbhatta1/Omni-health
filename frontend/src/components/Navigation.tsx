import { useEffect, useState } from 'react';
import { NavLink, Link } from 'react-router-dom';
import { currentTheme, saveTheme, watchSystemTheme, type Theme } from '../theme';

function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(currentTheme);
  useEffect(() => watchSystemTheme(setTheme), []);
  const dark = theme === 'dark';
  const next = dark ? 'light' : 'dark';
  return (
    <button type="button" className="button button--ghost theme-toggle"
      onClick={() => { saveTheme(next); setTheme(next); }}>
      <svg aria-hidden="true" focusable="false" width="18" height="18" viewBox="0 0 24 24" fill="none"
        stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        {dark ? (
          <>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
          </>
        ) : (
          <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
        )}
      </svg>
      Switch to {next} theme
    </button>
  );
}

export function Navigation() {
  return (
    <header className="site-header">
      <div className="container site-header__inner">
        <Link to="/" className="brand">Omni Health Lab</Link>
        <nav aria-label="Main">
          <ul className="nav-list">
            <li><NavLink to="/" end>Home</NavLink></li>
            <li><NavLink to="/analysis">Analysis</NavLink></li>
          </ul>
        </nav>
        <ThemeToggle />
      </div>
    </header>
  );
}
