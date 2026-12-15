<script lang="ts">
	import * as Plot from '@observablehq/plot';
	import { api, errorText } from '#lib/api.ts';
	import { diff, NOTE_LABEL } from '#lib/maimai.ts';
	import { theme, cssVar } from '#lib/theme.svelte.ts';
	import { NOTE_TYPES, type NoteType, type TrendWeek } from '#lib/types.ts';

	const MIN_NOTES = 50; // weekly points with fewer notes are drawn hollow and not joined
	const DIFF_OPTS = ['diff_expert', 'diff_master', 'diff_remaster', 'diff_advanced', 'diff_basic'];
	const CONSTS = Array.from({ length: 13 }, (_, i) => (9 + i * 0.5).toFixed(1));

	let difficulty = $state('');
	let minConst = $state('');
	let maxConst = $state('');
	let weeks = $state<TrendWeek[] | null>(null);
	let error = $state<string | null>(null);
	let loading = $state(false);
	let shown = $state<Record<NoteType, boolean>>({ tap: true, hold: false, slide: true, touch: false, break: false });

	$effect(() => {
		const q = new URLSearchParams();
		if (difficulty) q.set('difficulty', difficulty);
		if (minConst) q.set('minConst', minConst);
		if (maxConst) q.set('maxConst', maxConst);
		const qs = q.toString(); // not q.size: missing on iOS Safari < 17
		let cancelled = false;
		loading = true;
		api<TrendWeek[]>(`/api/me/stats/trends${qs ? '?' + qs : ''}`)
			.then((r) => !cancelled && ((weeks = r), (error = null)))
			.catch((e) => !cancelled && (error = errorText(e)))
			.finally(() => !cancelled && (loading = false));
		return () => (cancelled = true);
	});

	let width = $state(0);
	let host: HTMLDivElement | undefined = $state();
	const date = (w: string) => new Date(`${w}T00:00:00Z`);

	const points = $derived(
		(weeks ?? []).flatMap((w) =>
			NOTE_TYPES.map((t) => ({
				t,
				label: NOTE_LABEL[t],
				x: date(w.weekStart),
				week: w.weekStart,
				y: w.noteTypes[t]?.errorRate ?? null,
				notes: w.noteTypes[t]?.notes ?? 0,
				plays: w.plays
			})).filter((p) => p.y != null)
		)
	);

	$effect(() => {
		void theme.dark;
		if (!host || !width || !weeks || weeks.length < 2) return;
		const on = NOTE_TYPES.filter((t) => shown[t]);
		const ptsOn = points.filter((p) => shown[p.t]);
		const solid = ptsOn.filter((p) => p.notes >= MIN_NOTES);
		const thin = ptsOn.filter((p) => p.notes < MIN_NOTES);
		const surface = cssVar('--surface');
		const colors = Object.fromEntries(NOTE_TYPES.map((t) => [t, cssVar(`--nt-${t}`)]));
		const last = on.flatMap((t) => {
			const s = solid.filter((p) => p.t === t);
			return s.length ? [s[s.length - 1]] : [];
		});
		const ymax = Math.max(0.01, ...ptsOn.map((p) => p.y as number));
		const chart = Plot.plot({
			width,
			height: width < 480 ? 230 : 270,
			marginLeft: 44,
			marginRight: on.length <= 4 ? 52 : 16,
			marginTop: 26,
			style: { background: 'none', fontFamily: 'inherit', fontSize: '12px', color: cssVar('--ink-2'), overflow: 'visible' },
			x: {
				type: 'utc',
				label: null,
				tickFormat: '%m/%d',
				// one tick per week (thinned on phones), never daily ticks between weeks
				ticks: weeks.map((w) => date(w.weekStart)).filter((_, i, a) => a.length <= (width < 480 ? 5 : 10) || i % Math.ceil(a.length / (width < 480 ? 5 : 10)) === 0)
			},
			y: { domain: [0, ymax * 1.1], label: null, grid: true, tickFormat: (v: number) => `${+(v * 100).toFixed(1)}%`, ticks: 5 },
			marks: [
				Plot.ruleY([0], { stroke: cssVar('--axis') }),
				// average chart constant per week, along the top: context, not a second axis
				Plot.text(weeks, {
					x: (w: TrendWeek) => date(w.weekStart),
					frameAnchor: 'top',
					dy: -16,
					text: (w: TrendWeek) => (w.avgInternalLevel == null ? '' : `≈${w.avgInternalLevel.toFixed(1)}`),
					fill: cssVar('--ink-3'),
					fontSize: 10.5
				}),
				Plot.line(solid, { x: 'x', y: 'y', z: 't', stroke: (p) => colors[p.t], strokeWidth: 2, curve: 'linear' }),
				Plot.dot(solid, { x: 'x', y: 'y', fill: (p) => colors[p.t], stroke: surface, strokeWidth: 2, r: 4.5 }),
				Plot.dot(thin, { x: 'x', y: 'y', fill: surface, stroke: (p) => colors[p.t], strokeWidth: 1.5, r: 4, strokeOpacity: 0.7 }),
				on.length <= 4
					? Plot.text(last, { x: 'x', y: 'y', text: 'label', dx: 8, textAnchor: 'start', fill: cssVar('--ink'), fontSize: 11.5 })
					: null,
				Plot.tip(
					ptsOn,
					Plot.pointer({
						x: 'x',
						y: 'y',
						fill: surface,
						stroke: cssVar('--axis'),
						channels: { 'Note type': 'label', Notes: 'notes', Plays: 'plays' },
						format: { x: (d: Date) => `week of ${d.toISOString().slice(5, 10).replace('-', '/')}`, y: (v: number) => `${(v * 100).toFixed(1)}%`, stroke: false, fill: false }
					})
				)
			]
		});
		host.replaceChildren(chart);
		return () => chart.remove();
	});
