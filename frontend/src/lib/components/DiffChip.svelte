<script lang="ts">
	// Kept for the older pages; same look as DiffBadge.
	import DiffBadge from './DiffBadge.svelte';
	let { code }: { code: string | null | undefined; short?: boolean } = $props();
</script>

<DiffBadge {code} />
