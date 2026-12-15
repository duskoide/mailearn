// mailearn collector — run on maimai DX NET (maimaidx.jp or maimaidx-eng.com) while logged in.
// Fetches the recent playlog, opens each play's detail page, and downloads everything
// (including the note-type × judgment table and fast/late) as a JSON file.
// Only plays newer than the last export are fetched (tracked in localStorage).
(async () => {
  const BASE = "/maimai-mobile";
  const DELAY_MS = 600; // be gentle with SEGA's servers
  const LS_KEY = "mailearn:lastPlayKey";
  const NOTE_ROWS = ["tap", "hold", "slide", "touch", "break"];
  const JUDGE_COLS = ["critical", "perfect", "great", "good", "miss"];

  if (!location.pathname.startsWith(BASE)) {
    alert("mailearn: open maimai DX NET (logged in) first, then run this bookmark.");
    return;
  }

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const parser = new DOMParser();
  const getDoc = async (path) => {
    const res = await fetch(BASE + path, { credentials: "include" });
    if (!res.ok) throw new Error(`HTTP ${res.status} on ${path}`);
    const html = await res.text();
    if (/ERROR CODE|エラーコード|メンテナンス中|under maintenance/.test(html)) {
      throw new Error(`DX NET returned an error/maintenance page on ${path}`);
    }
    return parser.parseFromString(html, "text/html");
  };
  // image basename without extension, e.g. ".../diff_master.png?ver=1" -> "diff_master"
  const imgName = (el) => {
    const src = el?.getAttribute("src") ?? "";
    return /\/([^/?#]+)\.(?:png|jpg|jpeg|webp)/i.exec(src)?.[1] ?? null;
  };
  const num = (s) => {
    const t = (s ?? "").replace(/[,\s　]/g, "");
    return /^[+-]?\d+$/.test(t) ? Number(t) : null;
  };
  const fraction = (s) => {
    const m = /([\d,]+)\s*\/\s*([\d,]+)/.exec(s ?? "");
    return m ? [num(m[1]), num(m[2])] : [null, null];
  };
  const text = (el) => (el?.textContent ?? "").trim();

  // ---- list page --------------------------------------------------------
  // Each play block contains div.playlog_top_container; sub_title spans hold
  // "TRACK 04" and "2026/12/14 23:42" (JST).
  const parseHeader = (block) => {
    const spans = block.querySelectorAll("div.sub_title > span");
    const track = /TRACK\s*(\d+)/.exec(text(spans[0]))?.[1];
    const dt = /(\d{4})\/(\d{2})\/(\d{2}) (\d{2}):(\d{2})/.exec(text(spans[1]));
    if (!track || !dt) return null;
    const [, y, mo, d, h, mi] = dt;
    return {
      track: Number(track),
      playedAt: `${y}-${mo}-${d}T${h}:${mi}:00+09:00`,
      difficulty: imgName(block.querySelector("img.playlog_diff")), // diff_basic..diff_remaster, or utage
    };
  };

  const listDoc = await getDoc("/record/");
  const blocks = [...listDoc.querySelectorAll("div.main_wrapper > div")].filter((b) =>
    b.querySelector("div.playlog_top_container"),
  );
  if (!blocks.length) {
    alert("mailearn: no plays found on the record page (logged out, or layout changed?).");
    return;
  }

  const entries = blocks
    .map((b) => {
      const h = parseHeader(b);
      if (!h) return null;
      const titleBlock = b.querySelector("div.basic_block.break")?.cloneNode(true);
      const levelEl = titleBlock?.querySelector("div.music_lv_back");
      const level = text(levelEl);
      levelEl?.remove();
      const idx = b.querySelector("form input[name=idx]")?.getAttribute("value");
      return {
        ...h,
        title: text(titleBlock),
        level,
        chartType: imgName(b.querySelector("img.playlog_music_kind_icon")), // music_dx / music_standard
        jacketHash: /\/img\/Music\/([^/?#]+)\./i.exec(
          b.querySelector("img.music_img")?.getAttribute("src") ?? "",
        )?.[1] ?? null,
        idx,
      };
    })
    .filter(Boolean);

  const keyOf = (e) => `${e.playedAt}|${e.track}|${e.title}|${e.chartType}|${e.difficulty}`;
  entries.forEach((e) => (e.key = keyOf(e)));
  // Newest first on DX NET; stop at the last play we already exported.
  const lastKey = localStorage.getItem(LS_KEY);
  const cut = lastKey ? entries.findIndex((e) => e.key === lastKey) : -1;
  const todo = cut >= 0 ? entries.slice(0, cut) : entries;
  if (!todo.length) {
    alert("mailearn: no new plays since last export.");
    return;
  }
  if (cut < 0 && lastKey) {
    console.warn("mailearn: last exported play not in list — some plays may have been lost (DX NET keeps only recent plays).");
  }

  // ---- detail pages -----------------------------------------------------
  const parseDetail = (doc) => {
    const judgments = {};
    const rows = [...doc.querySelectorAll("table.playlog_notes_detail tr")].filter((r) =>
      r.querySelector("th img"),
    );
    rows.forEach((r, i) => {
      const cells = [...r.querySelectorAll("td")].map((td) => num(td.textContent));
      const name = NOTE_ROWS[i] ?? `row${i}`;
      // Blank row (e.g. TOUCH on STANDARD charts) => null, not zeros.
      judgments[name] = cells.every((c) => c === null)
        ? null
        : Object.fromEntries(JUDGE_COLS.map((c, j) => [c, cells[j] ?? 0]));
    });
    const fl = [...doc.querySelectorAll("div.playlog_fl_block > div")].map((d) =>
      num(d.querySelector("div")?.textContent),
    );
    const scoreBlock = (icon) =>
      [...doc.querySelectorAll("div.playlog_score_block")].find((b) =>
        [...b.querySelectorAll("img")].some((i) => imgName(i) === icon),
      );
    const [maxCombo, totalCombo] = fraction(text(scoreBlock("maxcombo")?.querySelector("div.f_r")));
    const [maxSync, totalSync] = fraction(text(scoreBlock("maxsync")?.querySelector("div.f_r")));
    const ratingText = text(doc.querySelector("div.playlog_rating_detail_block"));
    const resultImgs = [...doc.querySelectorAll("div.playlog_result_innerblock > img")].map(imgName);
    const achTxt = text(doc.querySelector("div.playlog_achievement_txt")).replace(/[%\s]/g, "");
    const [dxScore, dxScoreMax] = fraction(text(doc.querySelector("div.playlog_score_block")));
    return {
      achievement: achTxt ? Number(achTxt) : null, // percent, e.g. 100.2905
      dxScore,
      dxScoreMax,
      comboFlag: resultImgs[0] ?? null, // fc_dummy / fc / fcplus / ap / applus
      syncFlag: resultImgs[1] ?? null,
      achievementNewRecord: !!doc.querySelector("img.playlog_achievement_newrecord"),
      dxScoreNewRecord: !!doc.querySelector("img.playlog_deluxscore_newrecord"),
      fast: fl[0] ?? null,
      late: fl[1] ?? null,
      maxCombo,
      totalCombo,
      maxSync,
      totalSync,
      rating: num(/(\d[\d,]*)/.exec(ratingText)?.[1]),
      ratingDelta: num(/\(([+-]?\d+)\)/.exec(ratingText)?.[1]),
      place: text(doc.querySelector("#placeName > span")) || null,
      judgments,
    };
  };

  const plays = [];
  const failures = [];
  for (let i = 0; i < todo.length; i++) {
    const e = todo[i];
    console.log(`mailearn: ${i + 1}/${todo.length} ${e.title}`);
    try {
      if (!e.idx) throw new Error("no idx");
      const doc = await getDoc(`/record/playlogDetail/?idx=${encodeURIComponent(e.idx)}`);
      const { idx, ...meta } = e;
      plays.push({ ...meta, ...parseDetail(doc) });
    } catch (err) {
      failures.push({ key: e.key, error: String(err) });
      if (/maintenance|error\/maintenance/.test(String(err))) break;
    }
    await sleep(DELAY_MS);
  }

  const out = {
    source: location.host,
    exportedAt: new Date().toISOString(),
    collectorVersion: 1,
    plays,
    failures,
  };
  const blob = new Blob([JSON.stringify(out, null, 1)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `mailearn-plays-${out.exportedAt.replace(/[:.]/g, "-")}.json`;
  document.body.appendChild(a);
  a.click();
  a.remove();

  // Only advance the cursor when every new play was captured, so failed ones are retried next run.
  // (The importer de-duplicates, so re-exporting a play is harmless.)
  if (!failures.length && plays.length) localStorage.setItem(LS_KEY, plays[0].key);
  alert(`mailearn: exported ${plays.length} play(s)` + (failures.length ? `, ${failures.length} failed (see file)` : ""));
})().catch((err) => alert("mailearn error: " + err));
