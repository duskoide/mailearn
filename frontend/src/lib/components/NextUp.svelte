<script lang="ts">
	import RatingRecs from './RatingRecs.svelte';
	import Underperforming from './Underperforming.svelte';
</script>

<section class="card">
	<h2>What to play next</h2>
	<div class="grid">
		<RatingRecs />
		<Underperforming />
	</div>
</section>

<style>
	.grid {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 1.5rem;
	}
	@media (min-width: 960px) {
		.grid {
			grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
			gap: 2rem;
		}
	}
</style>
