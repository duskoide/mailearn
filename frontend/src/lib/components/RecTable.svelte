<script lang="ts">
	import type { RecRow } from '#lib/recs.svelte.ts';
	import { constant } from '#lib/format.ts';
	import { achClass, rankClass } from '#lib/maimai.ts';
	import Jacket from './Jacket.svelte';
	import DiffBadge from './DiffBadge.svelte';
	import ScoreBar from './ScoreBar.svelte';
	import RankLadder from './RankLadder.svelte';

	let {
		title,
		rows,
		range,
		ladder,
		selected,
		onselect
	}: {
		title: string;
		rows: RecRow[];
		range: [number, number];
		ladder: boolean;
		selected: string | null;
		onselect: (key: string) => void;
	} = $props();

	const RANKS = ['S', 'S+', 'SS', 'SS+', 'SSS', 'SSS+'];
	const f = (v: number | null) => (v == null ? '—' : `${v.toFixed(2)}%`);
</script>

<section class="card table" aria-label={title}>
	<div class="scroll">
		<div class="grid" class:ladder>
			<div class="row headrow">
				<span class="gtitle">{title} <span class="count num">{rows.length}</span></span>
				<span class="lbl r">Best</span>
				<span class="lbl r">Usual</span>
				{#if ladder}
					{#each RANKS as r (r)}<span class="lbl c ach {rankClass(r)}">{r}</span>{/each}
				{:else}
					<span class="lbl">Best vs usual</span>
					<span class="lbl r">Gap</span>
				{/if}
			</div>
			{#each rows as row (row.key)}
				<button class="row item" aria-pressed={selected === row.key} onclick={() => onselect(row.key)}>
					<Jacket hash={row.jacketHash} size={56} />
					<span class="t">
						<span class="name">{row.title}</span>
						<span class="meta">
							<DiffBadge code={row.difficulty} />
							<span class="num">{constant(row.constant)}</span>
							{#if row.group === 'unplayed'}<span class="muted">not played</span>{/if}
							{#if row.chance != null}<span class="muted num">{Math.round(row.chance * 100)}% chance</span>{/if}
						</span>
					</span>
					<span class="num r ach {achClass(row.best)}">{f(row.best)}</span>
					<span class="num r muted">{f(row.usual)}</span>
					{#if ladder && row.ladder}
						<RankLadder steps={row.ladder} target={row.targetRank} layout="row" />
					{:else if ladder}
						{#each RANKS as r (r)}<span class="c muted">–</span>{/each}
					{:else}
						<span class="barcell"><ScoreBar {row} {range} labels={false} /></span>
						<span class="num r gap tone-{row.tone}">{row.headline}</span>
					{/if}
				</button>
			{/each}
		</div>
	</div>
</section>

<style>
	.table {
		padding: 6px 0 4px;
	}
	.scroll {
		overflow-x: auto;
	}
	.grid {
		min-width: 760px;
		--cols: 56px minmax(164px, 1fr) 76px 76px minmax(140px, 220px) 72px;
	}
	.grid.ladder {
		--cols: 56px minmax(164px, 1fr) 72px 72px repeat(6, 54px);
	}
	.row {
		display: grid;
		grid-template-columns: var(--cols);
		gap: 10px;
		align-items: center;
		padding: 10px 16px;
	}
	.headrow {
		align-items: end;
		padding-top: 12px;
	}
	.gtitle {
		grid-column: span 2;
		font-size: 0.85rem;
		font-weight: 600;
		color: #cfcfcf;
	}
	.count {
		margin-left: 6px;
		font-weight: 400;
		color: var(--ink-3);
	}
	.item {
		width: 100%;
		min-height: 0;
		border: 0;
		border-top: 1px solid #1c1c1c;
		border-radius: 0;
		background: transparent;
		color: var(--ink);
		font-weight: 400;
		text-align: left;
		justify-content: stretch;
	}
	.item:hover:not(:disabled) {
		filter: none;
		background: #121212;
	}
	.item[aria-pressed='true'] {
		background: #171717;
		box-shadow: inset 2px 0 0 var(--ink);
	}
	.item :global(img),
	.item :global(.ph) {
		border-radius: 8px;
	}
	.t {
		display: flex;
		flex-direction: column;
		gap: 4px;
		min-width: 0;
	}
	.name {
		font-size: 0.9rem;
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
	.r {
		text-align: right;
		font-size: 0.82rem;
	}
	.c {
		text-align: center;
	}
	.lbl {
		font-size: 0.62rem;
	}
	.gap {
		font-size: 0.92rem;
		font-weight: 600;
	}
	.tone-down {
		color: var(--danger);
	}
	.tone-warn {
		color: var(--warn);
	}
</style>
