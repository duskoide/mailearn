<script lang="ts">
	import { api, errorText } from '#lib/api.ts';
	import { diff } from '#lib/maimai.ts';
	import { num } from '#lib/format.ts';
	import DiffChip from './DiffChip.svelte';
	import type { Timing } from '#lib/types.ts';

	let t = $state<Timing | null>(null);
	let error = $state<string | null>(null);

	$effect(() => {
		api<Timing>('/api/me/stats/timing')
			.then((r) => (t = r))
			.catch((e) => (error = errorText(e)));
	});

	function interpret(fs: number | null): string {
		if (fs == null) return 'No FAST/LATE data yet.';
		const late = 1 - fs;
		if (Math.abs(fs - 0.5) < 0.05) return `Your timing is balanced: ${Math.round(fs * 100)}% fast, ${Math.round(late * 100)}% late.`;
		return fs > 0.5
			? `You hit early more often: ${Math.round(fs * 100)}% of off-timing judgements are FAST.`
			: `You hit late more often: ${Math.round(late * 100)}% of off-timing judgements are LATE.`;
	}

	const rows = $derived(
		t ? [...t.byDifficulty].sort((a, b) => diff(a.difficulty).order - diff(b.difficulty).order) : []
	);
</script>

<section class="card">
	<h2>Timing</h2>
	{#if error}
		<p class="error" role="alert">{error}</p>
	{:else if !t}
		<p class="muted">Loading…</p>
	{:else}
		<p class="headline">{interpret(t.fastShare)}</p>
		{#if t.fastShare != null}
			<div class="legend small" aria-hidden="true">
				<span><i style:background="var(--fast)"></i>FAST</span>
				<span><i style:background="var(--late)"></i>LATE</span>
			</div>
			<table>
				<caption class="sr-only">FAST and LATE judgement counts overall and by difficulty</caption>
				<thead class="sr-only">
					<tr><th>Group</th><th>Share</th><th>FAST</th><th>LATE</th></tr>
				</thead>
				<tbody>
					{#each [{ difficulty: null, plays: null, fast: t.fast, late: t.late, fastShare: t.fastShare }, ...rows] as r, i (i)}
						<tr class:total={i === 0}>
							<th scope="row">
								{#if i === 0}All{:else}<DiffChip code={r.difficulty} short />{/if}
							</th>
							<td class="barcell">
								{#if r.fastShare != null}
									<div class="bar" title="{Math.round(r.fastShare * 100)}% fast">
										<span class="f" style:width="{r.fastShare * 100}%"></span>
										<span class="l" style:width="{(1 - r.fastShare) * 100}%"></span>
									</div>
								{/if}
							</td>
							<td class="num v">{num(r.fast)} <span class="muted">F</span></td>
							<td class="num v">{num(r.late)} <span class="muted">L</span></td>
						</tr>
					{/each}
				</tbody>
			</table>
		{/if}
	{/if}
</section>

<style>
	.headline {
		font-size: 1.05rem;
		font-weight: 650;
		margin: 0 0 0.6rem;
	}
	.legend {
		display: flex;
		gap: 1rem;
		color: var(--ink-2);
		margin-bottom: 0.3rem;
	}
	.legend i {
		display: inline-block;
		width: 10px;
		height: 10px;
		border-radius: 2px;
		margin-right: 0.35rem;
		vertical-align: -1px;
	}
	table {
		width: 100%;
		border-collapse: collapse;
		font-size: 0.85rem;
	}
	th {
		text-align: left;
		font-weight: 600;
		width: 3.5rem;
		padding: 0.3rem 0.4rem 0.3rem 0;
	}
	.barcell {
		width: 100%;
		padding: 0.3rem 0.25rem;
	}
	.bar {
		display: flex;
		gap: 2px;
		height: 12px;
	}
	.bar span {
		display: block;
		height: 100%;
		min-width: 2px;
	}
	.f {
		background: var(--fast);
		border-radius: 4px 0 0 4px;
	}
	.l {
		background: var(--late);
		border-radius: 0 4px 4px 0;
	}
	tr.total .bar {
		height: 18px;
	}
	.v {
		text-align: right;
		white-space: nowrap;
		padding-left: 0.5rem;
	}
	.v .muted {
		font-size: 0.75em;
	}
</style>
