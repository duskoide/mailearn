export const pct = (v: number | null | undefined, digits = 1) =>
	v == null ? '–' : `${(v * 100).toFixed(digits)}%`;

export const ach = (v: number | null | undefined) => (v == null ? '–' : `${v.toFixed(4)}%`);

export const num = (v: number | null | undefined, digits = 0) =>
	v == null ? '–' : v.toLocaleString('en-US', { maximumFractionDigits: digits, minimumFractionDigits: digits });

export const constant = (v: number | null | undefined) => (v == null ? '–' : v.toFixed(1));

/** DX NET times are JST ISO strings ("2026-12-14T23:42:00+09:00"); show them as written, not converted. */
export function jst(iso: string | null | undefined): string {
	if (!iso) return '–';
	const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(iso);
	return m ? `${m[2]}/${m[3]} ${m[4]}:${m[5]}` : iso;
}

export function jstDate(iso: string | null | undefined): string {
	if (!iso) return '';
	return iso.slice(0, 10);
}

/** maishift timestamps: show in the viewer's local time if parseable, else the raw string. */
export function when(s: string | null | undefined): string {
	if (!s) return 'never';
	const d = new Date(s);
	if (isNaN(d.getTime())) return s;
	return d.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}
