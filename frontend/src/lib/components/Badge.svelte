<script lang="ts">
	import type { Snippet } from 'svelte';
	let { tone = 'plain', children }: { tone?: 'plain' | 'good' | 'warn' | 'info'; children: Snippet } = $props();
</script>

<span class="b {tone}">{@render children()}</span>

<style>
	.b {
		display: inline-block;
		font-size: 0.7rem;
		font-weight: 650;
		padding: 0.05rem 0.4rem;
		border-radius: 999px;
		border: 1px solid var(--border);
		color: var(--ink-2);
		white-space: nowrap;
	}
	.good {
		color: var(--good);
		border-color: color-mix(in srgb, var(--good) 40%, transparent);
	}
	.warn {
		color: var(--warn-ink);
		background: var(--warn-bg);
		border-color: transparent;
	}
	.info {
		color: var(--accent);
		border-color: color-mix(in srgb, var(--accent) 40%, transparent);
	}
</style>
