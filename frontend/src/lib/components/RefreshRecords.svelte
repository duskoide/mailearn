<script lang="ts">
	import { api, errorText } from '#lib/api.ts';
	import { when } from '#lib/format.ts';
	import { session } from '#lib/session.svelte.ts';
	import type { RefreshResult } from '#lib/types.ts';

	let { onrefreshed, primary = false }: { onrefreshed?: () => void; primary?: boolean } = $props();

	let busy = $state(false);
	let msg = $state<{ kind: 'ok' | 'err'; text: string } | null>(null);

	async function refresh() {
		busy = true;
		msg = null;
		try {
			const r = await api<RefreshResult>('/api/me/records/refresh', { method: 'POST' });
			msg = r.updated
				? { kind: 'ok', text: `Updated: ${r.records ?? 0} records (maishift sync ${when(r.syncedAt)}).` }
				: { kind: 'ok', text: `Already up to date (maishift last synced ${when(r.syncedAt)}).` };
			await session.load();
			if (r.updated) onrefreshed?.();
		} catch (e) {
			msg = { kind: 'err', text: errorText(e) };
		} finally {
			busy = false;
		}
	}
</script>

<div class="refresh">
	<button class:primary onclick={refresh} disabled={busy}>
		{busy ? 'Refreshing…' : 'Refresh records'}
	</button>
	{#if msg}
		<span class="small" class:muted={msg.kind === 'ok'} class:err={msg.kind === 'err'} role="status">
			{msg.text}
		</span>
	{/if}
</div>

<style>
	.refresh {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem 0.75rem;
	}
	.err {
		color: var(--danger);
	}
</style>
