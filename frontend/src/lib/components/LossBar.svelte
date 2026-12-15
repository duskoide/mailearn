<script lang="ts">
	import { NOTE_LABEL } from '#lib/maimai.ts';
	import { NOTE_TYPES, type NoteType } from '#lib/types.ts';

	/** loss: achievement % lost per note type (break is a remainder and may be slightly negative). */
	let { loss, scale }: { loss: Record<NoteType, number | null>; scale: number } = $props();

	const segs = $derived(
		NOTE_TYPES.map((t) => ({ t, v: Math.max(0, loss[t] ?? 0) })).filter((s) => s.v > 0)
	);
	const total = $derived(segs.reduce((a, s) => a + s.v, 0));
	const label = $derived(
		segs.length
			? 'Loss: ' + segs.map((s) => `${NOTE_LABEL[s.t]} ${s.v.toFixed(3)}%`).join(', ')
			: 'No loss data'
	);
</script>

<div class="loss" role="img" aria-label={label} title={label}>
	<div class="bar" style:width="{scale > 0 ? (total / scale) * 100 : 0}%">
		{#each segs as s (s.t)}
			<span style:flex-grow={s.v} style:background="var(--nt-{s.t})"></span>
		{/each}
	</div>
</div>

<style>
	.loss {
		width: 100%;
		min-width: 80px;
		height: 10px;
	}
	.bar {
		display: flex;
		gap: 2px;
		height: 100%;
		min-width: 0;
	}
	span {
		flex-basis: 0;
		min-width: 2px;
		height: 100%;
	}
	span:first-child {
		border-radius: 0;
	}
	span:last-child {
		border-radius: 0 4px 4px 0;
	}
</style>
