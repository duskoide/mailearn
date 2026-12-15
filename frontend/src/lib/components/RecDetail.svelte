<script lang="ts">
	import type { RecRow } from '#lib/recs.svelte.ts';
	import { constant } from '#lib/format.ts';
	import Jacket from './Jacket.svelte';
	import DiffBadge from './DiffBadge.svelte';
	import ScoreBar from './ScoreBar.svelte';
	import RankLadder from './RankLadder.svelte';

	let { row, range }: { row: RecRow; range: [number, number] } = $props();
</script>

<aside class="card detail" aria-label="Selected chart" aria-live="polite">
	<div class="head">
		<Jacket hash={row.jacketHash} size={128} />
		<div class="title">
			<h2>{row.title}</h2>
			<div class="meta">
				<DiffBadge code={row.difficulty} />
				<span class="num">{constant(row.constant)}</span>
				{#if row.group === 'unplayed'}<span class="muted">not played</span>{/if}
			</div>
		</div>
	</div>
	<div class="headline">
		<span class="muted">{row.headlineLabel[0].toUpperCase() + row.headlineLabel.slice(1)}</span>
		<span class="num tone-{row.tone}">{row.headline}</span>
	</div>
	<ScoreBar {row} {range} thick />
	{#if row.ladder}
		<div class="ladder">
			<h3>Rating gain by rank</h3>
			<RankLadder steps={row.ladder} target={row.targetRank} layout="grid" />
		</div>
	{/if}
	{#each row.why as w, i (i)}
		<p class="why" class:first={i === 0}>{w}</p>
	{/each}
</aside>

<style>
	.detail {
		padding: 20px;
		display: flex;
		flex-direction: column;
		gap: 16px;
		position: sticky;
		top: 16px;
	}
	.head {
		display: flex;
		align-items: center;
		gap: 14px;
	}
	.head :global(img),
	.head :global(.ph) {
		border-radius: 12px;
	}
	.title {
		display: flex;
		flex-direction: column;
		gap: 6px;
		min-width: 0;
	}
	h2 {
		margin: 0;
		font-size: 1.1rem;
		font-weight: 600;
		line-height: 1.3;
		overflow-wrap: anywhere;
	}
	.meta {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 0.8rem;
		color: #a8a8a8;
	}
	.headline {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
		border-top: 1px solid #1f1f1f;
		padding-top: 14px;
		font-size: 0.82rem;
	}
	.headline .num {
		font-size: 1.75rem;
		font-weight: 600;
	}
	.ladder {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}
	h3 {
		margin: 0;
		font-size: 0.82rem;
		font-weight: 600;
	}
	.why {
		margin: 0;
		font-size: 0.82rem;
		line-height: 1.55;
		color: #b5b5b5;
	}
	.why.first {
		border-top: 1px solid #1f1f1f;
		padding-top: 14px;
	}
	.tone-up {
		color: var(--good);
	}
	.tone-down {
		color: var(--danger);
	}
	.tone-warn {
		color: var(--warn);
	}
</style>
