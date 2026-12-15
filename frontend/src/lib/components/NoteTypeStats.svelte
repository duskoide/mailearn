<script lang="ts">
	import { api, errorText } from '#lib/api.ts';
	import NoteTypeCompare from './NoteTypeCompare.svelte';
	import NoteTypeTable from './NoteTypeTable.svelte';
	import { compareKeys, defaultKey, insight, rowKey, sortRows, type Metric } from '#lib/notetypes.ts';
	import type { Group, NoteTypeRow } from '#lib/types.ts';

	let group = $state<Group>('level');
	let metric = $state<Metric>('errorRate');
	let rows = $state<NoteTypeRow[] | null>(null);
	// The grouping `rows` was fetched with. While a new grouping loads, the old rows stay on screen
	// and must be keyed and labelled by their own grouping (mixing them crashed the page).
	let shown = $state<Group>('level');
	let error = $state<string | null>(null);
	let loading = $state(false);
	let picked = $state<string | null>(null);

	$effect(() => {
		const g = group;
		loading = true;
		error = null;
		let cancelled = false;
		api<NoteTypeRow[]>(`/api/me/stats/note-types?group=${g}`)
			.then((r) => {
				if (cancelled) return;
				rows = sortRows(r, g);
				shown = g;
				picked = defaultKey(compareKeys(r, g));
			})
			.catch((e) => !cancelled && (error = errorText(e)))
			.finally(() => !cancelled && (loading = false));
		return () => (cancelled = true);
	});

	const keys = $derived(rows && shown !== 'difficulty' ? compareKeys(rows, shown) : []);
	const compareRows = $derived(
		rows ? (shown === 'difficulty' ? rows : rows.filter((r) => rowKey(r, shown) === picked)) : []
	);
	const note = $derived(insight(compareRows, metric));
	const groups: [Group, string][] = [
		['difficulty', 'Difficulty'],
		['level', 'Level'],
		['constant', 'Constant']
	];
</script>

<section class="card">
	<div class="head">
		<h2>Note-type accuracy</h2>
		<div class="controls">
			<div class="seg" role="group" aria-label="Group by">
				{#each groups as [g, label] (g)}
					<button aria-pressed={group === g} onclick={() => (group = g)}>{label}</button>
				{/each}
			</div>
			<div class="seg" role="group" aria-label="Measure">
				<button aria-pressed={metric === 'errorRate'} onclick={() => (metric = 'errorRate')}>Error rate</button>
				<button aria-pressed={metric === 'avgLoss'} onclick={() => (metric = 'avgLoss')}>Loss / play</button>
			</div>
		</div>
	</div>

	{#if error}
		<p class="error" role="alert">{error}</p>
	{:else if !rows}
		<p class="muted">Loading…</p>
	{:else if rows.length === 0}
		<p class="muted">No plays with judgement tables yet.</p>
	{:else}
		<div class="body" class:stale={loading}>
			<div class="compare">
				<div class="compare-head">
					<h3>
						{shown === 'difficulty' ? 'EXPERT vs MASTER, all plays' : 'EXPERT vs MASTER at the same ' + (shown === 'level' ? 'level' : 'constant')}
					</h3>
					{#if shown !== 'difficulty'}
						<label>
							<span class="sr-only">Compare at</span>
							<select bind:value={picked}>
								{#each keys as k (k.key)}
									<option value={k.key}>
										{k.label} · {k.plays} plays{k.comparable ? '' : ' (one difficulty)'}
									</option>
								{/each}
							</select>
						</label>
					{/if}
				</div>
				{#if note}<p class="insight">{note}</p>{/if}
				{#if compareRows.some((r) => ['diff_expert', 'diff_master', 'diff_remaster'].includes(r.difficulty ?? ''))}
					<NoteTypeCompare
						rows={compareRows}
						{metric}
						caption="Per note type {metric === 'errorRate' ? 'error rate' : 'loss per play'} for each difficulty; values are in the table below."
					/>
				{:else}
					<p class="muted small">No EXPERT / MASTER / Re:MASTER plays in this group; see the table below.</p>
				{/if}
			</div>

			<h3 class="table-title">All groups</h3>
			<NoteTypeTable {rows} group={shown} {metric} highlight={shown === 'difficulty' ? null : picked} />
		</div>
	{/if}
</section>

<style>
	.head {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: center;
		gap: 0.5rem 1rem;
		margin-bottom: 0.75rem;
	}
	.head h2 {
		margin: 0;
	}
	.controls {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
	}
	.compare-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.4rem 1rem;
		margin-bottom: 0.3rem;
	}
	.compare-head h3 {
		margin: 0;
	}
	select {
		max-width: 100%;
	}
	.insight {
		margin: 0.25rem 0 0.5rem;
		font-weight: 600;
	}
	.table-title {
		margin-top: 1.25rem;
	}
	.stale {
		opacity: 0.6;
		transition: opacity 0.15s;
	}
</style>
