"""
strategy/runaway_plan.py  v5.11
v5.11 2026-12-29  OTV5 r243 (HYG.15 #4; record only) — THE ANCHOR STAMP READS THE 1h FORK. The record-only stamp wrote
      anchor_fork15 from the 15m fork_dir read, a fork the engine never builds (derived/forks.FRAMES = 1h, 1d), so it
      was None on every row (ORB dropped its own fork15 the same way). It now writes anchor_fork1h from fork_dir("1h"),
      the fork that exists; nothing reads it to decide anything.
v5.10 2026-12-21  OTV5 r211 (ENTRY.13) — THE ROW IS KEYED BY THE FRESH S, NOT THE 2 s FLUSH. fresh_obs (the observations
      _key_row and the rapid shots' _keyed_shot key the row by) read quote_series only - the 2 s flush - so at a pointer
      fire 0.05 s after the boundary the "freshest" S was up to 2 s old and re-keyed the pointer's row (QQQ 12-21
      09:42:00: pointer 676.56 -> row 676.57, re-keyed by S 676.65 age 1.54 s -> row 676.66, three steps off; the
      MATRIX_DISAGREE beside it compared two 1.5 s-old reads). fresh_obs now takes, per variable, the newer of the
      chain_marks row (the 0.25 s store the pointer reads) and the newest quote_series event; delta stays on
      greeks_series. At a pointer fire the S observation is the pointer's read (or a newer one), so the posted row is
      the pointer's unless a FRESHER option mid keys another (the operator 2026-12-17 freshest-variable rule, unchanged);
      the keyed row decides the hold (R floor, sizing), the size, the shots ladder and the recorded S. A store without
      chain_marks reads as before. No pricing change, no broker call.
v5.9  2026-12-20  OTV5 r209 (ENTRY.12; the operator 2026-12-20: "Dont wait the 2 seconds then. You're giving up the speed and
      accuracy we already have." / "At the close event (trigger) use the next .25s read that comes in & pad it (lightly)
      over mark. Don't wait 1 or 2 seconds, and rapid fire if you have to chase. Our bot is faster than the tape.") — THE
      ARMED FIRE KEYS ITS ACCEPTANCE FROM THE LIVE UNDERLYING POINTER, NOT THE 2 s CANDLE FLUSH. NEW pointer_1m: at the
      minute boundary b, ONE read-only look at the underlying's chain_marks row (the candle feed upserts every received
      quote there every MARKS_INTERVAL_S 0.25 s) + lead_entry.known_through; it is a FRESH POST-BOUNDARY OBSERVATION when
      the store is current past b (known_through >= b) and lead_entry.fresh passes on it (the existing rule: own age <=
      QUOTE_HARD_CAP_S 3 s, info age <= MAX_QUOTE_AGE_S 0.5 s) on a usable bid / ask (ask >= bid > 0); the price is its
      mid. WHY THE MID (PTR_REPLAY_20261220, 215 minute boundaries around the 11 Runaway fires 12-17 / 12-18): the last
      trade at the boundary equals the candle close best (70% the identical row) but the feed stores trades and the
      forming bar on the 2 s flush only (the forming bar as stored at the boundary: 30% identical, 1.2 s old) - the mid is
      the one underlying price written every 0.25 s (33% identical, 54% within one step, |mid - close| median 2 ticks;
      acceptance agreed on 11 / 11 fires and on 208 / 209 boundaries). fire_armed: the same acceptance predicate (a close
      beyond the 50) on the pointer's price, the row looked up by it (m.lookup), the elapsed column keyed by now - b as
      before (the post lands in the 0 s column; ARMED_ELAPSED_S kept as the fallback's axis); no fresh pointer -> today's
      candle path (closed_1m) unchanged, never a refusal. After the boundary the observer slice looks every
      ARMED_POINTER_POLL_S 0.05 s (a store read) until the pointer is fresh, then every ARMED_POLL_S as before. THE CANDLE
      IS THE AUDIT: every pointer-decided boundary (fire, held or no fire) is queued (AUDIT); when that bar's final row
      lands (closed_1m, within ARMED_AUDIT_S 6 s) one INFO line "[armed] POINTER AUDIT" carries both prices, both rows,
      both acceptances and the step difference; a different acceptance or a row more than one step away is a
      MATRIX_DISAGREE (the existing record-only machinery: ARMED_STATS["disagree"], one WARNING, a "matrix_disagree"
      signal-journal row; nothing is cancelled or re-posted by it). The existing r205 withdraw still applies: an ARMED
      fire whose FINAL close is not beyond the 50 is withdrawn by the plan's next tick (_armed_fire_unconfirmed,
      unchanged). The FIRE line names the key ("pointer mid" or "candle close"). main v5.61 keeps the observer slice
      calling fire_armed / next_due while an audit is pending (ARMED or AUDIT). No config, env, configure.sh, unit or
      schema change.
v5.8  2026-12-18  OTV5 r208 (ENTRY.11) — LOG TEXT ONLY: the FIRE line no longer says "no quote read"; it says "no pricing -
      the row as staged, capped at the live ask at the post" (execution/entry_engine v5.30 _live_ask_cap reads the
      contract's newest stored quote once at the post and posts min(staged price, live ask); a stale / missing /
      crossed / zero-bid quote posts nothing and is a MATRIX_MISS of kind ASKCAP_REFUSED through matrix_miss, which
      is unchanged). Nothing else in this file changes.
v5.7  2026-12-17  OTV5 r205 (ARMED; the operator 2026-12-16: "There should be no calculation when it fires, if you worked
      out the multi-point matrix ahead of it." / "That IS precisely the PURPOSE of having a PLAN." / "We don't need a
      'fresh' quote because we already know what the quote should be." / "The matrix should cover everything within 1SD
      of the expected move for a 15-second tick." / "Enter immediately upon a body close over the 50 & take our
      chances." / "Keep the commitment gate") — THE PLAN IS THE STAGED ORDER. While the plan HOLDs only for the 50's
      acceptance (direction, window, re-validation, ATR feasibility all clear; pre-break: the side of the range the
      price sits outside, the forming 1m bar opened inside it) prepare() builds the ARMED MATRIX every tick (NEW
      build_matrix / ArmedMatrix / ArmedRow, module ARMED): acceptance-close prices S_i centred on the price, spanning
      +/- 2 sigma (r205c; r205 / r205b: 1), sigma = max(the realised RMS of 15 s underlying changes over the trailing ARMED_REALISED_WINDOW_S
      600 s of this session, S x IV_atm x sqrt(15 / (252 x 6.5 x 3600))), step = max(one underlying tick, sigma / 20),
      <= ARMED_MAX_ROWS 81 rows (r205c; 40 steps a side: a snap error of at most sigma / 40). Rows on the wrong side of the 50
      are kept as no-fire rows (the lookup is total). Per row: the contract (gamma_leverage_pick at S_i over the chain
      projected to S_i by its own delta / gamma), m* = m0 + delta x dS + 1/2 gamma x dS^2 + theta x dt off the
      contract's basis quote carried forward (the newest stored quote moved by the underlying's change since its
      receipt; + Vega x dIV since r205b, below), the projected ask cap (m* + the
      current half-spread), the led limit (execution/lead_entry.lead_limit on the projected book, capped at the
      projected ask), R* (recorded; r205c: judged by criteria.r_verdict at BUILD, the R >= 1.00 floor), the 20% floor vs the projected spread, and
      - staged by main (sizing, the hard gates) - the size, the admission predicate and COMMIT.2 as ONE isolated
      predicate. A basis quote that is truly dead (> ARMED_BASIS_DEAD_S 10 s old, crossed or missing) is refreshed
      by r204's lead_entry.rest_quote AT BUILD TIME, never at the fire. One log line per tick: sigma realised /
      implied / used, the span, rows passing, the centre row. FIRE (NEW fire_armed, from main's ~2 s observer slice
      and a boundary-aligned slice): the first 1m BODY close beyond the 50 after the build (the engine's own latch
      reads the close, analysis/orb_engine._track_fifty_acceptance) looks up the row nearest the close (bisect, no
      pricing) and posts it at once through the staged poster - no quote read, no freshness check, no pricing,
      greeks, R or sizing call; a close outside the grid snaps to the edge row and is flagged (ARMED_STATS). Projected
      vs realised (S, m, R, price) is logged right after the order is out. Once the 50 is accepted and held the
      ready path stages the order the same way at the price (one row, prep.staged; the signal carries it), so the
      tick path posts the plan's price too. Every existing check, row, verdict and hold text is unchanged (r205c: the R
      floor included - strategy/plan.executable still refuses R < 1.00 on the ready path).
      MATRIX_MISS (the operator 2026-12-17: "It should be a rare occurrence if you're leading it with an accurate trigger
      matrix. If price is outrunning our matrix, that's a bot problem."): every acceptance close outside the +/- 1
      sigma grid (fire_armed) and every Runaway ONE_SHOT_GONE_RAN cancel (execution/entry_engine._cancel ->
      matrix_miss_ran) is a defect: one WARNING "[armed] MATRIX_MISS" line (symbol, contract, the row used, projected
      vs realised S, mark and ask, the miss in ticks and in sigma, the matrix's age) and one signal-journal row
      (event "matrix_miss", analysis/signal_journal -> the warehouse's signal_journal stream) the nightly review counts;
      ARMED_STATS["matrix_miss"]. A RAN cancel still leaves the fire open (r204 C); the next post is the price of the
      CURRENT tick's staged row (stage_one); a tick with no staged price (no basis quote even by REST) falls back to the
      one-shot's stream path (a fresh quote under 0.5 s or no post at all - never a post off a stale quote).
      PRICING (the operator 2026-12-17: "We have to account for some drift without paying the ask on entry."): each row
      is priced at the DRIFTED completion state S_i + mu x dt_lat (mu = the underlying's realised drift over the sigma
      window, the trailing 600 s of the session; dt_lat = ARMED_LATENCY_S 2.0 s, close -> post -> fill) and its limit
      is min(m*, m* + 0.5 x half-spread (r188's wide cap, reused), projected ask - 1 tick) - never the ask; the drift
      and the cap that bound are logged in the ARMED line and at the fire. (This replaces "lead_limit capped at the ask"
      above for the matrix rows and the staged order.) THE MATRIX HAS A TIME AXIS (the operator: "If we account for all
      the possibilities, not knowing what to bid should not be one of our problems."): every row is priced in
      ARMED_ELAPSED_S columns (0, 1, 2, 3 s from the close to the post), each at its own drifted point S_i + mu x
      (elapsed + dt_lat) with its own below-ask limit; the fire picks the row by the close and the column by the elapsed
      time - one pick, no math. Every reachable cell carries a bid or a planned NO_FIRE with its reason (unknown_cells).
      ANY COLUMN KEYS THE ROW (the operator: "Whatever the freshest variable we have will line up with a row on our
      matrix. We don't need them all, we only need one"): each row is one consistent state (S, mark, ask, delta, limit);
      at the fire the FRESHEST of the underlying quote, the option quote and the greeks event (fresh_obs, by timestamp)
      keys the close's contract's row (ArmedMatrix.lookup_by - a nearest pick; S, mark and delta are monotone in S
      within a contract); another observation as fresh (<= 1 s) keying a row more than one step away logs
      MATRIX_DISAGREE (record only, a signal-journal row); the keyed variable and its age are logged at the fire.
      FOLLOW-UP SHOTS ARE PRE-STAGED: every cell carries shots = [its limit, the same contract's next row in the run's
      direction one column later, the one after two columns later] (_stage_shots; the ready path: _stage_one_shots);
      execution/entry_engine re-posts them RAPIDLY from the observer slice after a spread-based rest - a lookup.
      r205b (the fix-up before land; r205 as first built never landed) - THE MATRIX'S IV TERM (the operator 2026-12-17:
      "a second or third fire should catch it, or we need to work on that matrix"; approved as "work on the matrix"):
      every cell's m* = m0 + delta dS + 1/2 gamma dS^2 + theta dt + Vega x dIV (NEW iv_term, price_row's ivs). dIV =
      beta x dS; beta = the contract's OWN IV-vs-spot slope over the trailing ARMED_REALISED_WINDOW_S 600 s of the
      session (NEW iv_slope / iv_points_fit / iv_fit: on the 15 s grid the contract's newest stored quote <= 10 s old,
      the underlying mid at that quote's receipt, the quote mid's Black-Scholes IV (execution/fill_observers.
      implied_vol, r = 0, calendar time to the 16:00 ET expiry); OLS through the origin of the IV changes on the
      underlying changes, shrunk by its t-statistic, beta = b t^2 / (1 + t^2) - no tuned constant; < 8 changes -> no
      term); Vega = the chain row's vega per vol point (lead_entry.read_book now carries chain_marks vega / iv), else
      the Black-Scholes vega at the newest mark IV. Computed at BUILD, once per distinct contract per tick; the fire
      reads the cell (tests/check_armed_fire F2 spies it). ARMED_IV_TERM (True) is one module constant: False = r205's
      m*. Chosen on held-out ticks over the literal dxFeed-greeks-IV slope (TastyTrade's Greeks events arrive ~every
      90 s: a slope existed on 15% of ticks), a Black-Scholes re-price at the mark IV and a calibrated mark-response
      slope (the r205b brief's accuracy table); on fast with-the-run moves across the six replay days the mean m* error
      went +0.94% -> +0.11% (UNH 12-16 +3.66% -> +0.05%), p90 |error| 5.84% -> 4.77%. The ARMED line names each
      contract's slope (raw -> shrunk, t^2, n) and IV; the fire line and the staged order's lwhy carry the cell's term.
      r205c (the final build; the operator 2026-12-17 "Concur, on all points") - (1) THE GRID SPANS +/- 2 SIGMA
      (ARMED_SPAN_SIGMA 2.0; UNH 12-11's 10:05 acceptance close 341.86 fell off the +/- 1 sigma grid and the fire failed
      MATRIX_FAIL; 23 of the replays' 67 matrices' closes were off a +/- 1 sigma grid), step unchanged max(tick,
      sigma / 20), <= ARMED_MAX_ROWS 81 rows; MATRIX_MISS / MATRIX_FAIL / MATRIX_DISAGREE unchanged. (2) THE R FLOOR
      STAYS FOR RUNAWAY (r205's Runaway exemption is gone; criteria.py and plan.py are r204's): every cell
      carries r_ok / r_why = criteria.r_verdict(R*) worked out at BUILD (strict: R* < 1.00 FAILs; relaxed MUTES, as
      everywhere), and ArmedMatrix.hold_reason holds a row whose R* fails ("R floor: R x below 1.00") - read at the
      fire, never computed there. (3) A SHOT miss names the quote that tested it (_tested_txt; execution/entry_engine
      replaces a shot on a quote, not a clock).
      r205d - THE NEXT SHOT IS THE TESTED QUOTE'S ROW (the operator: "Whatever the freshest variable we have will line up
      with a row on our matrix... We act on the earliest clue of what row we're on."): _stage_shots also hangs ONE ladder
      per contract on every cell's staged price (NEW _ladder: the rows' S and, per elapsed column, each cell's m*, delta
      and limit - built at BUILD, shared); NEW shot_from_ladder(ladder, col, cur_S, kind, value) is the pick: the row whose
      column-col value (mid -> m*, delta, S) is nearest, or the current shot's row + 1 when that row is not ahead of it in
      the run's direction. execution/entry_engine._keyed_shot calls it with the miss quote's mid; the pre-staged shots
      stay the fallback. Each cell's staged price also names its column (col).
      r205d LEAD (the operator 2026-12-17: "lead the Mark by padding which row of the matrix we select based on our
      impression of the tape speed: advance more rows for fast tape or lead it by less rows on a slower tape... We have
      to lead it by one or more rows to properly one-shot it.") - EVERY SHOT LEADS ITS KEYED ROW BY k ROWS: at BUILD,
      tape_lead(sigma, direction) takes z = the underlying quote mid's change over the ARMED_LEAD_WINDOW_S 30 s before
      the build, in the run's direction, in 15 s sigmas x sqrt(2) (sigma_15s's own read: chg_lead), and row_lead(z) the
      lead k: ARMED_ROW_LEAD (a plan constant - an int = a fixed k, "ADAPTIVE" = the ARMED_LEAD_MAP step on z, never
      below 1; no config / env key). NEW _apply_lead sets every priced cell's posted limit = min(the same contract's cell
      k rows ahead in the same column, the cell's own ask - 1 tick), never below its own unled limit (limit0); the cell
      records (k, the led row's S, capped). The fire (the close's keyed row) and the keyed shots (the ladder, built after
      the lead) post the led value - a lookup; the ready path's staged order (stage_one / _stage_one_shots, NEW _lead_one)
      prices its row k steps ahead at the tick. The ARMED line names z and k; the fire record carries lead_k, speed_z,
      lead, limit0. SHIPPED: fixed k = 1 (ARMED_ROW_LEAD = 1; the ADAPTIVE map fitted on the design days chose k = 1 in every tape-speed tercile). LEAD_PREREG_20261217 (sha256 3aecc011dc9d0388...; 93 Runaway fires with a held option tape 2026-11-10..12-16, holdout every 3rd day = 31; MARK_TOUCH; the 2 s flush quote model): k = 0 / 1 / 2 / 3 / 4 / 5 first-shot fill 54.8 / 60.2 / 63.4 / 64.5 / 67.7 / 67.7%, fill within 3 shots 90.3 / 92.5 / 92.5 / 93.5 / 94.6 / 94.6%, mean overpay at the fill 0.82 / 0.96 / 1.13 / 1.31 / 1.56 / 1.84 cents, mean value captured at +5 min 5.06 / 5.61 / 5.34 / 4.98 / 3.39 / 3.24 dollars a contract; the ask - 1 tick cap took 19 / 33 / 38 / 49 / 54 of 91 fires at k = 1..5; holdout value -6.89 (k 0) / -6.98 (k 1) dollars a contract
v5.6  2026-12-16  OTV5 r204 (ENTRY.9 B; the operator order 2026-12-16 18:46 ET) — prepare() REPORTS ITS THESIS EVERY TICK to
      execution/entry_engine.thesis_note (NEW _thesis): False with the reason on each early return that ends it - the
      window (clock unreadable, past the cutoff, before the open window), no break direction, the break not re-validated,
      the 50 not accepted, the 50 accepted but not held now; True once the 50 is accepted AND held now, whatever the
      contract, leverage or R gates say after it. The entry engine keeps a resting order while that report holds (a
      contract-gate flicker is not a thesis failure; 12-16 UNH 09:41-10:08 flipped 11 times). Every check, verdict,
      hold text, gate and value is unchanged; a data-starved tick reports nothing.
v5.5  2026-12-13  OTV5 r198 (RUN.14; REC-20261208-2) — DOCS ONLY: the arm is ONE 1m close beyond the 50 (the
      engine's latch, single close as traded) plus the live price beyond at the firing tick (fifty_held_now). The
      plan_tick hold text is kept byte-identical (its "held" is the fifty_held_now half; tests/check_preempt_record R10
      pins the replay digest). Every check, verdict and value unchanged; the atr_pct check records what main hands it.
v5.4  2026-12-12  OTV5 r191 (PRE.7; record only) — THE PREPARED-PLAN RECORD'S HOOKS (contract v1.1b s2, s4). prepare()
      hands utils/preempt_record.note_prepare the tick, the preparation and its references (orb, price, chain, df_1m,
      the break's frozen-band key) right after the tick opens, and nothing else; on a tick that runs the pick it keeps
      the pick's return and gamma_leverage_pick's record-only out-param on the tick (t._rec_pick). _measure is split:
      _measure_compute (the same measurement, writes nothing) + _measure (freezes and logs exactly as before), so the
      record's provisional band before acceptance never writes _frozen (s2.1). Every verdict, check and value unchanged.
v5.3  2026-12-04  OTV5 r178 (MARK.2) — PRICING = "mark": this plan's entries AND exits (every exit reason, the stops
      included) are RAPID MARK ORDERS (execution/mark_order): the current mark of a quote under 2 s old, snapped toward
      the fill side, a 2 s rest, cancel, re-post at the new mark; no opener rung, no better-than-mark rung, no bid or
      MARKET escalation for a stop. "ladder" here restores the r104 / r133 walk and LIVE.6. The operator, 2026-12-04:
      "I think rapid firing Mark orders to open and close is better than what we're doing". Nothing else changes.
v5.2  2026-10-31  OTV5 r68 (CFG.5) — THE OT_RUNAWAY_END IMPORT-TIME NOTICE IS GONE: config v5.10 fixes Runaway's end at 10:30
      and reads no key (the operator, 2026-10-31: "10&11–defaults are fine, take them out"), so there is no set or refused
      value to name. The end itself (config.RUNAWAY_CUTOFF_ET) is unchanged.
v5.1  2026-10-27  OTV5 r44 (BAR.1) — THE LAST CLOSED BAR IS FOUND BY TIME. fifty_held_now's "last closed 1m close", the
      frozen strength window and the re-validation walk read df_1m.iloc[-2] / iloc[:-1], one bar stale on a tick before
      the new minute's first row exists (META 2026-10-27 10:10:00 ET: a Breakout fired on 10:08 while 10:09 had closed
      back inside). They now use utils.time_utils.closed_pos / closed_part(df_1m, now_et); unchanged when the forming
      row is present. GATE tests/check_last_closed_bar.py.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v1.8 2026-10-18  OTV4TEST r289 (RUN.9, mirror of otv4 r492) — passes note= to gamma_leverage_pick and DECLINEs with its
     reason when the first OTM strike of the chain is not a candidate (no nearest-survivor fallback any more).
v1.7 2026-10-05  OTV4TEST r254 (OBS.1) — THE PLAN ALWAYS LOOKS, THE STRATEGY IS GATED ON THE HOUR: Breakout, Runaway and the Hunt are OBSERVED from their entry end to 15:40 - asked, recorded LOG-ONLY, never executed (the operator, 2026-10-05: "the plan always looks, but the strategies are gated on the hour of the day"; "Have those blocked TRADES just to Log only"). Here: past the cutoff the plan keeps looking only while observed.
v1.6  2026-10-03  OTV4TEST r220 (TIME.1) — its private HH:MM parser is utils.time_utils.parse_hm (eight plans carried the same copy), and an UNREADABLE clock is DORMANT - no trade - instead of skipping the window check.
v1.5  2026-10-03  OTV4TEST r193 (CFG.1) — its config dials are read as config.NAME with NO literal fallback; config v4.48 now defines them (they were getattr defaults on names config never had). Values unchanged.
v1.4  2026-10-03  OTV4TEST r189 (RUNW.1) — NAMES THE RUNAWAY END AT IMPORT. When OT_RUNAWAY_END is set it logs
      the end in force at INFO, and a value config REFUSED (malformed, or outside 09:36..15:40) at WARNING with
      the 10:30 it kept instead, so a box that meant 11:30 and typed 1130 is told, not silently held at 10:30.
      The window itself still comes only from config.ENTRY_WINDOWS (r148).
v1.3  2026-09-26  OTV4TEST r148 (WIN.1) — reads its entry window from config with NO literal fallback (one table, config.ENTRY_WINDOWS); a missing name now fails at import instead of silently defaulting. Value unchanged.
v1.2  2026-09-13  OTV4TEST r24 — THE RUNAWAY CANNOT ENTER BELOW ITS OWN 50, AND ITS BREAK
      STATE IS READ FROM THE BOOKS. (1) `runaway_confirmed` — last closed close
      AND live price beyond the 50 — existed with no caller; wired, so the
      session latch alone no longer admits a fill under the line (09-09 T2/T4/T5,
      09-11 T6). (2) the run is SIGNED, which revives the `run <= 0` guard `abs()`
      had disabled. (3) one-per-break and re-validation are derived every call
      from trades.db (`break_last_exit`) and the closed 1m bars since that exit;
      `_reval`/`_last_bar_ts` are gone, so a restart cannot re-open a spent
      break (09-09 11:28, four seconds after a bake). Fails closed on an
      unreadable book. check_runaway_plan R7/R8 re-derived, R14-R18 added.
v1.1  2026-09-09  OTV4TEST r12 — participation read from the prints at the boundary
      (record only; the composite is unchanged) and anchors stamped: charm/vanna at
      the target strike, 15m fork, VWAP distance.
v1.0  2026-09-08  OTV4TEST r3 — THE RUNAWAY PLAN (PLAN_SPEC §30), agreed with
      the operator 2026-09-08. The intent, his words: *"catch an early high
      velocity move from the market open where there's a lot of participation
      and a lot of volume and we just wanna participate in it and when it
      fizzles out … we want out of it."* Starting at the 50.

      ARM — the 50% level ACCEPTED: ONE 1m close beyond it (single close,
      r198 / REC-20261208-2; the live price beyond at the firing tick is
      `fifty_held_now` below). That is the engine's own latch (`orb.fifty_accepted`, r221), now also what
      invalidates the ORB (orb_engine v4.13) — one event, two consumers.
      Direction is the break's. A wick to the 50 arms nothing.

      MEASURE ONCE, AT ARM, AND FREEZE — the move from the boundary to the 50
      is a complete sample: `analysis.trend_strength.measure()` over the bars
      since the impulsive candle gives PACE (displacement per bar against true
      range — the bars-to-the-50 question, normalised) and ACCEPTANCE (where
      the closes sat in their bars). PARTICIPATION (aggressor share from the
      prints) is not wired here yet — recorded None, filed RUN.6 — so the
      composite is the mean of the two available components. Nothing gates on
      it: it is a DIAL.

      BAND FROM STRENGTH, GAMMA INSIDE IT — `gamma_leverage_pick` is unchanged
      and still runs on `run` (distance from the boundary); the plan hands it
      `run × band` where band is a declared prior: grind (< 0.40) 0.5 — nearer
      the money, pay for delta; normal 1.0 — today's rule; rip (≥ 0.70) 1.5 —
      cheaper, further out, gamma does the work. The teenie gate (a floor that
      does not clear its own spread is not a stop) still bounds the cheap end.
      ⚠️ The cutoffs and multipliers are CATEGORY 1 — a baseline so there is a
      starting point, not a fit. They are recorded on every row and fire.

      ONE PER BREAK, ANY EXIT — read from trades.db since r24 (was `FINISHED_BREAKS`, keyed on (direction,
      boundary) as at r174, but a WIN finishes the break too (trade_logger
      v4.9). RE-VALIDATION ON ACTUAL (operator): after any exit the standing
      state never re-fires; the plan watches the closed bars and re-opens the
      break only when the 50 was LOST on a close and then ACCEPTED again
      (close beyond, held). The r179 one-per-session cap is retired for this
      strategy: a new break is a new trade, as it is for the ORB.

      OUTSIDE 09:35–11:30 THE PLAN OBSERVES AND DOES NOT WRITE (dormant, one
      row on the transition). The feasibility floor (ATR) is KEPT by ruling.

      WHAT IT HANDS THE STRATEGY, ready before the fire: direction, the 50,
      the frozen strength vector and band, the contract, premium, floor, R
      (muteable through 09-11), run. The strategy's bars: 50 accepted, break
      not finished, ATR reachable, a contract, R (strict only). Zero of the
      selection lives in the strategy.
"""
from __future__ import annotations

