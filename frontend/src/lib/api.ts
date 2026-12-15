import { session } from './session.svelte.ts';

export class ApiError extends Error {
	constructor(
		public status: number,
		message: string,
		public relogin = false,
		public retryAfter: number | null = null
	) {
		super(message);
	}
}

/**
 * Same-origin JSON fetch. The session is an HttpOnly cookie, so nothing to attach.
 * FastAPI errors come as {detail} (HTTPException) or {error, relogin?} (custom handlers).
 * Any 401 flips the global session state, so every page shows the right prompt.
 */
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
	let res: Response;
	try {
		res = await fetch(path, { credentials: 'same-origin', ...init });
	} catch {
		throw new ApiError(0, 'Network error: could not reach mailearn.');
	}
	let body: unknown = null;
	const text = await res.text();
	if (text) {
		try {
			body = JSON.parse(text);
		} catch {
			body = text;
		}
	}
	if (res.ok) return body as T;

	const b = (body && typeof body === 'object' ? body : {}) as Record<string, unknown>;
	const raw = b.detail ?? b.error ?? (typeof body === 'string' && body ? body : null);
	// FastAPI validation errors (422) carry detail as an array of {msg, ...}
	const msg = Array.isArray(raw)
		? raw.map((d) => (d && typeof d === 'object' && 'msg' in d ? String(d.msg) : String(d))).join('; ')
		: typeof raw === 'string'
			? raw
			: res.statusText || `HTTP ${res.status}`;
	const relogin = b.relogin === true;
	const ra = res.headers.get('Retry-After');
	const retryAfter = ra && /^\d+$/.test(ra) ? Number(ra) : null;
	if (res.status === 401) session.unauthorized(relogin);
	throw new ApiError(res.status, msg || `HTTP ${res.status}`, relogin, retryAfter);
}

export function errorText(e: unknown): string {
	if (e instanceof ApiError) {
		if (e.status === 503 && e.retryAfter != null)
			return `maishift is rate-limiting us. Try again in about ${e.retryAfter} s.`;
		return e.message;
	}
	return e instanceof Error ? e.message : String(e);
}
