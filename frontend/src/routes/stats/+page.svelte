<script lang="ts">
	import { session } from '#lib/session.svelte.ts';
	import PlayerHeader from '#lib/components/PlayerHeader.svelte';
	import NoteTypeStats from '#lib/components/NoteTypeStats.svelte';
	import TrendsCard from '#lib/components/TrendsCard.svelte';
	import TimingCard from '#lib/components/TimingCard.svelte';
	import EmptyPlays from '#lib/components/EmptyPlays.svelte';
	import { recs } from '#lib/recs.svelte.ts';
</script>

<svelte:head><title>Stats · mailearn</title></svelte:head>

<div class="stack">
	<PlayerHeader onrefreshed={() => recs.load()} />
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