import bisect
import logging
import math
import time
from types import SimpleNamespace as _NS
from typing import Optional

import config
from strategy import observe as _observe   # r254 (OBS.1)
from strategy import criteria as _criteria   # r205c: the R floor on every matrix cell (read via the module)
from strategy.plan import Plan, _n
from strategy.runaway_continuation import (
    ATR_FLOOR_PCT, CUTOFF_ET, _break_key, break_last_exit, gamma_leverage_pick,
    runaway_confirmed, target_delta,
)
from utils.math_utils import safe_float

logger = logging.getLogger(__name__)

# r178 (MARK.2) — how this plan's orders are priced: "mark" (rapid mark orders, execution/mark_order) | "ladder"
# (the r104 / r133 walk). Read by execution.mark_order.pricing_for; no config or env key.
PRICING = "mark"

# ── GATE CATEGORIES AS DATA (WA §36) — the plan's own values ────────────────
GATES = {
    "ATR_FLOOR_PCT": "FEASIBILITY",       # kept by ruling 2026-09-08 (the strategy's)
    "CUTOFF_ET":     "FOUNDATIONAL",      # never relaxed (r176)
    "BAND_GRIND":    "SELECTION",         # prior — a dial, gates nothing
    "BAND_RIP":      "SELECTION",
}

WINDOW_OPEN_ET   = config.ENTRY_OPEN_ET   # r148: no literal fallback
MAX_LOSS_PCT     = float(getattr(config, "RUNAWAY_MAX_LOSS_PCT", 0.20))
# the strength → band prior (category 1: a baseline, recorded, unfitted)
STRENGTH_GRIND   = float(config.RUNAWAY_STRENGTH_GRIND)
STRENGTH_RIP     = float(config.RUNAWAY_STRENGTH_RIP)
BAND_GRIND       = float(config.RUNAWAY_BAND_GRIND)
BAND_NORMAL      = 1.0
BAND_RIP         = float(config.RUNAWAY_BAND_RIP)
MEASURE_MIN_BARS = 2                      # a two-bar rip is a reading, not noise


def band_for(strength: Optional[float]) -> float:
    if strength is None:
        return BAND_NORMAL
    if strength < STRENGTH_GRIND:
        return BAND_GRIND
    if strength >= STRENGTH_RIP:
        return BAND_RIP
    return BAND_NORMAL


from utils.time_utils import parse_hm as _hm      # r220 (TIME.1): the one parser
from utils.time_utils import closed_pos as _closed_pos, closed_part as _closed_part   # r44 (BAR.1)


def _cutoff_hm():
    try:
        h, m = str(CUTOFF_ET).split(":")[:2]
        return int(h), int(m)
    except (ValueError, AttributeError):
        return tuple(config.ENTRY_WINDOWS["RunawayContinuation"][1])   # r148: the table, not a literal


class RunawayPreparation:
    __slots__ = ("tick", "direction", "side", "boundary", "tp50", "run", "strength",
                 "pace", "acceptance", "participation", "band", "contract", "premium",
                 "floor_premium", "leverage", "considered", "r", "structural",
                 "starved", "unmet", "ready", "revalidation", "armed", "staged")

    def __init__(self, tick):
        self.tick = tick
        self.direction = self.side = ""
        self.boundary = self.tp50 = self.run = None
        self.strength = self.pace = self.acceptance = self.participation = None
        self.band = BAND_NORMAL
        self.contract = None
        self.premium = self.floor_premium = self.leverage = self.r = None
        self.considered = 0
        self.structural, self.starved, self.unmet = [], [], []
        self.ready = False
        self.revalidation = ""
        self.armed = None          # r205: the ARMED matrix built this tick (holding only for the acceptance)
        self.staged = None         # r205: the staged order (an ArmedRow at the price) once accepted and held

    def trade_line(self) -> str:
        c = self.contract
        if c is None:
            return "no contract selected"
        return (f"buy {float(c.strike):g}{self.side[0].upper()} @ {_n(self.premium)}  "
                f"floor {_n(self.floor_premium)} (-{MAX_LOSS_PCT:.0%})  R {_n(self.r)}  "
                f"band {self.band:g}x run {_n(self.run)} "
                f"(strength {_n(self.strength)}: pace {_n(self.pace)}, "
                f"acceptance {_n(self.acceptance)})  50% {_n(self.tp50)}")


def _thesis(direction, ok, why, withdraw: bool = False) -> None:
    """r204 (ENTRY.9 B) - this tick's thesis report to the entry engine (a resting order is kept while it holds).
    r205: withdraw=True asks the engine to cancel a resting order now (an ARMED fire the final close did not confirm).
    Never raises; changes nothing the plan decides."""
    try:
        from execution.entry_engine import thesis_note
        if withdraw:
            thesis_note("RunawayContinuation", direction, ok, why, withdraw=True)
        else:
            thesis_note("RunawayContinuation", direction, ok, why)
    except Exception:                                           # noqa: BLE001
        pass


# ══════════════════════════════════════════════════════════════════════════════
# r205 (ARMED) — THE STAGED ORDER: the multi-point matrix, built every tick while the plan holds only for the
# acceptance, looked up (never computed) at the fire. Constants in code, no config / env key (one line each).
# ══════════════════════════════════════════════════════════════════════════════
ARMED_HORIZON_S = 15.0           # the operator: "1SD of the expected move for a 15-second tick" (the tick period)
ARMED_SPAN_SIGMA = 2.0           # the grid spans +/- this many sigma around the price (r205c: 2; r205 / r205b: 1 -
                                 # UNH 12-11's acceptance close fell off a +/- 1 sigma grid; 23 of 67 replay closes did)
ARMED_STEPS_PER_SIGMA = 20       # step = max(one underlying tick, sigma / 20): snap error <= sigma / 40
ARMED_MAX_ROWS = 81              # r205c: 40 steps a side + the centre (2 sigma / (sigma / 20)); on a tick-limited step
                                 # fewer rows cover the same span. Every row is priced at BUILD (never at the fire), so
                                 # the cost is build time only: one gamma_leverage_pick per row + 4 cells per contract row
ARMED_REALISED_WINDOW_S = 600.0  # the realised sigma's look-back (this session only)
ARMED_REALISED_MIN_N = 8         # fewer 15 s changes than this -> no realised sigma (the implied one stands)
ARMED_BASIS_DEAD_S = 10.0        # a basis quote older than this (or crossed / missing) is refreshed by REST at BUILD
ARMED_TTL_S = 20.0               # a matrix older than this never fires (one 15 s tick + 5 s, like ASK_GRACE_S)
ARMED_FINAL_SLACK_S = 0.5        # a closed bar is final once the feed's heartbeat is this far past its end (or a later
                                 # bar row exists): the feed flushes candles every 2 s (data/candle_feed FLUSH_INTERVAL_S)
ARMED_ELAPSED_S = (0.0, 1.0, 2.0, 3.0)   # the matrix's TIME axis: seconds from the close to the post. The close reaches
                                 # the store 0-2 s after the minute (the feed's 2 s candle flush) and the slice posts
                                 # <= 0.25 s later (check_armed_fire F6): 0-2.3 s, plus the bar-final grace margin -> 0..3 s
                                 # at 1 s resolution (a column is a price, not a guess; later than 3.5 s snaps to the 3 s
                                 # column and is flagged LATE)
