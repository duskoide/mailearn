<script lang="ts">
	import * as Plot from '@observablehq/plot';
	import { diff } from '#lib/maimai.ts';
	import { theme, cssVar } from '#lib/theme.svelte.ts';
	import type { RecModel, RecordRow } from '#lib/types.ts';

	let { model, records }: { model: RecModel; records: RecordRow[] } = $props();
	let width = $state(0);
	let host: HTMLDivElement | undefined = $state();

	const SHOWN = ['diff_expert', 'diff_master', 'diff_remaster'];
	const pts = $derived(
		records
			.filter((r) => r.internal_level != null && r.achievement != null && r.internal_level >= model.fittedFrom)
			.map((r) => ({
				c: r.internal_level as number,
				a: r.achievement as number,
				d: SHOWN.includes(r.difficulty ?? '') ? diff(r.difficulty).label : 'Other',
				code: r.difficulty,
				title: r.title
			}))
	);
	const series = $derived(SHOWN.filter((d) => pts.some((p) => p.code === d)));

	$effect(() => {
		void theme.dark;
		if (!host || !width || !model.curve.length) return;
		const ys = model.curve.map((p) => p.expected);
		const lo = Math.max(Math.min(...ys) - 3, Math.min(...pts.map((p) => p.a), 100));
		const labels = [...series.map((d) => diff(d).label), 'Other'];
		const chart = Plot.plot({
			width,
			height: width < 480 ? 240 : 280,
			marginLeft: 48,
			marginRight: 12,
			style: { background: 'none', fontFamily: 'inherit', fontSize: '12px', color: cssVar('--ink-2'), overflow: 'visible' },
			x: { label: 'Chart constant →', grid: true, ticks: width < 480 ? 5 : 8 },
			y: { label: '↑ Achievement (%)', domain: [lo, 101], grid: true, clamp: false },
			symbol: { domain: labels, range: [...series.map((d) => diff(d).symbol), 'circle'] },
			color: { domain: labels, range: [...series.map((d) => cssVar(diff(d).series!)), cssVar('--ink-3')] },
			marks: [
				Plot.dot(pts, {
					x: 'c',
					y: 'a',
					fill: 'd',
					symbol: 'd',
					r: 3.5,
					fillOpacity: 0.75,
					clip: true,
					channels: { Song: 'title' },
					tip: { fill: cssVar('--surface'), stroke: cssVar('--axis'), format: { x: (v: number) => v.toFixed(1), y: (v: number) => `${v.toFixed(4)}%`, symbol: false } }
				}),
				Plot.line(model.curve, { x: 'internalLevel', y: 'expected', stroke: cssVar('--ink'), strokeWidth: 2, curve: 'monotone-x' })
			]
		});
		host.replaceChildren(chart);
		return () => chart.remove();
	});
</script>

<figure>
	<figcaption class="small muted">
		Your best scores by chart constant (from {model.fittedFrom.toFixed(1)} up) and your usual-score curve
		<span class="line" aria-hidden="true"></span>. Points well below the line are the charts listed here.
	</figcaption>
	<ul class="legend small" aria-hidden="true">
		{#each series as d (d)}
			<li><i style:background="var({diff(d).series})" class:sq={diff(d).symbol === 'square'} class:dia={diff(d).symbol === 'diamond2'}></i>{diff(d).label}</li>
		{/each}
		{#if pts.some((p) => p.d === 'Other')}<li><i style:background="var(--ink-3)"></i>Other</li>{/if}
	</ul>
	<div bind:this={host} bind:clientWidth={width} aria-hidden="true"></div>
</figure>

<style>
	figure {
		margin: 0.5rem 0 0;
	}
	figcaption {
		margin-bottom: 0.25rem;
	}
	.line {
		display: inline-block;
		width: 18px;
		height: 2px;
		background: var(--ink);
		vertical-align: middle;
	}
	.legend {
		display: flex;
		gap: 0.2rem 0.9rem;
		flex-wrap: wrap;
		list-style: none;
		padding: 0;
		margin: 0 0 0.25rem;
		color: var(--ink-2);
	}
	i {
		display: inline-block;
		width: 9px;
		height: 9px;
		border-radius: 50%;
		margin-right: 0.3rem;
	}
	i.sq {
		border-radius: 1px;
	}
	i.dia {
		border-radius: 1px;
		transform: rotate(45deg) scale(0.85);
	}
	div :global(svg) {
		display: block;
		max-width: 100%;
	}
</style>
