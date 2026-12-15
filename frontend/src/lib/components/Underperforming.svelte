<script lang="ts">
	import { api, errorText } from '#lib/api.ts';
	import { ach, constant } from '#lib/format.ts';
	import { chartTypeLabel, diff, NOTE_LABEL } from '#lib/maimai.ts';
	import type { RecordRow, UnderItem, UnderRecs } from '#lib/types.ts';
	import CurveChart from './CurveChart.svelte';
	import DiffChip from './DiffChip.svelte';
	import Jacket from './Jacket.svelte';

	let data = $state<UnderRecs | null>(null);
	let records = $state<RecordRow[] | null>(null);
	let error = $state<string | null>(null);
	let all = $state(false);
	let showCurve = $state(false);
	const SHORT = 5;

	$effect(() => {
		api<UnderRecs>('/api/me/recommendations/underperforming?limit=20')
			.then((r) => (data = r))
			.catch((e) => (error = errorText(e)));
	});
	$effect(() => {
		if (showCurve && !records)
			api<RecordRow[]>('/api/me/records').then((r) => (records = r)).catch(() => {});
	});

	const signed = (v: number, d = 1) => `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(d)}%`;

	const diffLine = $derived.by(() => {
		const ds = (data?.byDifficulty ?? [])
			.filter((d) => d.records >= 10)
			.sort((a, b) => diff(a.difficulty).order - diff(b.difficulty).order);
		if (ds.length < 2) return null;
		const parts = ds.map((d) => `${signed(d.medianResidual)} on ${diff(d.difficulty).label}`);
		const list = parts.length > 2 ? parts.slice(0, -1).join(', ') + ' and ' + parts.at(-1) : parts.join(' and ');
		return `At the same constant you score ${list} vs your curve.`;
	});

	function diagnosis(it: UnderItem): string | null {
		const t = it.diagnosis?.weakest;
		if (!t) return null;
		const n = it.diagnosis!.noteTypes[t];
		if (!n) return null;
		const base = n.baseline == null ? '' : ` vs your usual ${(n.baseline * 100).toFixed(0)}%`;
		return `mostly lost on ${NOTE_LABEL[t].toUpperCase()} (${(n.errorRate * 100).toFixed(0)}% errors${base}, ${it.diagnosis!.plays} ${it.diagnosis!.plays === 1 ? 'play' : 'plays'})`;
	}

	const shown = $derived(data ? (all ? data.items : data.items.slice(0, SHORT)) : []);
</script>

{#snippet row(it: UnderItem)}
	{@const d = diagnosis(it)}
	<li>
		<Jacket hash={it.jacketHash} size={40} />
		<div class="main">
			<span class="title">{it.title}</span>
			<span class="meta">
				<DiffChip code={it.difficulty} short />
				<span class="num">{constant(it.internalLevel)}</span>
				<span class="muted small">{chartTypeLabel(it.chartType)}</span>
				<span class="small num">{it.rank} {ach(it.achievement)}</span>
			</span>
			{#if d}<span class="diag small">{d}</span>{/if}
		</div>
		<div class="resid">
			<strong class="num">{signed(it.residual)}</strong>
			<span class="small muted">vs usual {it.expectedAchievement.toFixed(2)}%</span>
		</div>
	</li>
{/snippet}

<div class="block">
	<h3>Charts below your usual level</h3>
	{#if error}
		<p class="error" role="alert">{error}</p>
	{:else if !data}
		<p class="muted small">Loading…</p>
	{:else if !data.model}
		<p class="muted small">Needs your records: press “Refresh records” above.</p>
	{:else}
		{#if diffLine}<p class="insight">{diffLine}</p>{/if}
		{#if data.items.length === 0}
			<p class="muted small">Nothing stands out: your bests are close to your usual level everywhere.</p>
		{:else}
			<ol class="list">
				{#each shown as it (it.chartId)}{@render row(it)}{/each}
			</ol>
			{#if data.items.length > SHORT}
				<button class="more" onclick={() => (all = !all)}>{all ? 'Show fewer' : `Show all ${data.items.length}`}</button>
			{/if}
		{/if}
		{#if data.neglected.length}
			<details>
				<summary>Probably old attempts — replay to update ({data.neglected.length})</summary>
				<p class="small muted">Far below your usual score, which usually means one early or abandoned attempt rather than a weakness.</p>
				<ol class="list">
					{#each data.neglected as it (it.chartId)}{@render row(it)}{/each}
				</ol>
			</details>
		{/if}
		<details bind:open={showCurve}>
			<summary>Show your score curve</summary>
			{#if records}
				<CurveChart model={data.model} {records} />
			{:else}
				<p class="muted small">Loading…</p>
			{/if}
		</details>
	{/if}
</div>

<style>
	.insight {
		font-weight: 600;
		margin: 0 0 0.4rem;
	}
	.list {
		list-style: none;
		padding: 0;
		margin: 0;
	}
	li {
		display: flex;
		align-items: center;
		gap: 0.7rem;
		padding: 0.5rem 0;
		border-bottom: 1px solid var(--grid);
	}
	.main {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
	}
	.title {
		font-weight: 600;
		overflow-wrap: anywhere;
	}
	.meta {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.35rem;
	}
	.diag {
		color: var(--ink-2);
	}
	.resid {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		text-align: right;
		min-width: 4.5rem;
	}
	.resid strong {
		font-size: 1.05rem;
		color: var(--danger);
	}
	.more {
		margin-top: 0.5rem;
	}
	details {
		margin-top: 0.75rem;
	}
	summary {
		cursor: pointer;
		font-weight: 600;
		padding: 0.4rem 0;
	}
</style>
