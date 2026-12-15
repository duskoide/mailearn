<script lang="ts">
	let { relogin = false }: { relogin?: boolean } = $props();
</script>

<section class="landing">
	{#if relogin}
		<h1>Please log in again</h1>
		<p>Your maishift authorization has expired or was revoked. Log in again to keep using mailearn.</p>
	{:else}
		<h1>Know which chart to play next</h1>
		<p>
			mailearn looks at your maimai DX best scores and tells you which charts would raise your rating most, how much
			each rank (S to SSS+) would be worth, and which charts you score well below your usual level.
		</p>
		<ol>
			<li>Log in with your maishift account (that's where your records and chart constants come from).</li>
			<li>
				Optional: add the personal bookmarklet and run it on maimai DX NET after each session. It uploads your last 50
				plays, so mailearn can also show which notes (taps, slides, breaks…) cost you on a chart.
			</li>
		</ol>
	{/if}
	<!-- Full navigation: /auth/login is a backend redirect, not an SPA route. -->
	<a class="button primary login" href="/auth/login" data-sveltekit-reload>Log in with maishift</a>
	<p class="small muted privacy">
		<a href="/privacy">What mailearn stores and why</a>. You can delete everything at any time.
	</p>
</section>

<style>
	.landing {
		max-width: 38rem;
		padding: 2rem 0;
	}
	h1 {
		font-size: 1.6rem;
	}
	ol {
		padding-left: 1.2rem;
		color: var(--ink-2);
	}
	li {
		margin: 0.3rem 0;
	}
	.privacy {
		margin-top: 1rem;
	}
	.login {
		margin-top: 0.75rem;
		min-height: 46px;
		padding: 0.6rem 1.3rem;
	}
</style>
