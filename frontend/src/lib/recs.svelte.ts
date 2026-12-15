import { api, errorText } from './api.ts';
import { NOTE_LABEL } from './maimai.ts';
import type { LadderStep, NoteType, RatingItem, RatingRecs, UnderItem, UnderRecs } from './types.ts';

export type Tab = 'rating' | 'weak' | 'revisit';
export type Tone = 'up' | 'down' | 'warn';

/** One recommended chart, shaped for both the phone cards and the desktop table. */
export interface RecRow {
	key: string;
	group: 'played' | 'unplayed' | 'weak' | 'revisit';
	title: string;
	difficulty: string | null;
	chartType: string | null;
	constant: number;
	jacketHash: string | null;
	best: number | null;
	usual: number;
	/** big number on the card: "+7" or "−5.6%" */
	headline: string;
	headlineLabel: string;
	tone: Tone;
	targetRank: string | null;
	targetAchievement: number | null;
	/** rating tab only: how hard the step is (share of lost achievement to win back) */
	effort: number | null;
	/** rating tab only: estimated chance of reaching the target, when known */
	chance: number | null;
	gain: number | null;
	ladder: LadderStep[] | null;
	/** one or two plain sentences under the bar */
	why: string[];
}

const pct = (v: number) => `${v.toFixed(2)}%`;
const poolName = (p: 'new' | 'old') => (p === 'new' ? 'New 15' : 'Old 35');

const share = (p: number) => `${Math.round(p * 100)}%`;

function ratingRow(i: RatingItem, floors: Record<'new' | 'old', number>): RecRow {
	const why: string[] = [];
	if (i.chance != null) {
		why.push(
			i.played
				? `${(i.need ?? 0).toFixed(2)}% more for ${i.targetRank}: about a ${share(i.chance)} chance, judging by how players around your rating do on this chart and by your own scores.`
				: `About a ${share(i.chance)} chance of ${i.targetRank} here, judging by players around your rating. Enough to enter your ${poolName(i.pool)} (cut-off ${floors[i.pool]}).`
		);
	} else if (!i.played) {
		why.push(
			`Your usual score here already reaches ${i.targetRank}, enough to enter your ${poolName(i.pool)} (cut-off ${floors[i.pool]}).`
		);
	} else {
		const more = `${(i.need ?? 0).toFixed(2)}%`;
		why.push(
			i.reach === 'within reach'
				? `${more} more for ${i.targetRank}, which your usual score at this constant reaches.`
				: i.reach === 'close'
					? `Only ${more} more for ${i.targetRank}.` +
						((i.achievement ?? 0) > i.expectedAchievement
							? ` You already play this chart ${((i.achievement ?? 0) - i.expectedAchievement).toFixed(2)}% above your usual.`
							: '')
					: `${more} more for ${i.targetRank}. A stretch: ${(i.targetAchievement - i.expectedAchievement).toFixed(2)}% above your usual.`
		);
	}
	return {
		key: `r${i.chartId}`,
		group: i.played ? 'played' : 'unplayed',
		title: i.title ?? `Chart ${i.chartId}`,
		difficulty: i.difficulty,
		chartType: i.chartType,
		constant: i.internalLevel,
		jacketHash: i.jacketHash,
		best: i.achievement,
		usual: i.expectedAchievement,
		headline: `+${i.gain}`,
		headlineLabel: i.need != null ? `${i.need.toFixed(2)}% to ${i.targetRank}` : `rating at ${i.targetRank}`,
		tone: 'up',
		targetRank: i.targetRank,
		targetAchievement: i.targetAchievement,
		effort: i.effort,
		chance: i.chance,
		gain: i.gain,
		ladder: i.ladder,
		why
	};
}

function diagnosis(i: UnderItem): string[] {
	const d = i.diagnosis;
	if (!d) return ['No note breakdown yet. Play it once with the bookmarklet running to see which notes cost you.'];
	const worst = (Object.entries(d.noteTypes) as [NoteType, NonNullable<(typeof d.noteTypes)[NoteType]>][])
		.filter(([, v]) => v.excess != null && v.excess > 0.02 && v.baseline != null)
		.sort((a, b) => b[1].excess! * b[1].notes - a[1].excess! * a[1].notes)
		.slice(0, 2);
	if (!worst.length) return ['Your note accuracy on this chart looks normal; the gap may be from an older play.'];
	return worst.map(
		([t, v], n) =>
			`${NOTE_LABEL[t]}s: ${Math.round(v.errorRate * 100)}%${n === 0 ? ' judged Great or worse' : ''}, vs ${Math.round(v.baseline! * 100)}% usual.`
	);
}

function underRow(i: UnderItem, kind: 'weak' | 'revisit'): RecRow {
	return {
		key: `${kind[0]}${i.chartId}`,
		group: kind,
		title: i.title ?? `Chart ${i.chartId}`,
		difficulty: i.difficulty,
		chartType: i.chartType,
		constant: i.internalLevel,
		jacketHash: i.jacketHash,
		best: i.achievement,
		usual: i.expectedAchievement,
		headline: `−${Math.abs(i.residual).toFixed(1)}%`,
		headlineLabel: 'below usual',
		tone: kind === 'weak' ? 'down' : 'warn',
		targetRank: null,
		targetAchievement: null,
		effort: null,
		chance: null,
		gain: null,
		ladder: kind === 'revisit' ? (i.ladder ?? null) : null,
		why: kind === 'weak' ? diagnosis(i) : ['Likely an old score. One replay should bring it up to your current level.']
	};
}

class Recs {
	status = $state<'idle' | 'loading' | 'ready' | 'error'>('idle');
	error = $state<string | null>(null);
	rating = $state<RatingRecs | null>(null);
	under = $state<UnderRecs | null>(null);

	async load() {
		this.status = 'loading';
		try {
			const [r, u] = await Promise.all([
				api<RatingRecs>('/api/me/recommendations/rating?limit=40'),
				api<UnderRecs>('/api/me/recommendations/underperforming?limit=30')
			]);
			this.rating = r;
			this.under = u;
			this.status = 'ready';
			this.error = null;
		} catch (e) {
			this.status = 'error';
			this.error = errorText(e);
		}
	}

	/** Total DX rating from the two best pools (null until records exist). */
	get total(): number | null {
		const p = this.rating?.pools;
		return p ? p.new.total + p.old.total : null;
	}

	rows(tab: Tab): RecRow[] {
		if (tab === 'rating') {
			const p = this.rating?.pools;
			if (!p) return [];
			const floors = { new: p.new.floor, old: p.old.floor };
			return (this.rating?.items ?? []).map((i) => ratingRow(i, floors));
		}
		if (tab === 'weak') return (this.under?.items ?? []).map((i) => underRow(i, 'weak'));
		return (this.under?.neglected ?? []).map((i) => underRow(i, 'revisit'));
	}
}

export const recs = new Recs();

/** Achievement-axis range for a tab's bars, shared by every row so bars compare. */
export function barRange(rows: RecRow[]): [number, number] {
	const lows = rows.flatMap((r) => [r.best ?? r.usual, r.usual]);
	const lo = Math.min(96, Math.floor(Math.min(...lows, 100) - 1));
	return [lo, 100.5];
}

export const fmtPct = pct;
