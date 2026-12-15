<script lang="ts">
	import { api, errorText } from '#lib/api.ts';
	import { ach, constant, jst } from '#lib/format.ts';
	import { chartTypeLabel, NOTE_LABEL } from '#lib/maimai.ts';
	import { NOTE_TYPES, type NoteType, type RepeatChart } from '#lib/types.ts';
	import DiffChip from './DiffChip.svelte';
	import Jacket from './Jacket.svelte';
	import Sparkline from './Sparkline.svelte';

	let charts = $state<RepeatChart[] | null>(null);
	let error = $state<string | null>(null);
	let all = $state(false);
	const SHORT = 6;

	$effect(() => {
		api<RepeatChart[]>('/api/me/stats/repeats?minPlays=2')
			.then((r) => (charts = r))
			.catch((e) => (error = errorText(e)));
	});

	const signed = (v: number, d = 4) => `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(d)}%`;
	const pts = (v: number) => `${v > 0 ? '+' : '−'}${Math.abs(v * 100).toFixed(1)} pts`;

	/** Most improved (most negative change) and most worsened (most positive) note type. */
	function movers(c: RepeatChart) {
		const ch = NOTE_TYPES.map((t) => [t, c.errorRateChange[t]] as [NoteType, number | null]).filter(
			(x): x is [NoteType, number] => x[1] != null && Math.abs(x[1]) >= 0.001
		);
		const best = ch.reduce<[NoteType, number] | null>((a, b) => (b[1] < 0 && (!a || b[1] < a[1]) ? b : a), null);
		const worst = ch.reduce<[NoteType, number] | null>((a, b) => (b[1] > 0 && (!a || b[1] > a[1]) ? b : a), null);
		return { best, worst };
	}

	const shown = $derived(charts ? (all ? charts : charts.slice(0, SHORT)) : []);
</script>

<section class="card">
	<h2>Progress on replayed charts</h2>
	{#if error}
		<p class="error" role="alert">{error}</p>
	{:else if !charts}
		<p class="muted small">Loading…</p>
	{:else if charts.length === 0}
		<p class="muted">Play a chart more than once to see progress.</p>
	{:else}
		<p class="small muted intro">
			First → latest attempt. Error-rate changes are in percentage points; down is better.
		</p>
		<ol>
			{#each shown as c (c.chartId)}
				{@const first = c.attempts[0]}
				{@const last = c.attempts[c.attempts.length - 1]}
				{@const m = movers(c)}
				<li>
					<Jacket hash={c.jacketHash} size={52} />
					<div class="main">
						<span class="title">{c.title}</span>
						<span class="meta">
							<DiffChip code={c.difficulty} short />
							<span class="num">{constant(c.internalLevel)}</span>
							<span class="muted small">{chartTypeLabel(c.chartType)} · {c.plays} plays</span>
						</span>
						<span class="small">
							<span class="muted num">{ach(first.achievement)} → </span><strong class="num">{ach(last.achievement)}</strong>
							{#if c.achievementChange !== null}
								<span class="chg num" class:up={c.achievementChange > 0} class:down={c.achievementChange < 0}>
									{signed(c.achievementChange)}
								</span>
							{/if}
						</span>
						{#if m.best}<span class="small up">{NOTE_LABEL[m.best[0]]} errors {pts(m.best[1])}</span>{/if}
						{#if m.worst}<span class="small down">{NOTE_LABEL[m.worst[0]]} errors {pts(m.worst[1])}</span>{/if}
					</div>
					<div class="spark" title="Achievement per attempt: {c.attempts.map((a) => `${jst(a.playedAt)} ${ach(a.achievement)}`).join(', ')}">
						<Sparkline values={c.attempts.map((a) => a.achievement)} />
						<span class="small muted">best {ach(c.best)}</span>
					</div>
				</li>
			{/each}
		</ol>
		{#if charts.length > SHORT}
			<button onclick={() => (all = !all)}>{all ? 'Show fewer' : `Show all ${charts.length}`}</button>
		{/if}
	{/if}
</section>

<style>
	.intro {
		margin: 0 0 0.25rem;
	}
	ol {
		list-style: none;
		margin: 0 0 0.5rem;
		padding: 0;
	}
	li {
		display: flex;
		align-items: center;
		gap: 0.7rem;
		padding: 0.55rem 0;
		border-bottom: 1px solid var(--grid);
	}
	.main {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 0.12rem;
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
	.chg {
		font-weight: 650;
		margin-left: 0.25rem;
	}
	.up {
		color: var(--good);
	}
	.down {
		color: var(--danger);
	}
	.spark {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		flex: none;
	}
	@media (max-width: 400px) {
		.spark :global(svg) {
			width: 72px;
		}
	}
</style>
