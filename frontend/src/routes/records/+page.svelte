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
		const out = (records ?? []).filter(
			(r) =>
				(!needle || (r.title ?? '').toLowerCase().includes(needle)) &&
				(!fDiff || r.difficulty === fDiff) &&
				(!fLevel || r.level === fLevel) &&
				(!fBest || (fBest === 'any' ? r.in_best != null : r.in_best === fBest))
		);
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
			<select bind:value={fDiff} aria-label="Difficulty">
				<option value="">All difficulties</option>
				{#each diffs as d (d)}<option value={d}>{diff(d).label}</option>{/each}
			</select>
			<select bind:value={fLevel} aria-label="Level">
				<option value="">All levels</option>
				{#each levels as l (l)}<option value={l}>{l}</option>{/each}
			</select>
			<select bind:value={fBest} aria-label="Rating best">
				<option value="">All records</option>
				<option value="any">In best (new + old)</option>
				<option value="new">Best: new songs</option>
				<option value="old">Best: old songs</option>
			</select>
		</div>
		<p class="small muted count">{shown.length} of {records.length}</p>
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
								{#if fmtFlag(r.combo)}<span class="flag">{fmtFlag(r.combo)}</span>{/if}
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
		flex-wrap: wrap;
		gap: 0.5rem;
		margin-top: 1rem;
	}
	.filters input {
		flex: 1 1 12rem;
	}
	.filters select {
		flex: 1 1 8rem;
	}
	.count {
		margin: 0.5rem 0 0.25rem;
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
