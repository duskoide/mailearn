<script lang="ts">
	import '../app.css';
	import favicon from '#lib/assets/favicon.svg';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { session } from '#lib/session.svelte.ts';
	import Landing from '#lib/components/Landing.svelte';
	import Footer from '#lib/components/Footer.svelte';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();

	onMount(() => {
		session.load();
		session.loadMeta();
	});

	const links = [
		{ href: '/', label: 'Dashboard' },
		{ href: '/plays', label: 'Plays' },
		{ href: '/records', label: 'Records' },
		{ href: '/bookmarklet', label: 'Bookmarklet' },
		{ href: '/account', label: 'Account' }
	];
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<div class="shell">
	<header class="top">
		<a class="brand" href="/">mailearn</a>
		{#if session.status === 'ready'}
			<nav aria-label="Main">
				{#each links as l (l.href)}
					<a href={l.href} aria-current={page.url.pathname === l.href ? 'page' : undefined}>{l.label}</a>
				{/each}
			</nav>
		{/if}
	</header>

	<main>
		{#if page.url.pathname === '/privacy'}
			<!-- public page: readable whether or not you're logged in -->
			{@render children()}
		{:else if session.status === 'loading'}
			<p class="muted" aria-live="polite">Loading…</p>
		{:else if session.status === 'error'}
			<div class="error" role="alert">
				Couldn't reach the mailearn server ({session.error}).
				<button onclick={() => location.reload()}>Retry</button>
			</div>
		{:else if session.status === 'anon'}
			<Landing />
		{:else if session.status === 'relogin'}
			<Landing relogin />
		{:else}
			{#if session.me?.needsRelogin}
				<div class="notice relogin" role="status">
					Your maishift authorization has expired, so records can't be refreshed.
					<a href="/auth/login" data-sveltekit-reload>Log in with maishift again</a>
				</div>
			{/if}
			{@render children()}
		{/if}
	</main>

	<Footer />
</div>

<style>
	.shell {
		width: 100%;
		max-width: 1100px;
		margin: 0 auto;
		padding: 0 16px;
		min-height: 100vh;
		display: flex;
		flex-direction: column;
	}
	.top {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.25rem 1.25rem;
		padding: 0.9rem 0 0.6rem;
	}
	.brand {
		font-weight: 800;
		font-size: 1.15rem;
		color: var(--ink);
		text-decoration: none;
		letter-spacing: -0.01em;
	}
	nav {
		display: flex;
		min-width: 0;
		gap: 0.15rem;
		flex-wrap: wrap;
		max-width: 100%;
	}
	nav a {
		padding: 0.4rem 0.55rem;
		border-radius: 6px;
		color: var(--ink-2);
		text-decoration: none;
		white-space: nowrap;
		font-size: 0.92rem;
	}
	nav a[aria-current='page'] {
		color: var(--ink);
		background: var(--surface-2);
		font-weight: 600;
	}
	main {
		flex: 1;
		min-width: 0;
		padding-bottom: 2rem;
	}
	.relogin {
		margin-bottom: 1rem;
	}
</style>
