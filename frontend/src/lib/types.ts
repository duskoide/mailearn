// Response shapes of the FastAPI backend (mailearn/app.py, mailearn/analytics.py).

export const NOTE_TYPES = ['tap', 'hold', 'slide', 'touch', 'break'] as const;
export type NoteType = (typeof NOTE_TYPES)[number];

export interface Me {
	playerId: string;
	handle: string | null;
	region: string | null;
	/** in-game name and icon from maishift; the icon is SEGA's URL, shown as given */
	name: string | null;
	iconUrl: string | null;
	needsRelogin: boolean;
	hasUploadToken: boolean;
	recordsSyncedAt: string | null;
	plays: number;
	records: number;
	/** set when maishift access was lost: data is deleted then unless the player logs in again */
	deleteAt: string | null;
}

export interface Meta {
	notice: string;
}

export interface NoteTypeCell {
	notes: number;
	great: number;
	good: number;
	miss: number;
	errorRate: number | null;
	avgLoss: number | null; // achievement % lost per play
}

export type Group = 'difficulty' | 'level' | 'constant';

export interface NoteTypeRow {
	difficulty: string | null;
	level?: string | null;
	internal_level?: number | null;
	plays: number;
	avgAchievement: number | null;
	noteTypes: Record<NoteType, NoteTypeCell>;
}

export interface TimingRow {
	difficulty: string | null;
	plays: number;
	fast: number | null;
	late: number | null;
	fastShare: number | null;
}

export interface Timing {
	fast: number;
	late: number;
	fastShare: number | null;
	byDifficulty: TimingRow[];
}

export interface Play {
	key: string;
	played_at: string | null;
	track: number | null;
	title: string | null;
	chart_type: string | null;
	difficulty: string | null;
	level: string | null;
	internal_level: number | null;
	jacket_hash: string | null;
	achievement: number | null;
	dx_score: number | null;
	dx_score_max: number | null;
	combo_flag: string | null;
	sync_flag: string | null;
	fast: number | null;
	late: number | null;
	rating: number | null;
	rating_delta: number | null;
	loss: Record<NoteType, number | null>;
	checksPassed: boolean | null; // null = nothing could be checked
}

export interface RecordRow {
	region: string;
	chart_id: number;
	title: string | null;
	chart_type: string | null;
	difficulty: string | null;
	level: string | null;
	internal_level: number | null;
	achievement: number | null;
	combo: string | null;
	sync: string | null;
	dx_score: number | null;
	dx_score_max: number | null;
	rating: number | null;
	rating_accurate: number | null;
	in_best: 'new' | 'old' | null;
}

export interface RefreshResult {
	updated: boolean;
	syncedAt: string | null;
	records?: number;
}

export interface UploadToken {
	token: string;
	bookmarklet: string;
}

// ---- recommendations (mailearn/recommend.py) ----
export interface RecModel {
	fittedFrom: number;
	curve: { internalLevel: number; expected: number }[];
	tailSlopePerLevel: number;
	difficultyOffsets: Record<string, number>;
}

export interface Pool {
	size: number;
	count: number;
	total: number;
	floor: number;
}

/** Rating gain at one rank (S..SSS+), ascending. Reached ranks gain 0. */
export interface LadderStep {
	rank: string;
	achievement: number;
	rating: number;
	reached: boolean;
	gain: number;
	/** chart search only: chance of reaching this rank (null when reached or no community stats) */
	chance?: number | null;
}

export interface RatingItem {
	chartId: number;
	title: string | null;
	chartType: string | null;
	difficulty: string | null;
	level: string | null;
	internalLevel: number;
	jacketHash: string | null;
	pool: 'new' | 'old';
	played: boolean;
	inBest: 'new' | 'old' | null;
	achievement: number | null;
	rank: string | null;
	targetAchievement: number;
	targetRank: string;
	expectedAchievement: number;
	/** from the chance when known (>=60% / >=35% / >=15%); otherwise the own-curve rules */
	reach: 'within reach' | 'close' | 'stretch';
	/** estimated chance of reaching the target: players around this rating on this chart, adjusted
	 * by the player's own scores and current best. Null when maishift has no stats for the chart. */
	chance: number | null;
	/** chance x gain; the server's ordering */
	expectedGain: number;
	/** achievement % still needed (played charts only) */
	need: number | null;
	/** share of the still-lost achievement (101 - best) the step needs; lower is easier */
	effort: number | null;
	ratingNow: number | null;
	ratingAtTarget: number;
	gain: number;
	ladder: LadderStep[];
}

export interface RatingRecs {
	pools: { newVersions: number[]; new: Pool; old: Pool } | null;
	model: RecModel | null;
	items: RatingItem[];
}

export interface DiagNote {
	notes: number;
	errorRate: number;
	baseline: number | null;
	excess: number | null;
}

export interface UnderItem {
	chartId: number;
	title: string | null;
	chartType: string | null;
	difficulty: string | null;
	level: string | null;
	internalLevel: number;
	jacketHash: string | null;
	achievement: number;
	rank: string;
	expectedAchievement: number;
	residual: number;
	inBest: 'new' | 'old' | null;
	diagnosis: { plays: number; weakest: NoteType | null; noteTypes: Partial<Record<NoteType, DiagNote>> } | null;
	/** only on `neglected` items */
	ladder?: LadderStep[] | null;
}

export interface UnderRecs {
	model: RecModel | null;
	byDifficulty: { difficulty: string; records: number; medianResidual: number; offsetUsed: number }[];
	items: UnderItem[];
	neglected: UnderItem[];
}

// ---- trends / repeats (mailearn/analytics.py) ----
export type RateMap = Record<NoteType, { notes: number; errorRate: number | null }>;

export interface TrendWeek {
	weekStart: string; // Monday, JST date
	plays: number;
	avgAchievement: number | null;
	avgInternalLevel: number | null;
	noteTypes: RateMap;
}

export interface Attempt {
	playedAt: string;
	achievement: number | null;
	fast: number | null;
	late: number | null;
	noteTypes: RateMap;
}

export interface RepeatChart {
	chartId: number;
	title: string | null;
	chartType: string | null;
	difficulty: string | null;
	level: string | null;
	internalLevel: number | null;
	jacketHash: string | null;
	plays: number;
	best: number;
	achievementChange: number | null;
	errorRateChange: Record<NoteType, number | null>;
	attempts: Attempt[];
}

export interface SearchChart {
	chartId: number;
	chartType: string | null;
	difficulty: string | null;
	level: string | null;
	internalLevel: number | null;
	pool: 'new' | 'old' | null;
	achievement: number | null;
	rank: string | null;
	combo: string | null;
	rating: number | null;
	inBest: 'new' | 'old' | null;
	/** what the player usually scores at this constant and difficulty (own curve) */
	expectedAchievement: number | null;
	/** S..SSS+, ascending; null without a constant or version */
	ladder: LadderStep[] | null;
}

export interface SearchSong {
	songId: number;
	title: string | null;
	artist: string | null;
	jacketHash: string | null;
	charts: SearchChart[];
}
