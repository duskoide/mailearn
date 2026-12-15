<script lang="ts">
	import DiffChip from './DiffChip.svelte';
	import { NOTE_LABEL } from '#lib/maimai.ts';
	import { LOW_N, rowKey, value, type Metric } from '#lib/notetypes.ts';
	import { NOTE_TYPES, type Group, type NoteTypeRow } from '#lib/types.ts';

	let {
		rows,
		group,
		metric,
		highlight = null
	}: { rows: NoteTypeRow[]; group: Group; metric: Metric; highlight?: string | null } = $props();

	// Heat scale is relative to well-sampled rows only, so one 3-play outlier can't wash out the rest.
	const max = $derived(
		Math.max(
			1e-9,
			...rows
				.filter((r) => r.plays >= LOW_N)
				.flatMap((r) => NOTE_TYPES.map((t) => value(r, t, metric) ?? 0))
		)
	);
	const fmt = (v: number | null) =>
		v == null ? '–' : metric === 'errorRate' ? `${(v * 100).toFixed(1)}%` : v.toFixed(2);
	const heat = (v: number | null, low: boolean) =>
		v == null || low ? 0 : Math.round(Math.min(1, v / max) * 55);
</script>

<div class="wrap">
	<table>
		<caption class="sr-only">
			Per note type {metric === 'errorRate' ? 'error rate' : 'average achievement loss per play'} by
			{group}. Rows with fewer than {LOW_N} plays are greyed out.
		</caption>
		<thead>
			<tr>
				<th scope="col" class="g">{group === 'difficulty' ? 'Difficulty' : group === 'level' ? 'Level' : 'Constant'}</th>
				<th scope="col" class="n">Plays</th>
				{#each NOTE_TYPES as t (t)}
					<th scope="col"><span class="sw" style:background="var(--nt-{t})"></span>{NOTE_LABEL[t]}</th>
				{/each}
			</tr>
		</thead>
		<tbody>
			{#each rows as r (r.difficulty + rowKey(r, group))}
				{@const low = r.plays < LOW_N}
				<tr class:low class:hl={highlight != null && rowKey(r, group) === highlight}>
					<th scope="row" class="g">
						<DiffChip code={r.difficulty} short={group !== 'difficulty'} />
						{#if group !== 'difficulty'}<span class="k">{rowKey(r, group) === 'unknown' ? '?' : rowKey(r, group)}</span>{/if}
					</th>
					<td class="n num">{r.plays}{#if low}<span class="sr-only"> (few plays)</span>{/if}</td>
					{#each NOTE_TYPES as t (t)}
						{@const v = value(r, t, metric)}
						{@const c = r.noteTypes[t]}
						<td
							class="num cell"
							style:--h="{heat(v, low)}%"
							title="{NOTE_LABEL[t]}: {c?.notes ?? 0} notes, {c?.great ?? 0} Great / {c?.good ?? 0} Good / {c?.miss ?? 0} Miss"
						>
							<span class="v">{fmt(v)}</span>
							<span class="nn">{c?.notes ? `${c.notes}n` : ''}</span>
						</td>
					{/each}
				</tr>
			{/each}
		</tbody>
	</table>
</div>
<p class="small muted legend-note">
	Shading darkens with {metric === 'errorRate' ? 'error rate' : 'loss'}. “n” = notes of that type
	(hidden on narrow screens; tap a cell for details).
	Rows under {LOW_N} plays are greyed out and left unshaded.
	{metric === 'avgLoss' ? 'Loss is in achievement percentage points per play.' : ''}
</p>

<style>
	.wrap {
		overflow-x: auto;
		margin: 0 -4px;
	}
	table {
		border-collapse: separate;
		border-spacing: 2px;
		width: 100%;
		min-width: 340px;
		font-size: 0.85rem;
	}
	th {
		font-weight: 600;
		font-size: 0.75rem;
		color: var(--ink-2);
		text-align: right;
		padding: 0.2rem 0.3rem;
		white-space: nowrap;
	}
	th.g {
		text-align: left;
	}
	tbody th.g {
		color: var(--ink);
	}
	.k {
		margin-left: 0.25rem;
		font-weight: 650;
		font-size: 0.85rem;
	}
	.sw {
		display: inline-block;
		width: 8px;
		height: 8px;
		border-radius: 2px;
		margin-right: 4px;
		vertical-align: 1px;
	}
	td {
		text-align: right;
		padding: 0.3rem 0.35rem;
		border-radius: 4px;
	}
	td.n {
		color: var(--ink-2);
	}
	.cell {
		background: color-mix(in oklab, var(--seq) var(--h), var(--surface));
	}
	.v {
		display: block;
		font-weight: 600;
	}
	.nn {
		display: block;
		font-size: 0.68rem;
		color: var(--ink-2);
		min-height: 1em;
	}
	tr.low > * {
		opacity: 0.45;
	}
	tr.hl th.g {
		box-shadow: inset 3px 0 0 var(--accent);
	}
	@media (max-width: 480px) {
		/* fit all five note types on a phone; note counts stay in each cell's tooltip */
		table {
			font-size: 0.78rem;
			min-width: 0;
		}
		td,
		th {
			padding: 0.25rem 0.2rem;
		}
		.nn {
			display: none;
		}
		.sw {
			display: none;
		}
	}
	.legend-note {
		margin: 0.4rem 0 0;
	}
</style>
