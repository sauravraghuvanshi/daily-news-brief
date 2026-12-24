import { store } from './store.ts';

/** True once the server says nobody is signed in. The whole app then shows one message. */
export const signedOut = store(false);

/** True while requests aren't getting through. */
export const offline = store(!navigator.onLine);
addEventListener('offline', () => offline.set(true));
addEventListener('online', () => offline.set(false));

/** When Today is a copy saved on this device, the time it was saved. Otherwise empty. */
export const savedCopy = store('');

export class ApiError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/** The request never reached the server. */
export class NoConnection extends ApiError {
  constructor() {
    super(0, "You're offline, or the brief can't be reached. Check your connection and try again.");
  }
}

interface Options {
  body?: unknown;
  /** Raw bytes to upload instead of JSON. */
  file?: Blob;
  signal?: AbortSignal;
  /** Lets a request finish after the page closes. */
  keepalive?: boolean;
}

type Method = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

async function ask(method: Method, path: string, options: Options): Promise<Response> {
  const headers: Record<string, string> = { 'X-Requested-With': 'daily-news-brief' };
  if (options.file) headers['Content-Type'] = options.file.type || 'application/octet-stream';
  else if (options.body !== undefined) headers['Content-Type'] = 'application/json';
  let reply: Response;
  try {
    reply = await fetch(path, {
      method,
      headers,
      redirect: 'manual',
      // Azure's sign-in layer refuses a POST that doesn't say which page sent it.
      referrerPolicy: 'same-origin',
      body: options.file ?? (options.body === undefined ? null : JSON.stringify(options.body)),
      signal: options.signal ?? null,
      keepalive: options.keepalive ?? false,
    });
  } catch (problem) {
    if (problem instanceof DOMException && problem.name === 'AbortError') throw problem;
    offline.set(true);
    throw new NoConnection();
  }
  // The service worker marks an answer it had saved with the time it was saved.
  const saved = reply.headers.get('X-Saved-At') ?? '';
  offline.set(saved !== '');
  if (path === '/api/today') savedCopy.set(saved);
  // The sign-in page answers with a redirect to another site, which a page can only see as "opaque".
  if (reply.type === 'opaqueredirect' || reply.status === 401) {
    signedOut.set(true);
    throw new ApiError(401, "You've been signed out.");
  }
  if (!reply.ok) throw new ApiError(reply.status, await message(reply));
  return reply;
}

async function message(reply: Response): Promise<string> {
  try {
    const told = (await reply.json()) as { message?: unknown };
    if (typeof told.message === 'string' && told.message) return told.message;
  } catch {
    // Not JSON: a gateway answered, not the app.
  }
  return "The brief didn't answer properly. Try again in a minute.";
}

export async function call<T = unknown>(method: Method, path: string, options: Options = {}): Promise<T> {
  const reply = await ask(method, path, options);
  return (await reply.json()) as T;
}

/** Fetches a file and hands it to the browser to save. */
export async function download(path: string, name: string): Promise<void> {
  const reply = await ask('GET', path, {});
  const address = URL.createObjectURL(await reply.blob());
  const link = document.createElement('a');
  link.href = address;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(address), 60_000);
}

export function words(problem: unknown): string {
  return problem instanceof Error ? problem.message : 'Something went wrong. Try again in a minute.';
}

/** Only web addresses become links, whatever a source or a model put in the text. */
export function safeUrl(url: string): string | undefined {
  return /^https?:\/\//i.test(url) ? url : undefined;
}

export const signInAddress = (): string =>
  `/.auth/login/aad?post_login_redirect_uri=${encodeURIComponent(location.pathname + location.search)}`;
