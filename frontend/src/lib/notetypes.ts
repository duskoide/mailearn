import { diff, levelValue } from './maimai.ts';
import type { Group, NoteType, NoteTypeRow } from './types.ts';
import { NOTE_TYPES } from './types.ts';

export const LOW_N = 5; // groups with fewer plays than this are shown de-emphasised
export type Metric = 'errorRate' | 'avgLoss';

export const COMPARE_DIFFS = ['diff_expert', 'diff_master', 'diff_remaster'];

export function rowKey(r: NoteTypeRow, g: Group): string {
	if (g === 'level') return r.level ?? '?';
	if (g === 'constant') return r.internal_level == null ? 'unknown' : r.internal_level.toFixed(1);
	return 'all';
}

export function keyLabel(k: string, g: Group): string {
	if (g === 'level') return `Level ${k}`;
	if (g === 'constant') return k === 'unknown' ? 'Constant unknown' : `Constant ${k}`;
	return 'All plays';
}

function keyValue(k: string, g: Group): number {
	if (g === 'level') return levelValue(k);
	if (g === 'constant') return k === 'unknown' ? -1 : Number(k);
	return 0;
}

export function sortRows(rows: NoteTypeRow[], g: Group): NoteTypeRow[] {
	return [...rows].sort(
		(a, b) =>
			keyValue(rowKey(b, g), g) - keyValue(rowKey(a, g), g) ||
			diff(a.difficulty).order - diff(b.difficulty).order
	);
}

export interface CompareKey {
	key: string;
	label: string;
	plays: number;
	diffs: string[];
	comparable: boolean; // has >= 2 of EXPERT / MASTER / Re:MASTER
}

export function compareKeys(rows: NoteTypeRow[], g: Group): CompareKey[] {
	const m = new Map<string, CompareKey>();
	for (const r of rows) {
		const k = rowKey(r, g);
		const e = m.get(k) ?? { key: k, label: keyLabel(k, g), plays: 0, diffs: [], comparable: false };
		e.plays += r.plays;
		if (r.difficulty) e.diffs.push(r.difficulty);
		m.set(k, e);
	}
	for (const e of m.values())
		e.comparable = e.diffs.filter((d) => COMPARE_DIFFS.includes(d)).length >= 2;
	return [...m.values()].sort((a, b) => keyValue(b.key, g) - keyValue(a.key, g));
}

/** Default comparison: the comparable group with the most plays, else the busiest group. */
export function defaultKey(keys: CompareKey[]): string | null {
	const pick = (ks: CompareKey[]) => ks.reduce<CompareKey | null>((a, b) => (!a || b.plays > a.plays ? b : a), null);
	return (pick(keys.filter((k) => k.comparable)) ?? pick(keys))?.key ?? null;
}

export function value(r: NoteTypeRow, t: NoteType, metric: Metric): number | null {
	const c = r.noteTypes[t];
	if (!c || !c.notes) return null;
	return c[metric];
}

/** One sentence on the biggest EXPERT -> MASTER change within a comparison group. */
export function insight(rows: NoteTypeRow[], metric: Metric): string | null {
	const ex = rows.find((r) => r.difficulty === 'diff_expert');
	const ma = rows.find((r) => r.difficulty === 'diff_master');
	if (!ex || !ma) return null;
	let best: { t: NoteType; a: number; b: number } | null = null;
	for (const t of NOTE_TYPES) {
		const a = value(ex, t, metric);
		const b = value(ma, t, metric);
		if (a == null || b == null) continue;
		if (!best || b - a > best.b - best.a) best = { t, a, b };
	}
	if (!best) return null;
	const fmt = (v: number) => (metric === 'errorRate' ? `${(v * 100).toFixed(1)}%` : `${v.toFixed(2)}%`);
	const thin = ex.plays < LOW_N || ma.plays < LOW_N ? ' (few plays, treat as a hint)' : '';
	const what = metric === 'errorRate' ? 'error rate' : 'loss per play';
	if (best.b - best.a <= 0)
		return `MASTER isn't worse than EXPERT on any note type here${thin}.`;
	return `Biggest EXPERT → MASTER jump: ${best.t} ${what} ${fmt(best.a)} → ${fmt(best.b)}${thin}.`;
}
