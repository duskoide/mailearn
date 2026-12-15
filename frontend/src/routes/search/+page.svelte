<script lang="ts">
	import { page } from '$app/state';
	import { replaceState } from '$app/navigation';
	import { api, errorText } from '#lib/api.ts';
	import { ach, constant } from '#lib/format.ts';
	import { achClass, chartTypeLabel, rankClass } from '#lib/maimai.ts';
	import type { SearchChart, SearchSong } from '#lib/types.ts';
	import Jacket from '#lib/components/Jacket.svelte';
	import DiffBadge from '#lib/components/DiffBadge.svelte';

	let q = $state(page.url.searchParams.get('q') ?? '');
	let songs = $state<SearchSong[] | null>(null);
	let error = $state<string | null>(null);
	let loading = $state(false);
	let seq = 0;

	// Search as you type, 250 ms after the last key; stale answers are dropped.
	$effect(() => {
		const term = q.trim();
		const n = ++seq;
		const t = setTimeout(async () => {
			const url = new URL(location.href);
			if (term) url.searchParams.set('q', term);
			else url.searchParams.delete('q');
			replaceState(url, {});
			if (!term) {
				songs = null;
				error = null;
				return;
			}
			loading = true;
			try {
				const res = await api<{ songs: SearchSong[] }>(`/api/me/charts/search?q=${encodeURIComponent(term)}`);
				if (n === seq) {
					songs = res.songs;
					error = null;
				}
			} catch (e) {
				if (n === seq) error = errorText(e);
			} finally {
				if (n === seq) loading = false;
			}
		}, 250);
		return () => clearTimeout(t);
	});

	const COMBO: Record<string, string> = {
		FULL_COMBO: 'FC',
		FULL_COMBO_PLUS: 'FC+',
		ALL_PERFECT: 'AP',
		ALL_PERFECT_PLUS: 'AP+'
	};
	const pctChance = (p: number) => (p >= 0.995 ? '>99%' : p < 0.01 ? '<1%' : `${Math.round(p * 100)}%`);
	// Only charts without a chance get a note: the usual score is the next best hint.
	const chanceText = (c: SearchChart) =>
		c.ladder && !c.ladder.some((s) => s.chance != null) && c.ladder.some((s) => !s.reached && s.gain > 0)
			? `No chance estimate for this chart${c.expectedAchievement != null ? `; you usually score about ${c.expectedAchievement.toFixed(2)}% at this constant` : ''}.`
			: '';
</script>

<svelte:head><title>Search · mailearn</title></svelte:head>

<section class="card">
	<h1>Search</h1>
	<p class="small muted">
		Find a song to see the rating each rank gives, how much it adds to your total, and your chance of reaching it.
	</p>
	<p class="legend small muted" aria-hidden="true">
		Each box: <span class="k">rank</span> · <span class="k">rating on the chart</span> ·
		<span class="k">added to your total</span> · <span class="k">your chance</span>. Chances come from players around
		your rating, adjusted by your own scores.
	</p>
	<!-- svelte-ignore a11y_autofocus -->
	<input type="search" placeholder="Song title or artist" bind:value={q} aria-label="Song title or artist" autofocus />
</section>

