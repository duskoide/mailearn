<script lang="ts">
	import { diff } from '#lib/maimai.ts';
	let { code }: { code: string | null | undefined } = $props();
	const d = $derived(diff(code));
</script>

<span class="badge" style:--c={d.accent} title={d.label}>{d.short === 'ReM' ? 'Re:MAS' : d.short}</span>

<style>
	.badge {
		display: inline-block;
		font-size: 0.64rem;
		font-weight: 700;
		letter-spacing: 0.05em;
		padding: 0.05rem 0.4rem;
		border-radius: 5px;
		color: color-mix(in srgb, var(--c) 70%, #fff);
		border: 1px solid color-mix(in srgb, var(--c) 40%, #111);
		white-space: nowrap;
	}
</style>
