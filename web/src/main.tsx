import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './app.tsx';
import { load } from './lib/load.ts';
import { startOutbox } from './lib/outbox.ts';
import { startServiceWorker } from './lib/pwa.ts';
import { startRouter } from './lib/router.tsx';
import './styles/base.css';
import './styles/parts.css';
import './player/player.css';
import './edition/edition.css';

// Ask for the first screen's data before anything is drawn.
void load('/api/me');
if (location.pathname === '/' && !location.search) void load('/api/today');

startRouter();
startOutbox();
startServiceWorker();

const root = document.getElementById('root');
if (root) {
  createRoot(root).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