ARMED_LIMIT_TERMS = ("m*", "mid+0.5half", "ask-1tick")   # the limit = min of these (the operator 2026-12-17: "account
                                 # for some drift without paying the ask"); a one-line edit drops a term (the replay's
                                 # --cap=wide measures the fill rate without the m* term)
ARMED_FRESH_S = 1.0              # MATRIX_DISAGREE: a second observation this fresh that keys a row > 1 step away
ARMED_POLL_S = 0.25              # after a minute boundary the observer slice looks every 0.25 s ...
ARMED_CLOSE_WATCH_S = 3.0        # ... for this long (the bar's final flush lands within one 2 s flush)
ARMED_POINTER_POLL_S = 0.05      # r209: until the live pointer is fresh after a boundary the slice looks this often (one
                                 # read-only store read; the feed writes the underlying's quote every 0.25 s)
ARMED_AUDIT_S = 6.0              # r209: the candle audit waits this long past the boundary for the bar's final row (the
                                 # 2 s flush + the 0.5 s final slack, three flushes); none by then -> one line, no audit
UNDERLYING_TICK = 0.01           # one underlying tick (every roster symbol trades in cents)
ARMED_LATENCY_S = 2.0            # dt_lat, close -> post -> fill: the slice posts <= 0.3 s after the close reaches the store
                                 # (tests/check_armed_fire F6) and the order works ~1-2 s (the paper mark-hold fills in
                                 # 0.6-4.8 s in the replays); = lead_entry.ORDER_LATENCY_S, the price map's own latency
ARMED_IV_TERM = True             # r205b: every cell's m* carries Vega x dIV (dIV = the contract's own IV-vs-spot slope x dS);
                                 # False = r205's m* (no IV term) - the replays' "before"; a one-line edit, no config key
ARMED_LEAD_WINDOW_S = 30.0       # r205d LEAD: the tape speed's look-back before the BUILD (the underlying's quote mid)
ARMED_ROW_LEAD = 1               # r205d LEAD: the rows every shot leads the keyed row by - an int (a fixed k) or "ADAPTIVE"
                                 # (row_lead(speed z), ARMED_LEAD_MAP). A plan constant, never a config / env key. 1 = the
                                 # LEAD_PREREG_20261217 study's pick (93 held-tape fires: k = 1 had the best mean value
                                 # captured; the ADAPTIVE fit chose k = 1 in every tape-speed tercile; k >= 2 eligible nowhere)
ARMED_LEAD_MAP = ((float("-inf"), 1), (0.5164, 1), (0.9689, 1))   # ADAPTIVE: (z threshold, k) ascending - the largest
                                 # threshold <= z gives k; the study's frozen design-day fit (terciles of z), all k = 1
ARMED_IV_QUOTE_AGE_S = 10.0      # an IV-slope grid point's option quote at most this old (= ARMED_BASIS_DEAD_S)
_IV_YEAR_S = 365.0 * 86400.0     # the IV inversion's year, calendar seconds to the 16:00 ET expiry (the chain's theta is
                                 # per calendar day too)
_YEAR_S = 252.0 * 6.5 * 3600.0   # the implied sigma's year, in trading seconds
_THETA_DAY_S = 86400.0           # the chain's theta is per calendar day

ARMED: dict = {}                 # strategy name -> the ArmedMatrix in force (built this tick, staged by main)
ARMED_STATS = {"built": 0, "fires": 0, "held": 0, "off_grid": 0, "no_fire_closes": 0, "matrix_miss": 0, "matrix_fail": 0,
               "lead_capped": 0, "lead_cells": 0,
               "disagree": 0, "keyed_S": 0, "keyed_mid": 0, "keyed_delta": 0}
MISS_LOG: list = []              # the last MATRIX_MISS records (dicts), newest last; kept to 50
ARMED_LOG: list = []             # the last fires (dicts: projected vs realised), newest last; kept to 50
AUDIT: dict = {}                 # r209: name -> the pointer-decided boundary awaiting its candle row (the audit)


class ArmedRow:
    """One completion state of the ARMED matrix: everything the order needs, worked out before the close."""
    __slots__ = ("i", "S", "fire", "run", "contract", "occ", "sym", "strike", "m_star", "half", "ask_cap", "limit",
                 "lwhy", "delta", "gamma", "r", "floors_ok", "why", "book", "basis", "signal", "sizing", "contracts",
                 "size_ok", "staged_price", "drift", "cap_bound", "cells", "iv_term", "d_iv", "ivs", "r_ok", "r_why",
                 "ask1", "limit0", "lead")

    def __init__(self, i, S, fire, run):
        self.i, self.S, self.fire, self.run = i, float(S), bool(fire), run
        self.contract = None
        self.occ = self.sym = ""
        self.strike = self.m_star = self.half = self.ask_cap = self.limit = self.r = None
        self.delta = self.gamma = None
        self.lwhy = self.why = self.basis = ""
        self.floors_ok = False
        self.book = self.signal = self.sizing = self.staged_price = None
        self.contracts = 0
        self.size_ok = None                # None = not staged (main fills it)
        self.drift, self.cap_bound = 0.0, ""
        self.iv_term, self.d_iv, self.ivs = 0.0, 0.0, None   # r205b: the cell's Vega x dIV, its dIV, the slope fit
        self.cells = {}                    # elapsed s -> the cell (its own drifted price, limit, cap, floors)
        self.ask1 = self.limit0 = None    # r205d LEAD: the cell's own ask - 1 tick, its unled limit
        self.lead = None                   # r205d LEAD: (k, the led row's S, capped by ask - 1 tick)
        self.r_ok, self.r_why = None, ""   # r205c: the R floor's verdict on R*, worked out at BUILD (criteria.r_verdict)

    def line(self) -> str:
        if self.contract is None:
            return f"S {self.S:.2f} {'FIRE' if self.fire else 'no-fire'}: {self.why or 'no contract'}"
        return (f"S {self.S:.2f} {'FIRE' if self.fire else 'no-fire'} {' '.join(self.occ.split())}"
                f" m* {_n(self.m_star)} (drift {self.drift:+.3f}) ask {_n(self.ask_cap)} limit {_n(self.limit)}"
                f" [{self.cap_bound or '-'} bound] x{self.contracts} R {_n(self.r)}"
                + (f" ({self.why})" if self.why else ""))


class ArmedMatrix:
    """The staged order: rows sorted by S, the pre-evaluated hard gates and COMMIT.2 (main stages them), the poster."""

    def __init__(self, name, symbol, direction, tp50, boundary, S0, built_at, seen_bar_end, sig, step, rows,
                 band, provisional):
        self.name, self.symbol, self.direction = name, symbol, direction
        self.tp50, self.boundary, self.S0 = float(tp50), float(boundary), float(S0)
        self.built_at, self.seen_bar_end = float(built_at), float(seen_bar_end or 0.0)
        self.sig = sig                      # {"realised", "implied", "used", "n"}
        self.step, self.rows, self.band, self.provisional = step, rows, band, bool(provisional)
        self.S_list = [r.S for r in rows]
        self.admit_ok, self.admit_why = None, "not staged"
        self.commit2_ok, self.commit2_why = None, "not staged"   # COMMIT.2: ONE isolated predicate (remove = this pair)
        self.poster = None
        self.staged = False
        self.fired = False
        self.checked_end = 0.0
        self.speed_z, self.lead_k = None, 0  # r205d LEAD: the tape speed at the build and the row lead every shot carries

    def lookup(self, close):
        """(row, off_grid) - the row nearest `close` on the FIRE side (a close beyond the 50 never snaps to a no-fire
        row); off_grid when the close lies more than half a step outside the grid (snapped to the edge row). Bisect
        only: no pricing."""
        rows = self.rows
        if not rows:
            return None, True
        j = bisect.bisect_left(self.S_list, close)
        cand = [k for k in (j - 1, j) if 0 <= k < len(rows)]
        k = min(cand, key=lambda k: abs(rows[k].S - close))
        if not rows[k].fire:                                 # the 50 sits between two rows: the nearest FIRE row
            fire_k = [x for x in range(len(rows)) if rows[x].fire]
            if fire_k:
                k = min(fire_k, key=lambda x: abs(rows[x].S - close))
        off = close < self.S_list[0] - 0.5 * self.step - 1e-9 or close > self.S_list[-1] + 0.5 * self.step + 1e-9
        return rows[k], off

    def rows_of(self, occ):
        """The rows of one contract, in S order - within a contract S, the mark and delta are monotone together (a
        call's rise with S, a put's fall), so each column is an index."""
        return [r for r in self.rows if r.occ == occ and r.contract is not None]

    def lookup_by(self, kind, value, occ, col):
        """The row of contract `occ` nearest `value` in column `kind` ("S": the row's S; "mid": the cell's projected
        mark; "delta": the cell's delta) at elapsed column `col`. A pick (nearest), no pricing."""
        best, bd = None, None
        for r in self.rows_of(occ):
            c = r.cells.get(col) if r.cells else None
            v = r.S if kind == "S" else (getattr(c, "m_star", None) if kind == "mid" else getattr(c, "delta", None))
            if v is None:
                continue
            dd = abs(float(v) - float(value))
            if bd is None or dd < bd:
                best, bd = r, dd
        return best

    def hold_reason(self, row) -> str:
        """'' when the row may post; else why not. Reads the pre-evaluated fields only."""
        if row is None:
            return "no row"
        if not row.fire:
            return f"row S {row.S:.2f} is on the wrong side of the 50 {self.tp50:.2f}"
        if row.contract is None or row.limit is None:
            return row.why or "no contract / no price staged for this row"
        if not row.floors_ok:
            return row.why or "the 20% floor does not clear the projected spread"
        if row.r_ok is not True:                                # r205c: the R floor (R_FLOOR 1.00), pre-evaluated
            return f"R floor: {row.r_why or 'R not evaluated'}"
        if self.admit_ok is not True:
            return f"admission: {self.admit_why}"
        if self.commit2_ok is not True:                         # COMMIT.2, the one predicate (operator: keep it)
            return f"COMMIT.2: {self.commit2_why}"
        if row.size_ok is not True:
            return f"sizing: {row.why or 'not sized'}"
        return ""


def disarm(name: str = "RunawayContinuation", why: str = "") -> None:
    """Drop the matrix in force (a new tick, a lost hold). Never raises."""
    try:
        if ARMED.pop(name, None) is not None and why:
            logger.debug("[armed] %s disarmed: %s", name, why)
    except Exception:                                           # noqa: BLE001
        pass


def _session_open_epoch(now: float) -> float:
    try:
        from datetime import datetime
        from utils.time_utils import ET
        d = datetime.fromtimestamp(float(now), ET)
        return d.replace(hour=9, minute=30, second=0, microsecond=0).timestamp()
    except Exception:                                           # noqa: BLE001
        return float(now) - ARMED_REALISED_WINDOW_S


def sigma_15s(symbol, now, price, iv_atm, db_path=None):
    """{"realised", "implied", "used", "n"}: the expected 15 s underlying move. realised = the RMS of the 15 s changes of
    the underlying's quote mid (sampled on a 15 s grid) over the trailing ARMED_REALISED_WINDOW_S of this session (None
    under ARMED_REALISED_MIN_N changes); implied = S x IV_atm x sqrt(15 / (252 x 6.5 x 3600)); used = the larger.
    READ-ONLY. Never raises."""
    out = {"realised": None, "implied": None, "used": None, "n": 0, "drift": 0.0}
    try:
        from execution import lead_entry as _LE
        t0 = max(float(now) - ARMED_REALISED_WINDOW_S, _session_open_epoch(now))
        c = _LE._ro(db_path)
        try:
            rows = c.execute("SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol = ? AND "
                             "ts_epoch >= ? AND ts_epoch <= ? ORDER BY ts_epoch",
                             (str(symbol), t0 - 30.0, float(now))).fetchall()
        finally:
            c.close()
        mids = [(float(t), _LE._mid(b, a)) for t, b, a in rows]
        mids = [x for x in mids if x[1] is not None]
        grid, j, last = [], 0, None
        tk = t0
        while tk <= float(now) + 1e-9:
            while j < len(mids) and mids[j][0] <= tk:
                last = mids[j][1]
                j += 1
            grid.append(last)
            tk += ARMED_HORIZON_S
        d = [b - a for a, b in zip(grid, grid[1:]) if a is not None and b is not None]
        out["n"] = len(d)
        old = [x[1] for x in mids if x[0] <= float(now) - ARMED_LEAD_WINDOW_S]   # r205d LEAD: the tape's last 30 s
        if mids and old:
            out["chg_lead"] = mids[-1][1] - old[-1]
        if len(d) >= ARMED_REALISED_MIN_N:                      # mu: the mean 15 s change per second, same window
            out["drift"] = sum(d) / (len(d) * ARMED_HORIZON_S)
        if len(d) >= ARMED_REALISED_MIN_N:
            out["realised"] = math.sqrt(sum(x * x for x in d) / len(d))
    except Exception:                                           # noqa: BLE001
        pass
    try:
        p, iv = float(price or 0.0), float(iv_atm or 0.0)
        if p > 0 and 0 < iv < 10:
            out["implied"] = p * iv * math.sqrt(ARMED_HORIZON_S / _YEAR_S)
    except (TypeError, ValueError):
        pass
    vals = [v for v in (out["realised"], out["implied"]) if v]
    out["used"] = max(vals) if vals else None
    return out


