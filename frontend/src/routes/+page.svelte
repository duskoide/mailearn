<script lang="ts">
	import { session } from '#lib/session.svelte.ts';
	import { recs, barRange, type RecRow, type Tab } from '#lib/recs.svelte.ts';
	import { when } from '#lib/format.ts';
	import RecCard from '#lib/components/RecCard.svelte';
	import RecTable from '#lib/components/RecTable.svelte';
	import RecDetail from '#lib/components/RecDetail.svelte';
	import RefreshRecords from '#lib/components/RefreshRecords.svelte';

	const TABS: { id: Tab; label: string; heading: string; intro: string }[] = [
		{
			id: 'rating',
			label: 'Rating',
			heading: 'Raise your rating',
			intro: 'Best bets first: the rating each rank adds, weighed by your chance of reaching it. Chances come from how players around your rating do on each chart, adjusted by your own scores. Gains are per chart; they don’t add up.'
		},
		{
			id: 'weak',
			label: 'Weak charts',
			heading: 'Weak charts',
			intro: 'Your best is well below what you usually score at that constant. Good practice targets.'
		},
		{
			id: 'revisit',
			label: 'Revisit',
			heading: 'Revisit',
			intro: 'So far below your usual that they’re likely old scores. The rank gains show which replays would also raise your rating.'
		}
	];
	const DIFFS = [
		{ id: 'all', label: 'All' },
		{ id: 'diff_expert', label: 'Expert' },
		{ id: 'diff_master', label: 'Master' },
		{ id: 'diff_remaster', label: 'Re:Master' }
	];

	let tab = $state<Tab>('rating');
	let diff = $state('all');
	let sort = $state<'best' | 'gain' | 'likely'>('best');
	let selected = $state<string | null>(null);
	let openCards = $state<Record<string, boolean>>({});

	const info = $derived(TABS.find((t) => t.id === tab)!);
	const all = $derived(recs.rows(tab));
	const range = $derived(barRange(all));
	const shown = $derived.by(() => {
		const rows = all.filter((r) => diff === 'all' || r.difficulty === diff);
		// server order is chance x gain; the other sorts reorder it
		if (tab !== 'rating' || sort === 'best') return rows;
		const likely = (r: RecRow) => r.chance ?? 1 - Math.min(r.effort ?? 1, 1);
		return [...rows].sort((a, b) =>
			sort === 'gain'
				? (b.gain ?? 0) - (a.gain ?? 0) || likely(b) - likely(a)
				: likely(b) - likely(a) || (b.gain ?? 0) - (a.gain ?? 0)
		);
	});
	const groups = $derived.by(() => {
		const g: { title: string; rows: RecRow[] }[] =
			tab === 'rating'
				? [
						{ title: 'Improve a chart you’ve played', rows: shown.filter((r) => r.group === 'played') },
						{ title: 'Try something new', rows: shown.filter((r) => r.group === 'unplayed') }
					]
				: [{ title: tab === 'weak' ? 'Furthest below usual' : 'Likely old scores', rows: shown }];
		return g.filter((x) => x.rows.length);
	});
	const current = $derived(shown.find((r) => r.key === selected) ?? shown[0] ?? null);
	// First rating card starts open so the per-rank gains are discoverable.
	const isOpen = (r: RecRow) => openCards[r.key] ?? (tab === 'rating' && r.key === shown[0]?.key);

	$effect(() => {
		if (session.status === 'ready' && recs.status === 'idle') recs.load();
	});
</script>

<svelte:head><title>Recommendations · mailearn</title></svelte:head>

