<script lang="ts">
	import { goto } from '$app/navigation';
	import { api, errorText } from '#lib/api.ts';
	import { session } from '#lib/session.svelte.ts';

	let busy = $state(false);
	let error = $state<string | null>(null);
	let confirming = $state(false);
	let typed = $state('');

	async function logout() {
		busy = true;
		error = null;
		try {
			await api('/auth/logout', { method: 'POST' });
			session.signedOut();
			await goto('/');
		} catch (e) {
			error = errorText(e);
		} finally {
			busy = false;
		}
	}

	async function del() {
		busy = true;
		error = null;
		try {
			await api('/api/me', { method: 'DELETE' });
			session.signedOut();
			await goto('/');
		} catch (e) {
			error = errorText(e);
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Account · mailearn</title></svelte:head>

<div class="stack">
	{#if error}<p class="error" role="alert">{error}</p>{/if}
	<section class="card">
		<h1>Account</h1>
		<p class="muted">Logged in as <strong>{session.me?.handle ?? session.me?.playerId}</strong> via maishift.</p>
		<button onclick={logout} disabled={busy}>Log out</button>
	</section>

	<section class="card danger-zone">
		<h2>Disconnect &amp; delete my data</h2>
		<p class="muted">
			Revokes mailearn's access to your maishift account and permanently deletes everything mailearn stores
			about you: uploaded plays, judgement tables, records and your bookmarklet key. This can't be undone.
		</p>
		{#if !confirming}
			<button class="danger" onclick={() => (confirming = true)}>Disconnect &amp; delete…</button>
		{:else}
			<div class="confirm" role="alertdialog" aria-labelledby="del-title">
				<p id="del-title"><strong>Type <code>delete</code> to confirm.</strong></p>
				<input type="text" bind:value={typed} aria-label="Type delete to confirm" autocomplete="off" autocapitalize="off" />
				<div class="row">
					<button class="danger" onclick={del} disabled={busy || typed.trim().toLowerCase() !== 'delete'}>
						{busy ? 'Deleting…' : 'Delete everything'}
					</button>
					<button onclick={() => ((confirming = false), (typed = ''))}>Cancel</button>
				</div>
			</div>
		{/if}
	</section>
</div>

<style>
	.stack {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 1rem;
	}
	.danger-zone {
		border-color: color-mix(in srgb, var(--danger) 45%, transparent);
	}
	.confirm {
		display: grid;
		gap: 0.5rem;
		max-width: 26rem;
	}
	.confirm p {
		margin: 0;
	}
	.row {
		display: flex;
		gap: 0.5rem;
		flex-wrap: wrap;
	}
</style>
