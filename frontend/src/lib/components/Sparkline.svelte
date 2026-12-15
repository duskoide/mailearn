<script lang="ts">
	let { values, width = 96, height = 28 }: { values: (number | null)[]; width?: number; height?: number } = $props();
	const pts = $derived.by(() => {
		const vs = values.map((v, i) => [i, v] as const).filter((p): p is readonly [number, number] => p[1] != null);
		if (vs.length < 2) return [];
		const ys = vs.map((p) => p[1]);
		const lo = Math.min(...ys);
		const hi = Math.max(...ys);
		const pad = 4;
		const n = values.length - 1 || 1;
		return vs.map(([i, v]) => [
			pad + (i / n) * (width - 2 * pad),
			hi === lo ? height / 2 : pad + (1 - (v - lo) / (hi - lo)) * (height - 2 * pad)
		]);
	});
</script>

<svg {width} {height} viewBox="0 0 {width} {height}" aria-hidden="true">
	{#if pts.length}
		<polyline points={pts.map((p) => p.join(',')).join(' ')} fill="none" stroke="var(--ink-3)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />
		{@const e = pts[pts.length - 1]}
		<circle cx={e[0]} cy={e[1]} r="4" fill="var(--accent)" stroke="var(--surface)" stroke-width="2" />
	{/if}
</svg>
