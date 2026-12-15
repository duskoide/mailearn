<script lang="ts">
	import '../app.css';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { session } from '#lib/session.svelte.ts';
	import Landing from '#lib/components/Landing.svelte';
	import Footer from '#lib/components/Footer.svelte';
	import { recs } from '#lib/recs.svelte.ts';
	import { num } from '#lib/format.ts';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();

	onMount(() => {
		session.load();
		session.loadMeta();
	});

	// On phones the nav row scrolls sideways: keep the current page's link visible.
	$effect(() => {
		void page.url.pathname;
		document.querySelector('nav a[aria-current="page"]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
	});

	// Rating total in the header comes from the recommendation data; load it once per session.
	$effect(() => {
		if (session.status === 'ready' && recs.status === 'idle') recs.load();
	});

	const links = [
		{ href: '/', label: 'Recommendations' },
		{ href: '/search', label: 'Search' },
		{ href: '/stats', label: 'Stats' },
		{ href: '/plays', label: 'Plays' },
		{ href: '/records', label: 'Records' },
		{ href: '/bookmarklet', label: 'Bookmarklet' }
	];

	// In-game icon from DX NET, hotlinked as maishift gives it; initial if missing or blocked.
	let iconFailed = $state(false);
	const initial = $derived((session.me?.name || session.me?.handle || '?').trim().charAt(0).toUpperCase());
</script>

<div class="shell">
	<header class="top">
		<a class="brand" href="/">
			<svg width="18" height="18" viewBox="0 0 32 32" fill="none" stroke-width="3" stroke-linecap="square" aria-hidden="true"
				><path d="M5 25V7l8 10 8-10v18" stroke="currentColor" /><path d="M24 25h4" stroke="var(--good)" /></svg
			>
			mailearn
		</a>
		{#if session.status === 'ready'}
			{#if recs.total != null}
				<span class="rating"><span class="lbl">Rating</span> <span class="num">{num(recs.total)}</span></span>
			{/if}
			<a
				class="account"
				href="/account"
				aria-label="Account"
				title="Account"
				aria-current={page.url.pathname === '/account' ? 'page' : undefined}
			>
				{#if session.me?.iconUrl && !iconFailed}
					<img src={session.me.iconUrl} alt="" width="32" height="32" referrerpolicy="no-referrer" onerror={() => (iconFailed = true)} />
				{:else}
					<span aria-hidden="true">{initial}</span>
				{/if}
			</a>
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
					mailearn can no longer read your maishift records (the login expired or was disconnected).
					{#if session.me.deleteAt}
						To protect your privacy, your mailearn data will be deleted on
						{new Date(session.me.deleteAt).toLocaleDateString(undefined, { dateStyle: 'medium' })} unless you log in again.
					{/if}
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
		max-width: 1240px;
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
		gap: 0.5rem 1.5rem;
		padding: 14px 0 12px;
		margin-bottom: 16px;
		border-bottom: 1px solid #1a1a1a;
	}
	.brand {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		font-weight: 700;
		font-size: 1.05rem;
		color: var(--ink);
		text-decoration: none;
	}
	.rating {
		order: 3;
		margin-left: auto;
		display: inline-flex;
		align-items: baseline;
		gap: 6px;
	}
	.rating .num {
		font-size: 1.05rem;
		font-weight: 600;
	}
	.account {
		order: 3;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		width: 34px;
		height: 34px;
		border-radius: 50%;
		overflow: hidden;
		background: var(--surface-2);
		border: 1px solid var(--border-2);
		color: var(--ink);
		font-weight: 600;
		font-size: 0.9rem;
		text-decoration: none;
		flex: none;
		margin-left: auto;
	}
	.rating + .account {
		margin-left: -0.5rem;
	}
	.account img {
		width: 100%;
		height: 100%;
		object-fit: cover;
	}
	.account:hover,
	.account[aria-current='page'] {
		border-color: var(--ink);
	}
	.account[aria-current='page'] {
		box-shadow: 0 0 0 2px var(--page), 0 0 0 3px var(--ink);
	}
	nav {
		order: 4;
		display: flex;
		gap: 2px;
		width: 100%;
		overflow-x: auto;
		scrollbar-width: none;
	}
	nav a {
		padding: 8px 12px;
		border-radius: 9px;
		color: var(--ink-2);
		text-decoration: none;
		white-space: nowrap;
		font-size: 0.85rem;
		font-weight: 500;
	}
	nav a[aria-current='page'] {
		color: var(--accent-ink);
		background: var(--ink);
		font-weight: 600;
	}
	@media (min-width: 1000px) {
		nav {
			order: 2;
			width: auto;
		}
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
