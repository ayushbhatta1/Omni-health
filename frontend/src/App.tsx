import { lazy, Suspense } from 'react';
import { Routes, Route } from 'react-router-dom';
import { ResearchAccess } from './components/ResearchAccess';
import { Navigation } from './components/Navigation';
import { Loading } from './components/StatusMessage';
import { useOnline } from './hooks/useOnline';
import { Home } from './pages/Home';
import { usePageHeading } from './hooks/usePageHeading';

const Analysis = lazy(() => import('./pages/Analysis'));

function NotFound() {
  const heading = usePageHeading('Page not found');
  return <div className="container page"><h1 tabIndex={-1} ref={heading}>Page not found</h1></div>;
}

export default function App() {
  const online = useOnline();
  return (
    <>
      <a className="skip-link" href="#main">Skip to main content</a>
      <Navigation />
      {!online && (
        <div className="offline-banner" role="status">
          <div className="container">You are offline. Analysis needs a connection to the API.</div>
        </div>
      )}
      <main id="main" tabIndex={-1}>
        <Suspense fallback={<div className="container page"><Loading label="Loading page" /></div>}>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/analysis" element={<ResearchAccess><Analysis /></ResearchAccess>} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </Suspense>
      </main>
      <footer className="site-footer">
        <div className="container">
          Research prototype. Not a medical device and not a diagnosis. In an emergency call your local
          emergency number (911 in the US); for suicidal thoughts call or text 988 (US).
        </div>
      </footer>
    </>
  );
}
