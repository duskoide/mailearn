/** Tracks the OS colour scheme so canvas-free SVG charts can re-read their CSS colour tokens. */
class Theme {
	dark = $state(false);
	constructor() {
		if (typeof window === 'undefined') return;
		const mq = window.matchMedia('(prefers-color-scheme: dark)');
		this.dark = mq.matches;
		mq.addEventListener('change', (e) => (this.dark = e.matches));
	}
}
export const theme = new Theme();

export function cssVar(name: string): string {
	return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}
