import { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';

let lastPath: string | null = null;

/** Sets document.title and, after client-side navigation, moves focus to the page h1. */
export function usePageHeading(title: string) {
  const heading = useRef<HTMLHeadingElement>(null);
  const { pathname } = useLocation();
  useEffect(() => {
    document.title = `${title} · Omni Health Lab`;
    // Leave focus alone on the first page load and when only the query string changes
    if (lastPath !== null && lastPath !== pathname) heading.current?.focus();
    lastPath = pathname;
  }, [title, pathname]);
  return heading;
}
