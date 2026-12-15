<script lang="ts">
	import type { RecRow } from '#lib/recs.svelte.ts';
	import { constant } from '#lib/format.ts';
	import Jacket from './Jacket.svelte';
	import DiffBadge from './DiffBadge.svelte';
	import ScoreBar from './ScoreBar.svelte';
	import RankLadder from './RankLadder.svelte';

	let { row, range, open = false, ontoggle }: { row: RecRow; range: [number, number]; open?: boolean; ontoggle?: () => void } =
		$props();
	const panelId = $derived(`ladder-${row.key}`);
</script>

<article class="card rec">
	<div class="head">
		<Jacket hash={row.jacketHash} size={48} />
		<div class="title">
			<h3>{row.title}</h3>
			<div class="meta">
				<DiffBadge code={row.difficulty} />
				<span class="num">{constant(row.constant)}</span>
				{#if row.group === 'unplayed'}<span class="muted">not played</span>{/if}
							{#if row.chance != null}<span class="muted num">{Math.round(row.chance * 100)}% chance</span>{/if}
			</div>
		</div>
		<div class="big">
			<span class="num tone-{row.tone}">{row.headline}</span>
			<span class="lbl">{row.headlineLabel}</span>
		</div>
	</div>

	<ScoreBar {row} {range} />

	{#if row.ladder}
		<div class="section">
			<button class="toggle" aria-expanded={open} aria-controls={panelId} onclick={ontoggle}>
				<span>Rating gain by rank</span>
				<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true" class:flip={open}>
					<path d="M3 5l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
				</svg>
			</button>
			{#if open}
				<div id={panelId}><RankLadder steps={row.ladder} target={row.targetRank} /></div>
			{/if}
		</div>
	{/if}

	{#if row.why.length}
		<p class="why">{row.why.join(' ')}</p>
	{/if}
</article>

<style>
	.rec {
		padding: 14px;
		display: flex;
		flex-direction: column;
		gap: 12px;
	}
	.head {
		display: flex;
		align-items: center;
		gap: 12px;
	}
	.head :global(img),
	.head :global(.ph) {
		border-radius: 10px;
	}
	.title {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 5px;
	}
	h3 {
		margin: 0;
		font-size: 0.95rem;
		font-weight: 600;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.meta {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 0.75rem;
		color: #a8a8a8;
	}
	.big {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		gap: 2px;
		text-align: right;
	}
	.big .num {
		font-size: 1.25rem;
		font-weight: 600;
	}
	.big .lbl {
		font-size: 0.56rem;
	}
	.section {
		display: flex;
		flex-direction: column;
		gap: 8px;
		border-top: 1px solid #1f1f1f;
		padding-top: 8px;
	}
	.toggle {
		justify-content: space-between;
		min-height: 36px;
		padding: 0;
		border: 0;
		background: transparent;
		color: #cfcfcf;
		font-size: 0.78rem;
	}
	.toggle svg {
		color: var(--ink-2);
		transition: transform 0.15s;
	}
	.toggle .flip {
		transform: rotate(180deg);
	}
	.why {
		margin: 0;
		font-size: 0.78rem;
		line-height: 1.5;
		color: #b5b5b5;
		border-top: 1px solid #1f1f1f;
		padding-top: 10px;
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
