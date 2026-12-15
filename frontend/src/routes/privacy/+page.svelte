<svelte:head><title>Privacy · mailearn</title></svelte:head>

<article class="card">
	<h1>What mailearn stores, and why</h1>

	<h2>From maishift (after you log in)</h2>
	<p>
		Your maishift handle and region, and your best score on each chart you've played (achievement,
		combo/sync, DX score, rating). Used for your rating and chart recommendations.
	</p>

	<h2>From maimai DX NET (only when you run your bookmarklet)</h2>
	<p>
		Your recent plays: song, difficulty, time played, achievement, DX score, FAST/LATE counts,
		combo/sync, rating change, and the per-note-type judgement table (TAP/HOLD/SLIDE/TOUCH/BREAK ×
		Critical/Perfect/Great/Good/Miss). Used to show where you lose accuracy. Arcade names are not collected.
	</p>

	<h2>Not stored</h2>
	<p>
		Your SEGA ID, password or friend code. Your maishift login tokens are stored encrypted, only so
		mailearn can refresh your records.
	</p>

	<h2>Who can see it</h2>
	<p>
		Only you, when logged in. The operator can access the server. Nothing is shared with other players
		or third parties, and nothing is sold. (If a friends comparison is added later, it will be opt-in.)
	</p>

	<h2>Backups</h2>
	<p>The database is backed up daily; backups are kept for 7 days.</p>

	<h2>Deleting</h2>
	<p>
		<a href="/account">Account</a> → “Disconnect &amp; delete my data” removes everything immediately and
		revokes mailearn's access at maishift. Backups containing your data expire within 7 days.
	</p>
	<p>
		If you disconnect mailearn from your maishift settings instead, mailearn notices within a day. Your data is
		then deleted automatically 30 days later unless you log in again. (maishift reports a disconnected app and
		an expired login the same way, so the 30 days also protect people whose login simply lapsed.)
	</p>

	<p class="muted small fine">
		mailearn is an unofficial, non-commercial fan project, not affiliated with SEGA. Data via maishift
		(<a href="https://maimai.shiftpsh.com" target="_blank" rel="noopener">maimai.shiftpsh.com</a>).
	</p>
</article>

<style>
	article {
		max-width: 44rem;
	}
	h2 {
		font-size: 1rem;
		margin-top: 1.25rem;
	}
	p {
		margin: 0.25rem 0;
	}
	.fine {
		margin-top: 1.5rem;
	}
</style>
