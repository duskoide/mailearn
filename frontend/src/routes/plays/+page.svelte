<script lang="ts">
	import { api, errorText } from '#lib/api.ts';
	import { session } from '#lib/session.svelte.ts';
	import { ach, constant, jst, jstDate, num } from '#lib/format.ts';
	import { chartTypeLabel } from '#lib/maimai.ts';
	import { NOTE_TYPES, type Play } from '#lib/types.ts';
	import DiffChip from '#lib/components/DiffChip.svelte';
	import LossBar from '#lib/components/LossBar.svelte';
	import NoteLegend from '#lib/components/NoteLegend.svelte';
	import RepeatsCard from '#lib/components/RepeatsCard.svelte';
	import EmptyPlays from '#lib/components/EmptyPlays.svelte';

	let plays = $state<Play[] | null>(null);
	let error = $state<string | null>(null);

	$effect(() => {
		api<Play[]>('/api/me/plays?limit=50')
			.then((r) => (plays = r))
			.catch((e) => (error = errorText(e)));
	});

	const totalLoss = (p: Play) => NOTE_TYPES.reduce((a, t) => a + Math.max(0, p.loss[t] ?? 0), 0);
	// One shared scale so bars compare across plays.
	const scale = $derived(Math.max(0, ...(plays ?? []).map(totalLoss)));
</script>

<svelte:head><title>Recent plays · mailearn</title></svelte:head>

{#if error}
	<p class="error" role="alert">{error}</p>
{:else if !plays}
	<p class="muted">Loading…</p>
{:else if plays.length === 0 || session.me?.plays === 0}
	<EmptyPlays />
{:else}
	<div class="stack">
	<RepeatsCard />
	<section class="card">
		<div class="head">
			<h1>Recent plays</h1>
			<span class="muted small">latest {plays.length} · times in JST</span>
		</div>
		<div class="legend-row">
			<span class="small muted">Achievement lost by note type:</span>
			<NoteLegend />
		</div>
		<table>
			<thead>
				<tr>
					<th scope="col">Played (JST)</th>
					<th scope="col">Song</th>
					<th scope="col" class="r">Achievement</th>
					<th scope="col" class="lossh">Loss by note type</th>
					<th scope="col" class="r">FAST / LATE</th>
				</tr>
			</thead>
			<tbody>
				{#each plays as p (p.key)}
					<tr>
						<td class="when num" data-label="Played" title={p.played_at}>
							{jst(p.played_at)}<span class="sr-only"> {jstDate(p.played_at)}</span>
						</td>
						<td class="song">
							<span class="title">{p.title ?? '?'}</span>
							<span class="meta">
								<DiffChip code={p.difficulty} short />
								<span class="lv">{p.level ?? '?'}</span>
								<span class="muted num" title="internal level (chart constant)">{constant(p.internal_level)}</span>
								<span class="muted small">{chartTypeLabel(p.chart_type)}</span>
							</span>
						</td>
						<td class="r num achv">
							{ach(p.achievement)}
							{#if p.checksPassed === false}
								<span
									class="warn"
									title="The judgement table didn't fully add up (DX score, note count or break range check failed); the loss split for this play may be off."
									aria-label="Consistency check failed: loss split may be inaccurate">⚠</span
								>
							{/if}
						</td>
						<td class="lossc">
							<LossBar loss={p.loss} {scale} />
							<span class="small muted num">−{totalLoss(p).toFixed(3)}%</span>
						</td>
						<td class="r num fl"><span class="f">{num(p.fast)}</span> / <span class="l">{num(p.late)}</span></td>
					</tr>
				{/each}
			</tbody>
		</table>
		<p class="small muted foot">
			⚠ = the judgement table failed a consistency check, so that play's loss split may be inaccurate.
			Break loss is estimated as the remainder after the other note types.
		</p>
	</section>
	</div>
{/if}

<style>
	.stack {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 1rem;
	}
	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0.25rem 1rem;
	}
	.legend-row {
		display: flex;
		flex-wrap: wrap;
		gap: 0.25rem 0.75rem;
		margin: 0.25rem 0 0.75rem;
	}
	table {
		width: 100%;
		border-collapse: collapse;
		font-size: 0.88rem;
	}
	th {
		text-align: left;
		font-size: 0.75rem;
		color: var(--ink-2);
		font-weight: 600;
		padding: 0.3rem 0.5rem;
		border-bottom: 1px solid var(--grid);
	}
	td {
		padding: 0.5rem;
		border-bottom: 1px solid var(--grid);
		vertical-align: middle;
	}
	.r {
		text-align: right;
	}
	.when {
		white-space: nowrap;
		color: var(--ink-2);
	}
	.title {
		display: block;
		font-weight: 600;
		overflow-wrap: anywhere;
	}
	.meta {
		display: inline-flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem;
		margin-top: 0.15rem;
	}
	.lv {
		font-weight: 650;
	}
	.achv {
		white-space: nowrap;
		font-weight: 650;
	}
	.warn {
		color: var(--warn-ink);
		background: var(--warn-bg);
		border-radius: 4px;
		padding: 0 0.2rem;
		cursor: help;
	}
	.lossc {
		width: 28%;
		min-width: 120px;
	}
	.lossc .small {
		display: block;
		margin-top: 0.15rem;
	}
	.fl {
		white-space: nowrap;
	}
	.foot {
		margin: 0.75rem 0 0;
	}

	/* Phones: each play becomes a two-line card instead of a wide table. */
	@media (max-width: 680px) {
		thead {
			display: none;
		}
		table,
		tbody {
			display: block;
		}
		tr {
			display: grid;
			grid-template-columns: 1fr auto;
			grid-template-areas:
				'song achv'
				'loss fl'
				'when when';
			gap: 0.2rem 0.75rem;
			padding: 0.65rem 0;
			border-bottom: 1px solid var(--grid);
		}
		td {
			border: 0;
			padding: 0;
		}
		.song {
			grid-area: song;
		}
		.achv {
			grid-area: achv;
			align-self: start;
		}
		.lossc {
			grid-area: loss;
			width: auto;
		}
		.fl {
			grid-area: fl;
			font-size: 0.8rem;
			color: var(--ink-2);
		}
		.when {
			grid-area: when;
			font-size: 0.75rem;
		}
	}
</style>
