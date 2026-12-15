<script lang="ts">
	import { api, errorText } from '#lib/api.ts';
	import { ach, constant, num } from '#lib/format.ts';
	import { chartTypeLabel } from '#lib/maimai.ts';
	import type { RatingRecs } from '#lib/types.ts';
	import Badge from './Badge.svelte';
	import DiffChip from './DiffChip.svelte';
	import Jacket from './Jacket.svelte';

	let data = $state<RatingRecs | null>(null);
	let error = $state<string | null>(null);
	let all = $state(false);
	const SHORT = 6;

	$effect(() => {
		api<RatingRecs>('/api/me/recommendations/rating?limit=20')
			.then((r) => (data = r))
			.catch((e) => (error = errorText(e)));
	});

	const shown = $derived(data ? (all ? data.items : data.items.slice(0, SHORT)) : []);
	const fmtAch = (v: number) => `${+v.toFixed(4)}%`;
</script>

<div class="block">
	<h3>Biggest rating gains</h3>
	{#if error}
		<p class="error" role="alert">{error}</p>
	{:else if !data}
		<p class="muted small">Loading…</p>
	{:else if !data.pools || data.items.length === 0}
		<p class="muted small">
			{data.pools ? 'No rating gains found within your usual range right now.' : 'Needs your records: press “Refresh records” above.'}
		</p>
	{:else}
		<dl class="pools">
			{#each [['New', data.pools.new], ['Old', data.pools.old]] as const as [name, p] (name)}
				<div>
					<dt>{name} best {p.size}</dt>
					<dd><strong class="num">{num(p.total)}</strong> <span class="muted small">({p.count}/{p.size} · cut-off {num(p.floor)})</span></dd>
				</div>
			{/each}
		</dl>
		<p class="small muted note">
			Each gain is computed on its own: improving two charts won't add both gains, because each one can push
			out the same cut-off chart.
		</p>
		<ol class="list">
			{#each shown as it (it.chartId)}
				<li>
					<Jacket hash={it.jacketHash} />
					<div class="main">
						<span class="title">{it.title}</span>
						<span class="meta">
							<DiffChip code={it.difficulty} short />
							<span class="num">{constant(it.internalLevel)}</span>
							<span class="muted small">{chartTypeLabel(it.chartType)}</span>
							{#if it.reach === 'within reach'}<Badge tone="good">within reach</Badge>{:else}<Badge tone="warn">stretch</Badge>{/if}
							{#if !it.played}<Badge tone="info">unplayed</Badge>{/if}
							<Badge>{it.pool}</Badge>
						</span>
						<span class="ranks small">
							{#if it.played}
								<span class="muted">{it.rank} {ach(it.achievement)}</span>
							{:else}
								<span class="muted">not played</span>
							{/if}
							→ <strong>{it.targetRank}</strong> <span class="muted">{fmtAch(it.targetAchievement)}</span>
							<span class="muted exp">· you usually get {fmtAch(it.expectedAchievement)} here</span>
						</span>
					</div>
					<div class="gain">
						<strong class="num">+{it.gain}</strong>
						<span class="small muted">rating</span>
					</div>
				</li>
			{/each}
		</ol>
		{#if data.items.length > SHORT}
			<button class="more" onclick={() => (all = !all)}>
				{all ? 'Show fewer' : `Show all ${data.items.length}`}
			</button>
		{/if}
	{/if}
</div>

<style>
	.pools {
		display: flex;
		flex-wrap: wrap;
		gap: 0.25rem 2rem;
		margin: 0 0 0.25rem;
	}
	dt {
		font-size: 0.75rem;
		color: var(--ink-2);
	}
	dd {
		margin: 0;
	}
	.note {
		margin: 0.25rem 0 0.5rem;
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
		padding: 0.55rem 0;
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
	.gain {
		text-align: right;
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		min-width: 3.2rem;
	}
	.gain strong {
		font-size: 1.15rem;
		color: var(--good);
	}
	.more {
		margin-top: 0.5rem;
	}
	@media (max-width: 480px) {
		.exp {
			display: block;
		}
	}
</style>
