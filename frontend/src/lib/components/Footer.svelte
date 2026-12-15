<script lang="ts">
	import { session } from '#lib/session.svelte.ts';
	const fallback =
		'mailearn is an unofficial fan project. Not affiliated with SEGA. Player data and chart constants via maishift.';
</script>

<footer>
	<p>
		{session.meta?.notice ?? fallback}
		<a href="https://maimai.shiftpsh.com" rel="noopener" target="_blank">maimai.shiftpsh.com</a>
	</p>
	<p><a href="/privacy">Privacy: what mailearn stores</a></p>
</footer>

<style>
	footer {
		border-top: 1px solid var(--border);
		padding: 1rem 0 1.5rem;
		color: var(--ink-2);
		font-size: 0.8rem;
	}
	p {
		margin: 0 0 0.35rem;
	}
</style>
