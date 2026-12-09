import express from 'express';
import { createHash } from 'crypto';
import { readFileSync } from 'fs';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

const app = express();
const port = process.env.PORT || 3000;

// CSP for the built app: its own scripts and styles, the inline theme script in
// index.html (allowed by hash, computed from the built file), and fetches to the API.
// API_ORIGIN must match the VITE_API_URL the app was built with.
const apiOrigin = new URL(process.env.API_ORIGIN || process.env.VITE_API_URL || 'http://localhost:8000').origin;

function inlineScriptHashes() {
  try {
    const html = readFileSync(join(__dirname, 'dist', 'index.html'), 'utf8');
    return [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)]
      .map((m) => `'sha256-${createHash('sha256').update(m[1]).digest('base64')}'`);
  } catch {
    return []; // not built yet
  }
}

const csp = [
  "default-src 'self'",
  `script-src 'self' ${inlineScriptHashes().join(' ')}`.trim(),
  "style-src 'self'",
  "img-src 'self' data:",
  "font-src 'self'",
  `connect-src 'self' ${apiOrigin}`,
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join('; ');

app.disable('x-powered-by');
app.use((req, res, next) => {
  res.setHeader('Content-Security-Policy', csp);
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

app.get('/test', (req, res) => {
  res.send('<h1>Backend Server is Alive 🚀</h1>');
});

// Serve static files from the dist directory
app.use(express.static(join(__dirname, 'dist')));

// Routes
app.get('/api/health', (req, res) => {
  res.json({ status: 'ok', message: 'Server is running' });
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