<div aria-live="polite" class="status">
	{#if error}
		<p class="error" role="alert">{error}</p>
	{:else if loading && !songs}
		<p class="muted">Searching…</p>
	{:else if songs && songs.length === 0}
		<p class="muted">No songs match “{q.trim()}”.</p>
	{/if}
</div>

{#if songs}
	<div class="songs">
		{#each songs as s (s.songId)}
			<article class="card song">
				<header>
					<Jacket hash={s.jacketHash} size={64} />
					<div class="ti">
						<h2>{s.title}</h2>
						{#if s.artist}<p class="small muted">{s.artist}</p>{/if}
					</div>
				</header>
				{#each s.charts as c (c.chartId)}
					<div class="chart">
						<div class="info">
							<div class="line">
								<DiffBadge code={c.difficulty} />
								<span class="small muted">{chartTypeLabel(c.chartType)}</span>
								<span class="num">{c.internalLevel != null ? constant(c.internalLevel) : c.level}</span>
								{#if c.inBest}<span class="best">{c.inBest === 'new' ? 'New 15' : 'Old 35'}</span>{/if}
							</div>
							<div class="line small">
								{#if c.achievement != null}
									<span class="num ach {achClass(c.achievement)}">{ach(c.achievement)}</span>
									{#if c.combo && COMBO[c.combo]}<span class="muted">{COMBO[c.combo]}</span>{/if}
									{#if c.rating != null}<span class="muted num">· {c.rating} rating</span>{/if}
								{:else}
									<span class="muted">Not played</span>
								{/if}
							</div>
						</div>
						{#if c.ladder}
							<ul class="ladder" aria-label="By rank">
								{#each c.ladder as st (st.rank)}
									<li
										class="{rankClass(st.rank)}"
										class:dim={st.reached || st.gain <= 0}
										aria-label="{st.rank} ({st.achievement}%): {st.reached
											? 'reached'
											: `${st.rating} rating, ${st.gain > 0 ? `+${st.gain} to your total` : 'no gain to your total'}${st.chance != null ? `, ${pctChance(st.chance)} chance` : ''}`}"
									>
										<span class="rk" aria-hidden="true">{st.rank}</span>
										<span class="rt num" aria-hidden="true">{st.rating}</span>
										<span class="gn num" aria-hidden="true">{st.reached ? 'done' : st.gain > 0 ? `+${st.gain}` : '+0'}</span>
										<span class="ch num" aria-hidden="true">{st.chance != null ? pctChance(st.chance) : ' '}</span>
									</li>
								{/each}
							</ul>
						{:else}
							<p class="small muted">No chart constant yet, so no rating estimate.</p>
						{/if}
					</div>
					{#if chanceText(c)}<p class="note small muted">{chanceText(c)}</p>{/if}
				{/each}
			</article>
		{/each}
	</div>
{/if}

<style>
	h1 {
		margin: 0 0 4px;
	}
	section.card {
		padding: 20px;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}
	input[type='search'] {
		width: 100%;
	}
	.status {
		margin: 12px 0;
	}
	.songs {
		display: flex;
		flex-direction: column;
		gap: 14px;
	}
	.song {
		padding: 16px;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}
	header {
		display: flex;
		align-items: center;
		gap: 12px;
	}
	header :global(img),
	header :global(.ph) {
		border-radius: 10px;
	}
	h2 {
		margin: 0;
		font-size: 1.05rem;
	}
	.ti p {
		margin: 2px 0 0;
	}
	.chart {
		display: grid;
		grid-template-columns: minmax(200px, 260px) 1fr;
		gap: 8px 16px;
		align-items: center;
		padding-top: 10px;
		border-top: 1px solid var(--border);
	}
	.info {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.line {
		display: flex;
		align-items: center;
		gap: 8px;
		flex-wrap: wrap;
	}
	.best {
		font-size: 0.64rem;
		font-weight: 700;
		letter-spacing: 0.05em;
		padding: 0.05rem 0.4rem;
		border-radius: 4px;
		border: 1px solid var(--border-2);
		color: var(--ink-2);
	}
	.ladder {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		grid-template-columns: repeat(6, minmax(0, 1fr));
		gap: 4px;
	}
	.ladder li {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 1px;
		padding: 6px 0;
		border-radius: 8px;
		background: #141414;
		border: 1px solid var(--border);
	}
	.rk {
		font-size: 0.64rem;
		font-weight: 700;
		letter-spacing: 0.04em;
		color: var(--rk, #cfcfcf);
	}
	.rt {
		font-size: 0.7rem;
		color: var(--ink-3);
	}
	.gn {
		font-size: 0.9rem;
		font-weight: 600;
		color: var(--rk, var(--good));
	}
	.ch {
		font-size: 0.7rem;
		color: var(--ink-2);
		min-height: 1em;
	}
	.dim .rk,
	.dim .gn {
		color: #5a5a5a;
	}
	.legend {
		margin: 0;
	}
	.legend .k {
		color: var(--ink-2);
	}
	.note {
		margin: -4px 0 0;
	}
	@media (max-width: 700px) {
		.chart {
			grid-template-columns: 1fr;
		}
	}
</style>
