<script lang="ts">
	import { session } from '#lib/session.svelte.ts';
	import { when, num } from '#lib/format.ts';
	import RefreshRecords from './RefreshRecords.svelte';

	let { onrefreshed }: { onrefreshed?: () => void } = $props();
	const me = $derived(session.me);
</script>

{#if me}
	<section class="card head">
		<div>
			<h1>{me.handle ?? 'Player'}</h1>
			<dl>
				<div><dt>Plays uploaded</dt><dd>{num(me.plays)}</dd></div>
				<div><dt>Records</dt><dd>{num(me.records)}</dd></div>
				<div><dt>Records synced</dt><dd>{when(me.recordsSyncedAt)}</dd></div>
			</dl>
		</div>
		<RefreshRecords {onrefreshed} />
	</section>
{/if}

<style>
	.head {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: flex-end;
		gap: 0.75rem 1.5rem;
	}
	h1 {
		margin-bottom: 0.35rem;
	}
	dl {
		display: flex;
		flex-wrap: wrap;
		gap: 0.25rem 1.5rem;
		margin: 0;
	}
	dt {
		font-size: 0.75rem;
		color: var(--ink-2);
	}
	dd {
		margin: 0;
		font-weight: 650;
	}
</style>