def grid_prices(S0, sigma, tick=UNDERLYING_TICK):
    """(step, [S_i]) - centred on S0, +/- ARMED_SPAN_SIGMA x sigma, step = max(tick, sigma / ARMED_STEPS_PER_SIGMA),
    at most ARMED_MAX_ROWS rows (k <= (ARMED_MAX_ROWS - 1) / 2 steps a side). The centre is S0 on the tick grid."""
    step = max(float(tick), float(sigma) / ARMED_STEPS_PER_SIGMA)
    n_t = -(-(step / tick - 1e-9) // 1)                          # whole ticks, up (the underlying's grid, not a price)
    step = n_t * tick
    k = min(int(-(-(ARMED_SPAN_SIGMA * float(sigma) / step - 1e-9) // 1)), (ARMED_MAX_ROWS - 1) // 2)
    c = int(float(S0) / tick + 0.5) * tick
    return round(step, 6), [round(c + i * step, 6) for i in range(-k, k + 1)]


def _expiry_epoch(contract):
    """The contract's expiry, 16:00 ET of OptionContract.expiry (YYYY-MM-DD), as an epoch; None when unreadable."""
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo                           # not utils.time_utils.ET: a pytz zone as tzinfo= is LMT
        d = datetime.strptime(str(getattr(contract, "expiry", "") or "")[:10], "%Y-%m-%d")
        return datetime(d.year, d.month, d.day, 16, 0, tzinfo=ZoneInfo("America/New_York")).timestamp()
    except Exception:                                           # noqa: BLE001
        return None


def _is_call(contract) -> bool:
    return str(getattr(contract, "option_type", "C") or "C").upper().startswith("C")


def iv_fit(points):
    """The IV-vs-spot slope of consecutive grid points [(u, iv)]: OLS through the origin of the IV changes on the
    underlying changes, b = sum(dS dIV) / sum(dS^2), then SHRUNK toward 0 by its own t-statistic, beta = b t^2 / (1 + t^2)
    (t^2 = b^2 sum(dS^2) / s^2, s^2 the residual variance) - a noisy slope counts for little, a clear one almost in full;
    no tuned constant. {"beta", "beta_raw", "t2", "n"}; beta None under ARMED_REALISED_MIN_N changes. Pure."""
    dx = [b[0] - a[0] for a, b in zip(points, points[1:])]
    dy = [b[1] - a[1] for a, b in zip(points, points[1:])]
    out = {"beta": None, "beta_raw": None, "t2": None, "n": len(dx)}
    sxx = sum(x * x for x in dx)
    if len(dx) < ARMED_REALISED_MIN_N or sxx <= 0:
        return out
    b = sum(x * y for x, y in zip(dx, dy)) / sxx
    res = [y - b * x for x, y in zip(dx, dy)]
    s2 = sum(r * r for r in res) / max(1, len(res) - 1)
    t2 = (b * b * sxx / s2) if s2 > 0 else 1e9
    out.update(beta_raw=b, t2=t2, beta=b * t2 / (1.0 + t2))
    return out


def iv_points_fit(oq, uq, *, K, call, exp_epoch, t0, now):
    """iv_slope's pure part: oq / uq = [(ts, bid, ask)] of the contract and the underlying. On the 15 s grid t0..now:
    the contract's newest quote <= ARMED_IV_QUOTE_AGE_S old, the underlying mid at that quote's receipt, the quote mid's
    Black-Scholes IV (fill_observers.implied_vol, r = 0, calendar time to expiry) -> iv_fit, plus the newest point's
    IV and BS vega per vol point. Never raises."""
    from execution import fill_observers as _FO
    out = {"beta": None, "beta_raw": None, "t2": None, "n": 0, "iv": None, "vega_bs": None}
    try:
        oq = [(float(t), float(b), float(a)) for t, b, a in oq if a and b and float(a) >= float(b) > 0]
        um = [(float(t), 0.5 * (float(b) + float(a))) for t, b, a in uq if a and b and float(a) >= float(b) > 0]
        ut = [x[0] for x in um]
        ot = [x[0] for x in oq]
        pts, last_iv = [], None
        tk = float(t0)
        while tk <= float(now) + 1e-9:
            j = bisect.bisect_right(ot, tk)
            if j:
                q = oq[j - 1]
                if tk - q[0] <= ARMED_IV_QUOTE_AGE_S:
                    k = bisect.bisect_right(ut, q[0])
                    if k:
                        u = um[k - 1][1]
                        T = max(float(exp_epoch) - q[0], 60.0) / _IV_YEAR_S
                        v = _FO.implied_vol(0.5 * (q[1] + q[2]), u, float(K), T, bool(call))
                        if v is not None and 0.0 < v < 4.99:
                            pts.append((u, v))
                            last_iv = (u, v, T)
            tk += ARMED_HORIZON_S
        out.update(iv_fit(pts))
        if last_iv is not None:
            u, v, T = last_iv
            d1 = (math.log(u / float(K)) + 0.5 * v * v * T) / (v * math.sqrt(T))
            out["iv"] = v
            out["vega_bs"] = u * math.exp(-0.5 * d1 * d1) / math.sqrt(2.0 * math.pi) * math.sqrt(T) / 100.0
    except Exception:                                           # noqa: BLE001
        pass
    return out


def iv_slope(contract, now, db_path=None):
    """r205b - THE CONTRACT'S OWN IV-vs-SPOT SLOPE over the trailing ARMED_REALISED_WINDOW_S of this session (the
    operator 2026-12-17: "If price is outrunning our matrix, that's a bot problem ... or we need to work on that
    matrix"). On the sigma window's 15 s grid: the contract's newest stored quote (<= ARMED_IV_QUOTE_AGE_S old), the
    underlying's mid at that quote's receipt, and the quote mid's Black-Scholes implied vol (execution/fill_observers,
    r = 0, calendar time to the 16:00 ET expiry); iv_fit over consecutive points. Also the newest point's IV and the
    Black-Scholes vega there (per vol point; the fallback when the chain row carries no vega). READ-ONLY, BUILD time
    only (never the fire). {"beta", "beta_raw", "t2", "n", "iv", "vega_bs", "why"}. Never raises."""
    out = {"beta": None, "beta_raw": None, "t2": None, "n": 0, "iv": None, "vega_bs": None, "why": ""}
    try:
        from execution import lead_entry as _LE
        sym = str(getattr(contract, "streamer_symbol", "") or "")
        K = float(getattr(contract, "strike", 0) or 0)
        exp = _expiry_epoch(contract)
        if not sym or K <= 0 or exp is None:
            out["why"] = "no streamer symbol / strike / expiry"
            return out
        call = _is_call(contract)
        now = float(now)
        t0 = max(now - ARMED_REALISED_WINDOW_S, _session_open_epoch(now))
        c = _LE._ro(db_path)
        try:
            oq = c.execute("SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol = ? AND "
                           "ts_epoch >= ? AND ts_epoch <= ? ORDER BY ts_epoch",
                           (sym, t0 - ARMED_IV_QUOTE_AGE_S, now)).fetchall()
            uq = c.execute("SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol = ? AND "
                           "ts_epoch >= ? AND ts_epoch <= ? ORDER BY ts_epoch",
                           (str(config.INSTRUMENT), t0 - 30.0, now)).fetchall()
        finally:
            c.close()
        out.update(iv_points_fit(oq, uq, K=K, call=call, exp_epoch=exp, t0=t0, now=now))
        if out["beta"] is None:
            out["why"] = f"{out['n']} IV changes (< {ARMED_REALISED_MIN_N}) - no IV term"
    except Exception as exc:                                    # noqa: BLE001
        out["why"] = f"IV slope unreadable ({type(exc).__name__}: {exc})"
    return out


def iv_term(book, ivs, dS):
    """(dollars, dIV, vega, how) - the cell's Vega x dIV: dIV = ivs beta x dS (beta: iv_slope, per $ of the underlying),
    vega = the chain row's vega (book.vega, per vol point - TastyTrade / dxFeed) or, when the row has none, the
    Black-Scholes vega at the contract's mark-implied IV (ivs vega_bs). (0.0, 0.0, None, why) when off or unknown."""
    if not ARMED_IV_TERM:
        return 0.0, 0.0, None, "IV term off"
    if not ivs or ivs.get("beta") is None:
        return 0.0, 0.0, None, (ivs or {}).get("why") or "no IV slope"
    vg = getattr(book, "vega", None)
    try:
        vg = float(vg) if vg is not None else 0.0
    except (TypeError, ValueError):
        vg = 0.0
    how = "chain vega"
    if not (0.0 < vg < 1e3):
        vg, how = float(ivs.get("vega_bs") or 0.0), "BS vega"
    if vg <= 0.0:
        return 0.0, 0.0, None, "no vega"
    d_iv = float(ivs["beta"]) * float(dS)
    return vg * 100.0 * d_iv, d_iv, vg, how


def _proj(c, dS):
    """A chain contract seen at the underlying + dS: bid / ask / mark moved by delta x dS + 1/2 gamma x dS^2, delta by
    gamma x dS (what gamma_leverage_pick reads). The contract object rides along as _src."""
    d, g = float(getattr(c, "delta", 0) or 0), float(getattr(c, "gamma", 0) or 0)
    sh = d * dS + 0.5 * g * dS * dS
    bid = float(getattr(c, "bid", 0) or 0)
    ask = float(getattr(c, "ask", 0) or 0)
    mark = float(getattr(c, "mark", 0) or 0)
    return _NS(strike=getattr(c, "strike", 0), bid=(max(0.0, bid + sh) if bid > 0 else 0.0),
               ask=(max(0.0, ask + sh) if ask > 0 else 0.0), mark=(max(0.0, mark + sh) if mark > 0 else 0.0),
               delta=d + g * dS, gamma=g, _src=c)


def _basis(contract, now, strategy="RunawayContinuation", db_path=None):
    """(book, how) - the contract's basis quote: the newest stored quote (lead_entry.read_book: bid / ask, its receipt,
    the underlying at it, the live greeks, the tape's v / ATR); truly dead (> ARMED_BASIS_DEAD_S old, crossed,
    missing) -> ONE r204 REST snapshot (lead_entry.rest_quote) AT BUILD TIME for a REST_QUOTE_STRATEGIES plan; (None,
    why) when neither."""
    from execution import lead_entry as _LE
    sym = str(getattr(contract, "streamer_symbol", "") or "")
    if not sym:
        return None, "no streamer symbol"
    book = _LE.read_book(sym, config.INSTRUMENT, now, db_path)
    if book is not None and float(now) - float(book.q_rx or 0.0) <= ARMED_BASIS_DEAD_S:
        return book, f"stream {float(now) - float(book.q_rx):.1f} s"
    why = "no usable stored quote" if book is None else f"stored quote {float(now) - float(book.q_rx):.1f} s old"
    if strategy not in _LE.REST_QUOTE_STRATEGIES:
        return None, why
    q, lat = _LE.rest_quote(str(getattr(contract, "symbol", "") or ""))
    if q is None:
        return None, f"{why}; {lat}"
    rx = time.time()
    return _LE.snapshot_book(book, sym, q[0], q[1], rx), f"REST {q[0]:.2f}/{q[1]:.2f} at build ({why})"


def price_row(row, book, now_u, t_fire, theta=0.0, drift=0.0, elapsed=0.0, ivs=None):
    """Fill row's price fields from the basis `book` carried forward to the DRIFTED completion state S_i + mu x dt_lat
    at t_fire + dt_lat (r205 pricing; the operator 2026-12-17: "We have to account for some drift without paying the
    ask on entry."): mu = `drift`, the underlying's realised drift ($/s, signed) over the sigma window (sigma_15s),
    dt_lat = ARMED_LATENCY_S (close -> post -> fill). m* = m0 + delta x dS + 1/2 gamma x dS^2 + theta x dt (dS from the
    underlying at the quote's receipt - the tick's price when the store has none - to the drifted S; dt from the
    receipt to t_fire + dt_lat) + Vega x dIV (r205b, iv_term: dIV = `ivs` beta x dS, the contract's own IV-vs-spot
    slope; 0 when ARMED_IV_TERM is False or no slope). The half-spread h is the
    basis quote's; the projected ask = m* + h. THE LIMIT NEVER PAYS THE ASK: min(m* (to the nearest tick), m* +
    lead_entry.WIDE_CAP_FRAC (0.5) x h (r188's wide cap - the same idea, reused), the projected ask - 1 tick), the caps
    down to the tick; row.cap_bound names the term that bound. Never raises; a row it cannot price keeps limit None
    with the reason."""
    try:
        from execution import lead_entry as _LE
        from execution.entry_ladder import _increment
        from execution.tick_size import snap_fill
        b, a = float(book.bid), float(book.ask)
        if a <= 0 or b < 0 or a < b:
            row.why = f"the basis quote is unusable ({b} / {a})"
            return row
        m0, h = 0.5 * (a + b), 0.5 * (a - b)
        u0 = book.u_at_q if getattr(book, "u_at_q", None) is not None else (
            book.u if getattr(book, "u", None) is not None else now_u)
        row.drift = float(drift or 0.0) * (float(elapsed) + ARMED_LATENCY_S)   # mu x (elapsed since the close + dt_lat)
        S_d = float(row.S) + row.drift
        dS = S_d - float(u0)
        d = float(book.delta or 0.0)
        d = d if -1.0 <= d <= 1.0 else 0.0
        g = float(book.gamma or 0.0)
        g = g if 0.0 <= g < 1.0 else 0.0
        dt = max(0.0, float(t_fire) + ARMED_LATENCY_S - float(book.q_rx or t_fire))
        m = m0 + d * dS + 0.5 * g * dS * dS + float(theta or 0.0) * dt / _THETA_DAY_S
        row.iv_term, row.d_iv, _vg, _ivhow = iv_term(book, ivs, dS)      # r205b: + Vega x dIV
        m += row.iv_term
        m = max(m, 0.01)
        row.m_star, row.half, row.ask_cap = round(m, 4), round(h, 4), round(m + h, 4)
        row.delta, row.gamma = d + g * dS, g
        pb = _NS(sym=book.sym, bid=max(0.0, m - h), ask=m + h, q_rx=float(t_fire), known=float(t_fire),
                 delta=d + g * dS, gamma=g, u=S_d, u_at_q=S_d, v=float(getattr(book, "v", 0) or 0),
                 atr_s=getattr(book, "atr_s", None))
        row.book = pb
        inc = _increment(config.INSTRUMENT, m, pb.bid, pb.ask)
        inc = float(inc) if inc and float(inc) > 0 else 0.01
        _dn, _up = snap_fill(m + 1e-9, "sell", inc=inc), snap_fill(m - 1e-9, "buy", inc=inc)
        terms = {"m*": (_dn if (m - _dn) <= (_up - m) else _up),   # m* to the nearest tick
                 "mid+0.5half": snap_fill(m + _LE.WIDE_CAP_FRAC * h + 1e-9, "sell", inc=inc),
                 "ask-1tick": snap_fill(m + h - 0.5 * inc, "sell", inc=inc)}
        allt = dict(terms)
        terms = {k: v for k, v in terms.items() if k in ARMED_LIMIT_TERMS} or terms
        bound = min(terms, key=lambda k: (terms[k], ["m*", "mid+0.5half", "ask-1tick"].index(k)))
        lim = terms[bound]
        if lim <= 0:
            row.why = f"no price under the projected ask {m + h:.2f} on the {inc:.2f} tick"
            return row
        row.limit, row.cap_bound = round(lim, 4), bound
        row.ask1 = round(allt["ask-1tick"], 4)                  # r205d LEAD: the cap a led limit never passes
        row.lwhy = (f"ARMED price: S {row.S:.2f} + drift {row.drift:+.3f} ({float(drift or 0.0):+.4f}/s x "
                    f"({float(elapsed):g} + {ARMED_LATENCY_S:g}) s) -> m* {m:.3f} (IV term {row.iv_term:+.3f}: "
                    + (f"{_ivhow} {_vg:.4f} x dIV {row.d_iv:+.4f} = beta {float(ivs['beta']):+.5f}/$ x dS {dS:+.3f}"
                       if _vg is not None else _ivhow)
                    + f"); limit = min(m* {allt['m*']:.2f}, mid + 0.5 x half "
                    f"{allt['mid+0.5half']:.2f}, ask - 1 tick {allt['ask-1tick']:.2f}; in force {'/'.join(terms)}) = {lim:.2f} ({bound} bound); "
                    f"never the ask {m + h:.2f}")
        return row
    except Exception as exc:                                    # noqa: BLE001
        row.why = f"row not priced ({type(exc).__name__}: {exc})"
        return row


LIVE_LIMIT_TERMS = ("mid+0.5half", "ask-1tick")   # r209: the post's limit on the contract's LIVE read = min of these
                                 # (ARMED_LIMIT_TERMS' own two live-book terms: the pad is a quarter of the spread over the
                                 # mark, never the ask; the projected m* term has no live meaning), never under the mid


def live_limit(bid, ask, inc):
    """r209 - THE LIVE PRICE of a staged post (the operator 2026-12-20: "use the next .25s read that comes in & pad it
    (lightly) over mark"): on the contract's live bid / ask and its tick `inc`, (limit, bound, how):
    min("mid+0.5half" = mid + 0.5 x half-spread snapped DOWN, "ask-1tick" = the first tick under the ask - price_row's
    own two terms); when that is under the mid (a one-tick or locked market: ask - 1 tick = the bid), the mid snapped UP
    to the tick ("mid" bound: on a one-tick market that is the ask, on a locked market the ask = the mid); never above
    the ask (the caller's r208 cap also holds it). None on an unusable book. Pure."""
    try:
        from execution.tick_size import snap_fill
        b, a, inc = float(bid), float(ask), float(inc)
        if not (a >= b > 0) or inc <= 0:
            return None, "", f"unusable live book {b} / {a}"
        m, h = 0.5 * (a + b), 0.5 * (a - b)
        terms = {"mid+0.5half": snap_fill(m + 0.5 * h + 1e-9, "sell", inc=inc),
                 "ask-1tick": snap_fill(a - 0.5 * inc, "sell", inc=inc)}
        terms = {k: v for k, v in terms.items() if k in LIVE_LIMIT_TERMS}
        bound = min(terms, key=lambda k: (terms[k], list(LIVE_LIMIT_TERMS).index(k)))
        lim = terms[bound]
        if lim < m - 1e-9:
            lim, bound = snap_fill(m - 1e-9, "buy", inc=inc), "mid"
        lim = min(lim, a)
        how = (f"live {b:.2f} / {a:.2f}: min(mid + 0.5 x half {terms.get('mid+0.5half', float('nan')):.2f}, ask - 1 tick "
               f"{terms.get('ask-1tick', float('nan')):.2f}) = {lim:.2f} ({bound} bound; mid {m:.3f}, tick {inc:g})")
        return round(lim, 4), bound, how
    except Exception as exc:                                    # noqa: BLE001
        return None, "", f"live price failed ({type(exc).__name__}: {exc})"


def _r_of(row, prem):
    try:
        if row.run is None or row.run <= 0 or not prem or prem <= 0:
            return None
        gain = abs(float(row.delta or 0.0)) * row.run + 0.5 * float(row.gamma or 0.0) * row.run * row.run
        return round(gain / (float(prem) * MAX_LOSS_PCT), 4)
    except Exception:                                           # noqa: BLE001
        return None


def build_matrix(*, name, chain, direction, tp50, boundary, band, price_now, now, seen_bar_end, provisional=False,
                 sigma=None, db_path=None):
    """THE ARMED MATRIX (header v5.7). Returns an ArmedMatrix, or (None, why). Writes nothing; never raises."""
    try:
        side = "call" if direction == "long" else "put"
        contracts = list((chain.calls if side == "call" else chain.puts) or [])
        if not contracts:
            return None, f"no {side}s on the chain"
        sig = sigma if sigma is not None else sigma_15s(config.INSTRUMENT, now, price_now,
                                                        getattr(chain, "atm_iv", 0.0), db_path)
        if not sig.get("used"):
            return None, "no sigma (no realised 15 s changes and no ATM IV)"
        step, Ss = grid_prices(price_now, sig["used"])
        t_close = (float(now) // 60.0) * 60.0 + 60.0      # the close this matrix is built for
        rows = []
        for i, S in enumerate(Ss):
            fire = (S > tp50) if direction == "long" else (S < tp50)
            run = (S - boundary) if direction == "long" else (boundary - S)
            row = ArmedRow(i, S, fire, run)
            if run <= 0:
                row.why = f"S {S:.2f} at / inside the ORB boundary {boundary:.2f} - no run to lever"
            else:
                dS = S - float(price_now)
                why_none: list = []
                proj = [_proj(c, dS) for c in contracts]
                pc, lev, n, sr = gamma_leverage_pick(proj, direction, S, run * band, floor_pct=MAX_LOSS_PCT,
                                                     note=why_none)
                if pc is None:
                    row.why = (why_none[0] if why_none else
                               f"no {side} whose {MAX_LOSS_PCT:.0%} floor clears its projected spread ({sr} rejected)")
                else:
                    row.contract = pc._src
                    row.strike = float(pc.strike)
                    row.occ = str(getattr(pc._src, "symbol", "") or "")
                    row.sym = str(getattr(pc._src, "streamer_symbol", "") or "")
            rows.append(row)
        bases, slopes = {}, {}
        for row in rows:
            if row.contract is None:
                continue
            k = id(row.contract)
            if k not in bases:
                bases[k] = _basis(row.contract, now, name, db_path)
                slopes[k] = iv_slope(row.contract, now, db_path) if ARMED_IV_TERM else None   # r205b, build time
            book, how = bases[k]
            row.ivs = slopes[k]
            row.basis = how
            if book is None:
                row.why = f"no basis quote ({how})"
                continue
            for e in ARMED_ELAPSED_S:                           # every (S_i, elapsed) cell priced ahead of the close
                row.cells[e] = _cell(row, book, price_now, t_close, e, sig, how, now, row.ivs)
            _use_cell(row, row.cells[ARMED_ELAPSED_S[0]])
        z, k = tape_lead(sig, direction)                        # r205d LEAD: worked out at BUILD from pre-fire data
        _apply_lead(rows, direction, k)
        _stage_shots(rows, direction)                           # each cell's 2nd / 3rd shot, pre-staged
        for row in rows:                                        # every reachable cell: a bid, or a planned NO_FIRE
            if not row.fire:
                row.why = row.why or f"NO_FIRE: S {row.S:.2f} is not beyond the 50 {tp50:.2f}"
        m = ArmedMatrix(name, config.INSTRUMENT, direction, tp50, boundary, price_now, now, seen_bar_end, sig, step,
                        rows, band, provisional)
        m.speed_z, m.lead_k = z, k
        return m, ""
    except Exception as exc:                                    # noqa: BLE001
        return None, f"matrix not built ({type(exc).__name__}: {exc})"


def row_lead(z):
    """r205d LEAD - the rows every shot leads the keyed row by (the operator 2026-12-17: "lead the Mark by padding which
    row of the matrix we select based on our impression of the tape speed: advance more rows for fast tape or lead it by
    less rows on a slower tape... We have to lead it by one or more rows to properly one-shot it."). A fixed int
    ARMED_ROW_LEAD is that k; "ADAPTIVE" = the ARMED_LEAD_MAP step for the tape speed z, never below 1."""
    if not isinstance(ARMED_ROW_LEAD, str):
        return max(0, int(ARMED_ROW_LEAD))
    k = 1
    try:
        for thr, kk in ARMED_LEAD_MAP:
            if z is not None and float(z) >= float(thr):
                k = int(kk)
    except (TypeError, ValueError):
        k = 1
    return max(1, k)


def tape_lead(sig, direction):
    """r205d LEAD - (z, k): z = the underlying's change over the ARMED_LEAD_WINDOW_S before the BUILD, in the run's
    direction, in 15 s sigmas (chg / (sigma x sqrt(window / 15))); k = row_lead(z). Pre-fire data only (sigma_15s's own
    read); None z -> row_lead(None). Never raises."""
    try:
        chg, sg = sig.get("chg_lead"), float(sig.get("used") or 0.0)
        z = None
        if chg is not None and sg > 0:
            z = round((1.0 if direction == "long" else -1.0) * float(chg)
                      / (sg * math.sqrt(ARMED_LEAD_WINDOW_S / ARMED_HORIZON_S)), 4)
        return z, row_lead(z)
    except Exception:                                           # noqa: BLE001
        return None, row_lead(None)


def _apply_lead(rows, direction, k):
    """r205d LEAD - every priced cell's posted limit becomes the limit of the SAME contract's row k rows ahead in the
    run's direction (same column; the nearest priced row toward it at an edge), capped at the cell's own ask - 1 tick:
    min(led cell, ask - 1 tick). The unled limit stays in limit0; cell.lead = (k, the led row's S, capped). At BUILD."""
    d = 1 if direction == "long" else -1
    by = {}
    for r in rows:
        if r.contract is not None and r.cells:
            by.setdefault(r.occ, []).append(r)
    for _occ, rl in by.items():
        rl.sort(key=lambda r: r.S)
        for i, r in enumerate(rl):
            for e, c in r.cells.items():
                if c.limit is None or c.staged_price is None:
                    continue
                c.limit0 = c.limit
                j = min(max(i + int(k) * d, 0), len(rl) - 1)
                while j != i and (rl[j].cells.get(e) is None or rl[j].cells[e].limit is None):
                    j -= d
                led = rl[j].cells[e].limit0 if rl[j].cells[e].limit0 is not None else rl[j].cells[e].limit
                cap = c.ask1 if c.ask1 is not None else led
                lim = min(float(led), float(cap)) if j != i else float(c.limit0)
                lim = max(lim, float(c.limit0))
                capped = j != i and float(cap) < float(led)
                c.lead = (int(k), rl[j].S, capped)
                c.limit = round(lim, 4)
                c.staged_price.limit = c.limit
                c.staged_price.limit0, c.staged_price.lead = c.limit0, c.lead
                ARMED_STATS["lead_cells"] += 1
                if capped:
                    ARMED_STATS["lead_capped"] += 1


def _cell(row, book, price_now, t_close, e, sig, how, now, ivs=None):
    """ONE cell of the matrix: row's S at elapsed time t_at - the close (price_row at the drifted point, R*, the floor
    test, the staged price the poster sends). A cell it cannot price carries why (a planned NO_FIRE)."""
    c = ArmedRow(row.i, row.S, row.fire, row.run)
    c.contract, c.strike, c.occ, c.sym = row.contract, row.strike, row.occ, row.sym
    price_row(c, book, price_now, t_close + e, getattr(row.contract, "theta", 0.0), sig.get("drift") or 0.0, elapsed=e,
              ivs=ivs)
    if c.limit is None:
        c.why = c.why or "NO_FIRE: no price"
        return c
    c.r = _r_of(c, c.ask_cap)
    try:                                                        # r205c: the R floor restored (the operator 2026-12-17)
        _v, c.r_why = _criteria.r_verdict(c.r)                  # the plan's own decision point (strict 1.00 / relaxed)
        c.r_ok = _v != "FAIL"
    except Exception as exc:                                    # noqa: BLE001
        c.r_ok, c.r_why = False, f"R not judged ({type(exc).__name__}: {exc})"
    spread = 2.0 * float(c.half)
    c.floors_ok = bool(c.book.bid > 0 and MAX_LOSS_PCT * float(c.ask_cap) > spread)
    if not c.floors_ok:
        c.why = (f"NO_FIRE: the {MAX_LOSS_PCT:.0%} floor {MAX_LOSS_PCT * float(c.ask_cap):.3f} does not clear the "
                 f"projected spread {spread:.2f}")
    c.staged_price = _NS(limit=c.limit, sym=c.sym, bid=c.book.bid, ask=c.book.ask, book=c.book,
                         why=f"ARMED row S {c.S:.2f} +{e:g} s (basis {how}; m* "
                             f"{c.m_star:.3f}, ask {c.ask_cap:.3f})", lwhy=c.lwhy, S=c.S, m_star=c.m_star, r=c.r,
                         ask_cap=c.ask_cap, sigma=sig.get("used"), built_at=float(now), occ=c.occ,
                         iv_term=c.iv_term, d_iv=c.d_iv, col=float(e))
    return c


def _stage_shots(rows, direction):
    """THE FOLLOW-UP SHOTS, PRE-STAGED (the operator 2026-12-17: "It's like already knowing the windage & elevation...
    A wider spread may require a rapid second shot, god forbid a 3rd."): each cell (S_i, elapsed e) carries shots =
    [its own limit, the limit of the SAME contract's next row in the run's direction one column later, the row after
    that two columns later] - the rows the market moves to if a shot does not fill. Edges clamp; a blank keeps the
    previous shot. Re-posting is then a lookup (entry_engine's rapid shot)."""
    d = 1 if direction == "long" else -1
    by = {}
    for r in rows:
        if r.contract is not None and r.cells:
            by.setdefault(r.occ, []).append(r)
    cols = list(ARMED_ELAPSED_S)
    for occ, rl in by.items():
        rl.sort(key=lambda r: r.S)
        ladder = _ladder(rl, d)                                 # r205d: the contract's rows, keyed for the next shot
        for i, r in enumerate(rl):
            for e, c in r.cells.items():
                if c.staged_price is None:
                    continue
                shots = []
                for k in range(3):
                    j = min(max(i + k * d, 0), len(rl) - 1)
                    e2 = cols[min(cols.index(e) + k, len(cols) - 1)]
                    cc = rl[j].cells.get(e2)
                    v = cc.limit if (cc is not None and cc.limit is not None) else (shots[-1] if shots else c.limit)
                    shots.append(v)
                c.staged_price.shots = shots
                c.staged_price.ladder = ladder


def _ladder(rl, d):
    """r205d - ONE contract's rows (sorted by S) as the next shot's lookup table, built at BUILD: per elapsed column the
    cell's (m*, delta, limit) - the limit already min(m*, mid + 0.5 x half, projected ask - 1 tick), never recomputed.
    d = +1 for a long (calls: a higher S is the run), -1 for a short. Shared by every cell of the contract."""
    out = {"d": d, "sym_u": str(config.INSTRUMENT), "S": [r.S for r in rl], "cols": {}}
    for e in ARMED_ELAPSED_S:
        col = []
        for r in rl:
            c = r.cells.get(e)
            col.append((getattr(c, "m_star", None), getattr(c, "delta", None),
                        getattr(c, "limit", None) if c is not None and c.staged_price is not None else None))
        out["cols"][e] = col
    return out


def shot_from_ladder(ladder, col, cur_S, kind, value):
    """r205d - THE NEXT SHOT, KEYED BY THE QUOTE THAT TESTED THE LAST (the operator: "Whatever the freshest variable we
    have will line up with a row on our matrix... We act on the earliest clue of what row we're on."): the row of the
    pre-built ladder whose column-`col` `kind` ("mid": the cell's m*; "delta": its delta; "S": the row's S) is nearest
    `value`; when that row is at or behind the current shot's row (cur_S) in the run's direction, the current row + 1
    (as r205c). Returns (limit, row S, how) or None (no usable row). A nearest pick over a list - no pricing."""
    try:
        Ss = ladder["S"]
        cells = ladder["cols"].get(col)
        if not Ss or not cells or value is None:
            return None
        d = int(ladder.get("d", 1))
        i_cur = min(range(len(Ss)), key=lambda i: abs(Ss[i] - float(cur_S))) if cur_S is not None else None
        best, bd = None, None
        for i, (m, dl, lim) in enumerate(cells):
            v = Ss[i] if kind == "S" else (m if kind == "mid" else dl)
            if v is None or lim is None:
                continue
            dd = abs(float(v) - float(value))
            if bd is None or dd < bd:
                best, bd = i, dd
        if best is None:
            return None
        how = f"keyed by {kind} {float(value):.4f} -> row S {Ss[best]:.2f}"
        if i_cur is not None and (best - i_cur) * d <= 0:
            j = min(max(i_cur + d, 0), len(Ss) - 1)
            while 0 <= j < len(Ss) and cells[j][2] is None and j != i_cur:
                j += d
                if not 0 <= j < len(Ss):
                    return None
            best, how = j, how + f" (not ahead of the shot's row S {Ss[i_cur]:.2f}: +1 row -> S {Ss[j]:.2f})"
        lim = cells[best][2]
        return (float(lim), Ss[best], how) if lim is not None else None
    except Exception:                                           # noqa: BLE001
        return None


def _stage_one_shots(row, book, price_now, now, sig, direction, ivs=None, lead=0):
    """The ready path's follow-ups: the same contract priced at S + k x step in the run's direction (step = the matrix
    step for this sigma), k = 1, 2 - pre-staged like a matrix cell's. r205d LEAD: each led `lead` rows further
    (min(the led price, its own ask - 1 tick), never below its own)."""
    try:
        step, _S = grid_prices(row.S, sig.get("used") or UNDERLYING_TICK)
        d = 1 if direction == "long" else -1
        shots = [row.limit]
        for k in (1, 2):
            t = ArmedRow(0, row.S + k * d * step, True, (row.run or 0) + k * step)
            t.contract, t.occ, t.sym = row.contract, row.occ, row.sym
            price_row(t, book, price_now, now, getattr(row.contract, "theta", 0.0), sig.get("drift") or 0.0,
                      elapsed=float(k), ivs=ivs)
            if t.limit is not None and lead:
                _lead_one(t, book, price_now, now, sig, d, step, lead, float(k), ivs, row.contract)
            shots.append(t.limit if t.limit is not None else shots[-1])
        return shots
    except Exception:                                           # noqa: BLE001
        return [row.limit] * 3


def _lead_one(row, book, price_now, now, sig, d, step, lead, elapsed, ivs, contract):
    """r205d LEAD on the ready path's single row: price the same contract `lead` steps ahead and post min(that, the row's
    own ask - 1 tick), never below its own limit. At the tick (the build), never at the fire."""
    t = ArmedRow(0, row.S + lead * d * step, True, (row.run or 0) + lead * step)
    t.contract, t.occ, t.sym = contract, row.occ, row.sym
    price_row(t, book, price_now, now, getattr(contract, "theta", 0.0), sig.get("drift") or 0.0, elapsed=elapsed,
              ivs=ivs)
    row.limit0 = row.limit
    if t.limit is not None:
        cap = row.ask1 if row.ask1 is not None else t.limit
        row.limit = round(max(min(float(t.limit), float(cap)), float(row.limit0)), 4)
        row.lead = (int(lead), t.S, float(cap) < float(t.limit))
    return row


_CELL_FIELDS = ("m_star", "half", "ask_cap", "limit", "lwhy", "delta", "gamma", "r", "floors_ok", "book",
                "staged_price", "drift", "cap_bound", "iv_term", "d_iv", "r_ok", "r_why", "lead", "limit0")


def _use_cell(row, c):
    """The row takes cell c's priced fields (assignments only - the fire's pick)."""
    for f in _CELL_FIELDS:
        setattr(row, f, getattr(c, f))
    if c.why and not row.why:
        row.why = c.why
    elif not c.why and row.why.startswith("NO_FIRE: the"):
        row.why = ""
    if row.signal is not None and c.staged_price is not None:
        row.signal.staged = c.staged_price


def unknown_cells(m):
    """[(S, elapsed)] of every reachable cell (a FIRE row) that has neither a limit nor a planned NO_FIRE reason -
    must be empty: "not knowing what to bid should not be one of our problems"."""
    out = []
    for r in m.rows:
        if not r.fire:
            if not r.why:
                out.append((r.S, None))
            continue
        if not r.cells:
            if not r.why:
                out.append((r.S, None))
            continue
        for e, c in r.cells.items():
            if c.limit is None and not (c.why or r.why):
                out.append((r.S, e))
    return out


def stage_one(*, contract, S, run, price_now, now, name="RunawayContinuation", db_path=None):
    """The ready path's staged order (the 50 accepted and held): ONE row at the price for the contract the plan picked,
    priced exactly as a matrix row (basis carried forward to S, led, capped at the projected ask), t_fire = now.
    Returns the ArmedRow (limit None with the reason when it cannot be priced). Never raises."""
    row = ArmedRow(0, S, True, run)
    try:
        row.contract, row.strike = contract, float(contract.strike)
        row.occ = str(getattr(contract, "symbol", "") or "")
        row.sym = str(getattr(contract, "streamer_symbol", "") or "")
        book, how = _basis(contract, now, name, db_path)
        row.basis = how
        if book is None:
            row.why = f"no basis quote ({how})"
            return row
        _sg = sigma_15s(config.INSTRUMENT, now, price_now, getattr(contract, "iv", 0.0), db_path)
        row.ivs = iv_slope(contract, now, db_path) if ARMED_IV_TERM else None    # r205b
        price_row(row, book, price_now, now, getattr(contract, "theta", 0.0), _sg.get("drift") or 0.0, ivs=row.ivs)
        _dir = "long" if str(getattr(contract, "option_type", "C")).upper().startswith("C") else "short"
        _z, _k = tape_lead(_sg, _dir)                           # r205d LEAD: the ready path's post leads too
        _step = grid_prices(row.S, _sg.get("used") or UNDERLYING_TICK)[0]
        if row.limit is not None and _k:
            _lead_one(row, book, price_now, now, _sg, 1 if _dir == "long" else -1, _step, _k, 0.0, row.ivs, contract)
        if row.limit is not None:
            row.r = _r_of(row, row.ask_cap)
            row.floors_ok = bool(row.book.bid > 0 and MAX_LOSS_PCT * float(row.ask_cap) > 2.0 * float(row.half))
            row.staged_price = _NS(limit=row.limit, sym=row.sym, bid=row.book.bid, ask=row.book.ask, book=row.book,
                                   why=f"STAGED at S {row.S:.2f} (basis {how}; m* {row.m_star:.3f}, cap "
                                       f"{row.ask_cap:.3f})", lwhy=row.lwhy, S=row.S, m_star=row.m_star, r=row.r,
                                   ask_cap=row.ask_cap, sigma=_sg.get("used"), built_at=float(now), occ=row.occ,
                                   iv_term=row.iv_term, d_iv=row.d_iv)
            row.staged_price.shots = _stage_one_shots(row, book, price_now, now, _sg, _dir, row.ivs, lead=_k)
            row.staged_price.limit0, row.staged_price.lead = row.limit0, row.lead
    except Exception as exc:                                    # noqa: BLE001
        row.why = f"not staged ({type(exc).__name__}: {exc})"
    return row


def closed_1m(symbol, now, db_path=None):
    """((start_epoch, close), final) - the newest 1m bar of `symbol` in the feed store whose start + 60 <= now; final
    when a later bar row exists or the feed heartbeat is >= its end + ARMED_FINAL_SLACK_S. None when unreadable or
    no such bar. ONE read-only query pair; no pricing."""
    try:
        from execution import lead_entry as _LE
        c = _LE._ro(db_path)
        try:
            rows = c.execute("SELECT ts_epoch_ms, close FROM candles WHERE symbol = ? AND interval = '1m' AND close > 0 "
                             "AND ts_epoch_ms <= ? ORDER BY ts_epoch_ms DESC LIMIT 2",
                             (str(symbol), int(float(now) * 1000))).fetchall()
            hb = c.execute("SELECT last_write_epoch FROM feed_meta WHERE symbol = '__feed__' AND "
                           "interval = 'heartbeat'").fetchone()
        finally:
            c.close()
        if not rows:
            return None
        s0 = rows[0][0] / 1000.0
        if s0 + 60.0 <= float(now):
            fin = bool(hb and float(hb[0]) >= s0 + 60.0 + ARMED_FINAL_SLACK_S)
            return (s0, float(rows[0][1])), fin
        if len(rows) > 1:
            return (rows[1][0] / 1000.0, float(rows[1][1])), True
        return None
    except Exception:                                           # noqa: BLE001
        return None


def pointer_1m(symbol, now, boundary, db_path=None):
    """r209 - THE LIVE POINTER at a minute boundary: {"close" (the underlying's quote mid), "ts" (its receipt), "age",
    "known"} from the underlying's chain_marks row (written every 0.25 s by the candle feed) when the store is current
    past the boundary (lead_entry.known_through >= boundary: a post-boundary observation exists) and the EXISTING
    freshness rule lead_entry.fresh passes on it; None otherwise (the caller keeps today's candle path). ONE read-only
    store read; no pricing. Never raises."""
    try:
        from types import SimpleNamespace as _SNs
        from execution import lead_entry as _LE
        c = _LE._ro(db_path)
        try:
            kt = _LE.known_through(conn=c)
            r = c.execute("SELECT bid, ask, updated_epoch FROM chain_marks WHERE streamer_symbol = ?",
                          (str(symbol),)).fetchone()
        finally:
            c.close()
        if not r or kt < float(boundary) or r[2] is None:
            return None
        b, a, ts = float(r[0] or 0.0), float(r[1] or 0.0), float(r[2])
        if not (a >= b > 0):
            return None
        ok, _why = _LE.fresh(_SNs(q_rx=ts, known=kt), float(now))
        if not ok:
            return None
        return {"close": 0.5 * (a + b), "ts": ts, "age": round(float(now) - ts, 3), "known": kt}
    except Exception:                                           # noqa: BLE001
        return None


def audit_armed(now=None, reader=None):
    """r209 - THE CANDLE AUDIT of every pointer-decided boundary: once the bar's final row lands (closed_1m), one INFO
    line with both prices, rows, acceptances and the step difference; a different acceptance or a row more than one
    step away is a MATRIX_DISAGREE (record only). No row by ARMED_AUDIT_S -> one line, dropped. Never raises."""
    for name in list(AUDIT):
        try:
            a = AUDIT[name]
            m = a["m"]
            now = time.time() if now is None else float(now)
            got = (reader or closed_1m)(m.symbol, now)
            if got is None or got[0][0] != a["start"] or not got[1]:
                if now - a["b"] > ARMED_AUDIT_S:
                    AUDIT.pop(name, None)
                    logger.info("[armed] POINTER AUDIT %s %s: no final candle row by +%g s - not audited (pointer %.4f)",
                                m.symbol, _hhmm(a["start"]), ARMED_AUDIT_S, a["ptr"])
                continue
            AUDIT.pop(name, None)
            close = float(got[0][1])
            long_ = m.direction == "long"
            acc_c = close > m.tp50 if long_ else close < m.tp50
            rc, _off = m.lookup(close)
            rp = a["row"]
            steps = None
            if rc is not None and rp is not None and rc in m.rows and rp in m.rows:
                steps = m.rows.index(rc) - m.rows.index(rp)
            dS = close - a["ptr"]
            rec = a.get("rec")
            line = (f"pointer {a['ptr']:.4f} (quote age {a['age']:.2f} s) {'FIRE' if a['acc'] else 'no fire'} -> row S "
                    f"{_n(rp.S if rp else None)}; candle {close:.4f} {'FIRE' if acc_c else 'no fire'} -> row S "
                    f"{_n(rc.S if rc else None)}; difference {dS:+.4f} = "
                    f"{(f'{steps:+d} step(s)') if steps is not None else 'no row'} (step {m.step:.4f})")
            logger.info("[armed] POINTER AUDIT %s %s: %s", m.symbol, _hhmm(a["start"]), line)
            if rec is not None:
                rec.update({"audit_close": close, "audit_steps": steps, "audit_accept": acc_c})
            if acc_c != a["acc"] or (steps is not None and abs(steps) > 1):
                ARMED_STATS["disagree"] = ARMED_STATS.get("disagree", 0) + 1
                logger.warning("[armed] MATRIX_DISAGREE %s %s: the pointer keyed %s but the candle %s (record only)",
                               m.symbol, _hhmm(a["start"]), f"{a['ptr']:.4f}", line)
                try:
                    from analysis import signal_journal as _SJ
                    _SJ.journal("matrix_disagree", disagree={"symbol": m.symbol, "keyed": "pointer", "value": a["ptr"],
                                                             "row_S": rp.S if rp else None,
                                                             "others": [{"var": "candle", "value": close,
                                                                         "row_S": rc.S if rc else None,
                                                                         "steps": steps, "accept": acc_c}]})
                except Exception:                               # noqa: BLE001
                    pass
        except Exception:                                       # noqa: BLE001
            AUDIT.pop(name, None)


def next_due(now=None, name="RunawayContinuation"):
    """The epoch the observer slice should next look at by (main's sleep_observing due_fn): the next minute boundary
    while a staged matrix stands, then every ARMED_POLL_S for ARMED_CLOSE_WATCH_S after it; None otherwise."""
    try:
        now = time.time() if now is None else float(now)
        aud = (now + ARMED_POLL_S) if AUDIT else None           # r209: a pointer fire's candle audit is pending
        m = ARMED.get(name)
        if m is None or not m.staged or m.fired:
            return aud
        if now - m.built_at > ARMED_TTL_S:
            return aud
        b = (now // 60.0) * 60.0
        if now - b <= ARMED_CLOSE_WATCH_S and b > m.seen_bar_end and m.checked_end < b:
            return now + ARMED_POINTER_POLL_S                   # r209: the pointer is read within 0.05 s of its write
        return min(b + 60.0 + 0.05, aud) if aud else b + 60.0 + 0.05
    except Exception:                                           # noqa: BLE001
        return None


def fire_armed(now=None, reader=None, name="RunawayContinuation", pointer=None):
    """THE FIRE (header v5.7; r209 v5.9): at the minute boundary the live pointer (pointer_1m: the underlying's 0.25 s
    store mid, fresh by lead_entry.fresh) - else one read of the newest closed 1m bar; on the first price beyond the 50
    since the build, the nearest row (lookup) is posted at once through the staged poster (which prices it on the
    contract's live read, entry_engine v5.31). Nothing is sized or gated here - those are fields of the row. A pointer
    fire queues its candle audit (AUDIT). Returns the fire record (dict) or None. Never raises."""
    if AUDIT:
        audit_armed(now, reader)                                # r209: the candle audits the pointer's fire
    m = ARMED.get(name)
    if m is None or not m.staged or m.fired or m.poster is None:
        return None
    try:
        now = time.time() if now is None else float(now)
        if now - m.built_at > ARMED_TTL_S:
            return None
        bnd = (now // 60.0) * 60.0                              # r209: the live pointer first (no candle wait)
        ptr = None
        if bnd > m.seen_bar_end and m.checked_end < bnd:
            ptr = (pointer or pointer_1m)(m.symbol, now, bnd)
        if ptr is not None:
            got = ((bnd - 60.0, float(ptr["close"])), True)
        else:
            got = (reader or closed_1m)(m.symbol, now)          # no fresh pointer: today's candle path
        if got is None:
            return None
        (start, close), final = got
        end = start + 60.0
        if end <= m.seen_bar_end or not final or m.checked_end >= end:
            return None
        m.checked_end = end
        long_ = m.direction == "long"
        if ptr is not None:                                     # r209: the candle row audits this boundary
            AUDIT[name] = {"m": m, "b": end, "start": start, "ptr": close, "age": float(ptr["age"]),
                           "acc": bool(close > m.tp50 if long_ else close < m.tp50), "row": None, "rec": None}
        if not (close > m.tp50 if long_ else close < m.tp50):
            if ptr is not None:
                AUDIT[name]["row"] = m.lookup(close)[0]
            ARMED_STATS["no_fire_closes"] += 1
            logger.info("[armed] %s the %s %s %.2f is not beyond the 50 %.2f - no fire (the matrix stands to the "
                        "next tick)", name, _hhmm(start), "pointer mid" if ptr is not None else "close", close, m.tp50)
            return None
        row, off = m.lookup(close)
        el = now - end                                          # the time axis: seconds since the close
        col = min(ARMED_ELAPSED_S, key=lambda c: abs(c - el))   # the nearest column - a pick
        late = el > ARMED_ELAPSED_S[-1] + 0.5
        rec0 = {}
        if ptr is not None:                                     # r209: keyed by the live pointer at the boundary
            rec0.update({"key_src": "pointer", "ptr_age": float(ptr["age"])})
            AUDIT[name]["row"] = row
        if row is not None and row.contract is not None:       # the freshest variable keys the row (a pick)
            row = _key_row(m, row, col, now, rec0)
        if row is not None and row.cells.get(col) is not None:
            _use_cell(row, row.cells[col])
        m.fired = True
        ARMED_STATS["fires"] += 1
        if off:
            ARMED_STATS["off_grid"] += 1
        hold = m.hold_reason(row)
        rec = {"bar": start, "close": close, "S": row.S if row else None, "off_grid": off, "t_detect": time.time(),
               "cap_bound": row.cap_bound if row else None, "drift": row.drift if row else None,
               "iv_term": getattr(row, "iv_term", None) if row else None,
               "elapsed": round(el, 3), "column": col, "late": late,
               "row": row.line() if row is not None else None, "held": hold, **rec0,
               "lead_k": m.lead_k, "speed_z": m.speed_z, "lead": getattr(row, "lead", None) if row else None,
               "limit0": getattr(row, "limit0", None) if row else None}
        if off:
            rec["miss_pending"] = True
        if ptr is not None:
            AUDIT[name]["rec"] = rec
        if hold:
            ARMED_STATS["held"] += 1
            logger.info("[armed] %s FIRE HELD on the %s %s %.2f beyond the 50 %.2f -> row S %s%s: %s", name,
                        _hhmm(start), "pointer mid" if ptr is not None else "body close", close, m.tp50, _n(row.S if row else None), " (OFF GRID, edge row)" if off else "",
                        hold)
            _keep(rec)
            if off:
                _miss_offgrid(m, row, close, rec, now)
            return rec
        logger.info("[armed] %s FIRE on the %s %s %.2f beyond the 50 %.2f -> row S %.2f%s keyed by %s (age %s "
                    "s), column +%gs (%.2f s since the close%s): %s BUY x%d, staged row %.2f "
                    "(projected m* %.3f at the drifted S %+.3f incl. Vega x dIV %+.3f, projected ask %.3f, the %s cap bound, "
                    "R %s; the post is priced on the contract's live 0.25 s read: min(mid + 0.5 x half, ask - 1 tick), "
                    "never under the mid, capped at the live ask)", name,
                    _hhmm(start), ("pointer mid (quote age %.2f s; the candle audits it)" % float(ptr["age"]))
                    if ptr is not None else "body close", close, m.tp50, row.S, " (OFF GRID, edge row)" if off else "",
                    rec.get("keyed", "close"), rec.get("key_age"), col, el,
                    ", LATE" if late else "", row.occ,
                    int(row.contracts), float(row.limit), float(row.m_star), float(row.drift or 0.0),
                    float(getattr(row, "iv_term", 0.0) or 0.0), float(row.ask_cap), row.cap_bound or "-", _n(row.r))
        out = m.poster(row)
        rec["t_post"] = time.time()
        rec["posted"] = out
        _realised(m, row, close, rec)
        _keep(rec)
        if off:
            _miss_offgrid(m, row, close, rec, now)
        return rec
    except Exception as exc:                                    # noqa: BLE001
        logger.error("[armed] %s fire failed (%s: %s) - the tick decides", name, type(exc).__name__, exc)
        return None


def matrix_miss(kind, *, occ, row_S, real_S, m_star, real_mark, ask_cap, real_ask, sigma, built_at, now,
                why="", symbol=None):
    """r205 - ONE MATRIX_MISS: price outran the matrix ("that's a bot problem"). One WARNING line and one signal-journal
    row (event "matrix_miss"; analysis/signal_journal -> S3 signal_journal, counted by the nightly review). Returns the
    record. Never raises."""
    try:
        sym = str(symbol or config.INSTRUMENT)
        dS = None if (real_S is None or row_S is None) else float(real_S) - float(row_S)
        ticks = None if dS is None else int(dS * 10.0 / UNDERLYING_TICK) / 10.0    # the miss in underlying ticks (a count)
        in_sig = None if (dS is None or not sigma) else round(dS / float(sigma), 2)
        age = None if not built_at else round(float(now) - float(built_at), 2)
        rec = {"kind": kind, "symbol": sym, "contract": " ".join(str(occ or "").split()), "row_S": row_S,
               "real_S": real_S, "miss_ticks": ticks, "miss_sigma": in_sig, "sigma": sigma, "m_star": m_star,
               "real_mark": real_mark, "ask_cap": ask_cap, "real_ask": real_ask, "matrix_age_s": age, "at": float(now),
               "why": why}
        ARMED_STATS["matrix_miss"] = ARMED_STATS.get("matrix_miss", 0) + 1
        MISS_LOG.append(rec)
        del MISS_LOG[:-50]
        logger.warning("[armed] MATRIX_MISS %s %s %s: row S %s, projected S %s vs realised %s (miss %s ticks, %s sigma); "
                       "mark m* %s vs %s; ask cap %s vs %s; matrix built %s s before%s", kind, sym, rec["contract"],
                       _n(row_S), _n(row_S), _n(real_S), ticks, in_sig, _n(m_star), _n(real_mark), _n(ask_cap),
                       _n(real_ask), age, f" ({why})" if why else "")
        try:
            from analysis import signal_journal as _SJ
            _SJ.journal("matrix_miss", miss=rec)
        except Exception:                                       # noqa: BLE001
            pass
        return rec
    except Exception:                                           # noqa: BLE001
        return None


def matrix_fail(posts, *, occ="", now=None, symbol=None):
    """r205 - the 3rd post of an accepted move also missed: the fire is spent (entry_engine) and this is a MATRIX_FAIL -
    one WARNING line with all the posts' projected vs realised values and one signal-journal row (event "matrix_fail")
    the nightly review counts beside MATRIX_MISS. Never raises."""
    try:
        now = time.time() if now is None else float(now)
        ARMED_STATS["matrix_fail"] = ARMED_STATS.get("matrix_fail", 0) + 1
        rows = []
        for p_ in posts:
            ms = p_.get("miss") or {}
            rows.append({"n": p_.get("n"), "limit": p_.get("limit"), "row_S": p_.get("row_S"),
                         "real_S": ms.get("real_S"), "m_star": p_.get("m_star"), "real_mark": ms.get("real_mark"),
                         "ask_cap": p_.get("ask_cap"), "real_ask": ms.get("real_ask"), "miss_ticks": ms.get("miss_ticks"),
                         "miss_sigma": ms.get("miss_sigma")})
        rec = {"kind": "MATRIX_FAIL", "symbol": str(symbol or config.INSTRUMENT), "contract": " ".join(str(occ).split()),
               "posts": rows, "at": now}
        logger.warning("[armed] MATRIX_FAIL %s %s: %d posts missed, the fire is spent - %s", rec["symbol"],
                       rec["contract"], len(rows),
                       "; ".join(f"post {x['n']}: S {_n(x['row_S'])} vs {_n(x['real_S'])}, m* {_n(x['m_star'])} vs "
                                 f"{_n(x['real_mark'])}, limit {_n(x['limit'])}, ask {_n(x['ask_cap'])} vs "
                                 f"{_n(x['real_ask'])} ({x['miss_ticks']} ticks, {x['miss_sigma']} sigma)" for x in rows))
        MISS_LOG.append(rec)
        try:
            from analysis import signal_journal as _SJ
            _SJ.journal("matrix_fail", fail=rec)
        except Exception:                                       # noqa: BLE001
            pass
        return rec
    except Exception:                                           # noqa: BLE001
        return None


def _miss_offgrid(m, row, close, rec, now):
    """An acceptance close outside the +/- 1 sigma grid: a MATRIX_MISS (after the order is out). Never raises."""
    try:
        mr, ar = rec.get("m_real"), rec.get("ask_real")
        if mr is None and row is not None and row.sym:
            from execution import lead_entry as _LE
            bk = _LE.read_book(row.sym, config.INSTRUMENT, now)
            if bk is not None and bk.ask > 0 and bk.ask >= bk.bid:
                mr, ar = 0.5 * (bk.bid + bk.ask), float(bk.ask)
        rec["matrix_miss"] = matrix_miss("OFF_GRID", occ=row.occ if row else "", row_S=row.S if row else None,
                                         real_S=close, m_star=row.m_star if row else None, real_mark=mr,
                                         ask_cap=row.ask_cap if row else None, real_ask=ar,
                                         sigma=(m.sig or {}).get("used"), built_at=m.built_at, now=now,
                                         why=f"the acceptance close is outside the +/- {ARMED_SPAN_SIGMA:g} sigma grid "
                                             f"{m.S_list[0]:.2f}..{m.S_list[-1]:.2f}")
    except Exception:                                           # noqa: BLE001
        pass


def _tested_txt(q, t_post) -> str:
    """'3.70 / 4.10 at +4.5 s' - the quote that tested a shot (r205c); '?' when not known."""
    try:
        return f"{float(q[1]):.2f} / {float(q[2]):.2f} at +{float(q[0]) - float(t_post):.1f} s"
    except Exception:                                           # noqa: BLE001
        return "?"


def matrix_miss_ran(r, book=None, now=None, kind="RAN"):
    """execution/entry_engine._cancel's hook: a Runaway ONE_SHOT_GONE_RAN cancel is a MATRIX_MISS. `r` is the resting
    record (its signal carries the staged row: S, m*, ask cap, sigma, built_at); `book` the store's book at the
    cancel (realised S = its underlying, mark = its mid, ask). Never raises."""
    try:
        now = time.time() if now is None else float(now)
        st = getattr(getattr(r, "signal", None), "staged", None)
        if book is None:
            from execution import lead_entry as _LE
            book = _LE.read_book(getattr(r, "sym", ""), config.INSTRUMENT, now)
        mr = ar = us = None
        if book is not None:
            try:
                if book.ask > 0 and book.ask >= book.bid:
                    mr, ar = 0.5 * (book.bid + book.ask), float(book.ask)
                us = book.u
            except Exception:                                   # noqa: BLE001
                pass
        return matrix_miss(kind, occ=getattr(r, "occ", ""), row_S=getattr(st, "S", None), real_S=us,
                           m_star=getattr(st, "m_star", None), real_mark=mr,
                           ask_cap=getattr(st, "ask_cap", None), real_ask=ar, sigma=getattr(st, "sigma", None),
                           built_at=getattr(st, "built_at", None), now=now,
                           why=(f"ONE_SHOT_GONE_RAN: the predicted mark ran past the limit {float(r.limit):.2f}"
                                if kind == "RAN" else f"ONE_SHOT_GONE_SHOT: a new quote "
                                f"{_tested_txt(getattr(r, 'tested_by', None), getattr(r, 't_post', None))} missed "
                                f"{float(r.limit):.2f}")
                               + ("" if st is not None else "; the order carried no staged row"))
    except Exception:                                           # noqa: BLE001
        return None


def fresh_obs(sym_u, sym_o, now, db_path=None):
    """[(kind, value, ts)] - the newest observation of each variable at or before `now` from the feed store: the
    underlying's quote ("S": its mid), the option's quote ("mid") and its greeks event ("delta"). Three one-row reads;
    no pricing. Never raises."""
    out = []
    try:
        from execution import lead_entry as _LE
        c = _LE._ro(db_path)
        try:
            for kind, sym in (("S", sym_u), ("mid", sym_o)):
                r = c.execute("SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol = ? AND "
                              "ts_epoch >= ? AND ts_epoch <= ? ORDER BY ts_epoch DESC LIMIT 1",
                              (sym, float(now) - 60.0, float(now))).fetchone()
                try:                                            # r211: the 0.25 s row (quote_series is the 2 s flush)
                    cm = c.execute("SELECT updated_epoch, bid, ask FROM chain_marks WHERE streamer_symbol = ? AND "
                                   "updated_epoch >= ? AND updated_epoch <= ?",
                                   (sym, float(now) - 60.0, float(now))).fetchone()
                except Exception:                               # noqa: BLE001  (no chain_marks: quote_series only)
                    cm = None
                if cm and cm[1] is not None and cm[2] is not None and float(cm[2]) >= float(cm[1]) > 0 and (
                        not r or float(cm[0]) > float(r[0])):
                    r = cm
                if r and r[1] is not None and r[2] is not None and float(r[2]) >= float(r[1]) > 0:
                    out.append((kind, 0.5 * (float(r[1]) + float(r[2])), float(r[0])))
            try:
                r = c.execute("SELECT ts_epoch, delta FROM greeks_series WHERE streamer_symbol = ? AND ts_epoch >= ? "
                              "AND ts_epoch <= ? ORDER BY ts_epoch DESC LIMIT 1",
                              (sym_o, float(now) - 60.0, float(now))).fetchone()
                if r and r[1] is not None:
                    out.append(("delta", float(r[1]), float(r[0])))
            except Exception:                                   # noqa: BLE001  (no greeks_series: no delta key)
                pass
        finally:
            c.close()
    except Exception:                                           # noqa: BLE001
        pass
    return out


def _key_row(m, row, col, now, rec):
    """The operator 2026-12-17: "Whatever the freshest variable we have will line up with a row on our matrix. We don't
    need them all, we only need one." The FRESHEST of the underlying / the option mid / the delta keys the row of the
    close's contract (lookup_by - a pick); a keyed row on the wrong side of the 50 keeps the close's row. Another
    observation as fresh (within ARMED_FRESH_S) that keys a row more than one step away is a MATRIX_DISAGREE (record
    only). Returns the row to post."""
    obs = fresh_obs(m.symbol, row.sym, now)
    if not obs:
        rec["keyed"] = "close (no observation)"
        return row
    kind, val, ts = max(obs, key=lambda o: o[2])
    k = m.lookup_by(kind, val, row.occ, col)
    rec["keyed"], rec["key_age"] = kind, round(float(now) - ts, 3)
    ARMED_STATS["keyed_" + kind] = ARMED_STATS.get("keyed_" + kind, 0) + 1
    rows = m.rows_of(row.occ)
    if k is not None:
        dis = []
        for k2, v2, t2 in obs:
            if k2 == kind or ts - t2 > ARMED_FRESH_S:
                continue
            o = m.lookup_by(k2, v2, row.occ, col)
            if o is not None and abs(rows.index(o) - rows.index(k)) > 1:
                dis.append({"var": k2, "value": round(v2, 4), "age": round(float(now) - t2, 3), "row_S": o.S})
        if dis:
            ARMED_STATS["disagree"] = ARMED_STATS.get("disagree", 0) + 1
            rec["disagree"] = dis
            logger.warning("[armed] MATRIX_DISAGREE %s %s: %s %.4f (age %.2f s) keys row S %.2f but %s - the model is off "
                           "(record only)", m.symbol, " ".join(row.occ.split()), kind, val, float(now) - ts, k.S,
                           "; ".join(f"{d['var']} {d['value']} (age {d['age']} s) keys S {d['row_S']:.2f}" for d in dis))
            try:
                from analysis import signal_journal as _SJ
                _SJ.journal("matrix_disagree", disagree={"symbol": m.symbol, "contract": " ".join(row.occ.split()),
                                                         "keyed": kind, "value": val, "row_S": k.S, "others": dis})
            except Exception:                                   # noqa: BLE001
                pass
        if k.fire:
            return k
    return row


def _keep(rec):
    ARMED_LOG.append(rec)
    del ARMED_LOG[:-50]


def _ivs_line(m) -> str:
    """The ARMED line's IV-term note: per contract the slope (raw -> shrunk, t^2, n), the newest mark IV, the vega used
    at the centre row and its dollars there. Log text only."""
    try:
        if not ARMED_IV_TERM:
            return "off (ARMED_IV_TERM False: r205's m*)"
        seen, parts = set(), []
        for r in m.rows:
            if r.contract is None or r.occ in seen or not r.ivs:
                continue
            seen.add(r.occ)
            v = r.ivs
            if v.get("beta") is None:
                parts.append(f"{' '.join(r.occ.split())}: none ({v.get('why')})")
            else:
                parts.append(f"{' '.join(r.occ.split())}: dIV/dS {v['beta_raw']:+.5f} -> {v['beta']:+.5f}/$ (t^2 "
                             f"{v['t2']:.1f}, n {v['n']}), IV {_n(v.get('iv'), '.3f')}")
        cen = min((r for r in m.rows if r.contract is not None), key=lambda r: abs(r.S - m.S0), default=None)
        tail = f"; centre row Vega x dIV {cen.iv_term:+.3f}" if cen is not None else ""
        return "; ".join(parts) + tail if parts else "no priced contract"
    except Exception:                                           # noqa: BLE001
        return "unreadable"


def _hhmm(epoch) -> str:
    try:
        from datetime import datetime
        from utils.time_utils import ET
        return datetime.fromtimestamp(float(epoch), ET).strftime("%H:%M")
    except Exception:                                           # noqa: BLE001
        return "?"


def _realised(m, row, close, rec) -> None:
    """AFTER the order is out: projected vs realised - S (the close vs the row), m (the stored mid at the post vs m*),
    R (on the realised ask and run vs R*), price (the limit vs the realised ask). Log + rec only. Never raises."""
    try:
        from execution import lead_entry as _LE
        t = rec.get("t_post") or time.time()
        bk = _LE.read_book(row.sym, config.INSTRUMENT, t)
        mr = ar = rr = None
        if bk is not None and bk.ask > 0 and bk.ask >= bk.bid:
            mr, ar = 0.5 * (bk.bid + bk.ask), float(bk.ask)
            run = (close - m.boundary) if m.direction == "long" else (m.boundary - close)
            d = abs(float(bk.delta or row.delta or 0.0))
            g = float(bk.gamma or row.gamma or 0.0)
            rr = round((d * run + 0.5 * g * run * run) / (ar * MAX_LOSS_PCT), 4) if run > 0 and ar > 0 else None
        rec.update({"S_err": round(close - row.S, 4), "m_star": row.m_star, "m_real": mr, "R_star": row.r,
                    "R_real": rr, "limit": row.limit, "ask_real": ar,
                    "q_age": (round(t - float(bk.q_rx), 2) if bk is not None else None)})
        logger.info("[armed] %s projected vs realised at the post: S %.2f vs close %.2f (%+.2f)%s; m* %.3f vs mid %s "
                    "(%s); R* %s vs %s; limit %.2f vs ask %s", m.name, row.S, close, close - row.S,
                    " OFF GRID" if rec.get("off_grid") else "", float(row.m_star), _n(mr),
                    (f"{mr - row.m_star:+.3f}" if mr is not None else "no stored quote"), _n(row.r), _n(rr),
                    float(row.limit), _n(ar))
    except Exception:                                           # noqa: BLE001
        pass


class RunawayPlan:
    name = "RunawayContinuation"
    PLAN_CHECKS = ("entry_window", "price", "atr_pct", "orb_direction", "fifty_accepted",
                   "break_finished", "revalidation", "run", "strength", "pace",
                   "acceptance", "participation", "band", "considered", "spread_rejected",
                   "contract", "leverage", "debit", "stop_premium", "target_distance", "r")

    def __init__(self):
        self.planner = Plan(self.name, self.PLAN_CHECKS,
                            record_only=True, self_ledgers=True)
        self._frozen: dict = {}        # break key -> {"strength","pace","acceptance","band"}
        # r24 — NO re-validation state lives here: it is read from trades.db and
        # the candles on every call (DEC.1). `_frozen` is keyed on the break AND
        # its last exit, so a re-validated new move is measured anew.

    # ── strength, measured once per break ───────────────────────────────
    def _measure(self, key, orb, df_1m, direction, now=None):
        if key in self._frozen:
            return self._frozen[key]
        out = self._measure_compute(orb, df_1m, direction, now=now)
        self._frozen[key] = out
        logger.info("[runaway-plan] strength FROZEN for %s: %s -> band %.1fx (%s)",
                    key, out["strength"], out["band"], out["reason"] or "ok")
        return out

    @staticmethod
    def _measure_compute(orb, df_1m, direction, now=None):
        """r191 (PRE.7) — _measure's measurement, writing nothing (the record's provisional band uses it too)."""
        out = {"strength": None, "pace": None, "acceptance": None, "band": BAND_NORMAL,
               "reason": ""}
        try:
            from analysis.trend_strength import measure
            k = int(getattr(orb, "bars_since_break", 0) or 0)
            if df_1m is None or len(df_1m) < MEASURE_MIN_BARS + 1:
                out["reason"] = "not enough bars"
            else:
                # the closed bars since the impulsive candle (k retest bars + the
                # candle); the frame may hold fewer — take what it has.
                # r44 (BAR.1): the closed bars BY TIME (was iloc[-(k + 2):-1])
                _cl = _closed_part(df_1m, now)
                bars = _cl.iloc[-(k + 1):] if len(_cl) >= k + 1 else _cl
                ts = measure(bars, direction, min_bars=MEASURE_MIN_BARS)
                out["pace"] = getattr(ts, "pace", None)
                out["acceptance"] = getattr(ts, "acceptance", None)
                comps = [v for v in (out["pace"], out["acceptance"]) if v is not None]
                out["strength"] = round(sum(comps) / len(comps), 4) if comps else None
                out["reason"] = str(getattr(ts, "reason", "") or "")
        except Exception as exc:                                # noqa: BLE001
            out["reason"] = f"measure failed: {exc}"
        out["band"] = band_for(out["strength"])
        return out

    # ── re-validation on actual, after any exit ─────────────────────────
    def _revalidate(self, key, tp50, direction, df_1m, last=None, now=None) -> str:
        """"" when the break may trade, else the reason it may not.

        🔴 r24 — DERIVED FROM THE BOOKS ON EVERY CALL, NOTHING REMEMBERED.
        `last` is `break_last_exit()`'s answer from trades.db. The re-validation
        walk runs over the CLOSED 1m bars since that exit: the 50 must be LOST on
        a close, then two consecutive closes beyond it (a close back inside
        resets the pair). The old version counted in a dict that a restart
        emptied — and "not in the set" meant "may trade".
        """
        if last is None:
            return ""
        if last == "unreadable":
            return ("the trade book is unreadable — this break cannot be proven "
                    "untraded, so it does not trade (fails closed)")
        if last == "open":
            return "a runaway on this break is still open"
        try:
            if df_1m is None or len(df_1m) < 2:
                return "break finished — waiting for the 50 to be lost and re-accepted (no bars)"
            import pandas as pd
            closed = _closed_part(df_1m, now)                    # r44 (BAR.1): by time, was iloc[:-1]
            cut = pd.Timestamp(float(last), unit="s", tz="UTC")
            idx = closed.index
            if getattr(idx, "tz", None) is None:
                cut = cut.tz_convert("America/New_York").tz_localize(None)
            else:
                cut = cut.tz_convert(idx.tz)
            closes = [float(c) for c in closed[idx >= cut]["close"]]
            lost, pair = False, 0
            for c in closes:
                beyond = c > tp50 if direction == "long" else c < tp50
                if not lost:
                    lost = not beyond
                    continue
                if beyond:
                    pair += 1
                    if pair >= 2:
                        return ""
                else:
                    pair = 0
            if not lost:
                return ("break finished — the 50 must be LOST on a close, then accepted "
                        "again")
            if pair:
                return "the 50 re-crossed on a close — pending the hold"
            return "the 50 was lost on a close — waiting for a fresh acceptance"
        except Exception as exc:                                # noqa: BLE001
            return f"re-validation unreadable: {exc}"

    # ── r205 (ARMED) — the matrix, built while holding only for the acceptance ──
    def _arm(self, prep, chain, direction, tp50, boundary, price_now, df_1m, now_et, orb, provisional=False):
        """Build this tick's ARMED matrix (build_matrix) into prep.armed and ARMED; one log line. Never raises."""
        try:
            now = time.time()
            m_ = self._measure_compute(orb, df_1m, direction, now=now_et)   # provisional band; writes nothing
            seen = None
            try:
                _cl = _closed_part(df_1m, now_et)
                if _cl is not None and len(_cl):
                    seen = _cl.index[-1].timestamp() + 60.0
            except Exception:                                   # noqa: BLE001
                seen = None
            mx, why = build_matrix(name=self.name, chain=chain, direction=direction, tp50=tp50, boundary=boundary,
                                   band=m_["band"], price_now=price_now, now=now,
                                   seen_bar_end=seen if seen is not None else (now // 60.0) * 60.0,
                                   provisional=provisional)
            if mx is None:
                logger.info("[armed] %s NOT ARMED (%s %s, 50 %.2f): %s", self.name,
                            "provisional" if provisional else "", direction, tp50, why)
                return None
            prep.armed = mx
            ARMED[self.name] = mx
            ARMED_STATS["built"] += 1
            fire = [r for r in mx.rows if r.fire]
            ok = [r for r in fire if r.limit is not None and r.floors_ok]
            cen = min(mx.rows, key=lambda r: abs(r.S - price_now))
            cons = sorted({" ".join(r.occ.split()) for r in ok})
            lims = [r.limit for r in ok]
            sg = mx.sig
            logger.info("[armed] %s ARMED %s%s, 50 %.2f, price %.2f: sigma15 realised %s (n %d) implied %s -> used "
                        "%.4f; span +/- %.4f, step %.2f, %d rows (%d fire, %d priced and clear of the floor); "
                        "centre %s; fire rows %s limits %s..%s; band %gx; drift mu %+.4f/s x %g s; caps bound %s; IV "
                        "term %s; tape speed z %s -> lead %d row(s) (%s)",
                        self.name, direction, " (provisional: pre-break)" if provisional else "", tp50, price_now,
                        _n(sg.get("realised"), ".4f"), int(sg.get("n") or 0), _n(sg.get("implied"), ".4f"),
                        float(sg["used"]), ARMED_SPAN_SIGMA * float(sg["used"]), mx.step, len(mx.rows), len(fire),
                        len(ok), cen.line(), ", ".join(cons) or "none", _n(min(lims) if lims else None),
                        _n(max(lims) if lims else None), mx.band, float(sg.get("drift") or 0.0), ARMED_LATENCY_S,
                        {k: sum(1 for r in ok if r.cap_bound == k) for k in ("m*", "mid+0.5half", "ask-1tick")},
                        _ivs_line(mx), _n(mx.speed_z, ".2f"), int(mx.lead_k),
                        ARMED_ROW_LEAD if not isinstance(ARMED_ROW_LEAD, str) else "ADAPTIVE")
            return mx
        except Exception as exc:                                # noqa: BLE001
            logger.warning("[armed] %s matrix build failed (%s: %s) - the tick path stands", self.name,
                           type(exc).__name__, exc)
            return None

    def _arm_prebreak(self, prep, orb, state, chain, price_now, df_1m, now_et):
        """r205 - BEFORE THE BREAK: the ORB is WAITING_FOR_BREAK and the price sits outside its range on one side, so
        the next close may break AND accept at once (CVX 12-16: the 09:41 bar did both). Armed on that side when the
        forming 1m bar opened inside the range (a break must, analysis/orb_engine) and the break is untraded /
        re-validated. Never raises."""
        try:
            if state != "WAITING_FOR_BREAK":
                return None
            hi, lo = safe_float(getattr(orb, "orb_high", None)), safe_float(getattr(orb, "orb_low", None))
            if not hi or not lo or hi <= lo:
                return None
            px = float(price_now)
            direction = "long" if px > hi else "short" if px < lo else ""
            if not direction:
                return None
            boundary = hi if direction == "long" else lo
            tp50 = hi + 0.5 * (hi - lo) if direction == "long" else lo - 0.5 * (hi - lo)
            if df_1m is None or len(df_1m) == 0 or _closed_pos(df_1m, now_et) != -2:
                return None                                     # no forming row: its open cannot be checked
            o = float(df_1m.iloc[-1]["open"])
            if not (lo < o < hi):
                return None
            _sess = df_1m.index[-1].date() if hasattr(df_1m.index[-1], "date") else None
            last = break_last_exit(direction, boundary, _sess)
            if self._revalidate(_break_key(direction, boundary), tp50, direction, df_1m, last, now=now_et):
                return None
            return self._arm(prep, chain, direction, tp50, boundary, px, df_1m, now_et, orb, provisional=True)
        except Exception as exc:                                # noqa: BLE001
            logger.debug("[armed] pre-break arm skipped: %s", exc)
            return None

    @staticmethod
    def _armed_fire_unconfirmed(df_1m, now_et, tp50, direction) -> str:
        """r205 - '' unless an ARMED fire posted on a bar whose FINAL close (the tick's frame) is NOT beyond the 50 or
        that the engine did not accept: then the reason, and the plan withdraws that order (the slice read the bar
        before its last prints were folded in, utils/time_utils BAR_FINAL_GRACE_S). Never raises."""
        try:
            if not ARMED_LOG or df_1m is None or len(df_1m) == 0:
                return ""
            rec = ARMED_LOG[-1]
            if rec.get("held") or not rec.get("t_post") or time.time() - float(rec["t_post"]) > 90.0:
                return ""
            _cl = _closed_part(df_1m, now_et)
            if _cl is None or not len(_cl):
                return ""
            ts = _cl.index[-1].timestamp()
            if abs(ts - float(rec["bar"])) > 1.0:
                return ""
            fin = float(_cl.iloc[-1]["close"])
            return (f"the ARMED fire's {_hhmm(rec['bar'])} close {float(rec['close']):.2f} became final at {fin:.2f}"
                    f"{'' if ((fin > tp50) if direction == 'long' else (fin < tp50)) else ', not beyond the 50'}"
                    f" and the 50 {tp50:.2f} is not accepted - the order is withdrawn")
        except Exception:                                       # noqa: BLE001
            return ""

    # ══════════════════════════════════════════════════════════════════════
    def prepare(self, *, orb, atr_pct, price_now, now_et, chain=None,
                df_1m=None, participation=None) -> RunawayPreparation:
        t = self.planner.tick(price_now)
        prep = RunawayPreparation(t)
        disarm(self.name)                                       # r205: a matrix lives from its build to the next ask
        _rec_refs = {"orb": orb, "price_now": price_now, "now_et": now_et, "chain": chain, "df_1m": df_1m,
                     "plan_obj": self}
        try:                                                    # r191 (PRE.7): record only - references, nothing else
            from utils import preempt_record as _PR
            _PR.note_prepare(self.name, t, prep, _rec_refs)
        except Exception:                                       # noqa: BLE001
            pass

        # window — outside it, observe only (one dormant row on the transition)
        hm = _hm(now_et)
        if hm is None:                                           # r220: a window that cannot be checked is not open
            t.dormant("entry_window", "the clock could not be read — no trade")
            _thesis("", False, "the clock could not be read")
            return prep
        # r254 (OBS.1) - observed past the end: the plan keeps looking, nothing it fires executes.
        _obs = bool(hm is not None and hm >= _cutoff_hm() and _observe.is_active("RunawayContinuation"))
        if hm is not None and hm >= _cutoff_hm() and not _obs:
            t.dormant("entry_window", f"past the {CUTOFF_ET} ET debit cutoff — observing only")
            _thesis("", False, f"past the {CUTOFF_ET} ET entry cutoff")
            return prep
        _rec_refs["obs"] = _obs                                 # r191 (PRE.7): OBS.1 ticks are not recorded
        if _obs:
            t.note(f"LOG-ONLY - past the {CUTOFF_ET} ET entry end: observed, recorded, never executed (OBS.1)")
        if hm is not None and hm < tuple(WINDOW_OPEN_ET):
            t.dormant("entry_window", f"before {WINDOW_OPEN_ET[0]:02d}:{WINDOW_OPEN_ET[1]:02d} "
                                      f"ET — the opening range is forming; observing only")
            _thesis("", False, "before the entry window")
            return prep
        t.check("entry_window", None, True)

        price_now = safe_float(price_now)
        if not price_now or price_now <= 0 or price_now > 1e7:
            prep.starved.append("price_now")
            t.starved("price_now")
            return prep
        t.check("price", price_now, True)

        # feasibility — kept by ruling
        _atr = safe_float(atr_pct)
        reachable = target_delta(atr_pct) is not None
        t.check("atr_pct", _atr, reachable)
        if not reachable:
            prep.unmet.append(("atr_pct", f"ATR {_n(_atr, '.3f')}% below the "
                                          f"{ATR_FLOOR_PCT}% reachability floor"))

        # direction: the break's
        state = str(getattr(orb, "state", "") or "").upper()
        bd = str(getattr(orb, "break_direction", "") or "").lower()
        inval = str(getattr(orb, "invalidation_reason", "") or "")
        direction = ("long" if "LONG" in state else "short" if "SHORT" in state
                     else bd if (inval == "runaway" and bd in ("long", "short")) else "")
        t.check("orb_direction", (1.0 if direction == "long" else -1.0) if direction else None,
                bool(direction))
        if not direction:
            t.hold(f"ORB {state.lower() or 'none'}"
                   + (f" (invalidated: {inval})" if inval else "")
                   + " carries no direction — nothing to prepare until it breaks")
            _thesis("", False, "the ORB carries no break direction")
            if reachable and not _obs and chain is not None:      # r205: pre-break, the side price sits outside
                self._arm_prebreak(prep, orb, state, chain, price_now, df_1m, now_et)
            return prep
        prep.direction, prep.side = direction, "call" if direction == "long" else "put"
        t.direction = direction
        tp50 = safe_float(getattr(orb, "target_50pct", None))
        boundary = safe_float(getattr(orb, "orb_high", None) if direction == "long"
                              else getattr(orb, "orb_low", None))
        if not tp50 or not boundary:
            miss = [n for n, v in (("target_50pct", tp50), ("orb_boundary", boundary)) if not v]
            prep.starved.extend(miss)
            t.starved(*miss)
            return prep
        prep.tp50, prep.boundary = float(tp50), float(boundary)
        t.anchor(trigger=prep.tp50)
        key = _break_key(direction, prep.boundary)

        # one per break, any exit — and re-validation on actual, both READ from
        # trades.db and the candles (r24, DEC.1)
        _sess = None
        try:
            _ix = df_1m.index[-1] if df_1m is not None and len(df_1m) else None
            _sess = _ix.date() if _ix is not None and hasattr(_ix, "date") else None
        except Exception:                                       # noqa: BLE001
            _sess = None
        last = break_last_exit(direction, prep.boundary, _sess)
        _rec_refs["frozen_key"] = (key, last if isinstance(last, float) else None)   # r191 (PRE.7): record only
        why_not = self._revalidate(key, prep.tp50, direction, df_1m, last, now=now_et)
        t.check("break_finished", prep.boundary, not why_not)
        if why_not:
            prep.revalidation = why_not
            t.check("revalidation", None, False)
            t.hold(f"ORB broke {direction} at {prep.boundary:.2f}: {why_not}")
            _thesis(direction, False, why_not)
            return prep
        t.check("revalidation", None, True)

        # the trigger: the 50 ACCEPTED (ONE 1m close beyond, r198) — the engine's latch
        accepted = bool(getattr(orb, "fifty_accepted", False))
        t.check("fifty_accepted", prep.tp50, accepted)
        # 🔴 r24 — THE RUN HAS A SIGN. `abs()` counted a move AGAINST the break as a
        # run: 2026-09-09 11:28, a LONG at 714.71 read "run 2.70" off a 717.41
        # boundary, R 9.97 — and it disabled the `run <= 0` guard below, the one
        # line written to refuse a price inside the boundary.
        run = (price_now - prep.boundary) if direction == "long" else (prep.boundary - price_now)
        prep.run = run
        t.check("run", run, run > 0)
        head = (f"ORB broke {direction} at {prep.boundary:.2f}, run {_n(run)} to "
                f"{price_now:.2f}, 50% {prep.tp50:.2f}")
        if not accepted:
            beyond_now = price_now > prep.tp50 if direction == "long" else price_now < prep.tp50
            t.hold(f"{head}: waiting on: the 50 ACCEPTED (a 1m close beyond, held)"
                   f"{' — price is beyond it now, pending the close' if beyond_now else ''}")
            _wd = self._armed_fire_unconfirmed(df_1m, now_et, prep.tp50, direction)   # r205
            _thesis(direction, False, _wd or f"the 50 {prep.tp50:.2f} is not accepted", withdraw=bool(_wd))
            if reachable and not _obs and chain is not None and not _wd:   # r205: ARMED - holding only for this
                self._arm(prep, chain, direction, prep.tp50, prep.boundary, price_now, df_1m, now_et, orb,
                          provisional=False)
            return prep

        # 🔴 r24 — THE 50 MUST BE HELD *NOW*, NOT ONLY LATCHED. `fifty_accepted` is
        # a session latch; three of 2026-09-09's four runaway longs and 09-11's
        # 10:00 long filled UNDER their own 50 on it. `runaway_confirmed` — the
        # last closed 1m close AND the live price beyond the 50 — existed in
        # runaway_continuation and had NO CALLER. Wired here.
        _prev = None
        try:
            if df_1m is not None and len(df_1m) >= 2:
                _prev = float(df_1m.iloc[_closed_pos(df_1m, now_et)]["close"])   # r44 (BAR.1)
        except Exception:                                       # noqa: BLE001
            _prev = None
        held = runaway_confirmed(orb, price_now, _prev, direction)
        t.check("fifty_held_now", prep.tp50, held)
        if not held:
            t.hold(f"{head}: the 50 is accepted on the latch but NOT held now (last close "
                   f"{_n(_prev)}, price {price_now:.2f}) — no entry on the wrong side of the 50")
            _thesis(direction, False, f"the 50 {prep.tp50:.2f} is not held now (last close {_n(_prev)}, "
                                      f"price {price_now:.2f})")
            return prep
        _thesis(direction, True, f"the 50 {prep.tp50:.2f} accepted and held (last close {_n(_prev)}, "
                                 f"price {price_now:.2f})")

        # strength, measured once per move and frozen; the band follows it
        m = self._measure((key, last if isinstance(last, float) else None), orb, df_1m, direction,
                          now=now_et)
        prep.strength, prep.pace, prep.acceptance = m["strength"], m["pace"], m["acceptance"]
        # r12 — participation READ from the prints at the boundary (RUN.6, record only
        # this revision: the composite still uses pace + acceptance)
        from derived import anchors as _A
        if participation is None:
            participation = _A.aggressor_share(prep.boundary)
        prep.participation = participation
        prep.band = m["band"]
        t.check("strength", prep.strength, None)
        t.check("pace", prep.pace, None)
        t.check("acceptance", prep.acceptance, None)
        t.check("participation", participation, None)
        t.check("band", prep.band, None)

        if run <= 0:
            prep.structural.append(("run", f"price {price_now:.2f} is at/inside the ORB "
                                           f"boundary {prep.boundary:.2f} — no run to lever"))
        elif chain is None:
            prep.starved.append("chain")
        else:
            contracts = chain.calls if prep.side == "call" else chain.puts
            why_none: list = []
            _rec_out: dict = {}                                 # r191 (PRE.7): record-only out-param
            c, lev, n, spread_rej = gamma_leverage_pick(
                contracts, direction, price_now, run * prep.band, floor_pct=MAX_LOSS_PCT,
                note=why_none, rec=_rec_out)
            t._rec_pick = {"c": c, "lev": lev, "n": n, "sr": spread_rej, "why": list(why_none), "rec": _rec_out,
                           "run": run, "band": prep.band}       # r191 (PRE.7): record only
            t.check("considered", n, n > 0)
            t.check("spread_rejected", spread_rej, None)
            if c is None and why_none:                     # r289 / RUN.9 (mirror of r492)
                prep.structural.append(("contract", f"{prep.side}: {why_none[0]}"))
            elif c is None:
                prep.structural.append(("contract",
                    f"no {prep.side} whose {MAX_LOSS_PCT:.0%} floor clears its own bid/ask "
                    f"spread ({spread_rej} rejected) inside a {prep.band:g}x band on a "
                    f"{run:.2f} run"))
            else:
                prem = float(getattr(c, "ask", 0) or getattr(c, "mark", 0) or 0)
                d_ = abs(float(getattr(c, "delta", 0) or 0))
                g_ = float(getattr(c, "gamma", 0) or 0)
                gain = d_ * run + 0.5 * g_ * run * run
                risk = prem * MAX_LOSS_PCT
                t.debit = prem
                t.reward, t.risk = round(gain, 4), round(risk, 4)
                t.r = round(gain / risk, 4) if risk > 0 else None
                t.check("contract", c.strike, True)
                t.check("leverage", lev, lev > 0)
                t.check("debit", prem, True)
                t.check("stop_premium", round(prem * (1 - MAX_LOSS_PCT), 4), None)
                t.check("target_distance", run, run > 0)
                t.check("r", t.r, None)
                ok, why = t.executable()          # strict vetoes R; relaxed records
                if not ok:
                    prep.structural.append(("r", why))
                else:
                    prep.contract, prep.premium, prep.leverage = c, prem, lev
                    prep.floor_premium = round(prem * (1 - MAX_LOSS_PCT), 4)
                    prep.considered, prep.r = n, t.r
                    t.note(why)
                    if not _obs:                                # r205: the plan's staged order at the price
                        prep.staged = stage_one(contract=c, S=price_now, run=run, price_now=price_now,
                                                now=time.time(), name=self.name)
                        _st = prep.staged
                        logger.info("[armed] %s STAGED at the price %.2f: %s", self.name, price_now,
                                    _st.line() if _st.limit is not None else f"not priced - {_st.why}")


        # r12 — ANCHORS, record only: dealer flow at the target strike, the 1h fork (r243: the 15m fork is never built)
        _k = float(getattr(prep.contract, "strike", 0) or 0) if prep.contract is not None else None
        _A.stamp(t, charm_at_strike=_A.charm_at(_k), vanna_at_strike=_A.vanna_at(_k),
                 fork1h=_A.fork_dir("1h"), vwap_minus_price=(lambda v: None if v is None else v - price_now)(_A.vwap()))
        if prep.starved:
            t.starved(*prep.starved)
            return prep
        if prep.structural:
            gate, why = prep.structural[0]
            t.refuse(gate, f"{head}: {why}")
            return prep
        if prep.unmet:
            gate, why = prep.unmet[0]
            t.refuse(gate, f"{head}: {why}")
            return prep
        prep.ready = True
        t.note(f"{head}: 50 ACCEPTED — {prep.trade_line()}")
        return prep