<div class="page">
	<div class="bar">
		<div class="seg" role="group" aria-label="Recommendation list">
			{#each TABS as t (t.id)}
				<button aria-pressed={tab === t.id} onclick={() => (tab = t.id)}>{t.label}</button>
			{/each}
		</div>
		{#if recs.rating?.pools}
			<div class="pools num">
				<span>New 15 cut-off <strong>{recs.rating.pools.new.floor}</strong></span>
				<span>Old 35 cut-off <strong>{recs.rating.pools.old.floor}</strong></span>
			</div>
		{/if}
	</div>

	<div class="intro">
		<div>
			<h1>{info.heading}</h1>
			<p class="muted">{info.intro}</p>
		</div>
		<div class="filters">
			{#if tab === 'rating'}
				<div class="chips" role="group" aria-label="Sort">
					<button class="chip" aria-pressed={sort === 'best'} onclick={() => (sort = 'best')}>Best bets</button>
					<button class="chip" aria-pressed={sort === 'gain'} onclick={() => (sort = 'gain')}>Most rating</button>
					<button class="chip" aria-pressed={sort === 'likely'} onclick={() => (sort = 'likely')}>Likeliest</button>
				</div>
			{/if}
			<div class="chips" role="group" aria-label="Difficulty">
				{#each DIFFS as d (d.id)}
					<button class="chip" aria-pressed={diff === d.id} onclick={() => (diff = d.id)}>{d.label}</button>
				{/each}
			</div>
		</div>
	</div>

	{#if session.me && session.me.records === 0}
		<div class="card empty">
			<h2>No records yet</h2>
			<p class="muted">
				Recommendations use your best scores from maishift. Refresh to pull them in (sync your maishift profile with DX NET
				first if it’s empty there too).
			</p>
			<RefreshRecords primary onrefreshed={() => recs.load()} />
		</div>
	{:else if recs.status === 'error'}
		<div class="error" role="alert">
			Couldn’t load recommendations ({recs.error}). <button onclick={() => recs.load()}>Retry</button>
		</div>
	{:else if recs.status !== 'ready'}
		<p class="muted" aria-live="polite">Loading recommendations…</p>
	{:else if !groups.length}
		<div class="card empty muted">Nothing here{diff === 'all' ? '' : ' for this difficulty'}.</div>
	{:else}
		<!-- phone and tablet: cards -->
		<div class="cards">
			{#each groups as g (g.title)}
				<section class="group" aria-label={g.title}>
					{#if tab === 'rating'}
						<h2 class="gh"><span>{g.title}</span><span class="num muted">{g.rows.length}</span></h2>
					{/if}
					{#each g.rows as r (r.key)}
						<RecCard row={r} {range} open={isOpen(r)} ontoggle={() => (openCards[r.key] = !isOpen(r))} />
					{/each}
				</section>
			{/each}
		</div>

		<!-- desktop: table + detail panel -->
		<div class="desk">
			<div class="tables">
				{#each groups as g (g.title)}
					<RecTable
						title={g.title}
						rows={g.rows}
						{range}
						ladder={tab !== 'weak'}
						selected={current?.key ?? null}
						onselect={(k) => (selected = k)}
					/>
				{/each}
			</div>
			{#if current}<RecDetail row={current} {range} />{/if}
		</div>
	{/if}

	{#if session.me && session.me.records > 0}
		<div class="foot small muted">
			<p>
				“Usual” is what you typically score at that constant on that difficulty, fitted from your {session.me.records} best
				scores. Records synced {when(session.me.recordsSyncedAt)}.
			</p>
			<RefreshRecords onrefreshed={() => recs.load()} />
		</div>
	{/if}
</div>

<style>
	.page {
		display: flex;
		flex-direction: column;
		gap: 14px;
	}
	.bar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 10px 20px;
	}
	.bar .seg {
		flex: 1 1 auto;
		max-width: 420px;
	}
	.bar .seg button {
		flex: 1;
	}
	.pools {
		display: flex;
		gap: 16px;
		font-size: 0.78rem;
		color: var(--ink-2);
	}
	.pools strong {
		color: var(--ink);
		font-weight: 600;
	}
	.intro {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: flex-end;
		gap: 12px 16px;
	}
	h1 {
		font-size: 1.45rem;
		font-weight: 600;
		letter-spacing: -0.01em;
		margin: 0 0 4px;
	}
	.intro p {
		margin: 0;
		font-size: 0.85rem;
		max-width: 36rem;
	}
	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 14px;
	}
	.chips {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
	}
	.chip {
		min-height: 34px;
		padding: 0 12px;
		border-radius: 17px;
		border: 1px solid #2a2a2a;
		background: transparent;
		color: var(--ink-2);
		font-size: 0.78rem;
	}
	.chip[aria-pressed='true'] {
		background: var(--surface-3);
		color: var(--ink);
		border-color: #5a5a5a;
	}
	.empty {
		padding: 20px;
	}
	.cards {
		display: flex;
		flex-direction: column;
		gap: 16px;
	}
	.group {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}
	.gh {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
		margin: 4px 2px 0;
		font-size: 0.85rem;
		font-weight: 600;
		color: #cfcfcf;
	}
	.gh .num {
		font-weight: 400;
		font-size: 0.78rem;
	}
	.desk {
		display: none;
	}
	.foot {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 8px 16px;
		margin-top: 6px;
	}
	.foot p {
		margin: 0;
		max-width: 40rem;
	}
	@media (min-width: 1000px) {
		.cards {
			display: none;
		}
		.desk {
			display: grid;
			grid-template-columns: minmax(0, 1fr) 340px;
			gap: 20px;
			align-items: start;
		}
		.tables {
			display: flex;
			flex-direction: column;
			gap: 14px;
			min-width: 0;
		}
	}
</style>
