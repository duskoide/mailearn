import type { Me, Meta } from './types.ts';
import { api } from './api.ts';

type Status = 'loading' | 'anon' | 'relogin' | 'ready' | 'error';

class Session {
	status = $state<Status>('loading');
	me = $state<Me | null>(null);
	meta = $state<Meta | null>(null);
	error = $state<string | null>(null);

	async load() {
		try {
			this.me = await api<Me>('/api/me');
			this.status = 'ready';
			this.error = null;
		} catch (e) {
			// 401 already handled by unauthorized(); anything else is an outage.
			if (this.status === 'loading') {
				this.status = 'error';
				this.error = e instanceof Error ? e.message : String(e);
			}
		}
	}

	async loadMeta() {
		try {
			this.meta = await api<Meta>('/api/meta');
		} catch {
			/* footer falls back to a static notice */
		}
	}

	unauthorized(relogin: boolean) {
		this.me = null;
		this.status = relogin ? 'relogin' : 'anon';
	}

	signedOut() {
		this.me = null;
		this.status = 'anon';
	}
}

export const session = new Session();
