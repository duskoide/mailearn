<script lang="ts">
	import { diff } from '#lib/maimai.ts';
	let { code, short = false }: { code: string | null | undefined; short?: boolean } = $props();
	const d = $derived(diff(code));
</script>

<span class="chip" style:--c={d.accent} title={d.label}>{short ? d.short : d.label}</span>

<style>
	.chip {
		display: inline-block;
		font-size: 0.72rem;
		font-weight: 700;
		letter-spacing: 0.02em;
		padding: 0.05rem 0.4rem 0.05rem 0.35rem;
		border-left: 4px solid var(--c);
		border-radius: 3px;
		background: color-mix(in srgb, var(--c) 16%, transparent);
		color: var(--ink);
		white-space: nowrap;
	}
</style>
