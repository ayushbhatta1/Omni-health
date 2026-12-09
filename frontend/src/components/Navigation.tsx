import { useEffect, useState } from 'react';
import { NavLink, Link } from 'react-router-dom';
import { currentTheme, saveTheme, watchSystemTheme, type Theme } from '../theme';

function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(currentTheme);
  useEffect(() => watchSystemTheme(setTheme), []);
  const dark = theme === 'dark';
  return (
    <button type="button" className="button button--ghost theme-toggle" aria-pressed={dark}
      onClick={() => { const next = dark ? 'light' : 'dark'; saveTheme(next); setTheme(next); }}>
      <span aria-hidden="true">{dark ? '☾' : '☀'}</span> Dark theme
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
            <li><NavLink to="/history">History</NavLink></li>
          </ul>
        </nav>
        <ThemeToggle />
      </div>
    </header>
  );
}
