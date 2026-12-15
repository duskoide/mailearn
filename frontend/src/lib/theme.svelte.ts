/** The site has one (dark) theme; charts read their colours from CSS tokens. */
class Theme {
	dark = $state(true);
}
export const theme = new Theme();

export function cssVar(name: string): string {
	return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}
