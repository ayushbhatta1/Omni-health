import express from 'express';
import { createHash } from 'crypto';
import { readFileSync, statSync } from 'fs';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

const app = express();
const port = process.env.PORT || 3000;

// CSP for the built app: its own scripts and styles, the inline theme script in
// index.html (allowed by hash, recomputed whenever the built file changes), and fetches
// to the API. API_ORIGIN must match the VITE_API_URL the app was built with; a relative
// value (for example /api) means the API is on this origin.
const apiUrl = process.env.API_ORIGIN || process.env.VITE_API_URL || 'http://localhost:8000';
const parsedApi = new URL(apiUrl, 'http://localhost');
const apiSource = /^[a-z][a-z\d+.-]*:/i.test(apiUrl) ? parsedApi.origin
  : apiUrl.startsWith('//') ? parsedApi.host // protocol-relative: same scheme as the page
  : null; // relative path: covered by 'self'
const indexHtml = join(__dirname, 'dist', 'index.html');

let cached = { mtime: null, csp: '' };

function inlineScriptHashes() {
  try {
    const html = readFileSync(indexHtml, 'utf8');
    return [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)]
      .map((m) => `'sha256-${createHash('sha256').update(m[1]).digest('base64')}'`);
  } catch {
    return []; // not built yet
  }
}

function currentCsp() {
  let mtime = null;
  try {
    mtime = statSync(indexHtml).mtimeMs;
  } catch {
    // not built yet
  }
  if (mtime !== cached.mtime || !cached.csp) {
    cached = {
      mtime,
      csp: [
        "default-src 'self'",
        `script-src 'self' ${inlineScriptHashes().join(' ')}`.trim(),
        "style-src 'self'",
        "img-src 'self' data:",
        "font-src 'self'",
        `connect-src 'self'${apiSource ? ' ' + apiSource : ''}`,
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
      ].join('; '),
    };
  }
  return cached.csp;
}

app.disable('x-powered-by');
app.use((req, res, next) => {
  res.setHeader('Content-Security-Policy', currentCsp());
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('X-Frame-Options', 'DENY');
  res.setHeader('Referrer-Policy', 'no-referrer');
  next();
});

// Middleware
app.use(express.json());

// Logging middleware
app.use((req, res, next) => {
  console.log(`${req.method} ${req.url}`);
  next();
});

// Serve static files from the dist directory
app.use(express.static(join(__dirname, 'dist')));

// Routes
app.get('/api/health', (req, res) => {
  res.json({ status: 'ok', message: 'Server is running' });
});

// Missing files and API paths get a plain 404; only navigation-style paths
// (no file extension in the last segment) fall back to the React app.
app.use((req, res, next) => {
  const lastSegment = req.path.split('/').pop();
  if (/^\/(assets|api)(\/|$)/.test(req.path) || lastSegment.includes('.')) {
    res.status(404).type('text/plain').send('Not Found');
    return;
  }
  next();
});

// Serve the React app for all other routes
app.get('*', (req, res) => {
  console.log('Serving index.html for:', req.url);
  res.sendFile(join(__dirname, 'dist', 'index.html'));
});

// Start server
app.listen(port, () => {
  console.log(`Server is running on port ${port}`);
  console.log(`Static files being served from: ${join(__dirname, 'dist')}`);
});
