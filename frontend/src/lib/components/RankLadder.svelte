<script lang="ts">
	import type { LadderStep } from '#lib/types.ts';
	import { rankClass } from '#lib/maimai.ts';

	/** cells: six in a row (cards, table); grid: 3x2 with thresholds (detail panel) */
	let { steps, target = null, layout = 'cells' }: { steps: LadderStep[]; target?: string | null; layout?: 'cells' | 'grid' | 'row' } =
		$props();

	const text = (s: LadderStep) => (s.reached ? 'done' : s.gain > 0 ? `+${s.gain}` : '0');
	const label = (s: LadderStep) =>
		`${s.rank} (${s.achievement}%): ${s.reached ? 'already reached' : s.gain > 0 ? `+${s.gain} rating` : 'no rating gain'}${s.rank === target ? ', suggested target' : ''}`;
</script>

{#if layout === 'row'}
	{#each steps as s (s.rank)}
		<span class="cell num {rankClass(s.rank)}" class:target={s.rank === target} class:dim={s.reached || s.gain <= 0} aria-label={label(s)}>
			{text(s)}
		</span>
	{/each}
{:else}
	<ul class="ladder {layout}" aria-label="Rating gain by rank">
		{#each steps as s (s.rank)}
			<li class={rankClass(s.rank)} class:target={s.rank === target} class:dim={s.reached || s.gain <= 0} aria-label={label(s)}>
				<span class="rank" aria-hidden="true">{s.rank}{#if layout === 'grid'}<span class="at num">{s.achievement}%</span>{/if}</span>
				<span class="gain num" aria-hidden="true">{text(s)}</span>
				{#if layout === 'cells'}<span class="at num" aria-hidden="true">{s.achievement}%</span>{/if}
			</li>
		{/each}
	</ul>
{/if}

<style>
	.ladder {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 4px;
	}
	.cells {
		grid-template-columns: repeat(6, minmax(0, 1fr));
	}
	.grid {
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 6px;
	}
	li,
	.cell {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 2px;
		padding: 7px 0;
		border-radius: 8px;
		background: #141414;
		border: 1px solid var(--border);
	}
	.grid li {
		align-items: flex-start;
		padding: 10px;
		border-radius: 10px;
	}
	.rank {
		font-size: 0.64rem;
		font-weight: 700;
		letter-spacing: 0.04em;
		color: var(--rk, #cfcfcf);
	}
	.grid .rank {
		font-size: 0.72rem;
	}
	.gain {
		font-size: 0.9rem;
		font-weight: 600;
		color: var(--rk, var(--good));
	}
	.grid .gain {
		font-size: 1.05rem;
	}
	.at {
		font-size: 0.58rem;
		color: var(--ink-3);
	}
	.grid .at {
		margin-left: 5px;
		font-weight: 400;
		font-size: 0.68rem;
	}
	.target {
		background: color-mix(in srgb, var(--rk, var(--good)) 14%, #141414);
		border-color: color-mix(in srgb, var(--rk, var(--good)) 60%, #141414);
	}
	.dim .gain,
	.dim .rank,
	.cell.dim {
		color: #5a5a5a;
	}
	.cell {
		font-size: 0.85rem;
		font-weight: 600;
		color: var(--rk, var(--good));
		padding: 6px 0;
		border-radius: 7px;
	}
</style>
