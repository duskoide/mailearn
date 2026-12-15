<script lang="ts">
	import { api, errorText } from '#lib/api.ts';
	import { session } from '#lib/session.svelte.ts';
	import type { UploadToken } from '#lib/types.ts';

	let result = $state<UploadToken | null>(null);
	let busy = $state(false);
	let confirming = $state(false);
	let error = $state<string | null>(null);
	let copied = $state<'ok' | 'fail' | null>(null);

	const hasOld = $derived(!!session.me?.hasUploadToken && !result);

	async function generate() {
		busy = true;
		error = null;
		copied = null;
		try {
			result = await api<UploadToken>('/api/me/upload-token', { method: 'POST' });
			confirming = false;
			if (session.me) session.me.hasUploadToken = true;
		} catch (e) {
			error = errorText(e);
		} finally {
			busy = false;
		}
	}

	async function copy() {
		if (!result) return;
		const raw = result.bookmarklet; // the exact string, never JSON-encoded
		try {
			await navigator.clipboard.writeText(raw);
			copied = 'ok';
		} catch {
			// Fallback for browsers without async clipboard access.
			const ta = document.createElement('textarea');
			ta.value = raw;
			ta.setAttribute('readonly', '');
			ta.style.position = 'fixed';
			ta.style.opacity = '0';
			document.body.appendChild(ta);
			ta.select();
			copied = document.execCommand('copy') ? 'ok' : 'fail';
			ta.remove();
		}
	}
</script>

<svelte:head><title>Bookmarklet · mailearn</title></svelte:head>

<div class="stack">
	<section class="card">
		<h1>Upload bookmarklet</h1>
		<p class="muted">
			A bookmark that, when opened on maimai DX NET, reads your recent plays (including the per-note
			judgement tables) and uploads them to mailearn. It contains a personal upload key, so don't share it.
		</p>

		{#if error}<p class="error" role="alert">{error}</p>{/if}

		{#if result}
			<div class="got">
				<p class="dragline">
					<!-- Raw javascript: URL straight from the API; Svelte sets it verbatim (verified in smoke test). -->
					<a class="bm" href={result.bookmarklet} onclick={(e) => e.preventDefault()}
						>mailearn upload</a
					>
					<span class="muted small">← drag this to your bookmarks bar</span>
				</p>
				<div class="row">
					<button class="primary" onclick={copy}>Copy bookmarklet code</button>
					{#if copied === 'ok'}<span class="small ok" role="status">Copied. Paste it as the URL of a new bookmark.</span>{/if}
					{#if copied === 'fail'}<span class="small err" role="status">Couldn't copy; select the text below instead.</span>{/if}
				</div>
				<details>
					<summary class="small">Show the code</summary>
					<textarea readonly rows="4" aria-label="Bookmarklet code" onfocus={(e) => e.currentTarget.select()}
						>{result.bookmarklet}</textarea
					>
				</details>
				<p class="notice small">
					This is shown only once. Generating a new bookmarklet later disables this one.
				</p>
			</div>
		{:else if hasOld && !confirming}
			<p>You already have a bookmarklet. If it still works, keep using it.</p>
			<button onclick={() => (confirming = true)}>Generate a new bookmarklet…</button>
		{:else if hasOld && confirming}
			<div class="confirm notice" role="alertdialog" aria-labelledby="cf-title">
				<p id="cf-title"><strong>Your old bookmarklet will stop working.</strong> Replace it with the new one everywhere you saved it.</p>
				<div class="row">
					<button class="primary" onclick={generate} disabled={busy}>{busy ? 'Generating…' : 'Yes, generate a new one'}</button>
					<button onclick={() => (confirming = false)}>Cancel</button>
				</div>
			</div>
		{:else}
			<button class="primary" onclick={generate} disabled={busy}>{busy ? 'Generating…' : 'Generate my bookmarklet'}</button>
			<p class="small muted">Generating a new bookmarklet always disables any previous one.</p>
		{/if}
	</section>

	<section class="card">
		<h2>How to use it</h2>
		<h3>On a computer</h3>
		<ol>
			<li>Drag the link above to your bookmarks bar (or create a bookmark and paste the copied code as its URL).</li>
			<li>Log in to maimai DX NET (<a href="https://maimaidx-eng.com" target="_blank" rel="noopener">maimaidx-eng.com</a> or <a href="https://maimaidx.jp" target="_blank" rel="noopener">maimaidx.jp</a>) and open any page there.</li>
			<li>Click the bookmark. A small status box appears; leave the tab open until it says it's done.</li>
		</ol>
		<h3>On a phone (Chrome)</h3>
		<ol>
			<li>Copy the code above, then add any page as a bookmark, edit it, name it e.g. <em>mailearn upload</em> and paste the code as its URL.</li>
			<li>Open maimai DX NET and log in.</li>
			<li>Tap the address bar, type the bookmark's name (<em>mailearn upload</em>) and tap the bookmark in the suggestions. Opening it from the bookmarks menu doesn't run it.</li>
		</ol>
		<h3>Good to know</h3>
		<ul>
			<li>It takes about a minute for 50 plays (each play's detail page is fetched one at a time).</li>
			<li>
				<strong>Run it after every session.</strong> DX NET only keeps your latest 50 plays, so older plays
				that weren't uploaded are gone for good. Plays already uploaded are skipped.
			</li>
		</ul>
	</section>
</div>

<style>
	.stack {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 1rem;
	}
	.dragline {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.9rem;
	}
	.bm {
		display: inline-block;
		padding: 0.55rem 1rem;
		border-radius: 8px;
		border: 2px dashed var(--accent);
		font-weight: 700;
		text-decoration: none;
		cursor: grab;
	}
	.row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.75rem;
		margin: 0.5rem 0;
	}
	textarea {
		width: 100%;
		font: 0.78rem/1.4 ui-monospace, monospace;
		background: var(--surface-2);
		color: var(--ink);
		border: 1px solid var(--border);
		border-radius: 8px;
		padding: 0.5rem;
		word-break: break-all;
	}
	.ok {
		color: var(--good);
	}
	.err {
		color: var(--danger);
	}
	.confirm p {
		margin-top: 0;
	}
	ol,
	ul {
		padding-left: 1.2rem;
	}
	li {
		margin: 0.25rem 0;
	}
	h3 {
		margin-top: 1rem;
	}
</style>
