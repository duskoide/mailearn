<script lang="ts">
	import { session } from '#lib/session.svelte.ts';
	import PlayerHeader from '#lib/components/PlayerHeader.svelte';
	import NextUp from '#lib/components/NextUp.svelte';
	import NoteTypeStats from '#lib/components/NoteTypeStats.svelte';
	import TrendsCard from '#lib/components/TrendsCard.svelte';
	import TimingCard from '#lib/components/TimingCard.svelte';
	import EmptyPlays from '#lib/components/EmptyPlays.svelte';

	// Recommendations depend on records; remount them after a refresh pulls new ones.
	let gen = $state(0);
</script>

<svelte:head><title>Dashboard · mailearn</title></svelte:head>

<div class="stack">
	<PlayerHeader onrefreshed={() => gen++} />
	{#if session.me && session.me.records > 0}
		{#key gen}<NextUp />{/key}
	{:else if session.me}
		<div class="card">
			<h2>No records yet</h2>
			<p class="muted">
				Recommendations use your best scores from maishift. Press “Refresh records” above to pull them
				in (sync your maishift profile with DX NET first if it's empty there too).
			</p>
		</div>
	{/if}
	{#if session.me && session.me.plays === 0}
		<EmptyPlays />
	{:else}
		<NoteTypeStats />
		<TrendsCard />
		<TimingCard />
		<a class="more" href="/plays">See your recent plays with per-play loss →</a>
	{/if}
</div>

<style>
	.stack {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 1rem;
	}
	.more {
		font-weight: 600;
	}
</style>
