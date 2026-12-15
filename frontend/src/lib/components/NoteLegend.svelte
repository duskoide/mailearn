<script lang="ts">
	import { NOTE_LABEL } from '#lib/maimai.ts';
	import { NOTE_TYPES } from '#lib/types.ts';
</script>

<ul class="legend small" aria-label="Note type colours">
	{#each NOTE_TYPES as t (t)}
		<li><i style:background="var(--nt-{t})"></i>{NOTE_LABEL[t]}</li>
	{/each}
</ul>

<style>
	.legend {
		display: flex;
		flex-wrap: wrap;
		gap: 0.2rem 0.9rem;
		list-style: none;
		margin: 0;
		padding: 0;
		color: var(--ink-2);
	}
	i {
		display: inline-block;
		width: 10px;
		height: 10px;
		border-radius: 2px;
		margin-right: 0.3rem;
		vertical-align: -1px;
	}
</style>
