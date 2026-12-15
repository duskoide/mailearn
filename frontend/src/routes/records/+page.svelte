<script lang="ts">
	import { api, errorText } from '#lib/api.ts';
	import { session } from '#lib/session.svelte.ts';
	import { ach, constant, when } from '#lib/format.ts';
	import { chartTypeLabel, diff, levelValue } from '#lib/maimai.ts';
	import type { RecordRow } from '#lib/types.ts';
	import DiffChip from '#lib/components/DiffChip.svelte';
	import RefreshRecords from '#lib/components/RefreshRecords.svelte';

	let records = $state<RecordRow[] | null>(null);
	let error = $state<string | null>(null);

	function load() {
		api<RecordRow[]>('/api/me/records')
			.then((r) => (records = r))
			.catch((e) => (error = errorText(e)));
	}
	$effect(load);

	type SortKey = 'title' | 'difficulty' | 'level' | 'internal_level' | 'achievement' | 'rating';
	let sortKey = $state<SortKey>('internal_level');
	let desc = $state(true);
	let q = $state('');
	let fDiff = $state('');
	let fLevel = $state('');
	let fBest = $state('');
	let fRank = $state('');
	let fLamp = $state('');
	let fType = $state('');
	let cMin = $state<number | null>(null);
	let cMax = $state<number | null>(null);

	// Rank thresholds, highest first (matches the server's RANKS).
	const RANKS: [number, string][] = [
		[100.5, 'SSS+'], [100.0, 'SSS'], [99.5, 'SS+'], [99.0, 'SS'], [98.0, 'S+'], [97.0, 'S'],
		[94.0, 'AAA'], [90.0, 'AA'], [80.0, 'A'], [0, 'below A']
	];
	const rankOf = (a: number | null) => (a == null ? null : RANKS.find(([t]) => a >= t)![1]);
	const LAMPS = ['FC', 'FC+', 'AP', 'AP+'];
	const BEST = [
		{ id: '', label: 'All' },
		{ id: 'any', label: 'In best 50' },
		{ id: 'new', label: 'New 15' },
		{ id: 'old', label: 'Old 35' },
		{ id: 'out', label: 'Not in best' }
	];
	const active = $derived(
		!!(q || fDiff || fLevel || fBest || fRank || fLamp || fType || cMin != null || cMax != null)
	);
	let more = $state(false);
	const extra = $derived(
		[fLevel, fRank, fLamp, fType].filter(Boolean).length + (cMin != null || cMax != null ? 1 : 0)
	);
	function clearAll() {
		q = fDiff = fLevel = fBest = fRank = fLamp = fType = '';
		cMin = cMax = null;
	}

	const levels = $derived(
		[...new Set((records ?? []).map((r) => r.level).filter((l): l is string => !!l))].sort(
			(a, b) => levelValue(b) - levelValue(a)
		)
	);
	const diffs = $derived(
		[...new Set((records ?? []).map((r) => r.difficulty).filter((d): d is string => !!d))].sort(
			(a, b) => diff(a).order - diff(b).order
		)
	);

	function sortVal(r: RecordRow, k: SortKey): number | string {
		switch (k) {
			case 'title':
				return (r.title ?? '').toLowerCase();
			case 'difficulty':
				return diff(r.difficulty).order;
			case 'level':
				return levelValue(r.level);
			default:
				return r[k] ?? -Infinity;
		}
	}

	const shown = $derived.by(() => {
		const needle = q.trim().toLowerCase();
		const rankMin = fRank ? RANKS.find(([, n]) => n === fRank)![0] : null;
		const out = (records ?? []).filter((r) => {
			const lamp = fmtFlag(r.combo);
			return (
				(!needle || (r.title ?? '').toLowerCase().includes(needle)) &&
				(!fDiff || r.difficulty === fDiff) &&
				(!fLevel || r.level === fLevel) &&
				(!fType || r.chart_type === fType) &&
				(cMin == null || (r.internal_level ?? -1) >= cMin) &&
				(cMax == null || (r.internal_level ?? 99) <= cMax) &&
				(!fBest ||
					(fBest === 'any' ? r.in_best != null : fBest === 'out' ? r.in_best == null : r.in_best === fBest)) &&
				(!fRank ||
					(fRank === 'below S'
						? (r.achievement ?? 0) < 97
						: fRank === 'below A'
							? (r.achievement ?? 0) < 80
							: rankOf(r.achievement) === fRank)) &&
				(!fLamp || (fLamp === 'none' ? !lamp : lamp === fLamp))
			);
		});
		const dir = desc ? -1 : 1;
		return out.sort((a, b) => {
			const x = sortVal(a, sortKey);
			const y = sortVal(b, sortKey);
			return (x < y ? -1 : x > y ? 1 : 0) * dir;
		});
	});

	function sortBy(k: SortKey) {
		if (sortKey === k) desc = !desc;
		else {
			sortKey = k;
			desc = k !== 'title';
		}
	}
	const aria = (k: SortKey) => (sortKey === k ? (desc ? 'descending' : 'ascending') : 'none');
	const SORTS: [SortKey, string][] = [
		['internal_level', 'Constant'],
		['achievement', 'Achievement'],
		['rating', 'Rating'],
		['level', 'Level'],
		['difficulty', 'Difficulty'],
		['title', 'Title']
	];
	const cols: [SortKey, string, string][] = [
		['title', 'Song', ''],
		['difficulty', 'Diff', ''],
		['level', 'Lv', 'r hide-sm'],
		['internal_level', 'Const', 'r'],
		['achievement', 'Achievement', 'r'],
		['rating', 'Rating', 'r hide-sm']
	];
	const FLAGS: Record<string, string> = {
		FULL_COMBO: 'FC',
		FULL_COMBO_PLUS: 'FC+',
		ALL_PERFECT: 'AP',
		ALL_PERFECT_PLUS: 'AP+'
	};
	const fmtFlag = (s: string | null) =>
		!s || s.toUpperCase() === 'PLAYED' ? '' : (FLAGS[s.toUpperCase()] ?? s.toUpperCase());