</script>

<section class="card">
	<h2>Accuracy over time</h2>
	<div class="filters">
		<select bind:value={difficulty} aria-label="Difficulty">
			<option value="">All difficulties</option>
			{#each DIFF_OPTS as d (d)}<option value={d}>{diff(d).label}</option>{/each}
		</select>
		<label class="range">
			<span class="small muted">Constant</span>
			<select bind:value={minConst} aria-label="Minimum constant">
				<option value="">any</option>
				{#each CONSTS as c (c)}<option value={c}>{c}</option>{/each}
			</select>
			<span class="muted">–</span>
			<select bind:value={maxConst} aria-label="Maximum constant">
				<option value="">any</option>
				{#each CONSTS as c (c)}<option value={c}>{c}</option>{/each}
			</select>
		</label>
	</div>
	<div class="toggles" role="group" aria-label="Note types shown">
		{#each NOTE_TYPES as t (t)}
			<button class="chip" aria-pressed={shown[t]} onclick={() => (shown[t] = !shown[t])}>
				<i style:background="var(--nt-{t})"></i>{NOTE_LABEL[t]}
			</button>
		{/each}
	</div>

	{#if error}
		<p class="error" role="alert">{error}</p>
	{:else if !weeks}
		<p class="muted small">Loading…</p>
	{:else if weeks.length < 2}
		<p class="muted">
			{weeks.length === 0
				? 'No plays match these filters.'
				: 'Only one week of plays so far. Come back after a few more sessions to see a trend.'}
		</p>
	{:else}
		<div class:stale={loading}>
			<div bind:this={host} bind:clientWidth={width} aria-hidden="true"></div>
			<p class="small muted cap">
				Weekly error rate (Great + Good + Miss ÷ notes), by week start (Monday, JST). The ≈ numbers
				along the top are each week's average chart constant: harder weeks look worse, so compare weeks at similar constants (use the
				filters). Hollow points have fewer than {MIN_NOTES} notes and aren't joined.
			</p>
			<details>
				<summary class="small">Table view</summary>
				<div class="wrap">
					<table>
						<thead>
							<tr>
								<th scope="col">Week</th><th scope="col">Plays</th><th scope="col">Avg const</th>
								{#each NOTE_TYPES as t (t)}<th scope="col">{NOTE_LABEL[t]}</th>{/each}
							</tr>
						</thead>
						<tbody>
							{#each weeks as w (w.weekStart)}
								<tr>
									<th scope="row">{w.weekStart}</th>
									<td>{w.plays}</td>
									<td>{w.avgInternalLevel?.toFixed(1) ?? '–'}</td>
									{#each NOTE_TYPES as t (t)}
										{@const c = w.noteTypes[t]}
										<td class:thin={(c?.notes ?? 0) < MIN_NOTES}>
											{c?.errorRate == null ? '–' : `${(c.errorRate * 100).toFixed(1)}%`}
										</td>
									{/each}
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			</details>
		</div>
	{/if}
</section>

<style>
	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem 0.75rem;
		align-items: center;
	}
	.range {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
	}
	.toggles {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem;
		margin: 0.6rem 0 0.25rem;
	}
	.chip {
		min-height: 32px;
		padding: 0.15rem 0.6rem;
		font-weight: 500;
		font-size: 0.82rem;
		border-radius: 999px;
		background: transparent;
		color: var(--ink-3);
	}
	.chip[aria-pressed='true'] {
		color: var(--ink);
		background: var(--surface-2);
		font-weight: 650;
	}
	.chip i {
		display: inline-block;
		width: 10px;
		height: 10px;
		border-radius: 2px;
		opacity: 0.35;
	}
	.chip[aria-pressed='true'] i {
		opacity: 1;
	}
	.cap {
		margin: 0.25rem 0 0;
	}
	.stale {
		opacity: 0.6;
	}
	div :global(svg) {
		display: block;
		max-width: 100%;
	}
	details {
		margin-top: 0.5rem;
	}
	.wrap {
		overflow-x: auto;
	}
	table {
		border-collapse: collapse;
		font-size: 0.8rem;
		width: 100%;
		font-variant-numeric: tabular-nums;
	}
	th,
	td {
		padding: 0.25rem 0.4rem;
		text-align: right;
		border-bottom: 1px solid var(--grid);
		white-space: nowrap;
	}
	th:first-child {
		text-align: left;
	}
	.thin {
		color: var(--ink-3);
	}
</style>
