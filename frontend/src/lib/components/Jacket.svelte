<script lang="ts">
	// Hotlinked from DX NET (not re-hosted). Falls back to a blank tile if missing or blocked.
	let { hash, size = 48 }: { hash: string | null; size?: number } = $props();
	let failed = $state(false);
</script>

{#if hash && !failed}
	<img
		src="https://maimaidx-eng.com/maimai-mobile/img/Music/{hash}.png"
		alt=""
		width={size}
		height={size}
		loading="lazy"
		referrerpolicy="no-referrer"
		onerror={() => (failed = true)}
	/>
{:else}
	<span class="ph" style:width="{size}px" style:height="{size}px" aria-hidden="true"></span>
{/if}

<style>
	img,
	.ph {
		display: block;
		flex: none;
		border-radius: 6px;
		background: var(--surface-2);
		object-fit: cover;
	}
</style>