</script>

<svelte:head><title>Records · mailearn</title></svelte:head>

<section class="card">
	<div class="head">
		<div>
			<h1>Records</h1>
			<p class="small muted">Best scores from maishift · synced {when(session.me?.recordsSyncedAt)}</p>
		</div>
		<RefreshRecords onrefreshed={load} primary={records?.length === 0} />
	</div>

	{#if error}
		<p class="error" role="alert">{error}</p>
	{:else if !records}
		<p class="muted">Loading…</p>
	{:else if records.length === 0}
		<p class="muted">
			No records yet. Press “Refresh records” to pull your best scores from maishift (make sure your
			maishift profile has been synced with DX NET first).
		</p>
	{:else}
		<div class="filters">
			<input type="search" placeholder="Search title" bind:value={q} aria-label="Search title" />
			<div class="chips" role="group" aria-label="Difficulty">
				<button class="chip" aria-pressed={!fDiff} onclick={() => (fDiff = '')}>All</button>
				{#each diffs as d (d)}
					<button class="chip" aria-pressed={fDiff === d} onclick={() => (fDiff = fDiff === d ? '' : d)}
						>{diff(d).label}</button
					>
				{/each}
			</div>
			<div class="chips" role="group" aria-label="Rating best">
				{#each BEST as b (b.id)}
					<button class="chip" aria-pressed={fBest === b.id} onclick={() => (fBest = b.id)}>{b.label}</button>
				{/each}
			</div>
			<button class="chip more" aria-expanded={more} aria-controls="more-filters" onclick={() => (more = !more)}>
				{more ? 'Fewer filters' : 'More filters'}{extra ? ` · ${extra} on` : ''}
			</button>
			<div class="row" id="more-filters" class:open={more}>
				<label class="field"
					><span class="lbl">Level</span>
					<select bind:value={fLevel}>
						<option value="">Any</option>
						{#each levels as l (l)}<option value={l}>{l}</option>{/each}
					</select></label
				>
				<label class="field"
					><span class="lbl">Constant</span>
					<span class="range">
						<input type="number" step="0.1" min="1" max="15" placeholder="min" bind:value={cMin} aria-label="Constant from" />
						<span class="muted">–</span>
						<input type="number" step="0.1" min="1" max="15" placeholder="max" bind:value={cMax} aria-label="Constant to" />
					</span></label
				>
				<label class="field"
					><span class="lbl">Rank</span>
					<select bind:value={fRank}>
						<option value="">Any</option>
						{#each RANKS.slice(0, -1) as [, n] (n)}<option value={n}>{n}</option>{/each}
						<option value="below S">Below S</option>
						<option value="below A">Below A</option>
					</select></label
				>
				<label class="field"
					><span class="lbl">Combo</span>
					<select bind:value={fLamp}>
						<option value="">Any</option>
						<option value="none">No FC</option>
						{#each LAMPS as l (l)}<option value={l}>{l}</option>{/each}
					</select></label
				>
				<label class="field"
					><span class="lbl">Chart</span>
					<select bind:value={fType}>
						<option value="">DX + Std</option>
						<option value="music_dx">DX</option>
						<option value="music_standard">Standard</option>
					</select></label
				>
				<label class="field"
					><span class="lbl">Sort</span>
					<span class="range">
						<select bind:value={sortKey}>
							{#each SORTS as [k, label] (k)}<option value={k}>{label}</option>{/each}
						</select>
						<button class="dir" onclick={() => (desc = !desc)} aria-label={desc ? 'Descending' : 'Ascending'}
							>{desc ? '↓' : '↑'}</button
						>
					</span></label
				>
			</div>
		</div>
		<p class="small muted count">
			{shown.length} of {records.length}
			{#if active}<button class="clear" onclick={clearAll}>Clear filters</button>{/if}
		</p>
		<div class="wrap">
			<table>
				<thead>
					<tr>
						{#each cols as [k, label, cls] (k)}
							<th scope="col" class={cls} aria-sort={aria(k)}>
								<button class="sort" onclick={() => sortBy(k)}>
									{label}<span aria-hidden="true">{sortKey === k ? (desc ? ' ▾' : ' ▴') : ''}</span>
								</button>
							</th>
						{/each}
						<th scope="col">Best</th>
					</tr>
				</thead>
				<tbody>
					{#each shown as r (r.region + r.chart_id)}
						<tr>
							<td class="title">
								{r.title}
								<span class="muted small">{chartTypeLabel(r.chart_type)}</span>
							</td>
							<td><DiffChip code={r.difficulty} short /></td>
							<td class="r hide-sm">{r.level}</td>
							<td class="r num">{constant(r.internal_level)}</td>
							<td class="r num">
								{ach(r.achievement)}
								<span class="flag">{rankOf(r.achievement) ?? ''}{fmtFlag(r.combo) ? ` · ${fmtFlag(r.combo)}` : ''}</span>
							</td>
							<td class="r num hide-sm">{r.rating ?? '–'}{r.rating_accurate === 0 ? '*' : ''}</td>
							<td>{#if r.in_best}<span class="best">{r.in_best}</span>{/if}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
</section>

<style>
	.head {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: flex-start;
		gap: 0.5rem 1rem;
	}
	.head p {
		margin: 0;
	}
	.filters {
		display: flex;
		flex-direction: column;
		gap: 10px;
		margin-top: 1rem;
	}
	.row {
		display: flex;
		flex-wrap: wrap;
		gap: 10px 12px;
	}
	.more {
		display: none;
		align-self: flex-start;
	}
	@media (max-width: 700px) {
		.more {
			display: inline-block;
		}
		.row:not(.open) {
			display: none;
		}
	}
	.field {
		display: flex;
		flex-direction: column;
		gap: 4px;
		flex: 1 1 7rem;
	}
	.range {
		display: flex;
		align-items: center;
		gap: 6px;
	}
	.range input,
	.range select {
		flex: 1 1 0;
		min-width: 0;
	}
	.dir {
		min-height: 36px;
		min-width: 36px;
		padding: 0;
	}
	.count {
		display: flex;
		align-items: center;
		gap: 12px;
		margin: 0.75rem 0 0.25rem;
	}
	.clear {
		border: 0;
		background: none;
		padding: 0;
		min-height: 0;
		color: var(--ink);
		text-decoration: underline;
		font-size: inherit;
	}
	.wrap {
		overflow-x: auto;
	}
	table {
		width: 100%;
		border-collapse: collapse;
		font-size: 0.86rem;
	}
	th {
		text-align: left;
		font-size: 0.75rem;
		color: var(--ink-2);
		border-bottom: 1px solid var(--grid);
		padding: 0;
		white-space: nowrap;
	}
	th:last-child {
		padding: 0.3rem;
	}
	.sort {
		all: unset;
		cursor: pointer;
		display: block;
		width: 100%;
		box-sizing: border-box;
		padding: 0.45rem 0.4rem;
		font-weight: 600;
	}
	.sort:focus-visible {
		outline: 2px solid var(--focus);
	}
	th.r .sort,
	.r {
		text-align: right;
	}
	td {
		padding: 0.4rem;
		border-bottom: 1px solid var(--grid);
	}
	.title {
		overflow-wrap: anywhere;
		min-width: 9rem;
	}
	td.num {
		white-space: nowrap;
	}
	.flag {
		display: block;
		font-size: 0.68rem;
		color: var(--ink-2);
		font-weight: 650;
	}
	.best {
		font-size: 0.72rem;
		font-weight: 700;
		text-transform: uppercase;
		padding: 0.05rem 0.35rem;
		border-radius: 3px;
		background: var(--surface-2);
		border: 1px solid var(--border);
	}
	@media (max-width: 560px) {
		.hide-sm {
			display: none;
		}
		table {
			font-size: 0.8rem;
		}
		.title {
			min-width: 6.5rem;
		}
		td {
			padding: 0.4rem 0.25rem;
		}
	}
</style>
