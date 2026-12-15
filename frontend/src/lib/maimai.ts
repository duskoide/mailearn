import type { NoteType } from './types.ts';

export interface DiffInfo {
	code: string;
	label: string;
	short: string;
	order: number;
	/** maimai's own colour, used only as a small accent chip */
	accent: string;
	/** series slot (validated categorical palette, see app.css) for charts, if any */
	series?: string;
	symbol: 'circle' | 'square' | 'diamond2' | 'triangle';
}

export const DIFFS: Record<string, DiffInfo> = {
	diff_basic: { code: 'diff_basic', label: 'BASIC', short: 'BAS', order: 0, accent: '#45c124', symbol: 'triangle' },
	diff_advanced: { code: 'diff_advanced', label: 'ADVANCED', short: 'ADV', order: 1, accent: '#ffba01', symbol: 'triangle' },
	diff_expert: { code: 'diff_expert', label: 'EXPERT', short: 'EXP', order: 2, accent: '#ff7b7b', series: '--d-expert', symbol: 'circle' },
	diff_master: { code: 'diff_master', label: 'MASTER', short: 'MAS', order: 3, accent: '#9f51dc', series: '--d-master', symbol: 'square' },
	diff_remaster: { code: 'diff_remaster', label: 'Re:MASTER', short: 'ReM', order: 4, accent: '#dbaaff', series: '--d-remaster', symbol: 'diamond2' },
	diff_utage: { code: 'diff_utage', label: 'UTAGE', short: 'UTA', order: 5, accent: '#ff6ffd', symbol: 'triangle' }
};

export function diff(code: string | null | undefined): DiffInfo {
	if (code && DIFFS[code]) return DIFFS[code];
	const label = (code ?? '?').replace(/^diff_/, '').toUpperCase();
	return { code: code ?? '', label, short: label.slice(0, 3), order: 9, accent: '#999', symbol: 'triangle' };
}

export const NOTE_LABEL: Record<NoteType, string> = {
	tap: 'Tap',
	hold: 'Hold',
	slide: 'Slide',
	touch: 'Touch',
	break: 'Break'
};

/** "13+" -> 13.6, "13" -> 13 (for sorting). */
export function levelValue(level: string | null | undefined): number {
	if (!level) return -1;
	const m = /^(\d+)(\+?)/.exec(level);
	return m ? Number(m[1]) + (m[2] ? 0.6 : 0) : -1;
}

export function chartTypeLabel(t: string | null | undefined): string {
	if (t === 'music_dx') return 'DX';
	if (t === 'music_standard') return 'STD';
	return t ?? '';
}

/** Rank thresholds, highest first (matches the server's RANKS). */
export const RANK_THRESHOLDS: [number, string][] = [
	[100.5, 'SSS+'], [100.0, 'SSS'], [99.5, 'SS+'], [99.0, 'SS'], [98.0, 'S+'], [97.0, 'S'],
	[94.0, 'AAA'], [90.0, 'AA'], [80.0, 'A'], [0, 'below A']
];
export const rankOf = (a: number | null | undefined) =>
	a == null ? null : RANK_THRESHOLDS.find(([t]) => a >= t)![1];

/** CSS class giving a rank its maishift-style colour (app.css); S and up only. */
export function rankClass(rank: string | null | undefined): string {
	const k: Record<string, string> = { S: 'rk-s', 'S+': 'rk-sp', SS: 'rk-ss', 'SS+': 'rk-ssp', SSS: 'rk-sss', 'SSS+': 'rk-sssp' };
	return (rank && k[rank]) || '';
}
export const achClass = (a: number | null | undefined) => rankClass(rankOf(a));
