import { createHash } from 'node:crypto';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import react from '@vitejs/plugin-react';
import { build, defineConfig, type Plugin } from 'vite';

const outDir = join(import.meta.dirname, '../app/static');
const publicDir = join(import.meta.dirname, 'public');

// The same policy as app/main.py, so a page that breaks it fails here before it goes live.
const policy = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self' data:",
  "media-src 'self' blob:",
  "connect-src 'self'",
  "worker-src 'self'",
  "manifest-src 'self'",
  "object-src 'none'",
  "base-uri 'none'",
  "frame-ancestors 'none'",
  "form-action 'self'",
].join('; ');

/** Builds /sw.js after the app, with the list of files it keeps for offline use. */
function serviceWorker(): Plugin {
  return {
    name: 'service-worker',
    apply: 'build',
    async writeBundle(_, bundle) {
      const extra = readdirSync(publicDir, { recursive: true, withFileTypes: true })
        .filter((file) => file.isFile())
        .map((file) =>
          join(file.parentPath, file.name)
            .slice(publicDir.length + 1)
            .replaceAll('\\', '/'),
        );
      const names = [...Object.keys(bundle), ...extra].filter((name) => name !== 'index.html').sort();
      const hash = createHash('sha256').update(readFileSync(join(import.meta.dirname, 'src/sw/sw.ts')));
      for (const name of ['index.html', ...names]) hash.update(name).update(readFileSync(join(outDir, name)));
      await build({
        configFile: false,
        publicDir: false,
        logLevel: 'warn',
        define: {
          __FILES__: JSON.stringify(names.map((name) => `/${name}`)),
          __VERSION__: JSON.stringify(hash.digest('hex').slice(0, 12)),
        },
        build: {
          outDir,
          emptyOutDir: false,
          modulePreload: false,
          rolldownOptions: {
            input: join(import.meta.dirname, 'src/sw/sw.ts'),
            output: { format: 'iife', entryFileNames: 'sw.js' },
          },
        },
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), serviceWorker()],
  build: { outDir, emptyOutDir: true, assetsInlineLimit: 0, reportCompressedSize: true },
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8010', '/podcast': 'http://localhost:8010' },
  },
  preview: {
    port: 4173,
    strictPort: true,
    // The strictest referrer policy, so tests fail if a request leans on the page's own.
    headers: { 'Content-Security-Policy': policy, 'Referrer-Policy': 'no-referrer' },
  },
});
