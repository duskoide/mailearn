<script lang="ts">
	import type { RecRow } from '#lib/recs.svelte.ts';
	import { achClass } from '#lib/maimai.ts';

	let { row, range, labels = true, thick = false }: { row: RecRow; range: [number, number]; labels?: boolean; thick?: boolean } =
		$props();

	const at = (v: number) => Math.max(0, Math.min(100, ((v - range[0]) / (range[1] - range[0])) * 100));
	const f = (v: number) => `${v.toFixed(2)}%`;
	const desc = $derived(
		`Best ${row.best == null ? 'none' : f(row.best)}, usual ${f(row.usual)}` +
			(row.targetAchievement != null ? `, target ${row.targetRank} at ${row.targetAchievement}%` : '')
	);
</script>

<div class="bar" class:thick role="img" aria-label={desc}>
	{#if row.best != null}<span class="fill" style:width="{at(row.best)}%"></span>{/if}
	<span class="tick usual {row.targetAchievement == null ? `tone-${row.tone}` : ''}" style:left="{at(row.usual)}%"></span>
	{#if row.targetAchievement != null}
		<span class="tick target tone-{row.tone}" style:left="{at(row.targetAchievement)}%"></span>
	{/if}
</div>
{#if labels}
	<div class="labels num" aria-hidden="true">
		<span>{#if row.best == null}Never played{:else}Best <span class="ach {achClass(row.best)}">{f(row.best)}</span>{/if}</span>
		{#if row.targetAchievement != null}
			<span>Usual {f(row.usual)}</span>
			<span class="tone-{row.tone}">{row.targetRank} {row.targetAchievement.toFixed(1)}%</span>
		{:else}
			<span class="tone-{row.tone}">Usual {f(row.usual)}</span>
		{/if}
	</div>
{/if}

<style>
	.bar {
		position: relative;
		height: 6px;
		border-radius: 3px;
		background: #232323;
	}
	.thick {
		height: 8px;
		border-radius: 4px;
	}
	.fill {
		position: absolute;
		inset: 0 auto 0 0;
		border-radius: inherit;
		background: var(--ink);
	}
	.tick {
		position: absolute;
		top: -4px;
		bottom: -4px;
		width: 2px;
		margin-left: -1px;
		border-radius: 1px;
		background: var(--ink-3);
	}
	.tick.target.tone-up {
		background: var(--good);
	}
	.labels {
		display: flex;
		justify-content: space-between;
		gap: 0.5rem;
		margin-top: 0.4rem;
		font-size: 0.72rem;
		color: var(--ink-2);
	}
	.tone-up {
		color: var(--good);
	}
	.tone-down {
		color: var(--danger);
	}
	.tone-warn {
		color: var(--warn);
	}
	.tick.usual.tone-down,
	.tick.usual.tone-warn {
		background: currentColor;
	}
</style>
