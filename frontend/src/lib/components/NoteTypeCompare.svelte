<script lang="ts">
	import * as Plot from '@observablehq/plot';
	import { diff, NOTE_LABEL } from '#lib/maimai.ts';
	import { theme, cssVar } from '#lib/theme.svelte.ts';
	import { LOW_N, value, type Metric } from '#lib/notetypes.ts';
	import { NOTE_TYPES, type NoteTypeRow } from '#lib/types.ts';

	let { rows, metric, caption }: { rows: NoteTypeRow[]; metric: Metric; caption: string } = $props();

	let width = $state(0);
	let host: HTMLDivElement | undefined = $state();

	const fmt = (v: number) => (metric === 'errorRate' ? `${(v * 100).toFixed(1)}%` : `${v.toFixed(2)}%`);

	const series = $derived(
		rows
			.filter((r) => diff(r.difficulty).series)
			.sort((a, b) => diff(a.difficulty).order - diff(b.difficulty).order)
	);

	const points = $derived(
		series.flatMap((r) =>
			NOTE_TYPES.map((t) => ({
				type: NOTE_LABEL[t],
				diff: diff(r.difficulty).label,
				code: r.difficulty,
				value: value(r, t, metric),
				plays: r.plays,
				notes: r.noteTypes[t]?.notes ?? 0,
				low: r.plays < LOW_N
			})).filter((p) => p.value != null)
		)
	);

	$effect(() => {
		void theme.dark; // re-read colour tokens when the OS scheme flips
		if (!host || !width) return;
		const ink2 = cssVar('--ink-2');
		const surface = cssVar('--surface');
		const color = (code: string | null) => cssVar(diff(code).series ?? '--ink-3');
		const types = NOTE_TYPES.map((t) => NOTE_LABEL[t]).filter((t) => points.some((p) => p.type === t));
		const links = types.flatMap((t) => {
			const vs = points.filter((p) => p.type === t).map((p) => p.value as number);
			return vs.length > 1 ? [{ type: t, x1: Math.min(...vs), x2: Math.max(...vs) }] : [];
		});
		const max = Math.max(0, ...points.map((p) => p.value as number));

		const chart = Plot.plot({
			width,
			height: Math.max(120, types.length * 44 + 44),
			marginLeft: 52,
			marginRight: 16,
			style: { background: 'none', fontFamily: 'inherit', fontSize: '12px', color: ink2, overflow: 'visible' },
			x: {
				domain: [0, max * 1.08 || 0.01],
				grid: true,
				label: null,
				tickFormat: (v: number) => (metric === 'errorRate' ? `${+(v * 100).toFixed(1)}%` : `${v}%`),
				ticks: width < 420 ? 4 : 6
			},
			y: { domain: types, label: null, tickSize: 0 },
			symbol: {
				domain: series.map((r) => diff(r.difficulty).label),
				range: series.map((r) => diff(r.difficulty).symbol)
			},
			marks: [
				Plot.ruleX([0], { stroke: cssVar('--axis') }),
				Plot.link(links, { x1: 'x1', x2: 'x2', y1: 'type', y2: 'type', stroke: cssVar('--axis'), strokeWidth: 2 }),
				// one mark per difficulty, nudged vertically so equal values (e.g. 0% breaks) don't hide each other
				...series.map((r, i) =>
					Plot.dot(
						points.filter((p) => p.code === r.difficulty),
						{
							x: 'value',
							y: 'type',
							dy: (i - (series.length - 1) / 2) * 6,
							symbol: 'diff',
							r: 6.5,
							stroke: (p) => (p.low ? color(p.code) : surface),
							strokeWidth: 2,
							fill: (p) => (p.low ? surface : color(p.code)),
							channels: { Difficulty: 'diff', Plays: 'plays', Notes: 'notes' },
							tip: {
								fill: surface,
								stroke: cssVar('--axis'),
								format: { x: (v: number) => fmt(v), y: true, symbol: false, fill: false, stroke: false }
							}
						}
					)
				)
			]
		});
		host.replaceChildren(chart);
		return () => chart.remove();
	});
</script>

<figure>
	<figcaption class="sr-only">{caption}</figcaption>
	<ul class="legend" aria-label="Legend">
		{#each series as r (r.difficulty)}
			{@const d = diff(r.difficulty)}
			<li>
				<svg width="14" height="14" viewBox="-7 -7 14 14" aria-hidden="true">
					{#if d.symbol === 'square'}
						<rect x="-5" y="-5" width="10" height="10" fill="var({d.series})" />
					{:else if d.symbol === 'diamond2'}
						<rect x="-4.5" y="-4.5" width="9" height="9" transform="rotate(45)" fill="var({d.series})" />
					{:else}
						<circle r="5.5" fill="var({d.series})" />
					{/if}
				</svg>
				{d.label}
				<span class="muted">{r.plays} {r.plays === 1 ? 'play' : 'plays'}</span>
			</li>
		{/each}
		<li class="muted">
			<svg width="14" height="14" viewBox="-7 -7 14 14" aria-hidden="true">
				<circle r="5" fill="none" stroke="currentColor" stroke-width="2" />
			</svg>
			hollow = under {LOW_N} plays
		</li>
	</ul>
	<div class="plot" bind:this={host} bind:clientWidth={width} aria-hidden="true"></div>
	<p class="axis-note small muted">
		{metric === 'errorRate'
			? 'Error rate = (Great + Good + Miss) ÷ notes of that type →'
			: 'Average achievement % lost per play on that note type →'}
	</p>
</figure>

<style>
	figure {
		margin: 0;
	}
	.legend {
		display: flex;
		flex-wrap: wrap;
		gap: 0.25rem 1rem;
		list-style: none;
		padding: 0;
		margin: 0 0 0.25rem;
		font-size: 0.82rem;
	}
	.legend li {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
	}
	.axis-note {
		margin: 0;
		text-align: right;
	}
	.plot {
		width: 100%;
		min-height: 120px;
	}
	.plot :global(svg) {
		display: block;
		max-width: 100%;
	}
</style>
