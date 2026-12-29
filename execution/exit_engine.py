"""
execution/exit_engine.py  v5.50
v5.50  2026-12-29  OTV5 r239 (PAGE.3; REC-20261228-4; alert text only) — THE HARD CAP PAGE SAYS WHAT THE BOT DID. 12-28 QQQ
      (the Runaway exit, ~09:44 ET) paged "HARD CAP - order 540396173 works 2, room 0, record remainder 5 — NOT replaced;
      cancelled and re-posted within the cap", but the order had already filled 5 of 5 at 2.03: the remainder filled
      between the poll and the positions read (room 0), the cancel then failed on a filled order and nothing was
      re-posted. _replace_close no longer pages at the refusal: it hands the page's head (order, works, room, record
      remainder, NOT replaced) to the poll loop on the legacy result (cap_note), and the loop sends ONE close-cap page
      when the cancel's outcome is known (NEW _cap_outcome): the order FILLED -> "the order had already FILLED N of Q at
      P — nothing cancelled, nothing re-posted" (fills unreadable: said so); it died -> "cancelled and re-posted within
      the cap" (kept; a part fill named); REJECTED, a cancel that failed or is still pending -> "nothing re-posted" and
      what resumes. The page kind (close-cap, once per trade) and every order, cancel, read and booking are unchanged.
v5.49  2026-12-27  OTV5 r232 (EXIT.7 MIRROR; REC-20261128-9; the operator 2026-12-14: "Do whichever version of each of those
      you recommend that best maximize our P&L.") — THE TRAIL'S FIRST TICK NEVER LOWERS THE STOP. _update_trail's
      first-activation branch wrote its seed entry x (1 + TRAIL_LOCK_PCT) over _trail_stops, discarding a higher trail already stored - the FVG trail written first on the same tick (armed at +20%), a
      post-target trail, or a restart's persisted level - against "the higher of the two governs": measured on OTV5,
      9 of 20 activations lowered a live stop 1-7 ticks (SPX 11-04 14.80 -> 14.50). The seed is now max(seed, the
      stored trail), and the log names a kept trail; the structure-trail variant (r91, Breakout's structure-floor
      seed, then 25% behind the move) is unchanged, exactly r497's scope. Mainline otv4 r497 (075c95a, 2026-10-20, the operator's yes) fixed
      exactly this and was never mirrored. Still on the live path after r190 / r216: RunawayContinuation reaches the
      trail (step 4 of _evaluate_orb) whenever the structure line and the profit lock hold. The stop only ratchets up;
      every other rule unchanged.
v5.48  2026-12-26  OTV5 r227 (HALF.2; study L-123 PASS; the operator 2026-12-26 "yes") — THE 12:00 HALF-DAY FLATTEN CLOSES AT THE
      MARK, THROUGH THE HARD CLOSE. On a 13:00 half day from 12:00:00 ET (time_utils.half_day_flatten_due, read on this
      module's now_et seam) _eod_label names every end-of-day close "hard_close_half_day_12:00_ET" (derived from
      time_utils.HALF_DAY_FLATTEN, never typed); _exit_policy prices it as the hard close prices a debit, at the mark
      ("debit_hard_close": the mark order for a mark-priced plan), assignment risk included (a blanket flatten), and as the
      cross once hard_close_order_mode reads "market" (12:55); paper books it at the mark at once instead of holding it to
      the cross (the 15:55-cross paper rule is the full-day close's, kept). Every other label, policy and full-day close is
      unchanged (the "hard_close" prefix every reader keys on is kept).
v5.47  2026-12-24  OTV5 r222 (LABEL.2; REC-20261125-8; label only) — THE REJECTED-POOL HANDOFF EXIT NO LONGER SAYS "sweep owns
      it". The operator's 2026-09-08 design keeps the handoff (a pool on the trade's side, beyond the entry, REJECTED on a
      close since entry -> exit); its taker, the sweep, was retired at r76 and the Hunt at r153, so the label named a
      trade that no longer exists (12-21 / 12-22 reviews: "nothing was handed to a Hunt"). _rejected_handoff's reason
      keeps its prefix "handoff: pool <level> (<provenance>) REJECTED on close (<depth> pierce <pct>%, bar <ts>)" - every
      reader keys on "handoff" / "handoff:" (lead_matrix STOP_EXCLUDE, the live floor-class list here, query.py, the key
      vocabulary) - and its tail is now "— the move reversed at the pool: exit (the 09-08 handoff)". The rule, its order (after the hard close, before
      the structure exits), the "HANDOFF:" log line and every other exit are unchanged. Replaces the parked r180
      removal (handoff_off), which will not land.
v5.46  2026-12-23  OTV5 r216b (LEAD.6; LIVE ORDER PRICING - the INDEX STOP; the operator's decision variant of r216, needs
      his yes: it reverses "never post below the bid" for index stops only) — AN INDEX STOP-CLASS CLOSE POSTS ONE
      MARKETABLE LIMIT ONE TICK UNDER THE FRESH BID. _exit_limit's mark branch asks NEW _stop_close_px first when
      lead_matrix.is_stop_reason(reason) (runaway_floor_, runaway_structure_, hard / level stops, the delta floors; never
      the fizzle, locks, trails, a handoff, thesis / backstop exits or the EOD close): on SPX / SPXW / QQQ, a fresh read
      (lead_entry.fresh) and a spread of at most lead_matrix.STOP_MAX_SPREAD_TICKS (3), the price is
      lead_matrix.stop_limit = snap_down(bid - 1 tick); record["_exit_lead"] carries stop True, so NEW _snap_bid lets the
      tick snap (_close_single_leg, _paper_post_price, the poll loop's re-read) sit under the bid. The order is replaced in
      place (r214 / r216's row-move rule: a new bid is a new price) through NEW _close_px_now. Anything else - an equity,
      a stale read, a wide book, every other reason - is r216 exactly. No config, env or configure.sh key.
v5.45  2026-12-23  OTV5 r216 (LEAD.5; LIVE ORDER PRICING - the mark close; the operator 2026-12-22: "you know what the
      price should be, and you know that it's moving. What part am I missing here?" / "We have a matrix & millisecond
      confirmation--use it."; REC-20261204-3 (2), "losing exits ... anticipating mark", never built until now) — A MARK
      CLOSE POSTS ONE LED ORDER AND IS REPLACED ONLY WHEN ITS ROW MOVES. _exit_limit's mark branch (single leg) asks NEW
      _led_close_px: one local read of the leg's freshest quote (lead_entry.read_book, judged by the existing
      lead_entry.fresh) priced by NEW execution/lead_matrix.led_limit - the exit matrix's row (rows one option tick apart,
      step = tick / |delta|) at the underlying expected at rest (S + v x lead_matrix.LATENCY_S), DOWN to the tick, never
      over the r178 mark price, NEVER UNDER THE FRESH BID; the read's bid / ask are re-stashed as the exit quote. No map
      move (|delta| < MIN_DELTA, no underlying, a stale / unusable read, a non-single) -> the r178 mark price, and the r214
      cadence, exactly. The poll loop: a led close (reprice given, record["_exit_lead"]) rests min_life_s, polls every
      lead_matrix.POLL_S (0.5 s; one get_order + one local read) and, at each poll past its life, REPLACES (r214's
      _replace_close) only when the led price has moved to another row; the same row keeps resting (no broker write).
      The tick's order ceiling / budget (MAX_ORDERS_PER_TICK, ctl.may()), the tick's last-order cancel, the hard cap,
      paper's cadence (_paper_close_strict) and the instant paper fill (_paper_close_price) are unchanged; paper posts the
      same led price (_paper_post_price -> _exit_limit). Entries untouched. No config, env or configure.sh key.
v5.44  2026-12-21  OTV5 r214 (EXIT.21; LIVE SAFETY + EXIT PACE; the operator 2026-12-21 "Yes": "When we're closing, there
      is no harm done in stacking close-to-cover orders. The only danger is buy to open."; the account sells cash-secured
      puts but no naked calls, so an over-filled PUT close is a real short put) — A MARK CLOSE RE-PRICES BY REPLACING ITS
      WORKING ORDER, AND NO CLOSE IS SENT PAST THE BROKER-HELD POSITION. r178's rapid mark close cancelled each 2 s order,
      waited for the broker to read the cancel dead (one LIVE_FILL_POLL_SECONDS 2 s sleep after "Cancel Requested", up to
      the 6 s race grace) and only then posted the next - ~4 s per re-price, up to ~8 s. Now the poll loop, at a mark
      order's deadline, asks _mark_close_loop's ceiling / budget (NEW ctl: ctl.n counts every order of the tick, ctl.may()
      the unchanged MAX_ORDERS_PER_TICK / budget test) and NEW _replace_close re-prices the order with tastytrade's
      Account.replace_order (PUT /accounts/{n}/orders/{id}: the same legs, the new LIMIT price; the reply is the
      replacement): _close_single_leg prices it exactly as a fresh mark post (_post_mark, _exit_limit, _round_to_tick) and
      _place's NEW replace branch sends it. After the reply NEW _after_replace reads the REPLACED order until terminal
      (NEW REPLACE_SETTLE_READS 3 x REPLACE_SETTLE_STEP_S 0.25 s) and harvests its fills (a partial before the replace),
      reads the replacement's working quantity from the broker's reply (never assumed) and, if that is more than the
      record's remainder or the cap allows (or the replaced order is not yet terminal), cancels the replacement at once
      through the unchanged cancel path (page replace-overcover). A replaced order whose fills are not final is kept in
      NEW record["_live_exit_replaced"] (live_exit_state "replaced", survives a restart; NEW _harvest_replaced reads it at
      the top of every pass) and no fresh close posts until it is. A replace that raises, is refused, is not offered by the
      account, or meets an order that is not LIVE / RECEIVED / ROUTED, not editable, with nothing left to work or a MARKET (the 15:55
      cross) -> today's cancel-confirm-dead-then-new path, unchanged; an old order that FILLED / died first is resolved by
      the loop as before; a replace whose reply was LOST is found on the old order's replacing_order_id and ADOPTED (NEW
      _follow_replacement, also on the resume read), else the LOST tag (r128) makes the next pass read the book. THE HARD
      CAP: NEW _close_room = the broker-held quantity less every OTHER working close's remaining quantity on the contract
      (book read first, then positions; None when unreadable -> the record's remainder, today's rule); a fresh close posts
      at most that (none at 0: page close-cap, nothing posted) and a replace is not sent when the order works more. And
      _book_from_fills books at most the contracts the trade opened: an over-fill books the first `total` (CRITICAL log +
      page overfill naming a short put). The tick's LAST order is still cancelled and confirmed dead; EXIT.11's kept id,
      EXIT.12, _resolve_lost_close and _give_up_kept_order are unchanged; entries are untouched. PAPER (_paper_close_strict):
      re-posts at once on the same cadence, each replaced order's race decided on what is stored NOW (NEW `undecided`,
      settle wait=False; a touch stored late books THAT order, the newer never worked) - the 2 s-flush wait only when the
      pass ends (r211 waited after every re-post when the flush lagged). No config, env or configure.sh key.
v5.43  2026-12-16  OTV5 r203 (PAPER.4; PAPER ONLY) — A PAPER CLOSE FILLS NO LATER THAN ITS 3rd POST, AT THAT POST'S PRICE
v5.43  2026-12-16  OTV5 r203 (PAPER.4; PAPER ONLY) — A PAPER CLOSE FILLS NO LATER THAN ITS 3rd POST, AT THAT POST'S PRICE
      (paper_fill v5.3, the liquid-chain model; the operator 2026-12-16: "I guarantee we would probably get it by the
      second or the third. There's no way we would chase it all the way to the bid."). _paper_close_strict counts its
      posts per position across passes (record["_paper_close_posts"], in memory, cleared when the close books; a
      restart starts the count again) and hands each to paper_fill.rest as post_n with kind "exit": posts 1 and 2 keep
      the touch test; post 3 fills on its first read at its posted price unless a quote reaches it first. The FillResult
      detail reads "paper liquid-chain fill: ..." for that rule. Live closes are byte-identical (check_paper_liquid L6:
      the r179-pinned live digests plus every other ExitEngine method but _paper_close_strict).
v5.42  2026-12-15  OTV5 r200 (LOG.7 (c); label only; REC-20261214-2) — A FLOOR EXIT THAT FINISHES A LATCHED FIZZLE BOOKS
      THE FIZZLE'S REASON. 12-14 GOOGL 25f428e0: runaway_fizzle fired and latched (r189), its mark closes missed, then the
      -35% floor fired and its close filled - the row read "runaway_floor_35 pnl=-36.4%", so the fizzle's exits were
      counted as floor stops (the 12-10 stop-label artifact). latch_exit now notes, when a "runaway_floor_" / "hard_stop_"
      reason re-latches over a latched "runaway_fizzle" (in memory or in the row after a restart), the fizzle's reason
      (the latch's "kept", saved with it in live_exit_state; record["_exit_reason_kept"]); NEW booked_reason(record,
      reason) returns it for that close and position_manager books it as exit_reason. The floor still decides, latches
      and prices as before (floor pricing, the mark), every order and fill is unchanged; nothing reads "kept" to
      decide.
v5.41  2026-12-14  OTV5 r199 (GATE.12; REC-20261127-5, the GATE.11 findings; the operator 2026-12-09 "yes") — the dead "tcs_breach" key leaves
      _FLOOR_REASONS (the TCS is retired since r88 and its reason read "breach: ...", so the key never matched a reason
      the engine writes; tests/check_dead_paths D7 listed it in DEAD_KEYS). No reason the engine writes changes its
      price: every other key, and the order of the table, is unchanged.
v5.40  2026-12-13  OTV5 r197 (PAPER.3; alert only; REC-20261210-6) — A PAPER CLOSE STILL UNFILLED AFTER 90 s PAGES ONCE.
      r171's net (_close_watch_begin / _end) returns on paper by design, so CVX's 161-minute paper close on 12-10 sent no
      page. NEW _paper_watch_begin / _paper_watch_end wrap the r181 strict paper close (the hard-close cross is not
      wrapped) on their own in-memory keys and page once per trade "PAPER close STILL NOT FILLED at 90 s <ref>
      (<reason>): <n> contract(s) still OPEN on paper; mark ..; last limit ..; first attempt .. ET (.. s ago); the box
      keeps re-posting at the mark" through _alert_live_exit_once (kind paper-still-unfilled). Worded so it does NOT match
      the cash-critical "STILL NOT FILLED after" (alert_route CRITICAL_RE and dtp alert_triage / alert_router, exact
      parity, unchanged): it is routed through control and triaged, never sent direct. A gap > CLOSE_WATCH_GAP_S between
      passes restarts the clock; a fill clears the keys. The live _close_watch_* bodies, every price, order and the
      close's FillResult are unchanged; the hooks never raise.
v5.39  2026-12-12  OTV5 r193 (EXIT.20; REC-20261204-13; label only) — A HARD STOP NAMES ITS FLOOR'S DISTANCE FROM THE
      SIGNAL'S MARK, NOT FROM THE FILL. The strategy prices stop_premium off the signal's mark, and the label divided
      it by the fill: UNH read hard_stop_15% and AMZN hard_stop_24% while both floors were 80% of the signal's mark
      (0.58 on 0.725, 1.064 on 1.33). evaluate's hard stop now labels 1 - stop_premium / entry_mark_at_fire
      (_hard_stop_floor_pct), falling back to the fill (today's number) when the record carries no mark. The prefix
      "hard_stop_", the pnl= part (fill-based), the decision and the price are unchanged. runaway_floor_35 is unchanged:
      since r190 that floor IS -35% of the fill, and the label names the box's constant. On r192's rows entry_mark_at_fire is the
      FILLED order's quote mid (REC-20261204-2); for the one-shot entry that is the book the fire was priced on, the
      same instant as the signal's mark.
v5.38  2026-12-12  OTV5 r192 (REC.3; record only; REC-20261130-8 + REC-20261202-5 + REC-20261204-2) — THE CLOSE'S BROKER FILL IDS ARE KEPT (FILL.5's owed half: the
      entry's ids have been stored since r168, the exit's never). _net_fill_price, every place a live close reads its
      fills off a PlacedOrder already in hand, notes each fill id of the order's legs on the record
      (_live_exit_fill_ids, de-duplicated, in read order; no broker call, never raises); _exit_state_save keeps them
      in live_exit_state beside the stashed partial fills (a restart mid-close keeps them) and _exit_state_load
      restores them; _book_from_fills returns them on NEW FillResult.fill_ids (None when none were read; paper: None)
      and clears them with the rest of the exit state. position_manager writes them to trades.exit_fill_ids. Every
      price, order, poll, cancel, deadline and booking is unchanged.
v5.37  2026-12-11  OTV5 r190 (STRUCTURE.1; REC-20261211-6, REC-20261211-7) — THE RUNAWAY INVALIDATES ON 5m STRUCTURE.
      The operator, 12-11: "It must invalidate on structure. Getting shaken out on normal price action is ridiculous"
      (SOFI 12-11 runaway_thesis_dead on a 1m close 12.63 vs 12.60, -$297, then new lows 12.53; GOOGL 12-11
      hard_stop_21% 12 s after entry; NFLX 12-11 hard_stop_23% while the 5m FVG held). For RunawayContinuation only
      (the Hunt and PARK unchanged), with the rules in execution/runaway_structure.py:
      - runaway_structure_pass (position_manager._manage_one before the plan, and evaluate) sets stop_premium to the
        -35% floor (persisted) in place of the -20% hard stop, so the plan's spec stop, evaluate's 1b floor and the
        quote watch read it; its exit says runaway_floor_35. It also tracks the peak mark.
      - evaluate's Runaway block: _runaway_structure (a COMPLETED 5m close beyond the line: the nearest unfilled 5m
        FVG's far edge, else the broken ORB edge; the FVG ratchet and the swing5 trail tighten it ->
        runaway_structure_fvg5 / _orb5 / _ratchet / _swing5), then _runaway_profit_lock on the LIVE mark (armed at
        +25%, keeps entry + 50% of the peak gain -> runaway_profit_lock). RATCHET_ENABLED and WINNER_MODE gate the
        winner side; whatever does not act is RECORDED.
      - _runaway_thesis_exits no longer returns runaway_thesis_dead or runaway_backstop for a Runaway (a 1m close never
        exits it); fizzle is unchanged (as in the sealed study, not read on a pass whose close is past the old 50%).
      - RECORD ONLY (_rw_cf: data/counterfactual/runaway_structure.jsonl + a "[rw-struct] CF" log line, once per trade
        and event): the old thesis_dead / backstop, the old -20% stop, the -35%-only control, the frozen R2_T1 rule,
        the base / FVG-ratchet / BE-lock / swing5 walks, the profit lock when it does not act.
      - _FLOOR_REASONS gains "runaway_structure_", "runaway_floor_", "runaway_profit_lock": each posts at the mark as
        stops post today and r189's latch keeps it working until filled.
      Logs: the entry line (structure level, floor), every line move, the profit lock's arm and rises, a 1m close
      inside the gap (once per minute).
v5.36  2026-12-11  OTV5 r189 (EXIT.8) — A FIRED EXIT STAYS WORKING UNTIL IT FILLS. 12-10 CVX: runaway_thesis_dead fired
      10:01:03 on a 1m close 1.7c past the line; every later 1m close back inside the line made the trigger say HOLD,
      and position_manager._manage_one ran the close only while the trigger said exit (started_close covers a LIVE
      partial / kept order id only, never paper, never a cancelled-unfilled mark order), so 15 gaps (54 min) had NO
      order working while the bid touched 1.24 (10:02:23) and 1.30 (11:43); filled 0.80 at 12:42 via the floor, -$518
      vs -$210 had the mark orders kept working. Now place_exit_order's head LATCHES the exit (latch_exit: reason, plus
      the pricing a management intent declared for it) on a single-leg record, paper and live, kept on the record
      (_exit_latch) and in the row's live_exit_state ("latch", restored by _exit_state_load / latched_exit after a
      restart); latched_exit(record) answers (reason, pricing) and _manage_one keeps closing under it while the
      trigger says HOLD. A fresh exit decision still decides (the hard floor, the EOD close escalate as before and
      re-latch under their reason). Released at the confirmed close (_book_from_fills, the paper branch,
      _latch_release). No price, paper fill rule, entry or pinned live path changes; no broker call added.
v5.35  2026-12-10  OTV5 r186 (PAPER.2) — _paper_close_strict books the outcome's fill_price (paper_fill v5.2: a sell
      at max(limit, bid), a buy-to-close at min(limit, ask), of the triggering quote) instead of the posted limit. A close
      posted at the mark that is not marketable fills at the mark exactly as before.
v5.34  2026-12-04  OTV5 r181 (PAPER.1; REC-20261204-4) — A PAPER SINGLE-LEG CLOSE FILLS ONLY WHEN THE MARKET REACHES ITS
      POSTED PRICE, AND AN UNFILLED PAPER CLOSE TAKES LIVE'S UNFILLED PATH. place_exit_order's paper branch hands every
      single-leg close but the 15:55 cross to NEW _paper_close_strict: the price is live's own (_post_mark's re-read
      with MARK.2's 2 s quote rule - a stale quote posts nothing -, then _exit_limit + _round_to_tick exactly as
      _close_single_leg posts; a ladder plan's stop mirrors LIVE.6's touch / MARKET steps through _stop_unfilled, with
      no page), each order rests on live's clock through execution/paper_fill.rest (MARK_ORDER_DEADLINE_S for a mark
      plan, LIVE_FILL_DEADLINE_SECONDS for a ladder plan; the 2 s poll; re-posted at the cancel as live, its window settled
      once the feed has stored it - paper_fill.settle) against the streamed quote tape,
      and books AT THE POSTED PRICE only when a bid >= it (a sale; a buy-back: an ask <= it) arrived at or after the
      post. A mark plan re-posts at once at the new mark inside the pass (MAX_ORDERS_PER_TICK, one tick budget - the
      _mark_close_loop's limits); a ladder plan posts one order per pass. A miss returns confirmed=False and the
      position stays open (position_manager retries next tick, as live). One paper_orders row per order. The 15:55
      cross (EOD.1) and spreads / tents book as before. Partial fills are not modelled. No live line changed.
v5.33  2026-12-04  OTV5 r178 (MARK.2) — A MARK-PRICED PLAN'S LIVE SINGLE-LEG CLOSE IS RAPID MARK ORDERS, EVERY EXIT REASON,
      THE STOPS INCLUDED (the operator, 2026-12-04: "rapid firing Mark orders to open and close"; "losing exits post at
      the mark, never walk to the bid"). For a record whose strategy's plan file says PRICING = "mark" (Runaway,
      PARK; _mark_priced, single legs only): _exit_limit posts limit_at_mark of the CURRENT mark toward the fill side (a
      sale DOWN, never below the bid) for every policy but eod_resting - no walk, no opener; _stop_escalation returns
      None (LIVE.6's bid / MARKET steps are off: SOFI 12-04's stop would have re-posted 0.07, never sold the bid 0.06);
      _post_mark takes only a quote under 2 s old (mark_order.quote_fresh; re-read twice 0.5 s apart; still old ->
      nothing posts this pass, no NO MARK page); NEW _mark_close_loop runs the unchanged pass with a 2 s order deadline
      (MARK_ORDER_DEADLINE_S; _confirm_and_book_live_exit_pass takes deadline_s) and re-posts AT ONCE at the new mark
      after an unfilled or partial dead order, until it fills or hands back to the next tick (a kept order, a
      rejection / refusal, no fresh quote, the tick budget, MAX_ORDERS_PER_TICK = 4); the per-order "NOT FILLED by
      deadline" page is a log line for these closes (the 90 s still-unfilled CRITICAL page is unchanged). The 15:55
      cross, the partial / lost-reply / kept-order / give-up paths and every "ladder" plan are unchanged; paper books
      _paper_close_price (the same limit_at_mark + _round_to_tick). Gate tests/check_mark_rapid.py.
v5.32  2026-12-04  OTV5 r177 (ROUND.1) — EVERY CLOSE PRICE IS SNAPPED TOWARD THE FILL SIDE THROUGH tick_size.snap_fill,
      THE ONE HELPER. LIVE 2026-12-04 SOFI: a SELL close at mark 0.075 posted 0.08 (limit_at_mark -> tick_size.snap, the
      2026-08-24 "always round in our favour" rule) and missed twice, then LIVE.6 sold at the bid 0.06. The operator,
      2026-12-04: "Yes, investigate it. Fix it." _round_to_tick takes a REQUIRED side (and the exit quote): a buy-back
      rounds UP, a sale DOWN, never past the opposite quote (was NEAREST); its tick is unchanged (_tick_for: SPX-family
      0.05, else 0.01; an SPX/SPXW single at or above $3.00 0.10, TICK.1). _exit_limit passes side to every
      limit_at_mark (the eod-resting fallback passed none); _eod_best_case's buy-back / sale snap by their side. PAPER: a
      single-leg simulated close books the mark snapped the same way (what live posts at the mark); spreads, tents and
      the settled best case as before. LIVE.6 (bid / ask / MARKET), the walk, policies and timing are unchanged. Gate
      tests/check_round_fill_side.py.
v5.31  2026-12-01  OTV5 r171 (ROUTE.3; alert only) — THE BOX'S OWN NET UNDER A LIVE CLOSE THAT DOES NOT FILL. The
      operator, 2026-12-01: "the emergency ones should come to us both at the same so if anything happens to you (AWS
      problem, etc) I won't be left in the dark". The first "LIVE close NOT FILLED .. retrying" page stays as it is
      (routed through control, which holds it 40 s and folds it into the close when the retry fills). NEW: a LIVE
      close still not filled STILL_UNFILLED_S (90 s) after its first attempt pages ONCE per trade, "LIVE close STILL
      NOT FILLED after 90 s <ref>", with the reason, the contracts still open of the total, the close order ids, the
      last mark and limit and the first attempt's ET time; its words are critical in notifications/alert_route v5.2,
      so it goes DIRECT to the operator AND to control (the net for a control that is down). _close_watch_begin
      stamps the first attempt (this module's seam, _epoch_now) before the live pass; _close_watch_end, after it,
      clears the stamps on a confirmed fill and otherwise pages once the 90 s are up. A close not retried for
      CLOSE_WATCH_GAP_S (60 s: the trigger went away before any order started) starts its clock again. Both run
      after / around _confirm_and_book_live_exit, read only the record (no broker call, no feed read), are wrapped,
      and return nothing: the FillResult, every order, price, wait and retry are unchanged; paper never reaches them
      (a paper box never pages it). Gate tests/check_alert_direct.py A4-A7.
v5.30  2026-11-27  OTV5 r169 (CLOCK.1; the OTVpro GAUNTLET read 2026-11-27, REC-20261127-2; the operator, 2026-11-26: "Yes,
      we should be using idle time for productivity") — EVERY EXIT DECISION READS THE MODULE'S CLOCK SEAM. _evaluate_park
      took its minute (the delta floor from 11:30, the 15:45 close, and the `now` handed to the X1 stop's completed-bar
      read) from datetime.now(ET) while _park_late_read and _decay_read took the same tick's minute from now_et(); a
      replay or a checker that pins the seam (`XE.now_et = ...`) got PARK's exits from the real wall clock (the r158 /
      GATE.10 class). Now: _evaluate_park, _evaluate_ogap and _eod_due read now_et(); _post_mark's quote age and the
      lost-close grace (_resolve_lost_close against _place's post instant) read _epoch_now() = now_utc().timestamp();
      the dead reads in _evaluate_condor_leg (_vnow) and _evaluate_tent (_n) are removed. Live it is the same instant
      (now_et() is datetime.now(ET); now_utc().timestamp() is time.time() to the microsecond): no rule, threshold,
      order, broker call or log line changes. Record stamps (the counterfactual rows' ts_epoch, stop_suppressed_ts) and
      time.monotonic elapsed timers are unchanged. Gate tests/check_exit_clock_seam.py C1-C5.
v5.29  2026-11-26  OTV5 r166 (PARK.6) — PARK'S X1 UNDERLYING STOP, PRICED AS A STOP. The sealed study
      ~/reviews/studies/PARK_EXHAUSTION_20261126 (arm X1_atr5_1.0, the only finalist of 131 arms that passed every
      pre-registered bar: pooled +$200 a trade [+49, +364], strict +$182; holdout +$193; no runner cut in 40 fires);
      the operator, 2026-11-26: "Yes to land". _evaluate_park gains step 0, FIRST MATCH (the study's candidate rule ran before the lock):
      _park_stop_read exits "park_stop: HH:MM 1m close C <= stop_level L" (a put: >=) when the last COMPLETED 1m close
      of the underlying (strategy/park_plan.stop_close_read: the newest bar starting at or before now's minute - 1;
      never the forming bar) is at or beyond the row's park_stop_level, stored at the fire (the 11:00 1m close - ATR5 for
      a call, + ATR5 for a put). Read from the record, so a restart keeps it (SELECT *: the live manager and
      paper_wall.recover alike). INDEX ONLY by name (park_plan.STOP_SYMBOLS: QQQ, SPX): any other symbol, or a row with
      no level, never arms; a tick without a mark is not read (the study's ticks); a failed bar read holds, said once
      per trade. _FLOOR_REASONS gains "park_stop" (the mark, the mark, the bid after 2, MARKET from 3, r139/r144); the
      key matches no other reason. The lock, the delta floor and the 15:45 close are unchanged and still walk; paper
      books the mark. Local reads only (the feed store), no broker call. Gate tests/check_park_x1_stop.py X1-X10.
v5.28  2026-11-22  OTV5 r144 (EXIT.19; the before-cash audit 2026-11-22 F1, live only) — A THESIS-INVALIDATED EXIT IS
      PRICED AS A STOP. The operator, 2026-11-22: "I agree with your recommendation on thesis dead". _FLOOR_REASONS gains
      "thesis_dead" (runaway_thesis_dead, hunt_thesis_dead), "runaway_backstop" (Runaway's and the Hunt's structure
      backstop) and "handoff:" (the rejected-pool handoff), so those closes post at the mark and escalate exactly as a
      stop does (r139: the mark, the mark, then the bid after LIVE_STOP_AT_BID_AFTER = 2 unfilled attempts, then MARKET
      from LIVE_STOP_MARKET_AFTER = 3). Before, they walked, and on a one-tick book (QQQ 1.00 / 1.01) the walk's
      terminal sell rung is the mark rounded in our favour - the ask - re-offered every pass. Profit locks and trails
      (park_lock, ogap_lock / ogap_trail, orb_trail_stop, orb_fvg_trail_stop, hunt_target_wicked), runaway_fizzle,
      theta_bleed, decay, target_hit, park_delta_floor / park_close, ogap_sweep / ogap_close keep the walk; the hard
      closes (15:45 / 15:50 / 15:55) are decided before the table and are unchanged. No management intent declares a
      pricing for any of these reasons (strategy/management EXIT_PRICING names none; the calculator step's conditions
      are not in it), so nothing overrides the table. Same calls as a stop today (no broker call added, none when
      idle); paper books the mark as before (the paper close never reads _exit_policy); no new config key. Gate
      tests/check_live_stop_escalation.py v5.3 E8-E16.
v5.27  2026-11-21  OTV5 r139 (EXIT.15 + EXIT.16 + EXIT.17 + EXIT.18; the live exit polling audit 2026-11-21 S1-S4, live only) —
      THE LIVE CLOSE DOES WHAT THE OPERATOR'S SPEC SAYS. The operator, 2026-11-21: "Yes, in that order" (the second
      build). EXIT.15 (S2, the stop spec: mark, mark, then the bid after LIVE_STOP_AT_BID_AFTER = 2, then MARKET from
      LIVE_STOP_MARKET_AFTER = 3): _stop_unfilled counted every unfilled pass of every close and nothing else, so a
      refused or rejected stop never escalated, a lock exit's unfilled walk counted (the first hard-stop attempt could
      post MARKET), and a restart reset it. Now _count_stop_attempt counts an attempt that did not close the position
      (unfilled, partial, rejected, refused, or a kept order that died between passes) ONLY under a floor-policy
      reason (_exit_policy, a declared pricing included), for that reason: _confirm_and_book_live_exit starts the count
      again when the reason changes (_stop_key: the reason with its numbers taken out, so "hard_stop_20% pnl=-21.4%"
      each tick is one reason), and the count and its reason ride in live_exit_state (stop_unfilled / stop_reason), so
      a restart continues it; cleared at the booking. The constants and the steps (_stop_escalation) are unchanged.
      EXIT.16 (S1): the SDK raises on every non-2xx, so a broker REFUSAL took r128's lost-reply path (LOST tag, the
      10 s wait, a book read). _broker_refusal: a TastytradeError whose every line is "code: message" (the SDK's
      parse of the error body) and whose HTTP status, read from the raising frame, is a 4xx (or unknown) is a refusal:
      no LOST tag, the rung refused, the stop attempt counted, the broker's reason paged once per distinct reason per
      trade ("refused:<reason>"); a reply carrying errors goes the same way. A timeout, a connection error, a 5xx (even
      with a JSON body) and an unparseable reply ("Couldn't parse response: ...") keep the lost-reply path. Entries
      are a different helper (entry_engine's own place_order and order_guard.after_lost_post) and are unchanged: any
      raise there is still a suspect (r135 GUARD.1). EXIT.17 (S3): _post_mark re-reads the record's legs from the
      feed store's chain_marks (execution.fill_observers._marks, the existing local read-only read; no broker call)
      immediately before every close posts and prices it off the FRESHEST stored mark, not the tick's copy; the quote's
      OWN age (updated_epoch) is logged on every post, and the mark is treated as missing only past the feed's own
      staleness rule (options_chain OT_CHAIN_STALE_S, 120 s; dxFeed is event-driven, so an unchanged quote is the
      current quote - no 10 s block); the re-read two-sided quote is re-stashed for the walk and the stop's touch
      step. Past 120 s -> mark None, today's no-mark close (single leg before the cross:
      nothing posts, one "nomark" page, retried each tick; at/after the 15:55 cross: MARKET; a vertical: the
      width-capped limit; a tent: nothing before the cross). A record position_manager did not stamp (a hand-built one)
      is priced as before. EXIT.18 (S4): a deadline cancel that raises is followed by ONE read of the order; FILLED ->
      booked in that pass, dead -> resolved in that pass (no "UNFILLED ... cancel failed" page); still working or
      unreadable -> as before (kept, page). The exit order (post at the mark, 2 s polls, 8 s deadline,
      cancel-confirm-dead before a re-post, the 15:55 cross) is unchanged; no new config key; paper unchanged; no extra
      broker call when nothing is wrong. Gate tests/check_exit_correctness.py C1-C17.
v5.26  2026-11-21  OTV5 r138 (EXIT.11 + EXIT.12 + EXIT.13 + EXIT.14; the live exit polling audit 2026-11-21 M1 M2 M3, live only) —
      A LIVE CLOSE NEVER POSTS BESIDE ITSELF ON AN UNREADABLE READ, NEVER SELLS TWICE ON LATE FILLS, AND A STARTED CLOSE
      FINISHES. The operator, 2026-11-21: "Yes, in that order" (all three). EXIT.11 (M1): resuming a kept close-order id,
      a failed get_order (429, timeout, 5xx, any exception) dropped the id and posted a fresh full close beside the live
      one; now the id is kept, nothing posts this pass, the pass returns unconfirmed and pages once ("resume-read"), and
      the next pass re-reads and resumes (r128's lost-close spirit). EXIT.12 (M2): an order reading FILLED with fills
      that could not be read dropped its id, so the next pass posted a new sell-to-close on a closed position; now the id
      is kept (in the row's live_exit_state too), each later pass re-reads THAT order, it books once when the fills
      read, and it pages once ("fills-unreadable"). EXIT.13 (M3): every live pass records its reason (and the pricing a
      management intent declared for it) as _live_exit_reason / _live_exit_pricing, kept in live_exit_state beside the
      fills and the order id and cleared at the booking; started_close(record) answers (reason, pricing) while a LIVE
      record holds partial-close fills or a kept close-order id (no broker call; None on paper), which position_manager
      v5.41 uses to keep closing under the last reason. EXIT.14: a kept id that stays unreadable stops blocking once
      the END-OF-DAY close drives it (a hard_close reason - flatten_all's, from 15:45 assignment risk / 15:50 else,
      and the 15:55 cross - or _eod_due by the clock): _give_up_kept_order reads the broker's book (get_live_orders),
      cancels every working order on the contract and confirms each dead, reads the positions, harvests the kept
      order's fills from the book (FILLED there -> books once, posts nothing), and closes the broker-held remainder
      under the EOD reason (never more than held: held none -> nothing, page once; held less -> that much, and
      later fresh closes are sized from the positions, held_check in the row). Book or positions unreadable -> as
      before, nothing posts, page once. The exit ORDER is unchanged: post at the mark, the 2 s polls, the
      8 s deadline, cancel-confirm-dead before a re-post, the stop escalation (its count untouched), the 15:55 cross.
      No new config key; paper unchanged; no extra broker call when nothing is wrong. Gate
      tests/check_exit_resume_safety.py R1-R17.
v5.25  2026-11-21  OTV5 r137 (LOCK.1) — PARK'S +60% / +20% LOCK DECIDES ON THE MARK, NOT THE BID. The operator, 2026-11-21:
      "any profit locks need to be on mark" (and 2026-11-19: "Mark is the worst buy or sell we accept."). _evaluate_park
      armed when the r105 bid stash (_exit_bid) reached entry x 1.60 and exited when it fell to entry x 1.20; it now
      reads the tick's mark (current_premium) for both, against the booked entry_premium (paper the mark, live the
      ladder's fill). The numbers (PARK_LOCK_ARM 0.60, PARK_LOCK_FLOOR 0.20), the delta floor, the 15:45 close and the
      EOD backstop are unchanged; the restart seed (max_premium_seen, the best mark) is now the same basis as the walk.
      The park_exit counterfactual row keeps the tick bid beside the mark and adds basis "mark" (record only). The
      OGAP route arm's comment says the mark (r136 made it so). Every other exit rule already read the mark (audited:
      the ORB evaluator for Runaway / the Hunt, the sweep defaults for Breakout, the decay stop, the PARK late shadow,
      the excursion peaks). The exit ORDER (exit-at-mark, the stop escalation, the 15:55 cross) is untouched.
v5.24  2026-11-21  OTV5 r136 (OGAP.3) — OGAP'S EXITS READ THE MARK, MEASURED FROM THE BOOKED FILL. The operator, 2026-11-20:
      "Ours needs the modification to account for how I would trade it, never pay the spread." / "Mark is the worst buy
      or sell we accept." ogap_fill_of is the row's entry_premium (paper: the mark at the fill; live: the ladder's fill,
      mark or better), no longer entry_ask or the notes' ask=; ogap_exit_step walks the MARK (the tick's current_premium),
      not the _exit_bid stash: the peak is the best mark, the 2.0x trail (0.60 x peak), the 1.6x lock (1.2x floor), the
      14:00 sweep (< 0.75x) and the 15:45 bell are Park's numbers on the mark. The restart seed (max_premium_seen, the
      best mark) is now the same basis, not a looser one. The ogap_exit counterfactual row keeps the tick bid beside
      the mark (record only). Exits still go out through the normal path (paper at the mark, live exit-at-mark).
v5.23  2026-11-16  OTV5 r128 (ERC.1 / FA.2, the cold audit 2026-11-15, critical, live-only) — A CLOSE WHOSE place_order
      REPLY WAS LOST IS NEVER POSTED A SECOND TIME BESIDE ITSELF. At r127 _submit_live_close swallowed the raise and
      returned None with no order id stored, so the next pass posted a fresh full-size close (at 15:55 a second MARKET
      order) while the first could be working or filled: two closes for one contract. Now _place keeps the post's start
      instant until the reply is read; a raise (or a reply with no order id) stamps _live_exit_order_id "LOST:<epoch>",
      kept in live_exit_state across a restart, and the next pass runs _resolve_lost_close before anything posts: a
      CLOSING order on the record's legs received no earlier than LOST_CLOSE_SLACK_S (60 s) before the post, not one
      this close already posted (posted_ids, now kept in the row too), is ADOPTED - polled, cancelled at the deadline,
      harvested, booked by the ordinary close path; with none, nothing posts for LOST_CLOSE_GRACE_S (10 s), then a fresh
      close posts only while the broker still holds the remaining quantity on every leg (gone -> nothing posts, page
      once, the reconcile settles the row); an unreadable book or positions -> nothing posts, page once. Paper never
      reaches _submit_live_close. Gate tests/check_double_close.py D1-D10.
v5.22  2026-11-15  OTV5 r124 (AM.13 + AM.14) — FIZZLE NEVER READS THE WHOLE SESSION, AND A LOST DIAL IS SAID. AM.13: when
      _entry_epoch() could not read entry_time (0.0), or the since-entry bar filter raised, the `t0 > 0` guard and an
      `except: pass` let fizzle grade EVERY closed bar of the day, pre-entry bars included (a "since entry" VWAP that
      is not since entry). Now fizzle is SKIPPED for that trade (no events, no dials, so it cannot fire), a WARNING is
      logged once per trade, and _fizzle_read says why; the thesis line and the structure backstop still run. AM.14:
      trend_strength.measure() is built never to raise, so ANY exception is unexpected: it still drops the
      acceptance_decay dial (as before) but is now logged once per trade at WARNING with its type and written into
      _fizzle_read. Evidence: 0 of 200 Runaway/Hunt rows 10-26..11-13 have an unreadable entry_time and the live 1m
      frame is tz-aware (data/market_data.py), so no past decision changes. The operator ordered the amnesty and
      hygiene items done before the cold audit (2026-11-14). Gate tests/check_fizzle_fallbacks.py.
v5.21  2026-11-14  OTV5 (OGAP.1) — OGAP GETS ITS OWN EXIT ROUTE: evaluate() routes strategy OGAP to _evaluate_ogap, Park's walk on the BID against the entry ASK (ogap_exit_step, pure: 2.0x -> floor 0.60 x peak, 1.6x -> floor 1.2x, the 14:00 sweep once, the 15:45 bell; the EOD schedule a backstop), every exit written once to data/counterfactual/ogap_exit.jsonl. Every other route is unchanged. The operator, 2026-11-14: "let's design & paper trade the OGAP on QQQ".
v5.20  2026-11-14  OTV5 r113 (AM.7) — _track_excursion counts ONE tick per pricing pass and takes the best and worst
      mark from every call: position_manager now calls it BEFORE the management plan decides (the plan's CLOSE skipped
      evaluate(), so the tick a target or plan stop exits on was never seen - NFLX 11-13 booked target_hit at 0.245
      with mfe_premium 0.205), and evaluate() still calls it, so a pass that reaches both is counted once (keyed on the
      record's _px_seq; a record with no _px_seq counts every call, as before). Telemetry only; no exit changes. The
      operator, 2026-11-14: "Let's fix the top 10 today" (amnesty bucket AM.7). Gate tests/check_excursion_plan_exit.py.
v5.19  2026-11-14  OTV5 r112 (AM.2 / LIVE.6) — A LIVE STOP NO LONGER CHASES THE MARK DOWN UNFILLED. A floor-policy close
      (hard_stop / stop_hit / structure_stop / adopted_stop / ...) of a SINGLE LEG re-posted LIMIT-AT-MARK every pass
      and never escalated before 15:55: in a fast squeeze each limit sat above the market and a "-20% stop" could fill at
      -40% or not at all. _resolve_dead_order counts each unfilled (or partial) pass on the record (_stop_unfilled);
      _close_single_leg posts at the mark for the first config.LIVE_STOP_AT_BID_AFTER (2) passes, then AT THE BID (the
      ask for a buy-back; no fresh quote -> market), and from config.LIVE_STOP_MARKET_AFTER (3) crosses with a MARKET
      order, as the 15:55 cross does, paging once when it escalates. Targets, trails and every non-floor close keep the
      walk; verticals (the dormant condor) are unchanged. The count is in memory: a restart starts again at the mark.
      Paper never places. The operator, 2026-11-14: "Let's fix the top 10 today" (amnesty bucket AM.2). Gate
      tests/check_live_stop_escalation.py.
v5.18  2026-11-11  OTV5 r107 (RETIRE.5 follow-up) — THE GENERIC BUTTERFLY EXIT GOES with the fly strategy removed at r103: the evaluate() fly route and _evaluate_butterfly, the fly EOD legs, the _close_order fly route and _close_butterfly, and the fly arm of _net_fill_price (with the unread BUTTERFLY_MAX_HOLD_MIN import). No butterfly can be opened since this revision and none is open (no overnight positions), so nothing reaches them. Runaway, Hunt, Breakout, PARK and the tent and vertical routes decide and close exactly as before. The operator, 2026-11-07: "Running dead code and logging dead code activity is unnecessary drag."
v5.17  2026-11-09  OTV5 r103 (RETIRE.5 step 2) — THE GEX PIN BUTTERFLY IS REMOVED: r73's two HOLD_TO_CLOSE_STRATEGIES reads go (the fly was the only member; config no longer carries the key), so evaluate() asks _decay_read and _evaluate_butterfly checks its hard stop exactly as for any record. KEPT, said plainly: _evaluate_butterfly, _close_butterfly and the multi-leg pricing stay - they close any butterfly record still on a book (the startup sweep, the reconcile, the 15:45 flatten); no live strategy opens one. The live setups route and decide exactly as before. The operator, 2026-11-08: "I concur on both, in that order".
v5.16  2026-11-08  OTV5 r88 (RETIRE.3) — the TC.6 branch (the 15%-of-credit stop and the breach backstop, answering only a TrendCreditSpread row) and its TCS_STOP_PCT_OF_CREDIT / is_trend_participation imports go with the TCS. The operator, 2026-11-08: "Delete" (the TCS shadow, which never fired: its own gates declined every candidate 11-02..11-06).
v5.15  2026-11-08  OTV5 r76 (RETIRE.1) — THE REMOVED TRADES' EXITS GO: the ORBStrategy and VOLT routes, _evaluate_volt, _sweep_breach_accepted (sweep verticals only), the velocity stall (it measured only the ORB trade and never cut anything else - _velocity_stall, its call, VELOCITY_* import), the Hunt's handoff GRANT to the sweep (its hunt_target_wicked exit is unchanged; the reason text loses "; handoff granted to the sweep"), and three uncalled helpers (_get_bos_tracker, _held_minutes, _underlying_from_5m). STRUCTURE_TRAIL_STRATEGIES is ("Breakout",). Runaway, Hunt, Breakout, PARK and the GEX fly route and decide exactly as before. The operator, 2026-11-07: "Running dead code and logging dead code activity is unnecessary drag. Yes, I want all of those things fixed."
v5.14 2026-11-03  OTV5 r73 (BFLY.17) — THE GEX PIN BUTTERFLY HOLDS TO THE CLOSE. The operator, 2026-11-03: "For the GEX fly, I
      want no stop except hold to close". _evaluate_butterfly skips its HARD STOP for a strategy in
      config.HOLD_TO_CLOSE_STRATEGIES (GEXPinButterfly), and evaluate() never asks _decay_read for one
      (whatever OT_DECAY_STOP_EXEMPT says; _decay_read itself is byte-for-byte unchanged), so the fly's only exit is the 15:45 flatten (15:55 resting close; _eod_due, unchanged).
      Still able to close a fly early, by design: the emergency watchdog's flatten_all, the broker reconcile's PHANTOM
      close (the broker no longer holds it), the startup sweep of an EXPIRED orphan, and a person. The ATP butterfly
      (off by default) keeps its 40% stop. Gate tests/check_gex_hold_close.py.
v5.13 2026-10-31  OTV5 r67 (PARC.4) — PARC'S EXITS ARE REMOVED: evaluate()'s strategy "PARC" route,
      _evaluate_parc, _parc_nickel and its two uses (paper place_exit_order's nickel booking, _exit_limit's resting
      0.05). The operator, 2026-10-31: "On PARC, no. It was an idea. It failed. It's done." and "Yes" to removing its code. No other strategy reached
      them (each keyed on strategy "PARC"). Gate tests/check_no_parc.py.
v5.12 2026-10-31  OTV5 r63 (PARK.LATE1) — THE PARK LATE-DAY PEAK SHADOW. RECORD ONLY: IT NEVER CLOSES OR CHANGES A PARK TRADE.
      The operator, 2026-10-30: "Giveback: $18,764 of $43,258 peak open profit; PARK accounts for $13,780 of it - this is
      disgusting ... We have to figure this out."; 2026-10-31, on the study's log-only shadow: "yes to all of the prepared
      solutions". evaluate() takes _park_late_read() after the decay read, inside its own try (a failure is logged at
      DEBUG and loses only the reading), and returns the SAME decision it did before. For a PARK record, from
      PARK_LATE_FROM_ET (14:30, close-anchored on a half day) on this module's now_et(): p = mark - entry, peak_p from
      _decay_read's peak source (this mark, mfe_premium, the persisted max_premium_seen - it survives a restart); armed
      once peak_p >= PARK_LATE_ARM (0.50) x entry; it WOULD exit when p <= peak_p x (1 - PARK_LATE_X (0.20)). The first
      tick that trips stores tripped_at (HH:MM:SS) and the mark, logs "[park-late shadow] ... WOULD EXIT" once, and
      would_exit is True on that tick only. park_late_reading / park_late_take serve management v5.4's park_late_* rows.
      _evaluate_park, _decay_read, _evaluate_route and DECAY_STOP_EXEMPT are byte-for-byte unchanged; OT_PARK_LATE_SHADOW=0
      turns it off. The study: scratchpad parkgb ("late X20 arm+50% from 14:30"). Gate tests/check_park_late_shadow.py.
v5.11 2026-10-31  OTV5 r62 (BRK.18) — THE EXHAUSTION EXIT'S MOMENTUM IS READ FROM TODAY'S BARS ONLY. A TRADING FIX (BROKEN, NOT
      TO SPEC), the operator on hearing of it: "this is a fucking problem". _momentum_divergence's ROC5 is the 5m close
      minus the close 5 rows back, and until the session's sixth 5m bar (09:55 ET) the row 5 back is YESTERDAY's: the
      2026-10-30 review's exhaust_* rows read "ROC5 = 5m close 2026-10-30T09:35 minus 5m close 2026-10-29T15:40" on
      every open Breakout (AMZN 067dbb54, gapped down after earnings and rallying, read ROC5 -9.95 / -8.00 on each new
      high; AVGO -14 to -17; SPX -85.82), and NFLX 3d320e88 was CLOSED 09:44:48 ET on "exhaustion: ... (ROC5 +0.23, 5m
      09:40 forming) vs prior 62.16 (ROC5 +0.21)" - both measured from 10-29 15:45. The overnight gap was the
      "momentum". The rule now counts the frame's trailing rows on the LAST row's ET date (_bars_in_session) and takes a
      reading only when at least 6 of them are today's - the SAME "no reading" path a frame shorter than 6 rows has
      always taken (False, no state update, no exhaust_reading), so the ROC5 never spans the session boundary and no
      exhaustion exit is possible before the 09:55 bar. A frame without a DatetimeIndex counts every row (the
      rule exactly as before). The verdict, the comparison, the extreme state and the reading are otherwise unchanged;
      the reading gains bars_in_session. Gate tests/check_exhaust_session.py.
v5.10 2026-10-30  OTV5 r58 (DECAY.1) — THE PEAK-DECAY PROFIT STOP. A TRADING CHANGE, ORDERED LIVE FOR MONDAY 2026-11-02 UNDER
      THE OPERATOR'S EXPLICIT OVERRIDE OF THE BENCHMARK FREEZE: "I'm thinking like some kind of stop that says we've decayed
      20% from the peak so cut it" ... "I want the decay stop running by Monday". evaluate() is now the front door: it
      runs _evaluate_route (the r57 evaluate(), renamed, byte-for-byte the same routing and exits) and, ONLY when that
      does not exit, _decay_read: p = open profit per unit premium, favourable-positive (debit incl. butterfly net:
      mark - entry; credit vertical / condor leg / tent: entry - cost to close), peak_p = the best p since entry from
      the best mark seen (this mark, mfe_premium / mae_premium, the persisted max_premium_seen / min_premium_seen - so
      the peak survives a restart). Armed once peak_p >= DECAY_STOP_ARM (0.05) x entry; armed, it closes when
      p <= peak_p x (1 - DECAY_STOP_X (0.30)), reason "decay: open profit +$X (p 0.120) fell 31% from peak +$Y
      (p 0.180), armed at 09:41:15 pnl=6.0%", through the normal close path (paper fills at the mark; live, no
      _FLOOR_REASONS substring, so _exit_policy walks the ladder as for a target). RunawayContinuation and PARK
      are exempt by default (DECAY_STOP_EXEMPT, OT_DECAY_STOP_EXEMPT); OT_DECAY_STOP=0 turns it off. Every tick's
      reading is kept (decay_reading / decay_take) for management v5.3's decay_* plan check rows. The study it
      mirrors: ~/reviews/decay coupled.py / hist.py "V0 B X30 arm+5", Runaway + PARK exempt. Gate tests/check_decay_stop.py.
v5.9  2026-10-30  OTV5 r55 (BRK.17) — THE EXHAUSTION EXIT'S EVIDENCE IS KEPT, NOT ONLY ITS VERDICT. RECORD ONLY. UNH 2026-10-29
      took three exhaustion exits (10534a1a, 4f01b80a, 449040f2 - the last 60 s after entry) and no review could judge
      them: _momentum_divergence returned a bool and its readings lived only in self._exhaust_state. The operator,
      2026-10-29: "The momentum values behind that exit aren't logged. -damn it, why?" ... "Yes, build it." On every
      NEW favourable extreme the call now also stores self._exhaust_last[trade_id] = {direction, new_ext, new_roc,
      prior_ext, prior_roc, diverged, bar_ts, bar_state, base_ts} (prior_* None on the first extreme; bar_ts the 5m row
      the ROC's close was read from, bar_state "forming" / "closed" by this module's now_et(), None when untimed; base_ts
      the row 5 back); a call that sees no new extreme leaves None. exhaust_reading(trade_id) returns it. The bool, the
      ROC, the extreme state and every input are exactly as before - a failure to build the reading is swallowed and
      only loses the reading. management v5.2 writes it. Gate tests/check_exhaust_evidence.py.
v5.8  2026-10-29  OTV5 r54 (BRK.16) — BREAKOUT'S TRAIL ARMS AT 0.5W, NOT AT ENTRY. The operator, 2026-10-29: "I want the
      trailing stop activation to occur at 1/2 W." W = orb_range_high - orb_range_low on the record. Until the UNDERLYING
      (record current_price, else the forming 1m bar's last price - management.decide's own price) reaches orb_high +
      BRK_TRAIL_ARM_W x W (long) / orb_low - BRK_TRAIL_ARM_W x W (short), _evaluate_sweep leaves the trail, its FVG lock
      and the post-target runner trail INERT for a Breakout (the hard stop, the 5m structure stop and every other exit
      still protect it). The tick it is reached the trail ARMS, seeded at max(stop_premium, peak mark since entry x 0.75)
      (peak = the best of entry, mfe_premium, max_premium_seen and this mark), and from then on today's mechanics run
      unchanged (peak x 0.75 ratchet, FVG lock, structure floor). The arm is latched per trade; after a restart a
      persisted trail_stop > 0 on a Breakout (only an armed trail writes one) re-arms it. A record WITHOUT a readable
      range or direction arms from entry exactly as before r54, warned once per trade (the trail can only close a trade
      sooner than the structure stop, never later, so an unreadable arm level must not remove it). trail_armed(record)
      answers management.decide's r98 nearer-stop deferral. ORB (_evaluate_orb) and every other strategy unchanged.
      GATE tests/check_brk_spec_1029.py.
v5.7  2026-10-28  OTV5 r52 (HUNT.15) — THE HUNT'S TARGET-WICK TAKE-OFF JUDGES ONLY A BAR THE TRADE LIVED THROUGH.
      TSLA 2026-10-28 (c0e55b76): a LiquidityHunt short entered 09:38:00 ET and was closed at 09:38:15 on
      "hunt_target_wicked: target 405.84 reached on a wick, close 406.44" - the 09:37 bar, which had closed BEFORE the
      entry (the level book had logged that wick at 09:38:00). The 09:38 bar then closed beyond the target (405.50),
      the case this rule calls accepted (hold), and TSLA ran to 397.18. _hunt_at_target now skips a bar whose end
      (start + 60 s) is at or before the entry time, the "since entry" its sibling _rejected_handoff already keeps; a
      bar that holds the entry (it ends after it) is judged as before. An unreadable entry time keeps today's reading.
      Gate tests/check_hunt_wick_since_entry.py.
v5.6  2026-10-28  OTV5 r48 (LIVE.7, PARC.1 nickel) — THREE LIVE EXIT-PATH EDGES FROM THE 2026-10-27 ORDER-PATH AUDIT.
      (c) _exit_quote reads the position manager's stash only when it is FRESH: stamped by this pricing pass
      (_exit_q_seq == the record's _px_seq) and under EXIT_QUOTE_MAX_AGE_S (10 s, under one 15 s poll) old; a stale
      stash reads as no quote, so _exit_limit posts at the fresh mark (the pre-r105 rule) instead of walking or
      clamping on an old quote. An unstamped stash (a hand-built record) reads as before. (Fly) _close_butterfly
      honours the declared pricing like a single leg: a close whose _exit_policy is `walk` (the fly's stop is
      declared `walk` in strategy/management.EXIT_PRICING) walks the exit ladder on the fly's own fresh composite
      quote (position_manager._stash_fly_quote: wings at the bid, body at the ask) through _exit_limit(quote=...);
      a floor reason, or no fresh quote, posts at the mark exactly as before. The 15:45 resting best case and the
      15:55 one-tick cross are untouched (LIVE.7(a), the resting model price, is NOT changed here). (b) with no mark
      before the cross, a resting vertical / fly whose best case cannot be estimated posts NOTHING (F3's hold:
      _exit_nomark_hold, one "nomark" page) instead of a limit at a zero mark (a fly sale at one tick), and a tent's
      end-of-day close with no mark rests at its best case (no best case: it declines, as before). Paper books
      the mark it is handed and never reaches these branches: no booking change. PARC's live nickel resting from
      entry (PARC.1) is NOT built: there is no standing exit-order machinery to reuse (see BACKLOG LIVE.7 / PARC.1).
      Gate tests/check_live_exit_paths.py L1-L3, L5.
v5.5  2026-10-27  OTV5 r46 (PARC.1) — PARC GETS ITS OWN EVALUATOR. The operator, 2026-10-27: "Get rid of the delta stop.
      This will be a hold to 1550 or stop on structure ... also add a nickel close — if price makes an aggressive move
      away from our spread"; "I also want to make sure it uses the ladder entry & exit"; and on the close: PARC is a
      short-leg structure, so it takes EOD.1's 15:45 resting best-case buy-back like every other one. evaluate() routes
      strategy "PARC" to _evaluate_parc BEFORE the credit arm (structure.of reads PARC as a lone credit vertical), FIRST
      MATCH WINS: (1) the STRUCTURE STOP - a touch through underlying_stop (the 5m swing), Breakout's rule from
      strategy/management.py (the forming 1m bar's last price: a long below, a short above), reason "structure_stop:
      touch X through Y"; (2) the NICKEL CLOSE - the spread can be bought for <= CONDOR_NICKEL_CLOSE (its stashed ask,
      or its mark), reason "nickel_close": live posts a resting buy-to-close AT 0.05 (_exit_limit), paper books 0.05;
      (3) EOD.1 (_eod_due / _eod_label): 15:45 resting best case, 15:55 cross. No delta exit, no PARK lock, no premium
      stop, no trail, no fizzle / theta / no-progress. Every exit is priced by the same exit path as every other
      strategy (_exit_policy / _exit_limit: the structure stop is a floor at the mark, EOD.1 rests then crosses).
      Gate tests/check_parc.py P5-P8, P11.
v5.4  2026-10-27  OTV5 r44 (BAR.1) — EVERY CLOSED-CANDLE READ FINDS THE LAST BAR CLOSED BY TIME. BOSTracker.update, the
      ORB/Breakout structure stop, the hunt's target wick, the runaway/hunt thesis line and its fizzle bars, and VOLT's
      5m structure stop (bar_s 300) read iloc[-2] / iloc[:-1], one bar stale on a tick before the new bar's first row
      exists (META 2026-10-27 3f2b1372: a Breakout short fired 10:10:00 ET on the 10:08 bar while 10:09 had already closed back inside the 623.20 edge). They read utils.time_utils.closed_pos / closed_part on this module's now_et(); unchanged when the
      forming row is present. The fizzle's pull (lows/highs.iloc[:-1] inside the closed bars) is not a forming-bar read
      and is untouched. GATE tests/check_last_closed_bar.py C4.
v5.3  2026-10-27  OTV5 r42 (EOD.3) — THE 15:55 ESTIMATE PRICES EACH LEG TO ITS OWN EXPIRY. _eod_best_case gave every leg
      the 5 minutes left to TODAY's 16:00, so a leg expiring on a later day was priced at its intrinsic value. CVX
      2026-10-27 (006f6eca, Breakout long 8 x 10-30 230P): valued 1.26 at spot 228.74, _eod_determined called that
      "settled", and paper booked 1.25 against a 3.70 / 4.85 quote: -$1,448 instead of about +$976 at the mark. Each
      leg now gets the days to its own expiry plus those 5 minutes, so a multi-day long keeps its time value, is not
      "settled", and books at the mark (EOD.1's rule). 0DTE pricing is unchanged. The bug was born at OTV4TEST r149
      (2509cc7, 2026-09-26). Gate tests/check_eod_expiry_value.py E1-E5.
v5.2  2026-10-26  OTV5 r36 (EOD.2) — FillResult.held: the paper EOD close HELD to the 15:55 cross says so (held=True), so
      the position manager can tell an intended hold from a failed exit. The hold itself is unchanged.
v5.1  2026-10-25  (DOC.31) — VOLT'S EXIT TEXT NAMES THE FRAME IT READ, AND _evaluate_volt'S DOCSTRING DESCRIBES THE STOP
      AND R IT USES. Both VOLT reasons said "1m close" while the close is frame.iloc[-2] of df_5m (the operator's
      2026-09-21 frame ruling): volt_structure_stop and volt_trail_stop now say "5m close". The docstring still described
      `underlying_stop` as "the 3x5m structural extreme" and R as |entry-stop|; since OTV4TEST r72 the stop IS the entry
      (a 5m close back through it) and R is the signal bar's range, read from underlying_target. Strings only; no logic
      changes. Gate tests/check_volt_exit_text.py T1-T4.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v4.45 2026-10-24  OTV4TEST r317 (STALE.1, D1) — NO HANDOFF EXIT WHEN THE ENTRY TIME IS UNKNOWN. _entry_epoch() returns 0.0
      for a record whose entry_time is missing or unreadable, and _rejected_handoff() then asked latest_rejection(sym,
      0.0): ANY REJECTED ever written (any day, or a seeded row) could close a live ORB/Runaway/Hunt. Found by
      1-REPORTER's staleness inventory (MSG-1REP-1024-35), verified here; the operator, 2026-10-24 16:04 ET: "Yes to
      all, on the latent question". Now an unknown entry time hands off nothing and says so once per trade.
      tests/check_handoff_entry_time.py.
v4.44 2026-10-18  OTV4TEST r295 (LIVE.2) — the live close's broker poll touches the heartbeat on every iteration
      (utils.heartbeat.touch); with LIVE_FILL_DEADLINE_SECONDS at 8 (config v4.69) a five-position ladder is ~70 s
      and never silent, where 5 x 36 s was >180 s = the watchdog's SIGKILL at ~15:53. Audit 2026-10-18 C2.
v4.43 2026-10-18  OTV4TEST r294 (EXIT.6; MIRROR OF otv4 r493 1c60b69, hunks VERBATIM) — A RESTART KEEPS THE LOCKED TRAIL.
      _seed_trail_from_record re-armed _trail_active only for ADOPTED, so for every other strategy the first tick at or
      above the activation level took _update_trail's first-activation branch and wrote the activation seed (here: the
      structure floor for Breakout, entry x 1.25 otherwise) over the recovered level, which position_manager then
      persisted. Reproduced 10-18: Breakout 1.00, peak 2.00, trail 1.50 persisted; a fresh engine at 1.45 HELD at
      1.0875. The seed now arms the flag wherever the uninterrupted engine would be armed (_trail_was_armed); the
      uninterrupted path is unchanged. Audit 10-18 A2; the operator, 2026-10-18 16:25 ET: "Yes to both".
v4.42 2026-10-18  OTV4TEST r291 (PARK.2) — THE PARK LOCK ARMS ON THE BID, AND A RESTART RE-ARMS FROM A COLUMN THAT EXISTS.
      r288's _evaluate_park read `mfe_premium` for the restart re-arm; trade_logger writes it only in log_exit, so a
      rehydrated open PARK had NULL and the +60%/+20% lock was forgotten (audit 10-18 A3). And `or mfe >= arm` ran every
      tick on the in-memory mark MFE, arming half a spread early vs the study's bid rule. Now: one seed per process from
      max_premium_seen (per-tick, SELECT * rehydrates it), then bid-only. check_park K10a2/K10b drive both through
      get_open_trades() on a scratch trades.db.
v4.41 2026-10-18  OTV4TEST r290 (HUNT.10) — THE HUNT'S STRUCTURE BACKSTOP JUDGES r285's LINE. _evaluate_orb step 2 read
      `underlying_stop` (the Hunt's ENTRY BOUNDARY) with no band, after _runaway_thesis_exits had already held the trade
      on the farther 5m line: QQQ 2026-10-15 ddeb0fab, line 721.15, exited "orb_structure_stop 717.03 > 717.01", -148.
      Found by the 2026-10-18 audit (A1). Step 2 now asks _hunt_line() for a LiquidityHunt record (log/off keep the
      boundary, as before). tests/check_hunt_stop5m H9a-c drive evaluate() - the front door - incl. the 10-15 replay.
v4.40 2026-10-18  OTV4TEST r288 (PARK.1) — PARK GETS ITS OWN EVALUATOR. The operator, 2026-10-17 18:21 ET: "Trade it ...
      Call it PARK"; "Are you sure we want to hold decaying zero DTE so long ...? Consider or study a delta based exit."
      _evaluate_park(), FIRST MATCH WINS: (1) the +60% / +20% LOCK on the BID (armed once bid >= entry x 1.60 - or, after a
      restart, the persisted mfe_premium mark - then out when bid <= entry x 1.20); (2) the DELTA FLOOR |delta| <= 0.30
      from 11:30 ET (PARK.X, picks sha 85dca420: QQQ +10,550 -> +11,786, SPX +13,320 -> +16,370, every winner kept); an
      unreadable delta (None or 0.0) HOLDS; (3) the 15:45 close; (4) the EOD schedule as a backstop. NO premium stop and
      NO trail - none applies to PARK. Every PARK exit writes data/counterfactual/park_exit.jsonl (bid, mark, delta, the
      contract) so Saturday can price what holding to 15:45 would have done.
v4.39 2026-10-14  OTV4TEST r285 (HUNT.8) — THE HUNT'S THESIS LINE IS THE 5m SWING, NOT ONLY ITS BOUNDARY. A 1m close back
      through the entry boundary killed right-way hunts inside one minute of noise (10-14 09:58 short: dead 10:03 on 737.28
      vs 736.90; QQQ fell to 732.4). _hunt_line() makes the line the FARTHER of underlying_stop (the boundary, unchanged for
      ENT.1) and strategy.breakout_plan.swing_5m_stop as of the ENTRY time (last 3 closed RTH 5m bars), read from the feed
      store each time (a restart decides the same); unreadable -> the boundary. OT_HUNT_STOP5M=trade|log|off (unset = trade).
      COUNTERFACTUAL data/counterfactual/hunt_stop.jsonl: the line chosen per trade, and the tick the OLD boundary would have
      ended it (mark, underlying). MEASURED /var/tmp/structure_hold_1014/v2_hunt.txt (n21, 1m close): -16.3 R -> -5.5 R, the
      1m-losing days -36.0 R -> -15.1 R. The operator, 2026-10-14 11:47 ET: "Yes, we have to". tests/check_hunt_stop5m.py.
v4.38 2026-10-06  OTV4TEST r256 (F3, MIRROR OF otv4 r475 5270801, WA 38.9) — NO MARKET CLOSE FOR WANT OF A MARK BEFORE THE CROSS. A single-leg close with no mark (None or <= 0) sent a MARKET order at any hour - on a thin 0DTE contract that fills at whatever the bid is. Now, before the cross (hard_close_order_mode != "market"), it posts NOTHING, pages once per trade ("nomark"), and the caller retries next tick; at/after the cross it still crosses. force_market is unchanged. Live-only (reached only through _submit_live_close). The logic and decision points are otv4's verbatim; THE ONE DIFFERENCE IS THE CLOCK, read from this tree's limit_ladder: the cross is 15:55 here (EOD.1, r149), 15:45 on mainline - so the messages say "before the cross". _confirm_and_book_live_exit_pass returns unconfirmed "no mark before the cross; nothing posted" so the generic SUBMIT FAILED page does not also fire. Pinned by tests/check_no_mark_close.py (N1 N2 N3b N5 born red on cd613cb).
v4.37 2026-10-04  OTV4TEST r248 (LIVE.1 BBK.1, MIRROR OF otv4 r470 b457102, WA 38.2) — a single-leg BUY_TO_CLOSE is priced as a BUY: _close_single_leg passed the literal "sell" to _exit_limit, so an adopted short's buy-back walked down from the ask and snapped up - paying above its mark (measured: 1.15 then 1.14 against a 1.10 mark; floor 1.15 vs 1.10). The side now follows the action. Diff verbatim; reviewed here BEFORE mainline landed it (the operator: "Have reporter do the buy-back & run the fix by you for a sanity check").
v4.36 2026-10-04  OTV4TEST r245 (LIVE.1 B3, MIRROR OF otv4 r467 b32c73b, WA 38.2) — A PARTIAL LIVE EXIT SURVIVES A RESTART: the close's state (filled portions, the working order id) is saved to the row's new live_exit_state column after the submit and after every pass, and loaded first; a restart resumes the working order or submits only the REMAINDER, and the booked price is the weighted average of every fill. Code hunks applied verbatim; getsource sha256[:16] of _exit_state_load / _exit_state_save / _confirm_and_book_live_exit identical to b32c73b (a71ca216 / b44de96e / 1819bebc).
v4.35 2026-10-04  OTV4TEST r242 (LIVE.1 B0, MIRROR OF otv4 r463 c912ce7, WA 38.2) — every Account call goes through tasty_client.sdk_result: on tastytrade 13.x the Account methods are coroutines and a bare call placed and closed NOTHING live (paper never calls them). Hunks applied verbatim from c912ce7.
v4.34 2026-10-03  OTV4TEST r230 (PREM.5) — ORCS LEGS TAKE THE CONDOR'S EXITS, VERBATIM. The operator, 2026-10-03 21:21 ET: "On rolling/defending the ORCS, adopt the condor logic verbatim." _evaluate_condor_leg no longer returns early for an ORCS leg: the stop is suppressed while its other side is open, a LONE leg stops at credit + 15% of risk, the nickel closes it, the final-form floor applies after a roll. r204's 'held to the close and nothing else' is superseded.
v4.33 2026-10-03  OTV4TEST r221 (UTIL.1) — _find_1m_fvgs calls utils.math_utils.find_fvgs (its own copy of the loop is gone; same
      gaps, same order). The runaway's vwap_recross event names its number honestly in the code (entry_vwap: a
      since-entry mean, NOT the session VWAP); the event label and the arithmetic are unchanged.
v4.32 2026-10-03  OTV4TEST r219 (TICK.2, SHARED - MIRROR OF otv4 r461 a407323) — A SINGLE-LEG CLOSE POSTED AT THE MARK LANDS ON THE
      VENUE GRID. _exit_limit priced a floor-policy close and the walk's fallback with limit_at_mark(mark,
      floor=tick) and NO symbol, so the limit was only rounded to cents: an invalid increment LIVE on a
      nickel or dime grid. For structure "single" it now passes the symbol, side and quote, so limit_at_mark
      snaps through execution/tick_size exactly as the walk path and the entry ladder already do. Spreads,
      flies and the end-of-day resting close are unchanged. Found here (MSG-1003-23), narrowed and authored
      on mainline by 1-REPORTER; the operator's yes 2026-10-03. Gate tests/check_exit_single_grid.py G1-G4.
v4.31 2026-10-03  OTV4TEST r209 (EXIT.4) — (1) _exit_policy READS THE DECLARED PRICING a management intent stamped on the
      record (floor / walk) when it belongs to THIS reason; the substring table remains only for exits this
      engine decides itself. No price changes: management.EXIT_PRICING is the old outcome written down.
      (2) RUN.10: the "would-have-floored (HELD)" branch is the HUNT's alone. For the Runaway it was dead code -
      its management plan closes at the same 20% floor first - and the operator, 2026-10-03, on the replay
      (holding cost 499 more on the 9 stopped trades, none recovered): "runaway, concur". The Hunt still holds.
v4.30 2026-10-03  OTV4TEST r204 (PREM.2) — ORCS IS HELD TO THE END-OF-DAY CLOSE AND NOTHING ELSE. _evaluate_condor_leg returns
      HOLD for strategy OpeningRangeCreditSpread right after the scheduled-close check: no lone stop, no breach,
      no nickel. The operator, 2026-10-03: "I want to paper trade it Monday"; the spec (PLAN_SPEC §41.1) is
      hold to the close - a stop at the short strike was measured and was worse in every cell.
v4.29 2026-10-03  OTV4TEST r190 (AUD.1, SHARED WITH otv4 CND.11 + TICK.1) — TWO FIXES FROM THE 10-03 AUDIT.
      (1) _condor_sibling_open's except returns `default`, not True. Both stop paths (TCS and the credit
      vertical) ask default=False so a probe error keeps the stop ARMED on a lone vertical; they got True,
      read "hedged", and the stop was SUPPRESSED. Function text verbatim with otv4 (getsource 2df83d77...).
      (2) An SPX/SPXW SINGLE-LEG close limit at or above $3.00 rounds to $0.10 (_round_to_tick(...,
      single_leg=True), only at _close_single_leg). Spreads, flies, XSP and every other symbol unchanged;
      nothing changes on a QQQ box. Pinned by tests/check_condor_sibling_default.py and tests/check_spx_tick.py.
v4.28 2026-09-30  OTV4TEST r182 (EXIT.3) — MESSAGE ONLY: A BREAKOUT NO LONGER LOGS "has no exit route
      ... Add a branch." That line is false for Breakout and has been since 2026-09-21: the operator
      ruled its exit stays as it is ("That exit is fucking solid. I actually don't want to change
      whatever it was using") and its management plan acts on it before this dispatch (EXIT.3). It
      logged 118 times and, since r171, woke the agent as UNUSUAL every day a Breakout traded. For
      Breakout the fall-through now logs, once per trade at INFO, that there is no branch here BY
      RULING. The routing is unchanged: a Breakout still falls through to the same evaluator. Any
      OTHER unrouted strategy still WARNS "has no exit route", so a real one still wakes the agent.
      The operator: "Agree on all", 2026-09-30.
v4.27 2026-09-26  OTV4TEST r149 (EOD.1) — THE OPERATOR'S END OF DAY. Every hard-close decision now reads ONE clock per position: ASSIGNMENT RISK (a short leg: verticals, condor/trend legs, the tent, butterflies, an adopted short) closes from 15:45 on a RESTING BEST-CASE limit — the structure's ESTIMATED VALUE AT 15:55 if spot holds (each leg priced with the 5 minutes then left to expiry at its own chain IV; no IV -> expiry value), a nickel floor on a buy-back, one tick under on a sale (operator: "Best case on the trajectory (nickel close, 1 delta, etc)", then "Can we instead estimate their assumed BY 1555 & rest that?"), re-priced each tick; everything else LADDERS from 15:50 (a long single never below parity - tick); at 15:55 EVERY structure crosses, credits included. 🔴 r105's "credit hard close takes the nickel or takes assignment and never crosses" is SUPERSEDED by the operator's 2026-09-26 ruling. Labels derive from the schedule: hard_close_resting_15:45_ET / hard_close_ladder_15:50_ET (the "hard_close" substring every reader keys on is kept). PAPER (operator: "use latest possible close allowed by code ... or best-case available when deep ITM (par, nickel)"; "I want to be accustomed to seeing late closing orders"): EVERY end-of-day close books at the 15:55 cross — at the mark (the ladder's last rung), or at its best case (nickel / parity less a tick) when the outcome is already SETTLED (_eod_determined: with IV, the 15:55 estimate prices to the same tick as the expiry value). Other paper exits are unchanged.
v4.26 2026-09-23  OTV4TEST r120 — THE SWEEP'S BREACH EXIT RUNS ON THE OPERATOR'S
      BREACHED (LVL.15 step 4). *"Price was accepted beyond the level ... as
      evidenced by the closure of a 1-min candle beyond the level [and the]
      start of a one minute candle formation on the pierced side."* The exit
      counted TWO CLOSED BARS beyond the pool (`ACCEPT_CLOSES`) — the third
      breach definition in the tree, beside the book's and `is_spent`'s. It now
      judges the bars since entry with `derived/level_rules.judge`, the same
      function the level book uses: a 1m close beyond the pool, then the next
      1m OPEN beyond. Live, that next bar is the forming one, whose open is
      known the moment it starts. REPLAYED on all 11 sweep trades on this box:
      on the 8 that exited on the 2-close rule the replay reproduces every exit
      minute, and BREACHED fires 1 minute earlier on 7 and the same minute on
      1; on two that bled to the premium stop it fires EARLIER (09-14 PDL
      10:20 vs the 11:06 -$306 stop, 09-22 asia 09:49 vs the 09:51 -$160
      stop). Two closes whose next bars OPEN BACK INSIDE are no longer a breach
      (the book agrees they are not). The exit label `sweep_breach_accepted`
      is kept: `is_spent` and the reports read it.
v4.25 2026-09-22  OTV4TEST r91 — THE STRUCTURE-ANCHORED TRAIL, for ORB and
      Breakout only. Operator: *"I don't want the 25% premium stop anymore.
      Put a 25% trailing stop on it that follows the move... I want it from
      the start."* Armed at entry, seeded on the STRUCTURE stop rather than
      `entry x 1.25`, ratcheting `current x 0.75` which with an upward-only
      ratchet IS `peak x 0.75`. 🔴 THE STRUCTURE FLOOR IS LOAD-BEARING: r44
      removed exactly this formula because a fraction of PREMIUM can sit BELOW
      ENTRY — 10 of 210 trail-exited fleet trades finished NEGATIVE with the
      trail armed. Seeding on the structure stop makes that impossible here.
      ⚠️ EVERY OTHER STRATEGY KEEPS `_gain_floor` and the +50% arm.
v4.24  2026-09-21  OTV4TEST r82 — DELTA ONLY. The extrinsic limb is REMOVED:
      measured over the whole trade, extrinsic-from-mid reaches zero at DELTA
      0.82, so it is not a proxy for par and r80's peer-promotion would have
      cost $2,500 on 81b1afae. r79 never needed widening either — delta
      crossed 0.98 at 13:44 and I sampled it in a trough at 14:08.
v4.23  2026-09-21  OTV4TEST r80 — r79's PAR RUNG DID NOT FIRE AND THE DEFECT
      WAS MINE. Extrinsic was gated behind "only if delta is absent", so
      81b1afae sailed past it live: feed delta 0.9675 under the 0.98 bar while
      the same contract priced at 99.3% intrinsic. A 0DTE deep-ITM delta print
      LAGS WHAT THE PRICE ALREADY SAYS. The two are complementary — EITHER
      reaching par is par.
v4.22  2026-09-21  OTV4TEST r79 (EXT.1) — PAR DELTA IS AN EXIT. Operator,
      live on a VOLT call at +468% with FOUR CENTS of extrinsic left: *"We
      need an extrinsic/intrinsic metered exit"*, then *"When Delta reaches
      PAR, we need to get the fuck out."* At par delta the position is stock
      carrying an expiry — no convexity left to absorb a pullback — so a
      run-fraction trail costs full dollars exactly when the trade has already
      won: 81b1afae held $4,630 with a leash worth $2,880 and $45 of theta
      risk. `_evaluate_volt` gains rung 2b, above the structure stop and the
      trail. Reads `current_delta`; falls back to extrinsic/mark off the same
      frames when the feed hands us none, because delta->1 and extrinsic->0
      are ONE condition in two instruments and a missing field must not
      silently disable a ruling.
v4.21  2026-09-21  OTV4TEST r75 — THE STRUCTURE STOP MUST READ A BAR THAT
      POSTDATES THE ENTRY. Found live: VOLT took 7 trades in 90 seconds, each
      stopped in ~14s against the 09:45 close while entering at 09:52. The
      replay had this guard; the shipped code did not, so every measurement
      that authorised the design was blind to it.
v4.20  2026-09-21  OTV4TEST r72 (CTRL.1) — `_evaluate_volt`, the control arm's
      OWN exit path: hard close, the universal catastrophic floor, a STRUCTURE
      stop and an R-trail. Four rules, deliberately not `_evaluate_orb` — that
      path carries theta bleed, the FVG trail and the 100%-TP ladder, and
      routing VOLT through it would make the yardstick a variant of the thing
      it measures.
      🔑 TWO OPERATOR RULINGS LIVE HERE. The stop is read on the **5-MINUTE**
      frame (15s/1m/5m give win 3.7/6.8/18.8% — at 1m, 93% of trades die on the
      stop and the trail never arms), and R comes from `underlying_target`, NOT
      from |entry-stop|, because the stop EQUALS the entry and a trail scaled on
      zero would never arm. The hard-close label is DERIVED from HARD_CLOSE_ET
      so it does not become a sixth stale literal (r71's W7 caught exactly that).
v4.19  2026-09-20  OTV4TEST r71 (LATE.1) — THE VERTICAL'S CLOSE LABEL IS
      DERIVED FROM `VERTICAL_HOLD_TO_ET` INSTEAD OF SPELLED. The operator moved
      the credit hold to 15:50; the branch still wrote `hard_close_15:45_ET`,
      which would have put a FALSE TIME on every late credit exit in the book.
      The superseded "held to 15:45 and not past it" doctrine is STRUCK, not
      deleted (r240). ⚠️ THE FIVE GENUINE `hard_close_15:45_ET` SITES ARE
      UNTOUCHED — they are the real hard close and W7 pins the count at 5.
v4.18  2026-09-18  OTV4TEST r44 — TWO EXIT CONSTANTS RE-ANCHORED.
      (1) THE THESIS LINE HAS A WIDTH. It was asserted to the cent: the hunt's
      line was 718.50, a bar closed 718.57 — SEVEN CENTS — and price then fell
      2.68 points. The band is the median 1m wick from the live tape (the
      level's own precision), measured per instrument as r39 ruled for the zone
      width. And a LiquidityHunt exit now says `hunt_thesis_dead`, not
      `runaway_thesis_dead` — that label cost a wrong diagnosis.
      (2) THE TRAIL FLOOR IS A FRACTION OF THE GAIN. Both paths used a fraction
      of PREMIUM (0.75 / 0.80), which can sit BELOW ENTRY — at the +20% arm
      threshold an 80% lock floors at 0.96 of entry, so ARMING THE TRAIL COULD
      GUARANTEE A LOSS. Measured on S3, 210 trail-exited fleet trades: median
      capture 42.9%, and 10 of 210 (5%) finished NEGATIVE with the trail armed.
      `entry + L x (peak - entry)` is >= entry by construction.
v4.17 2026-09-10  OTV4TEST r12 — THE LIQUIDITY HUNT'S EXITS (PLAN_SPEC §37): routed to
      the runaway's family (thesis-dead on a close back through the entry
      boundary, fizzle, backstop, no premium stop) with one exit of its own
      in front: the target level WICKED with the close short of it takes the
      hunt off and writes a HANDOFF GRANT to the sweep (execution/handoff.py).
      A close beyond the target is acceptance — over-delivered — and the
      runaway's hold logic keeps it.
v4.16 2026-09-09  OTV4TEST r11 — THE FINAL-FORM FLOOR ON A ROLLED STRUCTURE. After
      a risk-free roll both legs carry `final_form_group` and `final_form_basis`
      (condor_roll v4.8: the cost to close the structure as formed). A hedged
      leg with a group now exits when the GROUP's cost to close — the sum of
      both legs' current premiums — has grown 15% (TENT_FLOOR_PCT) from the
      basis: "final_form_floor". Both legs read the same numbers on the same
      tick, so both leave together. Operator: "we're out at 15% … unless no
      available strikes will make us whole again." The nickel and 15:45 stand.
      The tent evaluator is no longer reached (its rung is retired).
v4.15 2026-09-09  OTV4TEST r10 — the tent floor's reason names its basis: 15% from
      the structure AS FORMED (condor_roll v4.7 sets `entry_premium` to the
      as-formed cost and keeps `cumulative_credit` alongside). Operator: "15%
      of wherever our credit is from that point, not including the previous
      rolls and other transactions."
v4.14 2026-09-09  OTV4TEST r9 — THE TCS 15%-OF-CREDIT STOP IS LONE-ONLY: a hedged
      leg's sibling suppresses it (operator 2026-09-09), the same mechanism the
      sweep leg uses. Order for the TCS: hard close → 15% (lone) → the level
      lost (`tcs_breach`, a close back through the accepted extreme the spread
      was sold against — `underlying_stop` carries it). ⚠️ NO NICKEL CLOSE
      STANDS: the 2026-08-14 ruling ("no closing it short of a breach or the
      hard close") was MEASURED — EV held to expiry — and today's untangle
      listed a nickel in passing without revisiting that measurement. Left as
      ruled; flagged in the r9 report for an explicit decision.
v4.13 2026-09-09  OTV4TEST r5 — THE SWEEP VERTICAL'S STRUCTURAL EXIT. Operator:
      *"we exit quickly if the breach is accepted, otherwise hold to flatten
      or if it runs hard, we take the nickel close."* In `_evaluate_condor_leg`
      a SWEEP vertical (setup_type sweep_credit_spread) now exits on BREACH
      ACCEPTED — ACCEPT_CLOSES (2) consecutive closed 1m bars beyond the pool
      it sold against (`pool_price` on the record) — placed AFTER the
      15%-of-risk lone stop (operator: two minutes into a dead thesis can
      rack up serious losses; the floor answers first, the breach names the
      reason) and before the nickel close (0.05, CONDOR_NICKEL_CLOSE), which
      was already there. The level is marked SPENT on THIS exit only
      (trade_logger v4.13), not on a stop-out: a 15% wobble leaves a held
      level live. Hedged (condor) legs keep their stop suppression unchanged.
v4.12 2026-09-08  OTV4TEST r3 — THE HANDOFF, THE THESIS, THE FIZZLE, THE BACKSTOP.
      Operator 2026-09-08. In `_evaluate_orb`, for BOTH families:
      · REJECTED HANDOFF (position 2, after the hard close, before any floor):
        `DerivedStore.latest_rejection()` reports a pool on the trade's side,
        beyond the entry, REJECTED on a close since entry → exit "handoff:
        pool X rejected on close — sweep owns it". The reversal is where the
        ORB historically gave its gains back; the fact is emitted once, in
        derived/levels v4.1, and read here rather than re-detected.
      For RUNAWAY records only:
      · NO PREMIUM STOP. *"If we're going to immediately open another momentum
        trade the second the preceding one stops out, then why not just
        HOLD?"* The exit is the negation of the entry: THESIS DEAD = a 1m
        CLOSE back through the 50% level (boundary ± width/2 from the record's
        own range). While price holds beyond it, premium wobbles do not exit.
        What a 20% floor WOULD have done is recorded on the decision
        (`would_have_floored`) so the first sessions show whether a percent
        under the structure is needed — a question, not a bar.
      · FIZZLE — the entry's evidence decaying, measured on the bars since
        entry: EVENTS (no threshold) higher-low broken, VWAP recrossed (when
        the frame carries volume); DIALS (self-referenced) acceptance decaying
        (trend_strength acc_delta < 0 with acc_recent < 0.5), range
        contracting (< 0.5x the first bars), premium diverging (a new
        underlying high in the last 3 bars without a new premium high). Exit
        on two events, or one event plus one dial. Priors, recorded per tick.
      · STRUCTURE BACKSTOP — a 1m close back through the ORB boundary itself
        (beneath the 50; the air-pocket case). Replaces the 20% floor.
      Order for the runaway: hard close → handoff → thesis dead → fizzle →
      trail (unchanged) → theta bleed (kept) → backstop.
      ORB records keep their own list (§29) plus the handoff.
v4.11 2026-09-08  OTV4TEST r2 — VELOCITY STALL IS OUT OF THE ORB PATH. Operator,
      2026-09-08, on the seven ORB exits read back to him: *"Keep all but 5.
      Theta bleed should catch whatever a stall would have stood in for."*
      `_evaluate_orb` skips `_velocity_stall` for `ORBStrategy` records. The
      RunawayContinuation shares this evaluator and is NOT changed here — the
      runaway's exits are its own conversation, and this fork takes one trade
      at a time. Pinned by check_orb_plan P13 with the stall forced to fire.
v4.10 2026-09-05  r269 — 🔴 THE FORMED CONDOR'S LOSS BOUNDARY IS SETTLED: there
      is NONE, deliberately. Operator: *"The current architecture covers all
      condor management. It's a settled issue."* The 15:45 close, the nickel
      close and the roll ARE the management. This replaces a citation to
      `docs/HANDOFF_CONDOR_STOP_20260824.md`, deleted this revision — that
      document held the only statement of the open question, so the answer is
      recorded AT THE SITE that would otherwise invent a boundary. No code
      change.
v4.9  2026-09-04  r238 — 🔴 THE TREND-CREDIT BRANCH GAINS A
      15%-OF-CREDIT STOP, and it runs FIRST. Before this the branch checked the
      boundary breach and returned, so a trend credit had no premium stop at
      all. Operator, 2026-09-04: the 15% *"is doing the heavy lifting, flatten
      is last resort, nickel closes on a nice move."* NOT the lone stop's 15%
      OF RISK — 4x different, and chosen. On a $2.50 credit it is $0.375
      against a $2.45 win to the nickel: a realized 6.5:1, breakeven near 13%.
      `stop_survivable` at ENTRY is what stops it being the r155-inverted stop
      that fires on noise, so the entry gate is load-bearing for this exit.
v4.8  2026-08-27  r169: the butterfly's TARGET (20% of max profit) and MAX
      HOLD (150 min) are retired — operator: "1545 flatten or 25% loss,
      whichever comes first." Its exits are exactly two now, like the
      credits: the 25% floor and the 15:45 hard close.
v4.7  2026-08-27  r167: BOS EXIT RETIRED from the decision path (operator:
      "overall a loser"; measured 34% / 217 / -$7,085). The only live site was
      step 4 of _evaluate_sweep, the default route for every non-ORB debit.
      Everything else — the 50% trail, the post-target tightening off the
      peak, theta bleed, velocity stall — STAYS, and for the non-ORB
      strategies is now reached through strategy/management.py's decide(),
      which owns the decision and writes the row; this engine remains the
      calculator and the executor. ORB is untouched end to end.
v4.6  2026-08-24  r105 THE EXIT LADDER, per TRADES.md §6. Structural and
      profit-side closes WALK (25% in from best, one increment toward mark,
      ratcheted, never worse than mark); the 15% FLOOR goes straight to MARK and
      re-prices there (a thesis-invalidated stop is not a negotiation); the
      CREDIT hard close takes the nickel or takes ASSIGNMENT and never crosses,
      reversing hard_close_order_mode for credits only; DEBITS keep the cross
      because a long that does not close expires worthless rather than assigning.
      A refused rung advances; a booked fill clears the walk. Quote comes from
      position_manager's per-tick structure stash — the exit path had only ever
      been handed a mark.
v4.5  2026-08-24  (title corrected — the body carried r90's v4.5 content while
      the header still read v4.4)
v4.4  2026-08-24  CONDOR STOP SUPPRESSION (operator ruling: "The 25% stop
      should only apply to a lone vertical spread — never the condor").
      _evaluate_condor_leg: the per-leg premium stop and ratchet now run ONLY
      when no complement is open; while the condor is formed they are
      SUPPRESSED and RE-ARM the moment the leg is alone again (one-way
      suppression = naked full-sized position). Suppress/re-arm persist as
      NEW row fields stop_suppressed_ts / stop_suppressed_by (trade_logger
      v4.3) — stop_premium stays the immutable entry-time floor per the v3.1
      trail lesson — and are announced edge-triggered at INFO. Lone
      calibration unchanged at 15% (TRADES.md §5 / F6). The formed structure
      keeps 15:45 close, nickel close, and the roll. 🔴 SETTLED 2026-09-05
      (r269): THE FORMED CONDOR HAS NO FURTHER LOSS BOUNDARY, DELIBERATELY -
      operator, "the current architecture covers all condor management."
      Those three ARE the management. Stale CONDOR_STOP_LOSS_PCT import removed (unused here
      now; main.py still stamps the row floor with it). exit_reason gains
      "(lone 15%)".

v4.3  2026-08-25  r65 EXORCISM: every mention of the retired classification
      system removed - identifiers, comments, docstrings, schema. The word
      does not appear in this tree. Full accounting: REMOVAL_LOG (delivery).


v4.2  2026-08-21  PHASE B (r58): still_trending label arms deleted — dead by
      construction since the split; the trend vote alone decides, per the
      block's own doctrine.
      the condor-leg adverse exit DELETED - both tested trending LABELS v4
      never assigns, so neither had run once since the port. Two more exits
      that were dead for a quieter reason than F0.
Exit decisions: trails, structure stops, theta bleed, time.

v4.1  2026-08-20  AUDIT F0/F6/F7/F10. F0: the class was BISECTED - r38 landed
      _track_excursion at column 0 inside the class region, so evaluate and
      all 33 evaluators were nested locals of a telemetry function and EVERY
      intraday exit was dead code (AttributeError into the loop catch-all,
      every tick, every open position). Relocated below the class; the
      doctrine block above it carries the full mechanism. F6: the condor leg
      stop derives from hedge state - 15% unhedged / 25% hedged (TRADES.md 5,
      condor_stop 16 trades 19% win -$1,156 calibrated for a complete
      structure). F7: *_bars columns received 15s TICK counts; now poll-
      derived minutes - still COUNTED not timed, only the unit is honest.
      F10: RunawayContinuation routed to the ORB exit family its spec cites;
      the else-branch names its default out loud instead of absorbing
      strategies silently.
v4.0  2026-08-19  Ported from options_trader_v3 at the OTV4 split.

INHERITED DOCTRINE
MEASUREMENTS AND CONSTRAINTS CARRIED FROM v3 - NOT A CHANGELOG.
Dated release framing and trivia are stripped; what remains is the
reasoning behind the thresholds, the design guarantees, and the
defects that recur when forgotten. WORKING_AGREEMENT 32 requires
this block be read before the file is edited.

execution/exit_engine.py — AUDIT F7: the BREAKOUT_VOLATILE exemption was scoped to
        `_breakout` records only, so a standalone/handoff continuation that
        ACCELERATED into a breakout IN ITS OWN DIRECTION was closed as a
        Now ANY continuation survives, gated on the TREND VOTE agreeing -
        which is what v4.19's own comment already said should decide, and
        which the label cannot supply because BREAKOUT_VOLATILE has no
        direction. A long no longer survives a violent move DOWN.
v4.21 — Strategy-aware exit logic for all options positions.
🔴 AUDIT F1+F2+F4: THE v4.20 FIX NEVER BOUND, AND THE
        DISPATCH NEVER ROUTED. Two defects of the exact species v4.20 fixed,
        one hop away each, found by the adversarial audit and REPRODUCED AT
        RUNTIME (every failure below executed against 3d9e82e, not inferred):
        (F1) `is_trend_participation` was called at the top of
        `_evaluate_condor_leg` and NEVER IMPORTED into this module — NameError
        on every condor-leg tick and every legacy TC.6 row. The exception
        escapes _manage_one into the tick loop's error counter: 30 errors at
        15s ticks = sys.exit(1) about 7.5 min after any condor leg opens, then
        a systemd crash-loop until the 15:45 branch (which sits ABOVE the
        call) flattens it. The chain test asserted the STRING existed in this
        file — a mention, not a binding (WORKING_AGREEMENT section 20, at the
        import level). Import added, module level.
        (F2) `_execute_condor_leg` now writes strategy="TrendCreditSpread"
        (main v6.8) but evaluate() only routed "IronCondorStrategy" to the
        condor evaluator — every NEW TC.6 record fell to `_evaluate_sweep`,
        the DEBIT evaluator: KeyError 'trail_activation' on the first tick of
        a fresh record; after the crash-restart, target_premium=$0.05 (the
        nickel) read as a debit TP satisfied from tick one, so the position
        lived in the ORB post-target trail with SIGN-INVERTED P&L labels and
        lost the VERTICAL_HOLD_TO_ET exemption; TypeError once value decayed
        below the nickel. The dispatch now routes any record structure.py
        recognises as a credit vertical — both strategy names, legacy rows,
        and the rolled broken wing — to `_evaluate_condor_leg`.
        (F4, HISTORICAL — the condor ratchet was deleted in v4.5) the
        every bake reset an earned breakeven/+20% lock to the base -25% and
        re-opened the round-trip v4.1 exists to close. The earned level now
        rides the SAME persistence the directional trails use: emitted via
        decision.new_trail_stop (position_manager writes the trail_stop
        column) on the STANDALONE branch only — v4.17's formed branch
        deliberately neither applies nor updates it — and re-seeded from the
        column on restart. Only a value below base_stop can be a real condor
        ratchet; anything else is stale/foreign and ignored.
        Ships with tests/test_exit_dispatch_runtime.py — the first suite on
        this path that EXECUTES evaluate() with real record shapes (fresh AND
        rehydrated) instead of grepping source. Verified to fail against
        3d9e82e before this fix.
🔴 THE TC.6 BRANCH DIED ON RESTART. `is_trend_credit` IS
        NOT A COLUMN in the trades table — it lives only in the in-memory
        record. `get_open_trades_live()` does SELECT *, so **any restart
        rehydrated an open trend-participation position WITHOUT the flag**, this
        branch stopped firing, and the leg dropped into the condor ladder with
        the ratchet and the 25% premium stop. Same bug as the 08-14 identity fix,
        one level down: fixed for the process that OPENED the trade, still broken
        for any process that INHERITS it — and the hop that dropped it is a
        systemctl restart, which happens on every bake.
        Now DERIVED from `strategy` / `setup_type`, which are REAL COLUMNS and
        already round-trip. No new column, no migration — a column would fix
        tomorrow and not today, because rows opened before it would still
        rehydrate as None and read as False. The old flag is still honoured when
        present; only its ABSENCE stopped meaning "not a trend credit".
        See strategy/structure.py.
🔴 CNT.1 SHIPPED HALF A FEATURE AND THIS IS THE OTHER HALF.
        The entry branch (continuation_strategy, CNT.1, 2026-08-07) lets
        continuation OPEN on BREAKOUT_VOLATILE, taking direction from the trend
        vote and gating on ADX. `still_trending` here only ever accepted
        TRENDING_BULL / TRENDING_BEAR. So every `trend_continuation_breakout`
        trade was **BORN ALREADY FAILING ITS OWN EXIT TEST** — opened on tick N,
        closed on tick N+1 by reading the SAME UNCHANGED LABEL. THE LABEL NEVER
        Measured live 2026-08-14: 15-second holds, exactly one tick, repeating
        while the setup held. P&L symmetric noise — one tick of random walk minus
        the spread. **This has been true for every breakout continuation since
        2026-08-07.** Sits BEFORE bos_exit, so nothing else got a look.
🔴 LIVE FIX: THE TC.6 BRANCH HAD NO TERMINAL RETURN.
        When NEITHER breach NOR nickel fired it fell straight through to the
        ratchet and the 25% condor stop. `_execute_condor_leg` writes
        stop_premium = credit x 1.25 at entry, so a $0.06 credit put the stop at
        $0.07 — ONE CENT of widening closed the trade. Every TC.6 leg on the
        fleet stopped out within seconds of opening on 2026-08-14.
        THE MEASURED EV WAS HELD TO EXPIRY, UNMANAGED. A premium stop is a
        different trade, which is the entire reason the branch exists.
        ⚠️ THE TEST THAT MISSED IT asserted the branch CONTAINED two
        `return decision` statements. It did. Neither covered the path where
        neither condition fires — the path that was broken. **Counting returns
        proves nothing about the path that has none.** Now asserted on the
        branch's LAST STATEMENT via AST, and verified to FAIL against the
        shipped version.
THE RATCHET WAS CLOSING UNTESTED CONDOR LEGS. Operator:
        "the ratchet is inappropriate for this trade if the condor is fully
        formed. It should only be in effect if there's one side open" and
        "don't close a leg if it hasn't been tested - that's what the roll is
        for."
        MECHANISM: the base -25% stop only ever fires on the TESTED side,
        because a credit spread's value RISES as price approaches your short.
        The RATCHET does the opposite — it tightens the UNTESTED side's stop to
        breakeven at +20% and +20%-locked at +40% PRECISELY BECAUSE that side is
        winning. On the reversal the tested leg stops at -25% and the untested
        leg hits its ratcheted stop too. **A leg price never went near, closed
        by a stop that exists only because it was profitable.** That is the
        double-stop — 5 of 14 condor symbol-days had BOTH sides stopped — and it
        fires BEFORE the roll can be used, because the roll needs a tested side.
        FIX: while `_condor_sibling_open()` is true, the base floor is the ONLY
        stop; no tier, and the stored high-water is neither applied nor updated,
        so a leg returning to standalone resumes from a level it genuinely
        earned. Same interlock the take-profit already used, and it FAILS CLOSED
        (True on error) — treating a leg as part of a structure is the safe
        error.
        direction-aware — a call spread exits only on TRENDING_BULL, which IS
        price rising toward that short strike — so it already fires only on the
        threatened side and is a tested-side exit.
        PRESERVED: `condor_stop` went 0% -> 19% win after the ratchet shipped,
        but that evidence came mostly from STANDALONES (18 of 46 legs never got
        a second side). Scoping keeps the gain where it was measured.
        ⚠️ ACCEPTED COST: an untested leg that runs to +40% and reverses now
        gives it back rather than locking +20%.
VEL.1: THE VELOCITY STALL, ladder step 2c. THE THIRD
        QUESTION, and until now nobody asked it. `orb_structure_stop` asks "did
        the thesis break?"; `_theta_bleed` asks "is my GAIN about to evaporate?"
        — its gate 1 is a gain floor, so a LOSING position is invisible to it.
        **A losing position that has STOPPED MOVING answers no to both** and
        falls to the -40% percentage floor, which is the ABSENCE of a mechanism
        rather than one. 2026-08-12 QQQ: 50 minutes and -42.2% with the
        underlying sitting BELOW the short entry the entire hold — directionally
        right, bleeding anyway, and nothing watching.
        STATISTIC — and it needs NO TARGET, which is why it generalises to every
        long-premium strategy: bev = |theta| / (|delta| * 1440) is the pts/min
        at which delta gains exactly offset decay; ratio = delivered / bev, and
        1.0 IS THE FLAT LINE.
        MEASURED, 15 sessions / 145 ORB trades against the chain archive
        (tests/velocity_feasibility.py — the FIRST tool to ever read it), among
        trades STILL OPEN at each mark:
              mark   winners p10   losers p50   losers p90
               5m       -21.1        -37.3         91.3   <- NO SEPARATION
              10m         3.9         -6.7         20.5
              15m        18.0          0.3         26.7
              20m        29.8          0.9         18.5   <- barely overlap
        The median surviving LOSER treads water at ~1.0 — exactly breakeven —
        while the bottom decile of WINNERS runs at 30x it.
        ⚠️ ORDER IS DELIBERATE: theta_bleed evaluates FIRST so a trade up 10-20%
        and stalled exits GREEN via that path. INDEPENDENT gates, never a
        combined score — the QQQ failure was two mechanisms each correctly
        saying "not my problem" with nothing aggregating that into "then NOBODY
        is watching."
        ⚠️ GRACE IS FORCED BY DATA: winners p10 at 5 min is -21.1, so the bottom
        decile of eventual WINNERS was moving AWAY. No check before 10 minutes.
        ⚠️ SHIPS OBSERVE-ONLY (OT_VELOCITY_ENFORCE=0). Floors rest on n=22 at the
        20-minute mark and are ORB-derived; other strategies are logged, never
        cut, whatever ENFORCE says.
        ⚠️⚠️ EVALUATION DATE: **FRI 2026-08-14**, and it carries a DELETE
        CRITERION — **zero firings across 08-13 and 08-14 means REMOVE THIS
        CODE.** A mechanism that never triggers is not cautious; it is dead code
        that still has to be read, tested and maintained. Standing rule agreed
        with the operator 2026-08-12 after three observers shipped in two days
        with no dates: an observer ships with an evaluation date and a delete
        criterion, or it does not ship. The cautionary case is the chain archive
        — written 07-23, first read 08-12, twenty days later.
        ⚠️ THE ENTRY-FILTER FORM OF THIS IDEA WAS MEASURED AND REJECTED:
        feasibility ratio at entry ran HIGHER for losers than winners at every
        percentile (losers p50 5.05 vs winners 3.87, n=145) — a wide range gives
        a distant target AND a big required move, so feasibility and difficulty
        are the same axis pointing opposite ways. Recorded so it is not rebuilt.
BOS PROTECTED LEVEL GETS A MINIMUM DISTANCE. The level is
        seeded from the LOW of the first bar closing above entry. On a pullback
        entry that bar is the smallest, earliest part of the resumption, so its
        low sits a hair under entry — the level lands INSIDE the symbol's own
        noise band and the next ordinary wiggle fires it.
        OBSERVED LIVE, not inferred: JPM in $1.26 12:49 -> out **$0.00** 12:50
        -> back in $1.26 the same minute. A null round trip — the exit condition
        was already true at entry. QQQ the same session fragmented ONE move into
        four scratches (+$30/+$45.50/+$35/+$7), same strike, three minutes, each
        exit immediately followed by re-entry because the setup was still valid.
        The re-entry loop is a SYMPTOM: it cannot happen unless the position
        closes, so a cooldown would suppress the symptom and leave the premature
        exit intact.
        Fix: floor the level at BOS_MIN_DIST_ATR * ATR from entry, ATR-scaled so
        it widens on NVDA and tightens on GLD automatically. Applied ONLY on the
        continuation path, which seeds with `underlying_entry`.
        ⚠️ min_dist=0 IS BYTE-IDENTICAL to pre-v4.15, ratchet included — a test
        pins that, because otherwise the kill switch is not a kill switch and
        there is no A/B control.
        ⚠️ `low - min_dist` IS NOT MONOTONE: a widening ATR can produce a new
        candidate BELOW the old level, silently slackening the stop exactly when
        volatility rises. Longs max(), shorts min().
        ⚠️ PRE-EXISTING DEFECT FOUND AND DELIBERATELY NOT PATCHED HERE: the
        generic/ORB caller (~966) seeds the tracker with `entry_prem` — the
        OPTION premium — while BOSTracker compares against df_1m UNDERLYING
        closes. A ~$1.26 premium against ~$352 closes means the first bar always
        beats peak_close, so that path seeds a level on bar one regardless of
        structure. Recorded rather than silently fixed; an ATR distance in
        premium units would be meaningless anyway.
CNT.2 INSURANCE GATE (2c), continuation only. BOS (2b) is
        the thesis invalidator and is deliberately ungated on P&L, but
        `BOSTracker.protected_level` is None until the trade makes a new closing
        high past entry — so BOS is structurally BLIND on a trade that goes
        wrong from the first tick, and that is exactly the population running to
        the floor at −29% with MFE +1% (45 trades, 11 sessions). 2c arms the
        already-stamped `underlying_stop` ONLY while `protected_level is None`
        and disarms the instant BOS has a level, so the handoff is exact and
        needs no time window. Structural, not premium-percent: a tighter premium
        floor was measured to net ~zero because it cuts winners that merely dip.
        Exits tag `insurance_stop` so the rollup scores it apart from
        max_loss_floor and bos_exit. `_bos` construction moved OUT of the df_1m
        guard so 2c cannot reference an unbound name. OT_CONT_INSURANCE=0 to
        disable. The level has never been read by anything that trades — treat
        it as an untested prior.
W.2 follow-on: the v4.12 throttle reused the ALERT set,
        so the census classified a debug-only handler as "pages". Own set now.
W.2: the v4.11 escalation guard was a bare `except: pass`
        inside place_exit_order — a SILENT swallow in the census's tier 1. Now
        DEBUG, once per process. No behaviour change.
EXIT LADDER LATENCY (N.5, log-only). place_exit_order() —
        the ONE seam every close routes through, paper and live — now stamps
        submit and fill instants, counts the passes the close took, flags
        escalation, and records the MARK AT TRIGGER. Written to the trade row
        via trade_logger v3.11 set_exit_latency() on a CONFIRMED close only.
        WHY THE MARK MATTERS MORE THAN THE MILLISECONDS: TC.2 has to choose a
        stop trigger (-40% vs 35% vs 25%) "calibrated against measured ladder
        fill-latency", and latency is not a cost until it is priced. The cost
        is (mark when the exit fired) - (price it actually filled at). Paper
        books the mark, so the two are equal by construction there — that
        equality is the PLUMBING PROOF that the capture is wired, not a result.
        The real distribution only exists in the live week.
        STATE LIVES ON THE RECORD, NOT ON THE ENGINE, because a live close is
        MULTI-TICK: the deadline can expire and the next tick RESUMES the same
        broker order. Keying off the record means submit_ts is the FIRST submit
        of that close attempt and the pass count spans the whole sequence; an
        engine-level counter would reset on restart and undercount exactly the
        slow closes the study is about.
        NOTHING IN THE TRADING PATH READS ANY OF IT. No exit decision, no
        price, no size changes — the capture runs after the FillResult exists.
CREDIT VERTICAL MANAGEMENT — the measurements, kept; the encodings, retired.
        The RATCHET (r90) and the TIME-GATED TP (r106) are both GONE. What the
        study actually established survives and is the reason they went:
        on 18 lone verticals a TP@25% turned -$242.77 into -$8.43, and on 28
        paired legs a TP was WORSE AT EVERY LEVEL — a credit vertical must never
        be closed on profit. The v2 text drew the opposite conclusion from its
        own numbers and shipped a TP anyway.
        WHAT MANAGES A CREDIT VERTICAL NOW: a 15% floor while it is alone,
        suppressed while a complement is open (closing one end of an offset pair
        leaves a full-sized naked position), the nickel as a DISPOSAL preference,
        the 15:45 close, and the roll. Nothing else.
CONTINUATION EXIT REWORK (user directive). Three changes,
        all scoped to _evaluate_continuation — no other strategy touched:
        (a) TRAIL ANCHORS TO 5m FVGs. It was passing df_1m straight into
            _update_fvg_trail, bypassing the _fvg_frame() helper that ORB and
            sweep have used since v3.8. 1m gaps on a trend-continuation runner
            are noise-tight tripwires; 5m gaps are structurally meaningful and
            naturally wider. Now routed through _fvg_frame(df_1m, df_5m), so
            it also inherits the graceful 1m fallback when 5m is thin.
        (b) THETA-BLEED ENABLED. _theta_bleed had exactly ONE call site
            (_evaluate_orb) — continuation had NO theta protection at all, so
            a stalled winner decayed untouched toward the floor. Now called,
            with its existing four gates unchanged: >=THETA_MIN_GAIN_PCT gain,
            below the FVG_TRAIL_ARM_PCT trail ceiling, past the
            THETA_MIN_HOLD_MIN 20-minute blackout, and projected calendar-day
            decay >= the gain. Placed AFTER exhaustion so the smarter signal
            (momentum divergence) gets first refusal in the narrow overlap;
            theta only catches the genuinely STALLED case.
        (c) BACKSTOP 40%% -> 25%% via CONTINUATION_STOP_LOSS_PCT. The floor
            fallback no longer borrows the blanket MAX_LOSS_PCT.
RUNNER REFINEMENTS (all config/env-tunable; see config
        v2.0). Goals: let winners run harder, keep the loss unit deliberate,
        give 0DTE gamma room to breathe.
        (a) FLOOR 25%→40% for directionals: the -25% premium floor front-ran
            the impulsive-origin structure stop on normal gamma retests,
            stopping intact theses on noise. Floor fallbacks now read
            MAX_LOSS_PCT; the hard-stop label carries the record's ACTUAL
            floor pct (old records keep 25%, truthfully). Sizing is
            full-premium based, so at $1000 positions a floored trade now
            costs ~$400 — the daily cap should be set accordingly.
            Butterflies stay at 25% (BUTTERFLY_STOP_LOSS_PCT); condors
            unchanged.
        (b) 5-MINUTE FVG TRAILS (USE_5M_FVG_TRAIL): trails anchor to 5m gaps
            — structurally meaningful, naturally wider. 1m remains
            authoritative for the structure stop and BOS (speed-critical).
            evaluate()/_evaluate_orb/_evaluate_sweep accept df_5m; graceful
            1m fallback when 5m is absent.
        (c) FVG FLOOR CLAMP (FVG_FLOOR_MAX_LOCK_PCT=0.90): an FVG hugging
            price can no longer set a floor tighter than 90% of current —
            both the armed FVG trail and the post-target trail are clamped.
        (d) LEASH UN-INVERTED: post-target no-FVG fallback 0.85→0.75
            (POST_TARGET_TRAIL_LOCK_PCT, now in config) — proven runners no
            longer get a shorter leash than unproven ones.
        (e) SWEEP RUNNER MODE (SWEEP_POST_TARGET_TRAIL, default on): the +100%
            target_hit — the one hard TP among directionals — is replaced by
            the ORB post-target trail; env False restores it for A/B.
        Telemetry companion: trade_logger v3.8 records per-trade MFE/MAE
        (max/min premium seen) so every threshold above is tunable from
        evidence.
LIVE FILL-CONFIRMATION IMPLEMENTED (closes the Fable spec).
        _confirm_and_book_live_exit() is no longer a stub: it submits the close,
        captures the broker order id, polls to a bounded deadline
        (LIVE_FILL_POLL_SECONDS / LIVE_FILL_DEADLINE_SECONDS in config), and
        returns confirmed=True ONLY on a broker-confirmed fill at the broker's
        actual net fill price read back from per-leg fills — never the mark,
        never entry, never $0.00. Unfilled-at-deadline → cancel, resolve the
        cancel/fill race, return confirmed=False (position STAYS OPEN; the
        15:45→16:00 retry loop re-attempts and it pages once per trade/kind).
        PARTIALS: filled portion stashed on the record, remainder resubmitted
        next tick at a fresh mark; books once, at the quantity-weighted net
        price — never a partial as whole. IDEMPOTENT: a working order id is
        stashed on the record and RESUMED on re-entry, so retry ticks can never
        double-submit a close. Also fixed on the way (all live-only):
        (a) condor-leg verticals now close as ONE 2-leg spread order
            (BUY_TO_CLOSE short / SELL_TO_CLOSE long) — they previously routed
            to _close_single_leg, which sold the short symbol (wrong action)
            and orphaned the long leg at the broker;
        (b) spread closes are marketable LIMITs (tastytrade rejects MARKET on
            multi-leg): vertical debit capped at spread width, butterfly credit
            floored at one tick — the old MARKET butterfly close would have
            been rejected every tick;
        (c) SDK signed-price convention verified (v13.x): NewOrder.price is
            negative=debit / positive=credit and price_effect is IGNORED — a
            positive-priced buy-to-close would never fill;
        (d) adopted short single legs BUY_TO_CLOSE instead of selling more.
        PAPER PATH UNTOUCHED. Acceptance tests A–E:
        tests/test_live_fill_confirmation.py. Spec:
        FABLE_SPEC_live_exit_fill_confirmation.md.
FILL-CONFIRMED EXIT CONTRACT. place_exit_order() now returns
        a FillResult (confirmed / fill_price / order_id / partial), not a bare
        bool — the SHARED seam between paper and live so the two can't fight.
        PAPER: simulate the fill at the last-known mark (passed in) and confirm
        it in one pass; if no mark, decline (confirmed=False) rather than invent
        a price. LIVE: routes to _confirm_and_book_live_exit(), which MUST book
        only on a broker-confirmed fill at the ACTUAL fill price — currently a
        fail-loud stub (raises NotImplementedError) so flipping to cash before
        it exists can NEVER book an unconfirmed close at a fabricated $0.00.
        _submit_live_close() retained (submission != fill) for Fable to call.
        See FABLE_SPEC_live_exit_fill_confirmation.md. Fixes the 15:45 hard-close
        batch that logged every leg at +$0.00 (booked at entry premium).
F5 FIX (exit-reason integrity; behaviorally neutral).
        position_manager used to overwrite record['stop_premium'] (+DB) with
        every trail update, so the floor checks here (ORB #1b, sweep #2,
        adopted #2) fired AT THE TRAIL LEVEL and labeled every trail-armed
        exit 'hard_stop_25pct'/'stop_hit'/'adopted_stop_long' — including
        post-target exits at +100%+. Exit LEVEL was always correct (it was
        the trail); the LABEL lied, poisoning exit_reason distributions for
        Phase-3 calibration. Now: stop_premium is immutable (the true entry
        -25% floor), trails persist in the new trail_stop column, and
        _seed_trail_from_record() re-arms the in-memory trail on restart so
        recovery survivability is preserved. Same exit ticks, same exit
        prices — only the labels change to the truth.
DOC SYNC (no logic change). Three docstrings in this file
        contradicted the code beneath them and were actively dangerous: an agent
        or engineer reading them would "correct" working code back into a fixed
        bug.
        (a) `_evaluate_orb`'s docstring still described the PRE-v3.1 stop ("1-min
            candle closes back inside ORB range") — precisely the behaviour v3.1
            replaced. Rewritten to the actual, ordered trigger list, and it now
            states explicitly that the -25% floor and the structure stop are an
            AND, that there is NO BOS on ORB, NO max-hold, and that the 11:00 ET
            cutoff expires the ENGINE and not an open position.
        (b) The v1.1 changelog line describing that same old stop is now marked
            [HISTORICAL — do not restore].
        (c) `_evaluate_butterfly`'s docstring claimed a 25% profit target; the
            live value is BUTTERFLY_TP_PCT = 20%.
        Zero executable lines changed — verified by diff.
ORB STRUCTURE STOP now keys off the IMPULSIVE candle's
        origin, not the range boundary. The old rule (v1.1) exited on a 1-min
        close back inside the ORB range (close < orb_high for a long). That is
        "just entering the range," which by the strategy's definition is NOT an
        invalidation — the trade is allowed to breathe inside the range as long
        as it holds the impulsive (break) candle's origin. The stop now fires
        only on a 1-min CLOSE beyond that origin: below the impulsive candle's
        low for a long, above its high for a short, read from record
        `underlying_stop` (set correctly by orb_engine v3.1). Companion to the
        engine fix; the two ship together. The unconditional -25% premium floor
        (v1.6) is UNCHANGED and still evaluated first every tick — structure
        stop and dollar floor are an AND (either exits), catching thesis-death
        and total-premium-loss independently. Contained to _evaluate_orb.
v3.0 — original release
strategy-aware exit routing:
        ORB:     stop on 1-min close back inside range, trail at 50% TP, no BOS
                 [HISTORICAL — the range-boundary stop was REPLACED in v3.1 by
                  the impulsive-origin stop. Do not restore. See v3.1 above.]
        Sweep:   BOS on 1-min structure, hard stop 25%
        Butterfly: time/premium exits only, no BOS, no trail
ORB no longer hard-exits at 100% TP. Past 100%, the trail
        tightens to track the nearest unfilled 1-minute Fair Value Gap on the
        underlying (in the trade\'s favor), giving the position room to wick
        back and fill the gap without exiting on every dip, while still
        protecting the bulk of gains if the move actually reverses. FVG
        detection is scoped to 1m data only, matching ORB entry/exit logic
        which is always evaluated on the 1-minute timeframe.
long-option THETA PROTECTION + generalized FVG trail:
        (a) theta-bleed exit — a profitable long is closed when projected time
            decay over THETA_LOOKAHEAD_MIN would erase the current gain (the
            clock, not price, is the threat). Uses live per-contract theta.
        (b) FVG-anchored trailing stop for ALL longs (ORB + Sweep), armed at
            +FVG_TRAIL_ARM_PCT: parks at the far edge of the nearest unfilled
            in-favor 1m FVG (room to continue), runs with the % trail (max wins).
ADOPTED-position exit path: manages a position discovered
        open at the broker on a LIVE restart with no DB plan (see
        broker_reconcile) by the universal core of our rules — sign-correct
        max-loss stop (long/short), long-side profit trail, 15:45 hard close.
        No strategy-specific context required.
theta-bleed REWORK (merged onto the v1.4 adopted-position
        path; supersedes the v1.3 theta logic that shipped inside v1.4). The
        v1.3 check fired on the first green tick: on 07-07 and 07-08, ~50-58 of
        ~77-87 exits were theta_bleed at a median ~60s hold, capping trends
        while the day's P&L came from the trades that reached the trail.
        _theta_bleed is now bounded by four gates: (1) a minimum gain floor,
        (2) a trail ceiling (once armed, the trail owns the trade — theta goes
        silent so trends run), (3) a MIN-HOLD blackout after entry, and (4) a
        corrected per-CALENDAR-day decay projection (v1.3/v1.4 divided by
        RTH_MINUTES=390, overstating projected decay ~3.7x). No call sites
        change; the adopted-position exit path (_evaluate_adopted) is untouched.
ORB UNCONDITIONAL -25% HARD FLOOR (critical risk fix). The
        -25% dollar failsafe is universal by design and sweep/butterfly/adopted
        all enforce it directly (if current_premium <= stop_prem). ORB was the
        lone exception: it routed its floor through _update_trail, which returns
        None below the +50% trail activation — so any ORB trade that never armed
        the trail ran with NO dollar-loss stop and could bleed toward zero while
        the structure stop held (CRM 2026-07-09: -83%, underlying still above the
        range, trail never armed). _evaluate_orb now checks the floor DIRECTLY and
        UNCONDITIONALLY right after the hard-close check, mirroring the other
        three paths. _update_trail is unchanged (its de-arm is correct for the
        TRAIL; the floor no longer depends on it). Known failure mode — the
        adopted path's own comment already flagged _update_trail's de-arm.
repo-wide v3.0 bump: Yahoo-Finance purge & data stream
        mapping optimization (all market data now flows from the single
        shared TastyTrade candle feed — see data/candle_feed.py). No logic
        change in this file.
Exit triggers by strategy:
  ORB
    1. HARD CLOSE: EOD_SCHEDULE (r149) — assignment risk rests 15:45, others ladder 15:50, all cross 15:55
    2. STRUCTURE STOP: 1-min close beyond the impulsive candle's origin
       (close < impulsive low for longs, close > impulsive high for shorts).
       Closing back inside the range alone does NOT stop — only a close past
       the impulsive origin does. Runs beside the unconditional -25% floor.
    3. TRAIL (below 100% TP): activates at 50% TP, trails at 75% of current premium
    4. TRAIL (at/past 100% TP): tightens to track the nearest unfilled 1m FVG
       in the trade\'s favor — no hard exit at target, position can keep running
  SWEEP REVERSAL
    1. HARD CLOSE: EOD_SCHEDULE (r149) — assignment risk rests 15:45, others ladder 15:50, all cross 15:55
    2. HARD STOP: current premium <= 25% loss
    3. TARGET HIT: 100% TP
    4. BOS EXIT: 1-min break of structure against position
    5. TRAIL: activates at 50% TP
  BUTTERFLY
    1. HARD CLOSE: EOD_SCHEDULE (r149) — assignment risk rests 15:45, others ladder 15:50, all cross 15:55
    2. MAX HOLD: 2.5 hours
    3. HARD STOP: net value <= 25% loss
    4. TARGET HIT: 25% of max profit
  ADOPTED (broker-discovered, no DB plan)
    1. HARD CLOSE: EOD_SCHEDULE (r149) — assignment risk rests 15:45, others ladder 15:50, all cross 15:55
    2. MAX-LOSS STOP: sign-correct (long: premium <= stop; short: premium >= stop)
    3. LONG PROFIT TRAIL: standard trail to lock gains; short rides to hard close
"""

import json
import logging
import re
import time
import uuid                                                    # r181 (PAPER.1): paper order ids
from types import SimpleNamespace                              # r181 (PAPER.1)
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional, List, Tuple
from datetime import date, datetime

import pandas as pd

from tastytrade.order import (
    NewOrder, Leg, OrderAction, OrderType, OrderTimeInForce,
    PriceEffect, InstrumentType, OrderStatus
)

import config as _cfg   # live fill knobs read at CALL time (test/env tunable)
from utils.heartbeat import touch as _hb_touch   # r295 (LIVE.2): never raises

from database.trade_logger import TradeRecord, get_trade_logger
from data.tasty_client import get_session, get_account, TastyClientError, sdk_result
from config import (
    BOS_MIN_DIST_ATR,                          # v4.15
    PAPER_TRADING, CONTRACT_MULTIPLIER,
    TRAIL_LOCK_PCT, TRAIL_ACTIVATION_PCT, FVG_MIN_SIZE_PCT,
    THETA_LOOKAHEAD_MIN, RTH_MINUTES, FVG_TRAIL_ARM_PCT, FVG_TRAIL_LOCK_PCT,
    THESIS_BAND_WICKS, THESIS_BAND_LOOKBACK, TRAIL_GAIN_LOCK,
    HARD_CLOSE_ET,
    CONT_INSURANCE_STOP,
    MAX_LOSS_PCT, POST_TARGET_TRAIL_LOCK_PCT, FVG_FLOOR_MAX_LOCK_PCT,
    USE_5M_FVG_TRAIL, SWEEP_POST_TARGET_TRAIL,
    CONTINUATION_EXHAUST_EXT_ATR, CONTINUATION_EXHAUST_MIN_GAIN,
    CONTINUATION_EXHAUST_TRAIL_LOCK, CONTINUATION_STOP_LOSS_PCT
)
from utils.time_utils import (is_hard_close_time, minutes_since, now_utc,
                              fmt_et_short, now_et, ts_for_db)
from utils.time_utils import closed_pos as _closed_pos, closed_part as _closed_part   # r44 (BAR.1)
from utils.time_utils import _epoch_s as _bar_epoch                                 # r52 (HUNT.15)
from utils.time_utils import ET as _ET                                              # r62 (BRK.18)
from execution import runaway_structure as _RS                                      # r190 (STRUCTURE.1)
RW_FLOOR_LABEL = round(_RS.FLOOR_PCT * 100)        # r190: "runaway_floor_35" - the box's constant, not a per-trade value
from execution.limit_ladder import limit_at_mark, hard_close_order_mode
from execution import mark_order as _MO                        # r178 (MARK.2): rapid mark orders, plan-file choice
from execution import paper_fill as _PF                        # r181 (PAPER.1): paper fills only when reached
# v4.21 (AUDIT F1): the binding v4.20 forgot. `is_trend_participation` was
# called in _evaluate_condor_leg and never imported — NameError on every condor
# leg evaluation. `is_credit_vertical` routes the dispatch (F2).
# RETIRE.3 (r88): is_trend_participation went with the TCS (its one reader, the TC.6 branch, is deleted).
from strategy.structure import (is_credit_vertical,
                                is_tent, has_assignment_risk)
from utils.time_utils import eod_close_due                      # r149 (EOD.1)
from config import EOD_RESTING_AT_ET, EOD_LADDER_AT_ET          # r149 (EOD.1)


def _epoch_now() -> float:
    """r169 (CLOCK.1) — epoch seconds for the decisions that compare against a stored epoch (_post_mark's quote age,
    the lost-close grace): this module's now_utc(), the seam every checker pins (`XE.now_utc = ...`), never a direct
    time.time(). Live it is the same instant (datetime.now(utc) is time.time() to the microsecond)."""
    return now_utc().timestamp()


def _eod_due(record) -> bool:
    """r149 — has THIS position's end-of-day close begun (15:45 assignment risk, else 15:50)?

    ⚠️ GATED THROUGH is_hard_close_time() FIRST, deliberately. That function is
    the ONE seam every checker pins the clock through (`XE.is_hard_close_time =
    lambda: False`); an evaluator that asks the wall clock another way makes
    eleven checkers pass before 15:45 and fail after it — measured on the r149
    build at 15:55 ET. It opens at FLATTEN_WINDOW_OPEN_ET = EOD resting_at, the
    earliest end-of-day minute, so in production the conjunction is exactly
    eod_close_due(). ⚠️ AND THE MINUTE COMES FROM THIS MODULE'S `datetime`,
    the SECOND seam: the condor-leg branch read `datetime.now(ET)` here before
    r149, and three checkers freeze `XE.datetime` to pin it. r169 (CLOCK.1): the
    minute is now this module's now_et() - the seam every other exit reads and
    the one a checker pins (`XE.now_et = ...`); XE.datetime no longer reaches it."""
    return bool(is_hard_close_time()) and eod_close_due(has_assignment_risk(record),
                                                        now=now_et())


# r48 (LIVE.7 c) — a stashed exit quote older than this (or from an earlier pricing pass) is not used to price.
EXIT_QUOTE_MAX_AGE_S = 10.0


def _fresh_quote(record, bid_key: str, ask_key: str) -> Tuple[float, float]:
    """r48 (LIVE.7 c) — (bid, ask) from the record's stash, or (0, 0) when it is stale.

    Fresh = written by THIS pricing pass (position_manager stamps _exit_q_seq with the record's
    _px_seq) and under EXIT_QUOTE_MAX_AGE_S old. A stash with no stamp (a hand-built record; every
    stash position_manager writes is stamped) is read as before."""
    try:
        bid = float(record.get(bid_key) or 0.0)
        ask = float(record.get(ask_key) or 0.0)
    except (TypeError, ValueError):
        return (0.0, 0.0)
    if ask <= 0 or record.get("_exit_q_mono") is None:
        return (bid, ask)
    try:
        same_pass = int(record.get("_exit_q_seq") or 0) == int(record.get("_px_seq") or 0)
        age = time.monotonic() - float(record.get("_exit_q_mono"))
    except (TypeError, ValueError):
        same_pass, age = False, float("inf")
    if same_pass and 0 <= age <= EXIT_QUOTE_MAX_AGE_S:
        return (bid, ask)
    _tid = str(record.get("trade_id", ""))[:8]
    if ("stale-quote", _tid) not in _telemetry_logged:
        _telemetry_logged.add(("stale-quote", _tid))
        logging.getLogger(__name__).info(
            "[ladder] %s: stashed quote is stale (%s, %.1f s old) - pricing at the fresh mark",
            _tid, "same pass" if same_pass else "an earlier pricing pass", age)
    return (0.0, 0.0)


def _half_day_flatten_now() -> bool:
    """r227 (HALF.2) — True on a 13:00 half day from 12:00:00 ET, read on this module's clock seam. Never raises."""
    try:
        from utils.time_utils import half_day_flatten_due
        return bool(half_day_flatten_due(now_et()))
    except Exception:                                          # noqa: BLE001
        return False


def _half_day_label() -> str:
    from utils.time_utils import HALF_DAY_FLATTEN
    return "hard_close_half_day_%02d:%02d_ET" % (HALF_DAY_FLATTEN.hour, HALF_DAY_FLATTEN.minute)


def _is_half_day_flatten(reason) -> bool:
    return str(reason or "").lower().startswith("hard_close_half_day_")


def _eod_label(record) -> str:
    """r149 — the reason string, DERIVED from the schedule (r71: a label never names a time that did not fire).
    r227 (HALF.2): on a half day from 12:00 every close is the half-day flatten's."""
    if _half_day_flatten_now():
        return _half_day_label()
    if has_assignment_risk(record):
        return "hard_close_resting_%02d:%02d_ET" % tuple(EOD_RESTING_AT_ET)
    return "hard_close_ladder_%02d:%02d_ET" % tuple(EOD_LADDER_AT_ET)

logger = logging.getLogger(__name__)

# POST_TARGET_TRAIL_LOCK_PCT now lives in config (v3.8): 0.85→0.75 default —
# the old value made the leash TIGHTER past target than before it (inverted),
# harvesting proven runners on a single gamma wick. Env: OT_POST_TARGET_TRAIL_LOCK_PCT.

# ─── Theta-bleed gates (v1.5) ─────────────────────────────────────────────────
# Bound the theta-bleed exit to its legitimate job — a small, stalled winner
# that has had time to develop and still won't reach the trail. Without these
# the check fires on the first green tick (see v1.5 header note).
THETA_MIN_HOLD_MIN       = 20      # blackout: no theta exit in the first N min after entry
# r155 — the lone-vertical stop, anchored to RISK rather than credit.
from config import LONE_STOP_PCT_OF_RISK
THETA_MIN_GAIN_PCT       = 0.10    # gain floor: don't protect a gain smaller than this
MINUTES_PER_CALENDAR_DAY = 1440    # theta greek is $/share/CALENDAR day (not the 390 RTH min)


# W.2 — throttle keys for TELEMETRY-only debug lines. Deliberately NOT the
# alert set: swallow_audit classifies a handler by what its body names, and
# reusing `_live_exit_alerted` made a debug-only handler read as "pages". A
# census you can mislead by choosing a variable name is not a census.
_telemetry_logged: set = set()

# 🔴 r128 (ERC.1 / FA.2) — A CLOSE WHOSE place_order REPLY WAS LOST. The record's _live_exit_order_id holds
# LOST_CLOSE_TAG + the post's start (epoch seconds) instead of an order id, and is kept in the row's live_exit_state, so
# no pass and no restart posts a second close beside one that may be working. ExitEngine._resolve_lost_close reads the
# broker's book: a closing order on the record's legs received no earlier than LOST_CLOSE_SLACK_S before the post is
# ADOPTED (polled, cancelled at the deadline, harvested - the ordinary close machinery); with none, nothing posts for
# LOST_CLOSE_GRACE_S (an order still in flight), then a fresh close posts only while the broker still HOLDS the position.
LOST_CLOSE_TAG = "LOST:"
# r214 (EXIT.21): after a REPLACE the replaced order is read until terminal at most this many times this far apart
# (its fills decide what the replacement may work); still working -> the replacement is cancelled (never assumed).
REPLACE_SETTLE_READS = 3
REPLACE_SETTLE_STEP_S = 0.25
LOST_CLOSE_GRACE_S = 10.0
# r171 (ROUTE.3): the box's own page for a LIVE close still open 90 s after its first attempt (alert only)
STILL_UNFILLED_S = 90.0
CLOSE_WATCH_GAP_S = 60.0
LOST_CLOSE_SLACK_S = 60.0


def _is_lost_close_id(oid) -> bool:
    return isinstance(oid, str) and oid.startswith(LOST_CLOSE_TAG)


# 🔴 r139 (EXIT.16, audit S1) — A BROKER REFUSAL IS NOT A LOST REPLY. The SDK raises TastytradeError on every non-2xx
# (tastytrade/utils.py validate_response): a JSON error body becomes one "code: message" (or "domain: reason") line per
# error; a body it cannot parse becomes "Couldn't parse response: ..." (nginx's 429 page, a 502). Only a PARSED error on
# a 4xx is a refusal (the broker read the order and said no: nothing is working). A 5xx (even with a JSON body), a
# timeout, a connection error, any other exception, or an unparseable reply keeps the r128 lost-reply path.
_REFUSAL_LINE = re.compile(r"^[A-Za-z][\w.\-]*: \S.*$")


def _http_status_of(exc) -> Optional[int]:
    """The HTTP status the SDK saw, from the `response` local of the frame that raised (validate_response), or None."""
    tb = getattr(exc, "__traceback__", None)
    status = None
    while tb is not None:
        try:
            r = tb.tb_frame.f_locals.get("response")
            code = getattr(r, "status_code", None)
            if isinstance(code, int):
                status = code
        except Exception:                                      # noqa: BLE001
            pass
        tb = tb.tb_next
    return status


def _broker_refusal(exc) -> Optional[str]:
    """The broker's own reason when `exc` is a parsed broker refusal, else None (the outcome stays unknown)."""
    try:
        try:
            from tastytrade.utils import TastytradeError as _TE
            if not isinstance(exc, _TE):
                return None
        except ImportError:                                    # pragma: no cover - the venv always has it
            if type(exc).__name__ != "TastytradeError":
                return None
        text = str(exc or "")
        if not text.strip() or text.startswith("Couldn't parse response"):
            return None
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines or not all(_REFUSAL_LINE.match(ln) for ln in lines):
            return None
        status = _http_status_of(exc)
        if status is not None and status // 100 != 4:
            return None                                        # a 5xx: the broker may hold it - unknown
        return "; ".join(lines)[:240]
    except Exception:                                          # noqa: BLE001
        return None


def _stop_key(reason) -> str:
    """r139 (EXIT.15, audit S2) — the exit reason with its numbers taken out ("hard_stop_20% pnl=-21.4%" ->
    "hard_stop_#% pnl=#%"), so the live P&L a reason carries each tick is the SAME reason; a different rule is a
    different reason."""
    return re.sub(r"[-+]?\$?\d+(?:[.:]\d+)*", "#", str(reason or "")).strip()


def _stored_marks(streamer_symbols) -> dict:
    """r139 (EXIT.17, audit S3) — {streamer_symbol: (bid, ask, updated_epoch)} from the feed store's chain_marks, the
    existing LOCAL read-only read (execution.fill_observers._marks). No broker call. {} on any failure."""
    try:
        from execution.fill_observers import _marks
        from utils.paths import feed_db_path                   # stdlib only: no feed SDK in the bot process
        return _marks(list(streamer_symbols), feed_db_path()) or {}
    except Exception:                                          # noqa: BLE001
        return {}


@dataclass
class FillResult:
    """The outcome of a close order — the SHARED CONTRACT between paper and live.

    Both place_exit_order() modes return one of these; _execute_exit() books P&L
    from it and NEVER inspects paper_trading itself. This is the seam that lets
    the paper implementation (here, now) and the live broker-confirmation
    implementation (Fable — see FABLE_SPEC_live_exit_fill_confirmation.md)
    coexist without either re-tooling the other:

        - confirmed=True  → the close is REAL. Book P&L at fill_price. Only a
                            confirmed result may ever mark a DB row closed.
        - confirmed=False → NOT filled. Book NOTHING, mark NOTHING closed. The
                            position stays open and the caller retries/escalates.
                            This is the anti-orphan invariant: an unconfirmed
                            live close must never become a $0.00 (or any) row.

    fill_price is the price the position ACTUALLY closed at — a simulated mark in
    paper, the broker's real fill in live. It is never entry-as-a-fallback and
    never a fabricated 0.0; if there is no real price, confirmed must be False.
    """
    confirmed:   bool
    fill_price:  Optional[float] = None      # actual close price; None iff not confirmed
    order_id:    Optional[str]   = None       # broker order id (live); None in paper
    partial:     bool            = False      # live: partially filled, remainder working
    detail:      str             = ""         # human-readable status for logs/alerts
    held:        bool            = False      # r36: an INTENDED hold (paper EOD close held to the 15:55 cross)
    fill_ids:    Optional[list]  = None       # r192 (REC.3): the close's broker fill ids (live, record only); paper None


@dataclass
class ExitDecision:
    should_exit:        bool  = False
    exit_reason:        str   = ""
    new_trail_stop:     Optional[float] = None
    current_pnl_pct:    float = 0.0
    current_pnl_usd:    float = 0.0


@dataclass
class _SimpleFVG:
    """Minimal 1-minute FVG used only for the post-target ORB trail."""
    top:       float
    bottom:    float
    direction: str   # "bullish" or "bearish"
    index:     int


def _find_1m_fvgs(df_1m: pd.DataFrame) -> List["_SimpleFVG"]:
    """
    Detect Fair Value Gaps on the 1-minute timeframe only.
    Same 3-candle imbalance logic as structure_analyzer.py, scoped to 1m
    since ORB entry/exit conditions are always evaluated on 1m.
    Returns most-recent-first.
    """
    gaps: List[_SimpleFVG] = []
    if df_1m is None or len(df_1m) < 3:
        return gaps

    from utils.math_utils import find_fvgs                      # r221: the one finder
    for top, bottom, _size, direction, i in find_fvgs(df_1m, FVG_MIN_SIZE_PCT):
        gaps.append(_SimpleFVG(top=top, bottom=bottom, direction=direction, index=i))

    return sorted(gaps, key=lambda g: g.index, reverse=True)


def _nearest_unfilled_fvg_in_favor(df_1m: pd.DataFrame, current_price: float,
                                    direction: str) -> Optional["_SimpleFVG"]:
    """
    Find the nearest unfilled 1m FVG below current price for a long
    (bullish gap, price hasn\'t traded back down through it) or above
    current price for a short (bearish gap, price hasn\'t traded back
    up through it). This is the gap the trail should give the trade
    room to wick back into without exiting.
    """
    gaps = _find_1m_fvgs(df_1m)
    if not gaps:
        return None

    candidates = []
    for g in gaps:
        if direction == "long" and g.direction == "bullish" and g.top < current_price:
            candidates.append(g)
        elif direction == "short" and g.direction == "bearish" and g.bottom > current_price:
            candidates.append(g)

    if not candidates:
        return None

    if direction == "long":
        return max(candidates, key=lambda g: g.top)
    else:
        return min(candidates, key=lambda g: g.bottom)


class BOSTracker:
    """
    Tracks 1-minute Break of Structure for sweep reversal trades.
    Long:  tracks highest closing high \u2192 protected HL = low of that candle
           BOS = 1m close below protected HL
    Short: tracks lowest closing low \u2192 protected LH = high of that candle
           BOS = 1m close above protected LH
    """
    def __init__(self, direction: str, entry_price: float,
                 min_dist: float = 0.0):
        self.direction       = direction
        self.entry_price     = entry_price
        self.peak_close      = entry_price
        self.protected_level = None   # HL for longs, LH for shorts
        # v4.15 — MINIMUM DISTANCE. The protected level is seeded from the LOW
        # of the first bar that closes above entry, and on a pullback entry that
        # bar is the smallest, earliest part of the resumption — its low sits a
        # hair under entry. The level therefore lands INSIDE the symbol's own
        # noise band, and the next ordinary wiggle fires BOS.
        # Observed live 2026-08-10: JPM in at $1.26 12:49, out at EXACTLY $0.00
        # 12:50, back in at $1.26 the same minute. A null round trip — the exit
        # condition was already true at entry. QQQ the same session fragmented
        # ONE move into four scratches (+$30/+$45.50/+$35/+$7) by the same
        # mechanism: exit, setup still valid, re-enter, repeat.
        # `min_dist` is passed in ATR terms by the caller so it scales with the
        # symbol; a raw price gap never could.
        self.min_dist        = max(0.0, float(min_dist or 0.0))

    def update(self, df_1m: pd.DataFrame) -> bool:
        """
        Update structure tracking. Returns True if BOS triggered.
        Uses the last fully closed candle - by time since r44 (BAR.1), was iloc[-2].
        """
        if df_1m is None or len(df_1m) < 3:
            return False

        candle = df_1m.iloc[_closed_pos(df_1m, now_et())]   # last closed candle (r44 BAR.1: by time)
        close  = float(candle["close"])
        high   = float(candle["high"])
        low    = float(candle["low"])

        if self.direction == "long":
            if close > self.peak_close:
                self.peak_close      = close
                # v4.15 — never seed INSIDE the noise band, and never LOOSEN.
                # `low - min_dist` is not monotone: if the caller's ATR widens,
                # a new candidate can come out BELOW the old level, which would
                # silently slacken the stop exactly when volatility is rising.
                # max() makes the level ratchet in one direction only.
                if self.min_dist > 0:
                    _cand = min(low, self.entry_price - self.min_dist)
                    self.protected_level = (
                        _cand if self.protected_level is None
                        else max(self.protected_level, _cand))
                else:
                    # min_dist == 0 must be BYTE-IDENTICAL to pre-v4.15,
                    # ratchet included — otherwise the kill switch is not a
                    # kill switch and there is no A/B control. Caught by
                    # test_min_dist_zero_is_byte_identical_to_the_old_behaviour.
                    self.protected_level = low
                logger.debug(
                    f"BOS long: new HH close={close:.2f} "
                    f"protected_HL={self.protected_level:.2f}"
                )
            if self.protected_level and close < self.protected_level:
                logger.info(
                    f"BOS TRIGGERED (long): close={close:.2f} < "
                    f"protected_HL={self.protected_level:.2f}"
                )
                return True

        else:  # short
            if close < self.peak_close:
                self.peak_close      = close
                if self.min_dist > 0:
                    _cand = max(high, self.entry_price + self.min_dist)
                    self.protected_level = (
                        _cand if self.protected_level is None
                        else min(self.protected_level, _cand))
                else:
                    self.protected_level = high
                logger.debug(
                    f"BOS short: new LL close={close:.2f} "
                    f"protected_LH={self.protected_level:.2f}"
                )
            if self.protected_level and close > self.protected_level:
                logger.info(
                    f"BOS TRIGGERED (short): close={close:.2f} > "
                    f"protected_LH={self.protected_level:.2f}"
                )
                return True

        return False



# ══ r44 — A TRAIL FLOOR IS A FRACTION OF THE GAIN, NOT OF THE PREMIUM ═══════
# 🔴 MEASURED ON S3, 210 TRAIL-EXITED FLEET TRADES 2026-08-01..2026-09-18:
#    MFE gain    median +34.0%
#    realised    median +14.0%
#    CAPTURE     median 42.9%   — the trail gave back 57% of every good move
#    NEGATIVE    10 of 210 (5%) finished IN THE RED with the trail ARMED
# 🔴 THAT LAST ROW IS THE DEFECT, NOT THE FIRST. `floor = LOCK x current` is a
# fraction of PREMIUM, so at the +20% arm threshold an 80% lock puts the floor
# at 0.8 x 1.2 = 0.96 of entry — BELOW IT. Arming the trail could guarantee a
# loss. A gain-based floor cannot: `entry + L x (peak - entry)` is >= entry by
# construction, so those ten become structurally impossible rather than rarer.
# ⚠️ L=0.50 IS THE CONSERVATIVE END OF THE STUDY, DELIBERATELY. The simulated
# table favoured 0.60-0.70, but a higher floor exits EARLIER and can cut off
# MFE the trade only reached later — so those rows are an UPPER BOUND, not a
# promise. 0.50 beats the current median (17.0% vs 14.0%), matches its mean,
# and takes the negatives to zero without leaning on the optimistic end.
# 🔴 r91 — THE STRATEGIES WHOSE TRAIL IS STRUCTURE-ANCHORED, IN ONE PLACE.
# These are exactly the geometry-sized debits: their `stop_premium` is the
# impulsive candle's extreme rather than a flat percentage, so their trail can
# be floored on it and armed from entry (see `_update_trail`).
# ⚠️ A NAME LIST ROTS, AND IT ROTS PERMISSIVELY — §23's v3 cutoff held one, two
# of its three entries were deleted, and a new long-debit strategy was silently
# EXEMPT. It is keyed on `strategy`, which IS a trades column and therefore
# survives the rehydrate that killed `is_trend_credit` (§22); and
# `tests/check_structure_trail.py` pins this set against the strategies that
# actually declare geometry sizing, so adding one cannot silently miss here.
STRUCTURE_TRAIL_STRATEGIES = ("Breakout",)


# ── r54 (BRK.16) — BREAKOUT'S TRAIL ARMS AT 0.5W ────────────────────────────
# The operator, 2026-10-29: "I want the trailing stop activation to occur at 1/2 W." Breakout ONLY: ORB is retired and
# keeps its behaviour, and nothing else trails from a range edge.
BRK_TRAIL_ARM_STRATEGIES = ("Breakout",)
_BRK_ARM_UNREADABLE_SAID: set = set()          # trade_ids already warned about


def breakout_trail_arm(record):
    """r54 (BRK.16) - (arm_level, direction) for a Breakout record: orb_range_high + BRK_TRAIL_ARM_W x W for a long,
    orb_range_low - BRK_TRAIL_ARM_W x W for a short (W = high - low). A string naming why when the record carries no
    usable range (0.0 is the column default) or no direction (`direction`, else the option side). Never raises."""
    try:
        hi = float(record.get("orb_range_high") or 0.0)
        lo = float(record.get("orb_range_low") or 0.0)
    except (TypeError, ValueError, AttributeError):
        return "orb_range_high/low unreadable"
    if not (hi > 0 and lo > 0 and hi > lo and hi == hi and lo == lo):
        return f"no opening range on the record (orb_range_high={hi:g}, orb_range_low={lo:g})"
    d = str(record.get("direction") or "").lower()
    if d not in ("long", "short"):
        sd = str(record.get("option_side") or "").lower()
        d = "long" if sd.startswith("c") else "short" if sd.startswith("p") else ""
    if d not in ("long", "short"):
        return "no direction on the record"
    k = float(_cfg.BRK_TRAIL_ARM_W)
    w = hi - lo
    return ((hi + k * w) if d == "long" else (lo - k * w)), d


def _is_structure_trail(record) -> bool:
    """True when this trade's stop_premium is structural, not a percentage."""
    try:
        return str(record.get("strategy") or "") in STRUCTURE_TRAIL_STRATEGIES
    except AttributeError:
        return False


def _gain_floor(entry: float, peak: float, lock: float) -> float:
    """The trail floor: keep `lock` of the gain, never give back the entry."""
    e = float(entry or 0.0)
    p = float(peak or 0.0)
    if e <= 0 or p <= e:
        return e                      # no gain yet — the floor is breakeven
    return e + (p - e) * float(lock)



_HANDOFF_NO_ENTRY_SAID: set = set()          # r317 (STALE.1): trade_ids already warned about
_FIZZLE_SAID: set = set()                    # r124 (AM.13/AM.14): (trade_id, reason) already warned about


def _fizzle_say(record, kind: str, msg: str) -> None:
    """r124 (AM.13/AM.14) — one WARNING per (trade, kind) per process for a fizzle read that could not be made."""
    key = (str(record.get("trade_id", "") or ""), kind)
    if key in _FIZZLE_SAID:
        return
    _FIZZLE_SAID.add(key)
    logger.warning("[exit] %s %s: %s", str(record.get("trade_id", "") or "?")[:8], record.get("strategy"), msg)


def _bars_in_session(df) -> Optional[int]:
    """r62 (BRK.18) — how many of the frame's trailing rows share the LAST row's ET date (today's session's bars).
    A naive DatetimeIndex is read as ET wall time (as utils.time_utils._epoch_s reads a naive time). An index that
    is not a DatetimeIndex has no session to read and every row counts (len(df) - the reading as before r60).
    Never raises: an error also counts every row."""
    try:
        idx = df.index
        n = len(idx)
        if not isinstance(idx, pd.DatetimeIndex) or n == 0:
            return n
        days = list((idx.tz_convert(_ET) if idx.tz is not None else idx).date)
        k = 0
        for d in reversed(days):
            if d != days[-1]:
                break
            k += 1
        return k
    except Exception:                                           # noqa: BLE001
        try:
            return len(df)
        except Exception:                                       # noqa: BLE001
            return None



def ogap_fill_of(record) -> float:
    """OGAP's decision basis (r136 OGAP.3): the BOOKED fill, entry_premium - paper books the mark at the fill, live the
    ladder's fill (mark or better). Never the ask (Park's book; the operator: "never pay the spread"). 0.0 when none."""
    try:
        return float(record.get("entry_premium") or 0.0)
    except (TypeError, ValueError, AttributeError):
        return 0.0


def ogap_exit_step(st: dict, fill: float, mark: float, hm) -> str:
    """ONE look of Park's exit walk (orbgap.walk), PURE: updates `st` {"peak", "floor", "swept"} and returns the exit
    reason or "". `hm` = (hour, minute) ET of this look. The order is his: peak, the 2.0x trail, the 1.6x lock, the
    floor, the 14:00 sweep (once), the 15:45 bell. r136 (OGAP.3): `mark` is the price walked (Park's book walked the bid)
    and `fill` the booked fill (the mark at entry); his numbers are unchanged."""
    from config import (OGAP_TRAIL_ARM, OGAP_TRAIL_KEEP, OGAP_LOCK_ARM, OGAP_LOCK_FLOOR, OGAP_SWEEP_ET,
                        OGAP_SWEEP_BELOW, OGAP_CLOSE_ET)
    if mark is None or not fill > 0:
        return ""
    st["peak"] = max(float(st.get("peak") or 0.0), float(mark))
    peak = st["peak"]
    if peak >= OGAP_TRAIL_ARM * fill:
        st["floor"] = max(st.get("floor") or 0.0, OGAP_TRAIL_KEEP * peak)
    if peak >= OGAP_LOCK_ARM * fill:
        st["floor"] = max(st.get("floor") or 0.0, OGAP_LOCK_FLOOR * fill)
    if st.get("floor") is not None and mark <= st["floor"]:
        return ("ogap_trail" if peak >= OGAP_TRAIL_ARM * fill else "ogap_lock") + \
            f": mark {mark:.2f} <= floor {st['floor']:.2f} (fill {fill:.2f}, peak {peak:.2f})"
    if tuple(hm) >= tuple(OGAP_SWEEP_ET) and not st.get("swept"):
        st["swept"] = True
        if peak < OGAP_LOCK_ARM * fill and mark < OGAP_SWEEP_BELOW * fill:
            return f"ogap_sweep_1400: mark {mark:.2f} < {OGAP_SWEEP_BELOW:.2f} x fill {fill:.2f}, peak {peak:.2f}"
    if tuple(hm) >= tuple(OGAP_CLOSE_ET):
        return "ogap_close_%02d%02d" % tuple(OGAP_CLOSE_ET)
    return ""

def _hard_stop_floor_pct(record, stop_prem, entry_prem) -> float:
    """r193 (EXIT.20; REC-20261204-13, label only) — the NN of a "hard_stop_NN%" exit reason: the floor's distance from
    the SIGNAL'S MARK (record["entry_mark_at_fire"], the mark the strategy priced stop_premium from), not from the fill.
    UNH 0.58 on a 0.725 mark read hard_stop_15% against its fill; it is the 20% the plan set. No mark on the record (a
    walk never timed, an older row) or no stop_premium (the floor is then the fill's) -> the fill, as before; neither ->
    MAX_LOSS_PCT. The decision and price never read
    this; the pnl= part stays on the fill. Never raises."""
    try:
        mark = float(record.get("entry_mark_at_fire") or 0.0)
    except (TypeError, ValueError, AttributeError):
        mark = 0.0
    if not record.get("stop_premium"):                   # the floor itself fell back to the fill: so does its label
        mark = 0.0
    base = mark if mark > 0 else (float(entry_prem) if entry_prem and entry_prem > 0 else 0.0)
    return 1 - (float(stop_prem) / base) if base > 0 else MAX_LOSS_PCT


def _rw_floored(record, stop_prem) -> bool:
    """r190 (STRUCTURE.1) — True when this record's stop is the Runaway's -35% structure floor."""
    try:
        return (str(record.get("strategy") or "") == "RunawayContinuation"
                and isinstance(record.get("_rw_struct"), dict)
                and abs(float(stop_prem) - float(record["_rw_struct"].get("floor") or -1)) < 1e-6)
    except Exception:                                           # noqa: BLE001
        return False


class ExitEngine:
    """Evaluates every open options trade on each tick."""

    def __init__(self, paper_trading: bool = PAPER_TRADING):
        self.paper_trading  = paper_trading
        self._trail_stops:  dict = {}
        # v4.5: `self._condor_ratchet` deleted with the ratchet itself.
        self._exhaust_state: dict = {}   # per-trade {ext, mom} for continuation divergence
        self._exhaust_last: dict = {}    # r55 (BRK.17): trade_id -> the last call's new-extreme reading (record only)
        self._decay_state: dict = {}     # r58 (DECAY.1): trade_id -> {"armed_at": "HH:MM:SS" | None, "seen": True}
        self._decay_last: dict = {}      # r58 (DECAY.1): trade_id -> this tick's decay reading (the check rows)
        self._park_late_state: dict = {}  # r63 (PARK.LATE1): trade_id -> {"tripped_at", "mark"} once the shadow trips
        self._park_late_last: dict = {}   # r63 (PARK.LATE1): trade_id -> this tick's shadow reading (the check rows)
        self._trail_active: dict = {}
        self._bos_trackers: dict = {}   # trade_id \u2192 BOSTracker (sweep only)
        self._post_target_trail: dict = {}   # trade_id \u2192 bool (ORB only)
        self._brk_trail_armed: dict = {}     # r54 (BRK.16): trade_id -> True once a Breakout's trail has armed
        # VEL.1 - consecutive velocity breaches per trade. WITHOUT THIS the
        # check AttributeErrors on first call and the except swallows it,
        # leaving a permanent silent no-op.
        self._trade_logger  = get_trade_logger()
        self._live_exit_alerted: set = set()  # (trade_id, kind) — one page per failure kind

    @staticmethod
    def _fvg_frame(df_1m: Optional[pd.DataFrame],
                   df_5m: Optional[pd.DataFrame]) -> Optional[pd.DataFrame]:
        """v3.8: trails anchor to 5-MINUTE FVGs (structurally meaningful gaps,
        natural gamma room) when enabled and available; 1m remains the
        fallback — and stays authoritative for the structure stop and BOS,
        which are speed-critical and unchanged."""
        if USE_5M_FVG_TRAIL and df_5m is not None and len(df_5m) >= 3:
            return df_5m
        return df_1m

    def _seed_trail_from_record(self, record: TradeRecord) -> None:
        """v3.3 — recovery seed. If this trade has a persisted trail level
        (record['trail_stop'], written by position_manager v3.1) and this
        engine instance has no in-memory trail for it yet (i.e. we restarted
        mid-position), adopt the persisted level so the locked profit floor
        survives the restart. r493: any strategy whose trail was armed re-arms
        the flag (it was ADOPTED only, so the shared _update_trail re-seeded
        below the recovered level on its first armed tick)."""
        trade_id = record.get("trade_id", "")
        if not trade_id or trade_id in self._trail_stops:
            return
        try:
            persisted = float(record.get("trail_stop", 0.0) or 0.0)
        except (TypeError, ValueError):
            return
        if persisted > 0:
            self._trail_stops[trade_id] = persisted
            # r493 / EXIT.6 — re-arm wherever the uninterrupted engine WOULD be
            # armed, not only for ADOPTED: an un-armed flag sent _update_trail
            # down its first-activation branch, which wrote entry x (1 +
            # TRAIL_LOCK_PCT) over the recovered level. Armed = the persisted
            # peak reached trail_activation; with no peak on the row, a level
            # at or above the activation seed can only be an armed trail's.
            if record.get("strategy", "") == "ADOPTED" or _trail_was_armed(record, persisted):
                self._trail_active[trade_id] = True
            logger.info(
                f"Trail recovered from DB: {trade_id[:8]} trail=${persisted:.2f}"
            )




    def evaluate(self,
                 record: TradeRecord,
                 current_premium: float,
                 df_1m: Optional[pd.DataFrame] = None,
                 df_5m: Optional[pd.DataFrame] = None,
                 vol_state=None,
                 trend=None) -> ExitDecision:
        """r58 (DECAY.1) — THE FRONT DOOR: every existing exit first, then the peak-decay stop.

        _evaluate_route is the r57 evaluate() unchanged (every strategy's exits, the trail, the excursion tracker).
        Only when it does NOT exit does the decay stop get a say: armed once the trade's best open profit reached
        DECAY_STOP_ARM x entry premium, it closes when the open profit has faded DECAY_STOP_X of that peak. Both
        callers reach it here - position_manager for the records the plan does not cover, management.decide's
        calculator step for the ones it does (after its own spec exits). RunawayContinuation and PARK are
        exempt by default (DECAY_STOP_EXEMPT); OT_DECAY_STOP=0 turns it off. A failure inside the decay read is logged and returns the
        existing decision - the decay stop can add an exit, never cost one."""
        d = self._evaluate_route(record, current_premium, df_1m=df_1m, df_5m=df_5m,
                                 vol_state=vol_state, trend=trend)
        try:
            # r63 (PARK.LATE1): RECORD ONLY - the reading is stored for the check rows; `d` is never touched
            self._park_late_read(record, current_premium, existing_exit=bool(getattr(d, "should_exit", False)))
        except Exception as exc:                                  # noqa: BLE001
            logger.debug("[park-late shadow] read failed for %s: %s", str(record.get("trade_id", ""))[:8], exc)
        try:
            rd = self._decay_read(record, current_premium, existing_exit=bool(getattr(d, "should_exit", False)))
        except Exception as exc:                                  # noqa: BLE001
            logger.warning("[exit] decay read failed for %s: %s - the existing exits decide",
                           str(record.get("trade_id", ""))[:8], exc)
            return d
        if rd is not None and rd.get("fired"):
            logger.info(f"[exit] DECAY {str(record.get('trade_id', ''))[:8]}: {rd['reason']}")
            return ExitDecision(should_exit=True, exit_reason=rd["reason"],
                                current_pnl_pct=rd["pnl_pct"], current_pnl_usd=rd["pnl_usd"])
        return d

    def _decay_read(self, record: TradeRecord, current_premium, existing_exit: bool = False) -> Optional[dict]:
        """r58 (DECAY.1) — this tick's peak-decay reading, stored for the plan check rows; None when the rule does
        not apply (off, exempt, no entry premium, no usable mark).

        p = open profit per unit premium, favourable-positive, exactly the study's (~/reviews/decay hist.py / coupled.py):
          debit (single leg; butterfly, whose mark is the net lower - 2 x center + upper): p = mark - entry
          credit vertical / condor leg / tent (mark = cost to close):                       p = entry - mark
        peak_p = the best p since entry, from the best mark this position has seen: this tick's mark, the in-memory
        excursion (mfe_premium / mae_premium, _track_excursion) and the PERSISTED best / worst (max_premium_seen /
        min_premium_seen, trade_logger.update_current_premium every tick - what a rehydrated record carries after a
        restart). Floored at 0 (the study's peak starts at 0).
        ARMED once peak_p >= DECAY_STOP_ARM x entry; armed, FIRES when p <= peak_p x (1 - DECAY_STOP_X) - unless an
        existing exit already fired this tick (it wins; the reading says so). A 1e-9 tolerance on both comparisons so
        a fade of exactly X (or a peak of exactly ARM) is not lost to binary floating point."""
        tid = str(record.get("trade_id", "") or "")
        last = self.__dict__.setdefault("_decay_last", {})
        last.pop(tid, None)
        if not getattr(_cfg, "DECAY_STOP", False):
            return None
        strategy = str(record.get("strategy", "") or "")
        if strategy in tuple(getattr(_cfg, "DECAY_STOP_EXEMPT", ()) or ()):
            return None

        def _pos(v):
            try:
                x = float(v)
            except (TypeError, ValueError):
                return None
            return x if 0 < x <= 1e6 and x == x else None

        entry = _pos(record.get("entry_premium"))
        px = _pos(current_premium)
        if entry is None or px is None:
            return None
        X = float(getattr(_cfg, "DECAY_STOP_X", 0.30))
        ARM = float(getattr(_cfg, "DECAY_STOP_ARM", 0.05))
        credit = bool(is_credit_vertical(record) or is_tent(record))
        if credit:
            marks = [m for m in (px, _pos(record.get("mae_premium")), _pos(record.get("min_premium_seen")))
                     if m is not None]
            best = min(marks)
            p, peak = entry - px, entry - best
        else:
            marks = [m for m in (px, _pos(record.get("mfe_premium")), _pos(record.get("max_premium_seen")))
                     if m is not None]
            best = max(marks)
            p, peak = px - entry, best - entry
        peak = max(peak, 0.0)
        EPS = 1e-9
        armed = peak > 0 and peak >= ARM * entry - EPS
        st = self.__dict__.setdefault("_decay_state", {}).setdefault(tid, {})
        first = not st.get("seen")
        st["seen"] = True
        if armed and "armed_at" not in st:
            # armed on this engine's FIRST look at the trade, from a persisted peak above this mark: the arm happened
            # before this process (a restart) and its time is not known
            st["armed_at"] = None if (first and best != px) else now_et().strftime("%H:%M:%S")
        frac = (1.0 - p / peak) if peak > 0 else 0.0
        level = peak * (1.0 - X)
        would = bool(armed and p <= level + EPS)
        fired = would and not existing_exit
        try:
            n = float(record.get("contracts") or 0) * 100.0
        except (TypeError, ValueError):
            n = 0.0

        def _usd(v):
            return f"{'+' if v >= 0 else '-'}${abs(v):,.2f}"

        pnl_pct = p / entry
        at = st.get("armed_at")
        reason = (f"decay: open profit {_usd(p * n)} (p {p:.3f}) fell {frac:.0%} from peak {_usd(peak * n)} "
                  f"(p {peak:.3f}), armed at {at if at else 'n/a (before a restart)'} pnl={pnl_pct:.1%}")
        if not armed:
            note = (f"not armed: peak p {peak:.3f} < arm {ARM:g} x entry {entry:.2f} = {ARM * entry:.3f}; "
                    f"p {p:.3f}")
        elif fired:
            note = f"FIRED: p {p:.3f} <= peak {peak:.3f} x (1 - {X:g}) = {level:.3f} ({frac:.0%} faded)"
        elif would:
            note = (f"would fire (p {p:.3f} <= {level:.3f}, {frac:.0%} faded) but an existing exit fired first")
        else:
            note = f"armed at {at if at else 'n/a'}: p {p:.3f}, {frac:.0%} faded of peak {peak:.3f}; out at p <= {level:.3f}"
        rd = {"trade_id": tid, "credit": credit, "entry": entry, "mark": px, "best_mark": best,
              "p": p, "peak_p": peak, "armed": armed, "armed_at": at, "frac": frac, "level": level,
              "x": X, "arm": ARM, "would_fire": would, "fired": fired, "existing_exit": bool(existing_exit),
              "pnl_pct": pnl_pct, "pnl_usd": p * n, "reason": reason, "note": note}
        last[tid] = rd
        return rd

    def _park_late_read(self, record: TradeRecord, current_premium, existing_exit: bool = False) -> Optional[dict]:
        """r63 (PARK.LATE1) — RECORD ONLY: the PARK late-day peak shadow's reading for this tick, or None (off, not
        PARK, before PARK_LATE_FROM_ET, no entry premium, no usable mark). It decides nothing and returns nothing the
        caller acts on.

        p = mark - entry (PARK is a single-leg debit); peak_p = the best p since entry from the best mark seen - this
        mark, mfe_premium, the persisted max_premium_seen (as _decay_read; a rehydrated record keeps its peak), floored
        at 0. ARMED once peak_p >= PARK_LATE_ARM x entry; it WOULD EXIT when p <= peak_p x (1 - PARK_LATE_X). The
        window opens at PARK_LATE_FROM_ET moved to the day's bell (utils.time_utils.close_anchored: 14:30 -> 11:30 on
        a 13:00 close). The first tripping tick is kept (tripped_at, mark): would_exit is True on that tick only, and
        the "[park-late shadow]" line is logged once. A 1e-9 tolerance as _decay_read."""
        tid = str(record.get("trade_id", "") or "")
        last = self.__dict__.setdefault("_park_late_last", {})
        last.pop(tid, None)
        if not getattr(_cfg, "PARK_LATE_SHADOW", False):
            return None
        if str(record.get("strategy", "") or "") != "PARK":
            return None
        from utils.time_utils import close_anchored as _ca

        def _pos(v):
            try:
                x = float(v)
            except (TypeError, ValueError):
                return None
            return x if 0 < x <= 1e6 and x == x else None

        entry = _pos(record.get("entry_premium"))
        px = _pos(current_premium)
        if entry is None or px is None:
            return None
        now = now_et()
        frm = _ca(tuple(getattr(_cfg, "PARK_LATE_FROM_ET", (14, 30))), now)
        if (now.hour, now.minute) < (frm.hour, frm.minute):
            return None
        X = float(getattr(_cfg, "PARK_LATE_X", 0.20))
        ARM = float(getattr(_cfg, "PARK_LATE_ARM", 0.50))
        marks = [m for m in (px, _pos(record.get("mfe_premium")), _pos(record.get("max_premium_seen"))) if m is not None]
        best = max(marks)
        p, peak = px - entry, max(best - entry, 0.0)
        EPS = 1e-9
        armed = peak > 0 and peak >= ARM * entry - EPS
        level = peak * (1.0 - X)
        trips = bool(armed and p <= level + EPS)
        st = self.__dict__.setdefault("_park_late_state", {}).setdefault(tid, {})
        first_trip = trips and "tripped_at" not in st
        if first_trip:
            st["tripped_at"] = now.strftime("%H:%M:%S")
            st["mark"] = px
            try:
                n = float(record.get("contracts") or 0) * 100.0
            except (TypeError, ValueError):
                n = 0.0
            logger.info("[park-late shadow] %s WOULD EXIT at %s ET (record only): mark %.2f, open profit p %.3f "
                        "($%.2f) <= peak p %.3f x (1 - %g) = %.3f; best mark %.2f, entry %.2f%s",
                        tid[:8], st["tripped_at"], px, p, p * n, peak, X, level, best, entry,
                        "; a real PARK exit fired this tick" if existing_exit else "")
        frac = (1.0 - p / peak) if peak > 0 else 0.0
        if not armed:
            note = f"not armed: peak p {peak:.3f} < {ARM:g} x entry {entry:.2f} = {ARM * entry:.3f}; p {p:.3f}"
        elif first_trip:
            note = (f"WOULD EXIT {st['tripped_at']} ET at mark {px:.2f}: p {p:.3f} <= peak {peak:.3f} x (1 - {X:g}) "
                    f"= {level:.3f} ({frac:.0%} faded) - record only")
        elif "tripped_at" in st:
            note = f"tripped earlier at {st['tripped_at']} ET (mark {st['mark']:.2f}); p {p:.3f}, peak {peak:.3f}"
        else:
            note = f"armed: p {p:.3f}, {frac:.0%} faded of peak {peak:.3f}; would exit at p <= {level:.3f}"
        rd = {"trade_id": tid, "entry": entry, "mark": px, "best_mark": best, "p": p, "peak_p": peak,
              "armed": armed, "level": level, "frac": frac, "x": X, "arm": ARM, "from": frm.strftime("%H:%M"),
              "trips": trips, "would_exit": first_trip, "tripped_at": st.get("tripped_at"),
              "tripped_mark": st.get("mark"), "existing_exit": bool(existing_exit), "note": note}
        last[tid] = rd
        return rd

    def park_late_reading(self, trade_id) -> Optional[dict]:
        """r63 (PARK.LATE1) — the last evaluate()'s PARK late-shadow reading, or None."""
        return (self.__dict__.get("_park_late_last") or {}).get(str(trade_id or ""))

    def park_late_take(self, trade_id) -> Optional[dict]:
        """r63 (PARK.LATE1) — the reading, removed: its check rows are written once per evaluate()."""
        return (self.__dict__.get("_park_late_last") or {}).pop(str(trade_id or ""), None)

    def decay_reading(self, trade_id) -> Optional[dict]:
        """r58 (DECAY.1) — the last evaluate()'s decay reading for this trade, or None (not evaluated / exempt / off)."""
        return (self.__dict__.get("_decay_last") or {}).get(str(trade_id or ""))

    def decay_take(self, trade_id) -> Optional[dict]:
        """r58 (DECAY.1) — the reading, removed: a check row is written once per evaluate(), never from a stale tick."""
        return (self.__dict__.get("_decay_last") or {}).pop(str(trade_id or ""), None)

    def _evaluate_route(self,
                        record: TradeRecord,
                        current_premium: float,
                        df_1m: Optional[pd.DataFrame] = None,
                        df_5m: Optional[pd.DataFrame] = None,
                        vol_state=None,
                        trend=None) -> ExitDecision:
        """
        Strategy-aware exit evaluation (r58: the r57 evaluate(), renamed; evaluate() wraps it).
        Routes to the appropriate exit logic based on strategy_name.
                neutral strategies (butterfly, condor) that depend on RANGING.
        """
        strategy = record.get("strategy", "")

        # v3.3: restart recovery — re-arm the in-memory trail from the persisted
        # trail_stop column (position_manager writes it there as of v3.1;
        # stop_premium is the immutable -25% floor and is never overwritten).
        # Without this seed, a mid-trail restart would forget the locked level
        # until the trail re-armed on its own.
        self._seed_trail_from_record(record)
        _track_excursion(record, current_premium)

        # r106 — TENT FIRST: it is a credit structure and would otherwise be
        # claimed by the condor arm below, which would apply a nickel close and
        # a sibling probe to a structure that has neither.
        if is_tent(record):
            return self._evaluate_tent(record, current_premium)

        if strategy == "IronCondorStrategy" or is_credit_vertical(record):
            # v4.21 (AUDIT F2): route on the STRUCTURE, not one strategy string.
            # main v6.8 writes strategy="TrendCreditSpread"; the old test sent
            # every new TC.6 record to _evaluate_sweep (the DEBIT evaluator) —
            # the TC.6 branch inside the condor evaluator was unreachable for
            # every record opened after the identity fix. is_credit_vertical()
            # reads only persisted columns, so legacy rows and the rolled
            # broken wing route here too.
            return self._evaluate_condor_leg(record, current_premium, df_1m=df_1m)
        elif strategy == "ADOPTED":
            return self._evaluate_adopted(record, current_premium)
        elif strategy == "RunawayContinuation":
            # ⚠️ AUDIT F10 (2026-08-20): the flagship fell into the else below —
            # a fall-through whose comment still named SweepReversal, DELETED at
            # r33. The runaway's spec (TRADES.md §1, r17) cites orb_trail_stop
            # 96%/85/+$30,696 as its exit; the sweep evaluator is a cousin, not
            # the measured family. It routes to the ORB evaluator: hard close,
            # −25% floor, theta bleed, the trail. The structure stop reads
            # `underlying_stop`, which the runaway does not set — the ORB path
            # already treats 0.0 as INERT and refuses to let an inert stop look
            # like a passing check.
            return self._evaluate_orb(record, current_premium, df_1m, df_5m)
        elif strategy == "LiquidityHunt":                       # r12: the runaway's family
            return self._evaluate_orb(record, current_premium, df_1m, df_5m)
        elif strategy == "PARK":
            # r288 (PARK.1) — its own exits; none of the sweep defaults (25% stop, trail) apply.
            return self._evaluate_park(record, current_premium)
        elif strategy == "OGAP":
            # OGAP.1 — Park's friend's ORB-GAP: its own exits on the MARK vs the booked fill (r136); no defaults apply.
            return self._evaluate_ogap(record, current_premium)
        else:
            # Unknown directional strategies take the sweep rules (25% stop,
            # hard close — survivable defaults), but NEVER silently: an
            # unrouted strategy is a routing decision nobody made (F10's whole
            # mechanism). Once per trade.
            if not record.get("_unrouted_said"):
                record["_unrouted_said"] = 1
                if strategy == "Breakout":
                    # r182 (EXIT.3): no branch here BY RULING, not by omission.
                    logger.info("[exit] Breakout: no exit branch here by ruling (EXIT.3) - its "
                                "management plan acts first; this falls through to the sweep "
                                "rules as before.")
                else:
                    logger.warning("[exit] strategy %r has no exit route — "
                                   "defaulting to sweep rules. Add a branch.",
                                   strategy)
            return self._evaluate_sweep(record, current_premium, df_1m, df_5m)

    # \u2500\u2500\u2500 ORB Exit \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500

    _PARK_CF_SAID: set = set()

    def _evaluate_park(self, record: TradeRecord, current_premium: float) -> ExitDecision:
        """PARK exits (r288). FIRST MATCH WINS:
          0. X1 STOP     - r166 (PARK.6), QQQ / SPX only: the last COMPLETED 1m close at or beyond the row's
                           park_stop_level (the 11:00 close -/+ ATR5, stored at the fire) - "park_stop", priced as a
                           stop (_park_stop_read). A row with no level never arms.
          1. LOCK        - armed once the MARK reaches entry x (1 + PARK_LOCK_ARM); armed, out when the mark falls
                           to entry x (1 + PARK_LOCK_FLOOR). After a restart the persisted best MARK
                           (max_premium_seen, written every tick) re-arms it once - the same basis (r137 LOCK.1;
                           r288-r136 the lock walked the bid and this seed was the looser one).
          2. DELTA FLOOR - |delta| <= PARK_DELTA_FLOOR from PARK_DELTA_FROM_ET. None or 0.0 is UNREAD: hold.
          3. THE CLOSE   - at PARK_CLOSE_ET.
          4. EOD         - the schedule's own close, a backstop only.
        The mark is the tick's current_premium; entry is the booked entry_premium. The r105 bid stash (_exit_bid)
        is only recorded beside the exit in the counterfactual row; it decides nothing (the operator, 2026-11-21:
        "any profit locks need to be on mark")."""
        from config import (PARK_LOCK_ARM, PARK_LOCK_FLOOR, PARK_DELTA_FLOOR, PARK_DELTA_FROM_ET,
                            PARK_CLOSE_ET)
        decision = ExitDecision()
        e = float(record.get("entry_premium", 0.0) or 0.0)
        n = float(record.get("contracts", 0) or 0)
        if e > 0:
            decision.current_pnl_pct = (current_premium - e) / e
            decision.current_pnl_usd = (current_premium - e) * n * CONTRACT_MULTIPLIER
        bid = record.get("_exit_bid")                       # record only (the counterfactual row), r137
        try:
            mark = float(current_premium) if current_premium is not None else None
        except (TypeError, ValueError):
            mark = None
        if mark is not None and not mark > 0:
            mark = None                                     # no mark is no lock reading (never a 0.00 exit)
        _now = now_et()                                     # r169 (CLOCK.1): the module's clock seam
        hm = (_now.hour, _now.minute)
        # r166 (PARK.6) — 0. THE X1 UNDERLYING STOP, FIRST MATCH (the sealed study's candidate rule ran before the lock)
        try:
            stop_why = self._park_stop_read(record, _now) if mark is not None else ""
        except Exception as exc:                                  # noqa: BLE001
            stop_why = ""
            logger.warning("[park] %s X1 stop read failed (%s: %s) - the other exits decide",
                           str(record.get("trade_id", ""))[:8], type(exc).__name__, exc)
        why = ""
        if e > 0:
            arm = e * (1 + PARK_LOCK_ARM)
            if not record.get("_park_seeded"):
                # r291 (PARK.2) — THE RESTART SEED, ONCE PER PROCESS, FROM THE COLUMN THAT IS
                # ACTUALLY WRITTEN: the per-tick best mark lives in `max_premium_seen`
                # (update_current_premium), which SELECT * rehydrates (`mfe_premium` is written only
                # at the close). r137: the walk is on the mark too, so the seed is the same basis.
                record["_park_seeded"] = 1
                try:
                    best = float(record.get("max_premium_seen") or 0.0)
                except (TypeError, ValueError):
                    best = 0.0
                if not record.get("_park_armed") and best >= arm:
                    record["_park_armed"] = 1
                    logger.info("[park] %s lock RE-ARMED after a restart: persisted best mark %.2f >= %.2f",
                                str(record.get("trade_id", ""))[:8], best, arm)
            if mark is not None and not record.get("_park_armed") and mark >= arm:
                record["_park_armed"] = 1
                logger.info("[park] %s lock ARMED: mark %.2f >= %.2f",
                            str(record.get("trade_id", ""))[:8], mark, arm)
            if mark is not None and record.get("_park_armed") and mark <= e * (1 + PARK_LOCK_FLOOR):
                why = f"park_lock: mark {mark:.2f} <= {e * (1 + PARK_LOCK_FLOOR):.2f} after +{PARK_LOCK_ARM:.0%}"
        if stop_why:
            why = stop_why                                  # r166 (PARK.6): the stop wins the tick, as in the study
        d = record.get("current_delta")
        d = abs(float(d)) if d not in (None, "") else None
        if not why and hm >= tuple(PARK_DELTA_FROM_ET) and d and d <= PARK_DELTA_FLOOR:
            why = f"park_delta_floor: |delta| {d:.3f} <= {PARK_DELTA_FLOOR:.2f}"
        if not why and hm >= tuple(PARK_CLOSE_ET):
            why = "park_close_%02d:%02d_ET" % tuple(PARK_CLOSE_ET)
        if not why and _eod_due(record):
            why = _eod_label(record)
        if why:
            decision.should_exit = True
            decision.exit_reason = why
            self._park_cf(record, why, bid, current_premium, d)
            logger.info("[park] %s EXIT %s", str(record.get("trade_id", ""))[:8], why)
        return decision

    def _park_stop_read(self, record: TradeRecord, now) -> str:
        """r166 (PARK.6) — THE X1 UNDERLYING STOP (the sealed study PARK_EXHAUSTION_20261126, arm X1_atr5_1.0; the
        operator, 2026-11-26: "Yes to land"). "park_stop: ..." when the last COMPLETED 1m close of the underlying
        (strategy/park_plan.stop_close_read: the newest bar starting at or before now's minute - 1, never the forming
        bar) is AT OR BEYOND the row's park_stop_level - a call: close <= level; a put: close >= level - else "".
        The level was stored at the fire (park_plan.stop_fire_read: the 11:00 close -/+ ATR5) and is read from the
        record, so a restart (SELECT *, the live manager and paper_wall.recover alike) keeps it. INDEX ONLY by name
        (park_plan.STOP_SYMBOLS: QQQ, SPX): a row of any other symbol, or with no level, never arms. Priced as a stop
        (_FLOOR_REASONS "park_stop": the mark, the mark, the bid, MARKET); paper books the mark. A failed bar read
        holds (said once per trade) - the stop can add an exit, never raise. Local reads only, no broker call."""
        from strategy import park_plan as _pp
        tid = str(record.get("trade_id", "") or "")
        try:
            lvl = float(record.get("park_stop_level") or 0.0)
        except (TypeError, ValueError):
            lvl = 0.0
        sym = str(record.get("symbol", "") or "")
        if not _pp.stop_in_scope(sym):
            return ""
        said = self.__dict__.setdefault("_park_stop_said", set())
        if not lvl > 0:
            if (tid, "none") not in said:
                said.add((tid, "none"))
                logger.warning("[park] %s no park_stop_level on the row - the X1 stop is off for this trade", tid[:8])
            return ""
        side = str(record.get("option_side", "") or "").lower()
        if side not in ("call", "put"):
            return ""
        if (tid, "armed") not in said:
            said.add((tid, "armed"))
            logger.info("[park] %s X1 stop ARMED: stop_level %.4f (%s, %s)", tid[:8], lvl, sym, side)
        got = _pp.stop_close_read(sym, now)
        if isinstance(got, str):
            if (tid, "read") not in said:
                said.add((tid, "read"))
                logger.warning("[park] %s X1 stop HOLDS - %s", tid[:8], got)
            return ""
        hhmm, c = got
        if (side == "call" and c <= lvl) or (side == "put" and c >= lvl):
            return "park_stop: %s 1m close %.2f %s stop_level %.2f" % (hhmm, c, "<=" if side == "call" else ">=", lvl)
        return ""

    _OGAP_CF_SAID: set = set()

    def _evaluate_ogap(self, record: TradeRecord, current_premium: float) -> ExitDecision:
        """OGAP exits (OGAP.1, Park's spec of record §5), FIRST MATCH WINS, on the MARK (current_premium) against
        `fill` = the booked entry_premium (r136 OGAP.3; Park's book read the bid against the ask; ogap_fill_of):
          1. peak >= OGAP_TRAIL_ARM x fill -> floor = max(floor, OGAP_TRAIL_KEEP x peak), ratcheting
          2. peak >= OGAP_LOCK_ARM x fill  -> floor = max(floor, OGAP_LOCK_FLOOR x fill)
          3. mark <= floor                 -> ogap_trail (step 1 armed) / ogap_lock
          4. the first tick at/after OGAP_SWEEP_ET (once): peak never >= 1.6x and mark < OGAP_SWEEP_BELOW x fill
          5. OGAP_CLOSE_ET                 -> ogap_close_1545
          6. EOD                           -> the schedule's backstop only
        No stop before 1.6x, no take-profit, no decay stop (DECAY_STOP_EXEMPT), no management plan. After a restart the
        persisted best MARK (max_premium_seen) seeds the peak once - the same basis as the walk (r136). The r105 bid
        stash (_exit_bid) is only recorded beside the exit in the counterfactual row; it decides nothing."""
        decision = ExitDecision()
        e = float(record.get("entry_premium", 0.0) or 0.0)
        n = float(record.get("contracts", 0) or 0)
        if e > 0:
            decision.current_pnl_pct = (current_premium - e) / e
            decision.current_pnl_usd = (current_premium - e) * n * CONTRACT_MULTIPLIER
        bid = record.get("_exit_bid")                       # record only (the counterfactual row), r136
        try:
            mark = float(current_premium) if current_premium is not None else None
        except (TypeError, ValueError):
            mark = None
        if mark is not None and not mark > 0:
            mark = None
        fill = ogap_fill_of(record)
        now = now_et()                                      # r169 (CLOCK.1): the module's clock seam
        st = record.get("_ogap_state")
        if not isinstance(st, dict):
            st = {"peak": 0.0, "floor": None, "swept": False}
            try:
                best = float(record.get("max_premium_seen") or 0.0)
            except (TypeError, ValueError):
                best = 0.0
            if best > 0:
                st["peak"] = best
                logger.info("[ogap] %s peak SEEDED from the persisted best mark %.2f (restart)",
                            str(record.get("trade_id", ""))[:8], best)
            record["_ogap_state"] = st
        why = ogap_exit_step(st, fill, mark, (now.hour, now.minute)) if fill > 0 else ""
        if not why and _eod_due(record):
            why = _eod_label(record)
        if why:
            decision.should_exit = True
            decision.exit_reason = why
            self._ogap_cf(record, why, bid, mark, fill, st)
            logger.info("[ogap] %s EXIT %s", str(record.get("trade_id", ""))[:8], why)
        return decision

    def _ogap_cf(self, record, why, bid, mark, fill, st) -> None:
        """Once per trade per process: data/counterfactual/ogap_exit.jsonl (the tick mark that decided, the tick bid
        beside it, the floor, the peak - so the tick-vs-minute difference with Park's book is recorded, not hidden;
        r136: `fill` is the booked fill (was `fill_ask`), `basis` "mark"). Never raises."""
        tid = str(record.get("trade_id", "") or "")
        if not tid or tid in ExitEngine._OGAP_CF_SAID:
            return
        ExitEngine._OGAP_CF_SAID.add(tid)
        try:
            import json as _json, os as _os, time as _time
            d = _os.environ.get("OT_COUNTERFACTUAL_DIR") or _os.path.join(
                _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "data", "counterfactual")
            _os.makedirs(d, exist_ok=True)
            out = {"ts_epoch": _time.time(), "trade_id": tid, "symbol": record.get("symbol"), "rule": "ogap_exit",
                   "reason": why, "basis": "mark", "bid": bid, "mark": mark, "fill": fill, "peak": (st or {}).get("peak"),
                   "floor": (st or {}).get("floor"), "entry_premium": record.get("entry_premium"),
                   "contracts": record.get("contracts"), "option_symbol": record.get("option_symbol")}
            with open(_os.path.join(d, "ogap_exit.jsonl"), "a") as fh:
                fh.write(_json.dumps(out) + "\n")
        except Exception as exc:                                # noqa: BLE001
            logger.warning("[ogap] exit counterfactual row NOT written for %s: %s", tid[:8], exc)

    def _park_cf(self, record, why, bid, mark, delta) -> None:
        """Once per trade per process: data/counterfactual/park_exit.jsonl (r137: basis "mark" - the mark decided,
        the tick bid beside it, record only). Never raises."""
        tid = str(record.get("trade_id", "") or "")
        if not tid or tid in ExitEngine._PARK_CF_SAID:
            return
        ExitEngine._PARK_CF_SAID.add(tid)
        try:
            import json as _json, os as _os, time as _time
            d = _os.environ.get("OT_COUNTERFACTUAL_DIR") or _os.path.join(
                _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "data", "counterfactual")
            _os.makedirs(d, exist_ok=True)
            out = {"ts_epoch": _time.time(), "trade_id": tid, "symbol": record.get("symbol"), "rule": "park_exit",
                   "reason": why, "basis": "mark", "bid": bid, "mark": mark, "delta": delta,
                   "entry_premium": record.get("entry_premium"), "contracts": record.get("contracts"),
                   "option_symbol": record.get("option_symbol"), "streamer_symbol": record.get("streamer_symbol"),
                   "mfe_premium": record.get("mfe_premium")}
            with open(_os.path.join(d, "park_exit.jsonl"), "a") as fh:
                fh.write(_json.dumps(out) + "\n")
        except Exception as exc:                                # noqa: BLE001
            logger.warning("[park] exit counterfactual row NOT written for %s: %s", tid[:8], exc)

    def _evaluate_orb(self, record: TradeRecord,
                       current_premium: float,
                       df_1m: Optional[pd.DataFrame],
                       df_5m: Optional[pd.DataFrame] = None) -> ExitDecision:
        """
        ORB exit logic (v3.2 doc sync \u2014 this now matches the code below).
        Evaluated every tick, FIRST MATCH WINS:
          1. HARD CLOSE      \u2014 15:45 ET.
          2. HARD STOP       \u2014 premium <= entry * 0.75 (\u221225% floor).
                               UNCONDITIONAL, every tick, independent of trail state.
          3. STRUCTURE STOP  \u2014 last CLOSED 1m candle closes BEYOND the impulsive
                               (break) candle's wick: close < impulsive low (long) /
                               close > impulsive high (short), read from record
                               `underlying_stop`. NOT the ORB range boundary:
                               closing back INSIDE the range does NOT stop the trade.
                               (2) and (3) are an AND \u2014 premium death and thesis
                               death are caught independently, whichever fires first.
          4. THETA BLEED     \u2014 gated: held >= 20 min AND gain in [10%, 20%) AND
                               projected decay over the lookahead erases the gain.
             (velocity stall: RUNAWAY records only \u2014 OTV4TEST r2, by ruling)
          5. PAST 100% TP    \u2014 no hard exit. Trail tightens to the nearest unfilled
                               in-favor 1m FVG, floored at 85% of current premium.
          6. BELOW 100% TP   \u2014 FVG trail arms at +20%; % trail arms at +50% and
                               ratchets to 75% of current premium. Higher governs.
        NO break-of-structure exit (BOS is sweep-only). NO max-hold. The 11:00 ET
        cutoff expires the ENGINE, not an open position \u2014 a filled ORB runs to its
        own exits, up to the 15:45 hard close.
        """
        decision   = ExitDecision()
        trade_id   = record["trade_id"]
        entry_prem = record["entry_premium"]
        target     = record["target_premium"]
        trail_act  = record["trail_activation"]
        direction  = record.get("direction", "long")

        # P&L
        pnl_pct = (current_premium - entry_prem) / entry_prem if entry_prem > 0 else 0
        pnl_usd = (current_premium - entry_prem) * record["contracts"] * CONTRACT_MULTIPLIER
        decision.current_pnl_pct = pnl_pct
        decision.current_pnl_usd = pnl_usd

        # 1. HARD CLOSE
        if _eod_due(record):                                   # r149: per-position EOD clock
            decision.should_exit = True
            decision.exit_reason = _eod_label(record)
            return decision

        # 1b. HARD STOP — unconditional -25% dollar floor (v1.6). Mirrors the
        #     sweep/butterfly/adopted paths, which check the floor DIRECTLY. ORB
        #     previously relied on _update_trail for this, but that returns None
        #     below the +50% trail activation — so a trade that never armed the
        #     trail had NO floor and could bleed toward zero while the structure
        #     stop held (CRM 2026-07-09: -83%). The floor must fire every tick,
        #     regardless of trail state. As of v3.3, record['stop_premium'] is
        #     IMMUTABLE (set once at entry; trails persist in trail_stop), so
        #     this check is truthful: it fires only at the real -25% floor.
        _is_runaway = record.get("strategy") in ("RunawayContinuation", "LiquidityHunt")
        _is_hunt = record.get("strategy") == "LiquidityHunt"
        # r12 — THE HUNT TAKES OFF AT ITS TARGET'S WICK, and hands off on its rejection
        if _is_hunt:
            _ht = self._hunt_at_target(record, df_1m)
            if _ht:
                decision.should_exit = True
                decision.exit_reason = _ht
                logger.info("HUNT: %s %s", trade_id[:8], _ht)
                return decision
        # ── v4.12: REJECTED HANDOFF — a pool on our side rejected on a close ──
        _ho = self._rejected_handoff(record, direction)
        if _ho:
            decision.should_exit = True
            decision.exit_reason = _ho
            logger.info("HANDOFF: %s %s", trade_id[:8], _ho)
            return decision
        # ── r190 (STRUCTURE.1) — the Runaway exits on a completed 5m close through its structure line
        if record.get("strategy") == "RunawayContinuation":
            self.runaway_structure_pass(record, df_1m, current_premium)
            _rs = self._runaway_structure(record, current_premium, df_1m)
            if _rs:
                decision.should_exit = True
                decision.exit_reason = _rs
                logger.info("RUNAWAY STRUCTURE EXIT: %s %s", trade_id[:8], _rs)
                return decision
            _pl = self._runaway_profit_lock(record, current_premium)
            if _pl:
                decision.should_exit = True
                decision.exit_reason = _pl
                logger.info("RUNAWAY PROFIT LOCK EXIT: %s %s", trade_id[:8], _pl)
                return decision
        # ── v4.12: the runaway HOLDS while its thesis is true — no premium stop
        if _is_runaway:
            _rw = self._runaway_thesis_exits(record, direction, current_premium,
                                             entry_prem, pnl_pct, df_1m)
            if _rw:
                decision.should_exit = True
                decision.exit_reason = _rw
                logger.info("RUNAWAY EXIT: %s %s", trade_id[:8], _rw)
                return decision
        stop_prem = record.get("stop_premium", 0.0) or (entry_prem * (1 - MAX_LOSS_PCT))
        if _is_hunt and stop_prem > 0 and current_premium <= stop_prem:      # r209 (RUN.10): the Hunt ALONE holds
            # recorded, never acted on (operator: HOLD)
            if not record.get("_would_have_floored"):
                record["_would_have_floored"] = f"{current_premium:.2f} <= {stop_prem:.2f} pnl={pnl_pct:.1%}"
                logger.info("HUNT would-have-floored (HELD): %s %s", trade_id[:8],
                            record["_would_have_floored"])
            stop_prem = 0.0
        if stop_prem > 0 and current_premium <= stop_prem:
            decision.should_exit = True
            # label carries the record's ACTUAL floor pct (older records keep
            # their entry-time 25%; new ones carry MAX_LOSS_PCT) — truthful
            # either way for the exit_reason distributions.
            floor_pct = _hard_stop_floor_pct(record, stop_prem, entry_prem)   # r193 (EXIT.20): from the signal's mark
            decision.exit_reason = f"hard_stop_{floor_pct:.0%} pnl={pnl_pct:.1%}"
            if _rw_floored(record, stop_prem):                     # r190 (STRUCTURE.1): the -35% floor
                decision.exit_reason = f"runaway_floor_{RW_FLOOR_LABEL} pnl={pnl_pct:.1%}"
            logger.info(
                f"ORB HARD STOP: {trade_id[:8]} prem={current_premium:.2f} "
                f"<= floor={stop_prem:.2f} (pnl={pnl_pct:.1%})"
            )
            return decision

        # 2. STRUCTURE STOP \u2014 1-min CLOSE beyond the IMPULSIVE candle's origin
        #    (v3.1). The invalidation level is the impulsive (break) candle's wick
        #    \u2014 its low for a long, its high for a short \u2014 carried on the record as
        #    `underlying_stop`, NOT the ORB range boundary. Merely closing back
        #    inside the range does NOT stop the trade: price is allowed to breathe
        #    inside the range as long as it holds the impulsive origin. Only a
        #    close PAST that origin invalidates the thesis. This is close-based on
        #    the last CLOSED candle (iloc[-2]) so an intrabar wick into the range
        #    survives; only a confirmed close beyond the origin exits. The \u201325%
        #    premium floor above is independent and still fires first if the
        #    dollars are gone (theta, retracement, or the two combined) even when
        #    this structure level is still intact \u2014 the two are an AND, not an OR.
        if df_1m is not None and len(df_1m) >= 2:
            stop_level = float(record.get("underlying_stop", 0.0) or 0.0)
            if _is_hunt and stop_level > 0:
                # r290 (HUNT.10) — THE HUNT'S BACKSTOP JUDGES ITS LINE, NOT THE BARE BOUNDARY.
                # r285 moved thesis-dead to _hunt_line (the FARTHER of the boundary and the 5m
                # swing) and said the backstop followed; it did not - this block still read
                # `underlying_stop`, the entry boundary, with no band. QQQ 2026-10-15 ddeb0fab:
                # line 721.15 logged 09:54, exited here 10:00 on a 1m close of 717.03 vs 717.01
                # (-148) with _runaway_thesis_exits having HELD it the same tick. Same line,
                # same mode rule (log/off = the boundary), read from the store each call.
                stop_level = float(self._hunt_line(record, direction, stop_level) or stop_level)
            if stop_level > 0:
                last_close = float(df_1m.iloc[_closed_pos(df_1m, now_et())]["close"])   # r44 (BAR.1)
                if direction == "long" and last_close < stop_level:
                    decision.should_exit = True
                    decision.exit_reason = (
                        f"orb_structure_stop: 1m close {last_close:.2f} "
                        f"below impulsive-candle low {stop_level:.2f}"
                    )
                    logger.info(
                        f"ORB STOP: {trade_id[:8]} 1m close={last_close:.2f} "
                        f"< impulsive_low={stop_level:.2f} \u2014 origin violated"
                    )
                    return decision
                elif direction == "short" and last_close > stop_level:
                    decision.should_exit = True
                    decision.exit_reason = (
                        f"orb_structure_stop: 1m close {last_close:.2f} "
                        f"above impulsive-candle high {stop_level:.2f}"
                    )
                    logger.info(
                        f"ORB STOP: {trade_id[:8]} 1m close={last_close:.2f} "
                        f"> impulsive_high={stop_level:.2f} \u2014 origin violated"
                    )
                    return decision

        # 2b. THETA BLEED \u2014 profitable but time is about to eat the gain
        if self._theta_bleed(record, current_premium, pnl_pct):
            decision.should_exit = True
            decision.exit_reason = f"theta_bleed pnl={pnl_pct:.1%}"
            return decision
        # 3. PAST 100% TP \u2014 switch to tightened FVG-aware trail, no hard exit
        if current_premium >= target:
            if not self._post_target_trail.get(trade_id, False):
                self._post_target_trail[trade_id] = True
                logger.info(
                    f"ORB TARGET REACHED (no hard exit): {trade_id[:8]} "
                    f"pnl={pnl_pct:.1%} \u2014 switching to tightened FVG trail"
                )

            trail_stop = self._update_post_target_trail(
                trade_id, current_premium, record,
                self._fvg_frame(df_1m, df_5m), direction
            )
            if trail_stop is not None:
                if current_premium <= trail_stop:
                    decision.should_exit = True
                    decision.exit_reason = f"orb_fvg_trail_stop pnl={pnl_pct:.1%}"
                    return decision
                decision.new_trail_stop = trail_stop
            return decision

        # 4. TRAIL \u2014 below 100% TP: FVG-anchored once armed (+20%), plus the
        #    50% % trail; the higher of the two governs.
        if pnl_pct >= FVG_TRAIL_ARM_PCT:
            self._update_fvg_trail(trade_id, current_premium, record,
                                   self._fvg_frame(df_1m, df_5m), direction)
        trail_stop = self._update_trail(
            trade_id, current_premium, entry_prem, trail_act,
            record.get("stop_premium", 0.0) or entry_prem * (1 - MAX_LOSS_PCT),
            structure_trail=_is_structure_trail(record)
        )
        trail_stop = self._trail_stops.get(trade_id, trail_stop)
        if trail_stop is not None:
            if current_premium <= trail_stop:
                decision.should_exit = True
                decision.exit_reason = f"orb_trail_stop pnl={pnl_pct:.1%}"
                return decision
            decision.new_trail_stop = trail_stop

        return decision

    def _update_post_target_trail(self, trade_id: str, current_premium: float,
                                   record: TradeRecord,
                                   df_1m: Optional[pd.DataFrame],
                                   direction: str) -> Optional[float]:
        """
        Past 100% TP: trail tightens to track the nearest unfilled 1m FVG
        in the trade\'s favor, converted to an equivalent premium floor.
        Falls back to a tightened percentage trail (85% of current premium)
        if no usable FVG is found in the 1m data.
        """
        underlying_entry  = record.get("underlying_entry", 0.0)
        underlying_target = record.get("underlying_target", 0.0)
        entry_prem        = record["entry_premium"]

        fvg_floor_premium = None

        if df_1m is not None and underlying_entry > 0 and underlying_target > 0:
            current_underlying_move = abs(underlying_target - underlying_entry)
            fvg = _nearest_unfilled_fvg_in_favor(
                df_1m,
                current_price=underlying_target,
                direction=direction
            )
            if fvg is not None and current_underlying_move > 0:
                premium_per_point = (current_premium - entry_prem) / current_underlying_move \
                                    if current_underlying_move > 0 else 0
                if direction == "long":
                    underlying_floor = fvg.top
                else:
                    underlying_floor = fvg.bottom

                underlying_distance_from_entry = abs(underlying_floor - underlying_entry)
                fvg_floor_premium = entry_prem + (underlying_distance_from_entry * premium_per_point)

        pct_trail = current_premium * POST_TARGET_TRAIL_LOCK_PCT

        if fvg_floor_premium is not None:
            new_trail = max(fvg_floor_premium, pct_trail)
        else:
            new_trail = pct_trail
        # v3.8 CLAMP (same as _update_fvg_trail): the floor may never sit
        # tighter than FVG_FLOOR_MAX_LOCK_PCT of current premium.
        new_trail = min(new_trail, current_premium * FVG_FLOOR_MAX_LOCK_PCT)

        current_trail = self._trail_stops.get(trade_id, entry_prem)
        if new_trail > current_trail:
            self._trail_stops[trade_id] = new_trail
            logger.debug(
                f"ORB post-target trail updated: {trade_id[:8]} "
                f"trail=${self._trail_stops[trade_id]:.2f} "
                f"(fvg_based={fvg_floor_premium is not None})"
            )

        return self._trail_stops.get(trade_id)

    # ─── Long-option theta protection + general FVG trail ─────────────────────
    # ── v4.12 (OTV4TEST r3) helpers ─────────────────────────────────────
    @staticmethod
    def _entry_epoch(record) -> float:
        try:
            from datetime import datetime as _dt
            raw = record.get("entry_time")
            if isinstance(raw, (int, float)):
                return float(raw)
            if raw:
                return _dt.fromisoformat(str(raw)).timestamp()
        except Exception:                                       # noqa: BLE001
            pass
        return 0.0

    _HUNT_CF_SAID: set = set()

    def _hunt_line(self, record, direction, boundary: float) -> float:
        """r285 (HUNT.8) — the Hunt's thesis line: the FARTHER of its entry boundary and
        the 5m swing (last 3 closed RTH 5m bars ended by the entry time). Read from the
        feed store each call, so a restart decides the same; anything unreadable or
        absent keeps the boundary. OT_HUNT_STOP5M=log records and keeps the boundary."""
        mode = getattr(_cfg, "HUNT_STOP5M_MODE", "trade")
        if mode == "off" or not boundary or direction not in ("long", "short"):
            return boundary
        sw = None
        try:
            from datetime import datetime as _dt
            from zoneinfo import ZoneInfo as _Z
            from strategy.breakout_plan import swing_5m_stop
            t0 = self._entry_epoch(record)
            if t0 > 0:
                day = _dt.fromtimestamp(t0, _Z("America/New_York")).date()
                sw = swing_5m_stop(str(record.get("symbol") or getattr(_cfg, "INSTRUMENT", "") or ""), day, int(t0 * 1000),
                                   "short" if direction == "short" else "long",
                                   int(getattr(_cfg, "BRK_STOP5M_BARS", 3)))
        except Exception as exc:                                # noqa: BLE001
            sw = f"unreadable ({type(exc).__name__}: {exc})"
        line = boundary
        if isinstance(sw, float):
            line = max(boundary, sw) if direction == "short" else min(boundary, sw)
        used = line if mode == "trade" else boundary
        self._hunt_cf(record, {"event": "line", "mode": mode, "boundary": boundary,
                               "stop_5m": sw if isinstance(sw, float) else None,
                               "note": sw if isinstance(sw, str) else "", "line_used": used})
        return used

    def _hunt_cf(self, record, row: dict) -> None:
        """Once per (trade, event) per process: data/counterfactual/hunt_stop.jsonl."""
        tid = str(record.get("trade_id", "") or "")
        key = (tid, row.get("event"))
        if not tid or key in ExitEngine._HUNT_CF_SAID:
            return
        ExitEngine._HUNT_CF_SAID.add(key)
        try:
            import json as _json, os as _os, time as _time
            d = _os.environ.get("OT_COUNTERFACTUAL_DIR") or _os.path.join(
                _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "data", "counterfactual")
            _os.makedirs(d, exist_ok=True)
            out = {"ts_epoch": _time.time(), "trade_id": tid, "symbol": record.get("symbol"),
                   "rule": "hunt_stop_5m", "direction": record.get("direction"), **row}
            with open(_os.path.join(d, "hunt_stop.jsonl"), "a") as fh:
                fh.write(_json.dumps(out) + "\n")
            if row.get("event") == "line":
                logger.info("[hunt] %s thesis line %.2f (boundary %.2f, 5m %s, OT_HUNT_STOP5M=%s)",
                            tid[:8], row["line_used"], row["boundary"],
                            "-" if row.get("stop_5m") is None else f"{row['stop_5m']:.2f}", row.get("mode"))
        except Exception as exc:                                # noqa: BLE001
            logger.warning("[hunt] stop counterfactual row NOT written for %s: %s", tid[:8], exc)

    def _hunt_at_target(self, record, df_1m) -> str:
        """The hunt's own take-off: the closed bar WICKED its target level with
        the close short of it -> off (the reversal is the sweep's trade, and
        the grant is written). A close BEYOND the target = accepted: hold on
        the runaway's exits (nothing returned here)."""
        try:
            tgt = float(record.get("underlying_target") or 0.0)
            if tgt <= 0 or df_1m is None or len(df_1m) < 2:
                return ""
            _pos = _closed_pos(df_1m, now_et())                    # r44 (BAR.1): by time, was iloc[-2]
            bar = df_1m.iloc[_pos]
            # r52 (HUNT.15) — only a bar the trade lived through: one that ended at or before the entry is history
            _t0 = self._entry_epoch(record)
            _s0 = _bar_epoch(df_1m.index[_pos])                   # naive index = ET, as closed_pos reads it
            if _t0 > 0 and _s0 is not None and _s0 + 60.0 <= _t0:
                return ""
            hi, lo, close = float(bar["high"]), float(bar["low"]), float(bar["close"])
            d = str(record.get("direction") or "")
            wicked = (hi >= tgt and close < tgt) if d == "long" else (lo <= tgt and close > tgt)
            if wicked:
                return (f"hunt_target_wicked: target {tgt:.2f} reached on a wick, close {close:.2f} "
                        f"— off")
        except Exception as exc:                                # noqa: BLE001
            logger.debug("hunt target read failed: %s", exc)
        return ""

    def _rejected_handoff(self, record, direction) -> str:
        """A pool on the trade's side, beyond the entry, REJECTED on a close
        since entry (derived/levels v4.1). Returns the exit reason or ""."""
        try:
            from data.derived_store import get_derived_store
            store = get_derived_store()
            if store is None:
                return ""
            import config as _cfg
            sym = str(getattr(_cfg, "INSTRUMENT", "") or "")   # the level engine's symbol
            kind = "resistance" if direction == "long" else "support"
            # 🔴 r317 (STALE.1, D1) — "since entry" needs an entry. 0.0 would ask for EVERY rejection ever written.
            since = self._entry_epoch(record)
            if since <= 0:
                _tid = record.get("trade_id")
                if _tid not in _HANDOFF_NO_ENTRY_SAID:
                    _HANDOFF_NO_ENTRY_SAID.add(_tid)
                    logger.warning("[exit] %s: entry_time %r unreadable - no rejected-pool handoff for this "
                                   "trade (STALE.1)", _tid, record.get("entry_time"))
                return ""
            r = store.latest_rejection(sym, since, kind=kind)
            if not r:
                return ""
            entry = float(record.get("underlying_entry") or 0.0)
            lvl = float(r.get("price") or 0.0)
            beyond = (lvl > entry) if direction == "long" else (lvl < entry)
            if not beyond:
                return ""
            return (f"handoff: pool {lvl:.2f} ({r.get('provenance')}) REJECTED on close "
                    f"({r.get('depth')} pierce {float(r.get('pierce_pct') or 0) * 100:.2f}%, "
                    f"bar {r.get('bar_ts')}) — the move reversed at the pool: exit (the 09-08 handoff)")   # r222 (LABEL.2): was "— sweep owns it"
        except Exception as exc:                                # noqa: BLE001
            logger.debug("handoff read failed: %s", exc)
            return ""

    # ══ r190 (STRUCTURE.1) — THE RUNAWAY'S STRUCTURE LINE, ITS -35% FLOOR, AND THE RECORDED OLD RULES ══════════
    _RW_CF_SAID: set = set()
    _RW_SAID: set = set()

    def _rw_cf(self, record, row: dict) -> None:
        """RECORD ONLY, once per (trade, event) per process: data/counterfactual/runaway_structure.jsonl plus one
        greppable "[rw-struct] CF" log line. Never raises."""
        tid = str(record.get("trade_id", "") or "")
        key = (tid, row.get("event"))
        if not tid or key in ExitEngine._RW_CF_SAID:
            return
        ExitEngine._RW_CF_SAID.add(key)
        try:
            import json as _json, os as _os
            d = _os.environ.get("OT_COUNTERFACTUAL_DIR") or _os.path.join(
                _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "data", "counterfactual")
            _os.makedirs(d, exist_ok=True)
            out = {"ts_epoch": _epoch_now(), "trade_id": tid, "symbol": record.get("symbol"),
                   "rule": "runaway_structure", "direction": record.get("direction"),
                   "entry_premium": record.get("entry_premium"), **row}
            with open(_os.path.join(d, "runaway_structure.jsonl"), "a") as fh:
                fh.write(_json.dumps(out, default=str) + "\n")
            _te = row.get("ts_event")
            _ts = (datetime.fromtimestamp(float(_te), _ET).strftime("%H:%M:%S") if _te else "-")
            logger.info("[rw-struct] CF %s %s %s at %s price=%s mark=%s%s", tid[:8], record.get("symbol"),
                        row.get("event"), _ts, row.get("price"), row.get("mark"),
                        f" line={row['line']}" if row.get("line") is not None else "")
        except Exception as exc:                                # noqa: BLE001
            logger.warning("[rw-struct] counterfactual row NOT written for %s: %s", tid[:8], exc)

    def runaway_structure_pass(self, record, df_1m=None, current_premium=None) -> None:
        """r190 — once per pass for a RunawayContinuation record, before any exit is decided: the -35% floor becomes
        the record's stop_premium (persisted; the -20% it replaces is kept as _rw_struct["stop_old"]), and the
        premium-side old rules are recorded (old -20% stop, the -35%-only control). Idempotent; never raises."""
        if str(record.get("strategy") or "") != "RunawayContinuation":
            return
        try:
            entry = float(record.get("entry_premium") or 0.0)
            if entry <= 0:
                return
            fl = _RS.floor_premium(entry)
            st = record.get("_rw_struct")
            if not isinstance(st, dict) or "floor" not in st:
                old = float(record.get("stop_premium") or 0.0)
                if old <= fl + 1e-9:                    # a reloaded row already floored (or none): the -20% it had
                    old = round(entry * (1.0 - _RS.OLD_STOP_PCT), 4)
                st = dict(st or {}, floor=fl, stop_old=old)
                record["_rw_struct"] = st
            if abs(float(record.get("stop_premium") or 0.0) - fl) > 1e-9:
                record["stop_premium"] = fl
                try:
                    self._trade_logger.update_fields(record["trade_id"], stop_premium=fl)
                except Exception as exc:                        # noqa: BLE001
                    logger.warning("[rw-struct] floor not persisted for %s: %s", str(record.get("trade_id"))[:8], exc)
                logger.info("[rw-struct] %s %s floor -%d%% = %.2f (was the -20%% stop %.2f; entry %.2f)",
                            str(record.get("trade_id"))[:8], record.get("symbol"), round(_RS.FLOOR_PCT * 100), fl,
                            st["stop_old"], entry)
            p = float(current_premium) if current_premium is not None else None
            if p is not None and p > 0:
                _seed = 0.0
                if st.get("peak") is None:                # a reloaded row: the peak it already carries
                    _seed = max(float(record.get("max_premium_seen") or 0.0), float(record.get("mfe_premium") or 0.0))
                st["peak"] = max(float(st.get("peak") or 0.0), entry, p, _seed)
                now = _bar_epoch(now_et())
                if p <= float(st["stop_old"]):
                    self._rw_cf(record, {"event": "old_stop20_would_exit", "ts_event": now, "mark": p,
                                         "price": record.get("current_price"), "line": st["stop_old"]})
                if p <= fl:
                    self._rw_cf(record, {"event": "nofvg_ctrl_floor35_would_exit", "ts_event": now, "mark": p,
                                         "price": record.get("current_price"), "line": fl})
            if df_1m is not None and not st.get("said_entry"):
                self._runaway_structure(record, current_premium, df_1m)
        except Exception as exc:                                # noqa: BLE001
            logger.warning("[rw-struct] pass failed for %s: %s", str(record.get("trade_id"))[:8], exc)

    def _runaway_profit_lock(self, record, current_premium) -> str:
        """r190 (amendment 3) — the premium profit lock on the LIVE mark: armed once the peak mark since entry is
        >= +PROFIT_LOCK_ARM over the entry fill; floor = entry + PROFIT_LOCK_KEEP x (peak - entry), rising only. A mark
        at or below it exits as runaway_profit_lock (posted at the mark, latched by r189) when the winner mode has it
        on, else the would-exit is RECORDED. Logs the arm and each rise. Never raises."""
        try:
            entry = float(record.get("entry_premium") or 0.0)
            p = float(current_premium or 0.0)
            st = record.get("_rw_struct")
            if entry <= 0 or p <= 0 or not isinstance(st, dict):
                return ""
            peak = max(float(st.get("peak") or 0.0), entry, p)
            st["peak"] = peak
            lock = _RS.profit_lock(entry, peak)
            if lock is None:
                return ""
            tid = str(record.get("trade_id", "") or "")[:8]
            old = st.get("lock")
            if old is None:
                logger.info("[rw-struct] %s %s profit lock ARMED: peak %.2f >= +%d%% of %.2f -> lock %.2f",
                            tid, record.get("symbol"), peak, round(_RS.PROFIT_LOCK_ARM * 100), entry, lock)
            elif lock > float(old) + 1e-9:
                logger.info("[rw-struct] %s %s profit lock %.2f -> %.2f (peak %.2f)", tid, record.get("symbol"),
                            float(old), lock, peak)
            st["lock"] = lock = max(lock, float(old or 0.0))
            if p <= lock:
                reason = (f"runaway_profit_lock: mark {p:.2f} <= lock {lock:.2f} (peak {peak:.2f}, entry {entry:.2f}, "
                          f"keep {_RS.PROFIT_LOCK_KEEP:.0%})")
                if _RS.winner_active()[1]:
                    return reason
                self._rw_cf(record, {"event": "profit_lock_would_exit", "ts_event": _bar_epoch(now_et()), "mark": p,
                                     "price": record.get("current_price"), "line": lock})
        except Exception as exc:                                # noqa: BLE001
            logger.warning("[rw-struct] profit lock read failed for %s: %s", str(record.get("trade_id"))[:8], exc)
        return ""

    def _runaway_structure(self, record, current_premium, df_1m, now=None) -> str:
        """r190 — the acting structure exit reason, or "". Logs the entry line once, each line move once, a 1m close
        inside the gap once per minute, and records every variant's would-exit. Never raises ("" on any failure:
        the -35% floor still covers the trade)."""
        try:
            if df_1m is None or len(df_1m) < 2:
                return ""
            te = self._entry_epoch(record)
            t = _bar_epoch(now if now is not None else now_et())
            r = _RS.read(df_1m, record, t, te)
            if r is None:
                return ""
            st = record.get("_rw_struct")
            if not isinstance(st, dict):
                st = {}
                record["_rw_struct"] = st
            tid = str(record.get("trade_id", "") or "")
            sym = record.get("symbol")
            act, mid = r["act"], r["mid"]
            hh = _RS._hhmm
            if not st.get("said_entry"):
                st["said_entry"] = True
                g0 = act["gap0"]
                px = _RS.px
                lvl = (f"5m FVG {px(min(g0['near'], g0['far']))}-{px(max(g0['near'], g0['far']))} "
                       f"(c3 {hh(g0['c3_end'] - _RS.STRUCT_TF_MIN + 1)}) far edge {px(act['line0'])}"
                       if g0 else f"no 5m FVG at entry: ORB edge {px(act['line0'])}")
                c2 = r["r2t1"]["gap"]
                ctl = (f"R2_T1 control 1m FVG {px(min(c2['near'], c2['far']))}-{px(max(c2['near'], c2['far']))} "
                       f"CE {px(c2['ce'])}" if c2 else "R2_T1 control: no 1m FVG (study: old exits)")
                logger.info("[rw-struct] ENTRY %s %s %s: line %s; exit = a completed 5m close beyond it; floor -%d%% "
                            "= %.2f; ratchet %s (recorded BE lock at %s); %s", tid[:8], sym, record.get("direction"), lvl,
                            round(_RS.FLOOR_PCT * 100), _RS.floor_premium(float(record.get("entry_premium") or 0)),
                            ("ON (winner mode %s)" % _RS.WINNER_MODE) if _RS.RATCHET_ENABLED else "recorded only",
                            px(act["be_level"]), ctl)
            for mv in act["moves"]:
                k = (tid, "move", mv[0], round(mv[2], 4))
                if k not in ExitEngine._RW_SAID:
                    ExitEngine._RW_SAID.add(k)
                    logger.info("[rw-struct] %s %s line %s -> %s at %s (%s)", tid[:8], sym, _RS.px(mv[1]),
                                _RS.px(mv[2]), hh(mv[0] + 1), mv[3])
            # holding: the newest closed 1m bar closed inside the gap (once per minute)
            g = act["gap"]
            lm = r["last_min"]
            if g is not None and lm >= r["m_entry"]:
                c1m = r["B"][lm][3]
                lo_, hi_ = min(g["near"], g["far"]), max(g["near"], g["far"])
                k = (tid, "hold", lm)
                if lo_ <= c1m <= hi_ and k not in ExitEngine._RW_SAID:
                    ExitEngine._RW_SAID.add(k)
                    logger.info("[rw-struct] %s %s holding: inside 5m FVG %s-%s, line %s, 1m close %s (%s)",
                                tid[:8], sym, _RS.px(lo_), _RS.px(hi_), _RS.px(act["line"]), _RS.px(c1m), hh(lm))
            # RECORD ONLY — every variant's would-exit, stamped at its bar's end
            for name, w in (("base_struct_would_exit", r["base"]), ("fvg_ratchet_would_exit", r["fvg_ratchet"]),
                            ("be_lock_would_exit", r["be_lock"]), ("swing5_would_exit", r["swing5"])):
                if w["exit"]:
                    m, c, line, src = w["exit"]
                    self._rw_cf(record, {"event": name, "ts_event": _RS.bar_end_epoch(mid, m), "price": c,
                                         "line": line, "source": src, "mark": current_premium})
            c2 = r["r2t1"]
            if c2["gap"] is None:
                self._rw_cf(record, {"event": "r2t1_no_fvg", "ts_event": te, "price": None, "mark": None})
            elif c2["exit"]:
                self._rw_cf(record, {"event": "r2t1_ce_would_exit", "ts_event": _RS.bar_end_epoch(mid, c2["exit"][0]),
                                     "price": c2["exit"][1], "line": c2["gap"]["ce"], "mark": current_premium})
            if act["exit"]:
                return _RS.exit_label(act["exit"])
        except Exception as exc:                                # noqa: BLE001
            logger.warning("[rw-struct] structure read failed for %s: %s", str(record.get("trade_id"))[:8], exc)
        return ""

    def _runaway_thesis_exits(self, record, direction, current_premium, entry_prem,
                              pnl_pct, df_1m) -> str:
        """THESIS DEAD → FIZZLE, in that order. Returns the reason or ""."""
        if df_1m is None or len(df_1m) < 2:
            return ""
        try:
            hi = float(record.get("orb_range_high") or 0.0)
            lo = float(record.get("orb_range_low") or 0.0)
            if hi <= 0 or lo <= 0 or hi <= lo:
                return ""
            width = hi - lo
            tp50 = hi + width / 2 if direction == "long" else lo - width / 2
            _hunt_old = None
            if record.get("strategy") == "LiquidityHunt":
                # r12 — the hunt's thesis line is its ENTRY BOUNDARY (A1: the range
                # edge it broke; A2: the far boundary it re-entered), carried in
                # underlying_stop. The 50% level means nothing to it.
                tp50 = float(record.get("underlying_stop") or 0.0) or tp50
                # r285 (HUNT.8) — and no nearer than the 5m swing as of entry.
                _hunt_old = tp50
                tp50 = self._hunt_line(record, direction, tp50)
            _now_c = now_et()                                   # r44 (BAR.1): one clock for both reads
            last_close = float(df_1m.iloc[_closed_pos(df_1m, _now_c)]["close"])
            # ══ r44 — THE LINE HAS A WIDTH, BECAUSE THE LEVEL DOES ═══════════
            # 🔴 THIS TEST HAD ZERO TOLERANCE AND IT COST A 2.68 POINT MOVE.
            # 2026-09-18: the hunt's line was 718.50, the 09:52 bar closed
            # 718.57 — SEVEN CENTS — and the thesis was declared dead at
            # 09:53:31. Price then fell to 715.89. The trade was directionally
            # right and was stopped by an overshoot SMALLER THAN ONE TYPICAL
            # BAR'S WICK (median 1m wick on this instrument: 0.078).
            # 🔑 THE BAND IS THE LEVEL'S OWN PRECISION, NOT A FUDGE. A line
            # derived from a session extreme is exact to about one bar of
            # noise; asserting it to the cent asserts a precision the level
            # never had. This is r39's zone reasoning one timeframe down — and
            # like the zone width it is MEASURED from the instrument's own
            # tape, never a fixed cent amount, because a constant that suits
            # QQQ is wrong on MU by four-fold.
            band = 0.0
            try:
                _w = df_1m.tail(THESIS_BAND_LOOKBACK)
                _bh = _w[["open", "close"]].max(axis=1)
                _bl = _w[["open", "close"]].min(axis=1)
                _wick = (_w["high"] - _bh).combine(_bl - _w["low"], max)
                band = float(_wick.median()) * THESIS_BAND_WICKS
            except Exception as exc:                            # noqa: BLE001
                # ⚠️ NO BAND IS THE OLD BEHAVIOUR, and it FAILS TIGHT rather
                # than wide: an unmeasurable tape exits sooner, never later.
                logger.debug("thesis band unmeasurable, using 0: %s", exc)
                band = 0.0
            lost = (last_close < tp50 - band if direction == "long"
                    else last_close > tp50 + band)
            if _hunt_old is not None and not lost and _hunt_old != tp50:
                _old_lost = (last_close < _hunt_old - band if direction == "long"
                             else last_close > _hunt_old + band)
                if _old_lost:
                    self._hunt_cf(record, {"event": "old_line_would_exit", "line_old": _hunt_old,
                                           "line_used": tp50, "last_close": last_close, "band": band,
                                           "mark": current_premium, "entry_premium": entry_prem})
            if lost and record.get("strategy") == "RunawayContinuation":
                # r190 (STRUCTURE.1) — RECORDED, NEVER ACTED ON: a 1m close never exits the Runaway. As in the sealed
                # study (its thesis wrapper returned ""), fizzle is not read on this pass.
                self._rw_cf(record, {"event": "old_thesis_dead_would_exit", "ts_event": _bar_epoch(_now_c),
                                     "price": last_close, "line": tp50, "band": band, "mark": current_premium})
                return ""
            if lost:
                # ⚠️ THE LABEL NAMES THE STRATEGY IT FIRED FOR. "runaway_thesis_dead"
                # on a LiquidityHunt row cost a wrong diagnosis on 2026-09-18:
                # the line used IS the hunt's own boundary (above), but the
                # reason string said another strategy had killed it.
                _who = ("hunt_thesis_dead" if record.get("strategy") == "LiquidityHunt"
                        else "runaway_thesis_dead")
                return (f"{_who}: 1m close {last_close:.2f} back through "
                        f"{tp50:.2f} (band {band:.3f})")
            # ── fizzle, on the bars since entry ──
            t0 = self._entry_epoch(record)
            bars = _closed_part(df_1m, _now_c)                  # r44 (BAR.1): by time, was iloc[:-1]
            # 🔴 r124 (AM.13) — "SINCE ENTRY" NEEDS AN ENTRY. An unreadable entry_time (t0 0.0) or a filter that
            # raised used to fall through to EVERY closed bar of the day, pre-entry bars included. Now fizzle is
            # skipped for the trade and says so once; the thesis line above and the backstop below still run.
            _skip = ""
            if t0 <= 0:
                _skip = f"entry_time {record.get('entry_time')!r} unreadable"
            else:
                try:
                    bars = bars[bars.index.map(lambda x: x.timestamp()) >= t0]
                except Exception as exc:                        # noqa: BLE001
                    _skip = f"since-entry bar filter failed ({type(exc).__name__}: {exc})"
            if _skip:
                _skip = f"fizzle SKIPPED: {_skip}"
                _fizzle_say(record, "skip", _skip)
                bars = bars.iloc[0:0]
            n = len(bars)
            events, dials = [], []
            if n >= 4:
                highs = bars["high"].astype(float); lows = bars["low"].astype(float)
                closes = bars["close"].astype(float)
                # EVENT: higher-low broken (short: lower-high broken)
                if direction == "long":
                    pull = lows.iloc[:-1].rolling(3).min().dropna()
                    if len(pull) and closes.iloc[-1] < float(pull.iloc[-1]):
                        events.append(f"higher_low_broken {closes.iloc[-1]:.2f}<{float(pull.iloc[-1]):.2f}")
                else:
                    pull = highs.iloc[:-1].rolling(3).max().dropna()
                    if len(pull) and closes.iloc[-1] > float(pull.iloc[-1]):
                        events.append(f"lower_high_broken {closes.iloc[-1]:.2f}>{float(pull.iloc[-1]):.2f}")
                # EVENT: VWAP recrossed (only when the frame carries volume)
                if "volume" in bars.columns:
                    v = bars["volume"].astype(float)
                    if float(v.sum()) > 0:
                        # r221 — NOT the session VWAP. This is a volume-weighted mean of the
                        # closes in the bars handed to this evaluator (since entry). The session
                        # VWAP is derived.anchors.vwap_now(). The event label is unchanged.
                        entry_vwap = float((closes * v).sum() / v.sum())
                        if (direction == "long" and closes.iloc[-1] < entry_vwap) or \
                           (direction == "short" and closes.iloc[-1] > entry_vwap):
                            events.append(f"vwap_recross {closes.iloc[-1]:.2f} vs {entry_vwap:.2f}")
                # DIAL: acceptance decaying
                try:
                    from analysis.trend_strength import measure
                    ts = measure(bars, direction, min_bars=4)
                    ad, ar = getattr(ts, "acc_delta", None), getattr(ts, "acc_recent", None)
                    if ad is not None and ar is not None and ad < 0 and ar < 0.5:
                        dials.append(f"acceptance_decay delta={ad:.2f} recent={ar:.2f}")
                except Exception as exc:                        # noqa: BLE001
                    # r124 (AM.14) — measure() is built never to raise, so any exception is unexpected. The dial
                    # is still dropped (unchanged), but no longer silently.
                    _skip = f"acceptance_decay unreadable ({type(exc).__name__}: {exc})"
                    _fizzle_say(record, "dial", _skip)
                # DIAL: range contracting against the first bars since entry
                rng = (highs - lows)
                k = min(3, n // 2)
                if k >= 2 and float(rng.iloc[:k].mean()) > 0:
                    ratio = float(rng.iloc[-k:].mean()) / float(rng.iloc[:k].mean())
                    if ratio < 0.5:
                        dials.append(f"range_contraction {ratio:.2f}x")
                # DIAL: premium diverging from the underlying
                peak = max(float(record.get("_rw_peak_premium") or 0.0), float(current_premium))
                record["_rw_peak_premium"] = peak
                recent_hi = float(highs.iloc[-3:].max()) if direction == "long" else float(lows.iloc[-3:].min())
                prior = float(highs.iloc[:-3].max()) if direction == "long" else float(lows.iloc[:-3].min())
                new_underlying_extreme = (recent_hi > prior) if direction == "long" else (recent_hi < prior)
                if peak > 0 and new_underlying_extreme and current_premium < peak * 0.9:
                    dials.append(f"premium_divergence {current_premium:.2f} vs peak {peak:.2f}")
            record["_fizzle_read"] = f"events={events} dials={dials}" + (f" note={_skip}" if _skip else "")
            if len(events) >= 2 or (len(events) >= 1 and len(dials) >= 1):
                # r285 (HUNT.8) — a Hunt held on its 5m line is not cut by a 1m fizzle read
                # (10-14: the fizzle fires on the same 1m bounce the 5m line holds through).
                # Recorded once as what the old rule would have done.
                if (_hunt_old is not None and getattr(_cfg, "HUNT_STOP5M_MODE", "trade") == "trade"
                        and tp50 != _hunt_old):
                    self._hunt_cf(record, {"event": "fizzle_would_exit", "why": "; ".join(events + dials),
                                           "last_close": last_close, "line_used": tp50,
                                           "mark": current_premium, "entry_premium": entry_prem})
                else:
                    return f"runaway_fizzle: {'; '.join(events + dials)}"
            # ── structure backstop: a close back through the boundary ──
            boundary = hi if direction == "long" else lo
            if record.get("strategy") == "LiquidityHunt":
                boundary = float(record.get("underlying_stop") or 0.0) or boundary   # r12: its entry boundary
                if _hunt_old is not None:
                    boundary = tp50          # r285 (HUNT.8): the same line the thesis test used
            crossed = last_close < boundary if direction == "long" else last_close > boundary
            if crossed and record.get("strategy") == "RunawayContinuation":
                # r190 (STRUCTURE.1) — recorded only: the 1m backstop never exits the Runaway
                self._rw_cf(record, {"event": "old_backstop_would_exit", "ts_event": _bar_epoch(_now_c),
                                     "price": last_close, "line": boundary, "mark": current_premium})
                crossed = False
            if crossed:
                return (f"runaway_backstop: 1m close {last_close:.2f} through the ORB boundary "
                        f"{boundary:.2f}")
        except Exception as exc:                                # noqa: BLE001
            logger.warning("runaway thesis read failed: %s", exc)
        return ""

    def _final_form_floor(self, record, current_premium) -> str:
        """Rolled structure: exit when the GROUP's cost to close has grown
        TENT_FLOOR_PCT from the as-formed basis. Returns the reason or ""."""
        try:
            grp = record.get("final_form_group")
            basis = float(record.get("final_form_basis") or 0.0)
            if not grp or basis <= 0:
                return ""
            from config import TENT_FLOOR_PCT
            from database.trade_logger import get_trade_logger
            tl = get_trade_logger()
            total = float(current_premium or 0.0)
            if tl is not None:
                for t in tl.get_open_trades():
                    if t.get("final_form_group") == grp and t.get("trade_id") != record.get("trade_id"):
                        total += float(t.get("current_premium") or t.get("entry_premium") or 0.0)
            if total >= basis * (1.0 + TENT_FLOOR_PCT):
                return (f"final_form_floor: structure costs {total:.2f} to close vs basis "
                        f"{basis:.2f} as formed (+{TENT_FLOOR_PCT:.0%}) — the premise has gone "
                        f"wrong; out together")
        except Exception as exc:                                # noqa: BLE001
            logger.debug("final-form read failed: %s", exc)
        return ""

    def _theta_bleed(self, record: TradeRecord, current_premium: float,
                     pnl_pct: float) -> bool:
        """True only when a long has EARNED a real, sub-trail gain that time
        decay is now projected to erase — AND has been given room to develop
        first. Four gates (see v1.5 header) bound what was previously a
        first-green-tick guillotine:
          (1) GAIN FLOOR    — skip a trivial winner (< THETA_MIN_GAIN_PCT).
          (2) TRAIL CEILING — once up >= FVG_TRAIL_ARM_PCT the trail owns the
                              trade; theta stays silent so trends run.
          (3) MIN HOLD      — a THETA_MIN_HOLD_MIN blackout after entry lets the
                              move develop before the clock can cut it.
          (4) DECAY vs GAIN — only then, if projected decay over the lookahead
                              erases the gain, exit. Theta is $/share/CALENDAR
                              day, so scale the lookahead by 1440 min/day.
        Active window: held >= THETA_MIN_HOLD_MIN AND gain in
        [THETA_MIN_GAIN_PCT, FVG_TRAIL_ARM_PCT) AND stalling to theta."""
        # (1) gain floor — a tiny green is not worth protecting
        if pnl_pct < THETA_MIN_GAIN_PCT:
            return False
        # (2) trail ceiling — a running trade belongs to the trail, not theta
        if pnl_pct >= FVG_TRAIL_ARM_PCT:
            return False
        # (3) min-hold blackout — give the move room before the clock can cut it
        entry_time = record.get("entry_time")
        if not entry_time:
            return False                       # can't verify hold ⇒ don't cut
        entry_dt = entry_time if isinstance(entry_time, datetime) else None
        if entry_dt is None:
            try:
                entry_dt = datetime.fromisoformat(str(entry_time))
            except ValueError:
                return False
        if minutes_since(entry_dt) < THETA_MIN_HOLD_MIN:
            return False
        # (4) projected decay vs current gain
        theta = abs(float(record.get("current_theta", 0.0) or 0.0))  # $/share/CAL day
        if theta <= 0:
            return False
        gain_per_share = current_premium - record["entry_premium"]
        if gain_per_share <= 0:
            return False
        proj_decay = theta * (THETA_LOOKAHEAD_MIN / MINUTES_PER_CALENDAR_DAY)
        return proj_decay >= gain_per_share

    def _update_fvg_trail(self, trade_id: str, current_premium: float,
                          record: TradeRecord, df_1m: Optional[pd.DataFrame],
                          direction: str) -> Optional[float]:
        """FVG-anchored trailing stop for a long, armed once profitable. The
        stop parks at the FAR edge of the nearest unfilled in-favor 1m FVG
        (converted to an equivalent premium floor) so the trade has room to pull
        back INTO the gap for continuation; only a move beyond the gap exits.
        Falls back to a % lock of current premium when no usable FVG exists.
        Writes to the shared _trail_stops (highest trail wins)."""
        entry_prem       = record["entry_premium"]
        underlying_entry = record.get("underlying_entry", 0.0)
        fvg_floor_premium = None

        if df_1m is not None and len(df_1m) > 0 and underlying_entry > 0:
            cur_under = float(df_1m["close"].iloc[-1])
            move_from_entry = abs(cur_under - underlying_entry)
            fvg = _nearest_unfilled_fvg_in_favor(df_1m, current_price=cur_under,
                                                 direction=direction)
            if fvg is not None and move_from_entry > 0:
                premium_per_point = (current_premium - entry_prem) / move_from_entry
                # FAR edge → room to wick INTO the gap before exiting
                underlying_floor = fvg.bottom if direction == "long" else fvg.top
                dist = abs(underlying_floor - underlying_entry)
                fvg_floor_premium = entry_prem + dist * premium_per_point

        # r44 — was `current_premium * FVG_TRAIL_LOCK_PCT`. Same defect, same fix:
        # a fraction of the GAIN, floored at entry.
        pct_trail = _gain_floor(entry_prem, current_premium, TRAIL_GAIN_LOCK)
        new_trail = max(fvg_floor_premium, pct_trail) if fvg_floor_premium is not None else pct_trail
        # v3.8 CLAMP: an FVG hugging price must not turn the leash into a
        # tripwire — the floor may never sit tighter than
        # FVG_FLOOR_MAX_LOCK_PCT of current premium.
        new_trail = min(new_trail, current_premium * FVG_FLOOR_MAX_LOCK_PCT)

        current_trail = self._trail_stops.get(trade_id, entry_prem)
        if new_trail > current_trail:
            self._trail_stops[trade_id] = new_trail
            logger.debug(
                f"FVG trail: {trade_id[:8]} trail=${self._trail_stops[trade_id]:.2f} "
                f"(fvg_based={fvg_floor_premium is not None})"
            )
        return self._trail_stops.get(trade_id)

    # ─── Sweep Reversal Exit ──────────────────────────────────────────────────

    def _evaluate_sweep(self, record: TradeRecord,
                         current_premium: float,
                         df_1m: Optional[pd.DataFrame],
                         df_5m: Optional[pd.DataFrame] = None) -> ExitDecision:
        """
        Sweep reversal exit logic:
        - Hard stop: 25% premium loss
        - BOS: 1-min break of structure against position
        - TP: 100% of premium
        - Trail: activates at 50% TP
        """
        decision   = ExitDecision()
        trade_id   = record["trade_id"]
        entry_prem = record["entry_premium"]
        stop_prem  = record["stop_premium"]
        target     = record["target_premium"]
        trail_act  = record["trail_activation"]
        direction  = record.get("direction", "long")

        pnl_pct = (current_premium - entry_prem) / entry_prem if entry_prem > 0 else 0
        pnl_usd = (current_premium - entry_prem) * record["contracts"] * CONTRACT_MULTIPLIER
        decision.current_pnl_pct = pnl_pct
        decision.current_pnl_usd = pnl_usd

        # 1. HARD CLOSE
        if _eod_due(record):                                   # r149: per-position EOD clock
            decision.should_exit = True
            decision.exit_reason = _eod_label(record)
            return decision

        # 2. HARD STOP
        if current_premium <= stop_prem:
            decision.should_exit = True
            decision.exit_reason = f"stop_hit pnl={pnl_pct:.1%}"
            return decision

        # 2b. r54 (BRK.16) — A BREAKOUT'S TRAIL ARMS AT 0.5W. Until then the trail (5), its FVG lock and the
        #     post-target runner trail (3) are inert; every other strategy is armed as before.
        _armed = True
        if str(record.get("strategy") or "") in BRK_TRAIL_ARM_STRATEGIES:
            _armed = self._breakout_trail_gate(record, current_premium, df_1m)

        # 3. TARGET — v3.8 RUNNER MODE (SWEEP_POST_TARGET_TRAIL, default on):
        #    sweeps get the same post-target treatment as ORB — no hard TP,
        #    the trade switches to the tightened FVG-aware trail and runs
        #    until the market takes some back. This was the ONE hard
        #    take-profit among directionals; env OT_SWEEP_POST_TARGET_TRAIL=
        #    False restores the +100% target_hit for A/B.
        if current_premium >= target:
            if not SWEEP_POST_TARGET_TRAIL:
                decision.should_exit = True
                decision.exit_reason = f"target_hit pnl={pnl_pct:.1%}"
                return decision
            if not self._post_target_trail.get(trade_id, False):
                self._post_target_trail[trade_id] = True
                logger.info(f"SWEEP TARGET REACHED (runner mode, no hard exit): "
                            f"{trade_id[:8]} pnl={pnl_pct:.1%}")
            trail_stop = self._update_post_target_trail(
                trade_id, current_premium, record,
                self._fvg_frame(df_1m, df_5m), direction
            ) if _armed else None                                # r54 (BRK.16)
            if trail_stop is not None:
                if current_premium <= trail_stop:
                    decision.should_exit = True
                    decision.exit_reason = f"post_target_trail pnl={pnl_pct:.1%}"
                    return decision
                decision.new_trail_stop = trail_stop
            return decision

        # 4. BOS EXIT \u2014 RETIRED (r167). Operator, 2026-08-27: *"The other
        #    variables for the other strategies were all good except for the
        #    BOS. I believe that one was overall a loser."* Measured: 34% /
        #    217 trades / -$7,085 with the largest single loss in the v3 book
        #    (TRADES.md). The tracker class stays for the counterfactual
        #    recorder; nothing here may close a trade on it.

        # 4b. THETA BLEED \u2014 profitable but time is about to eat the gain
        if self._theta_bleed(record, current_premium, pnl_pct):
            decision.should_exit = True
            decision.exit_reason = f"theta_bleed pnl={pnl_pct:.1%}"
            return decision

        # 5. TRAIL \u2014 FVG-anchored once armed (+20%), plus the 50% % trail; the
        #    higher of the two governs (both write to _trail_stops).
        #    r54 (BRK.16): an unarmed Breakout trail is skipped whole - no trail, no lock, nothing to hit.
        if not _armed:
            return decision
        if pnl_pct >= FVG_TRAIL_ARM_PCT:
            self._update_fvg_trail(trade_id, current_premium, record,
                                   self._fvg_frame(df_1m, df_5m), direction)
        trail_stop = self._update_trail(
            trade_id, current_premium, entry_prem, trail_act, stop_prem,
            structure_trail=_is_structure_trail(record)
        )
        trail_stop = self._trail_stops.get(trade_id, trail_stop)
        if trail_stop is not None:
            if current_premium <= trail_stop:
                decision.should_exit = True
                decision.exit_reason = f"trail_stop_hit pnl={pnl_pct:.1%}"
                return decision
            decision.new_trail_stop = trail_stop

        return decision

    # \u2500\u2500\u2500 Shared Helpers \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500

    def _condor_sibling_open(self, record, default: bool = True) -> bool:
        """True if the OPPOSITE side of this symbol's condor is also open.

        The user's deconfliction rule used as a STATE CHECK: one leg open =
        standalone (take-profit applies); both open = a real condor (hold for
        the roll — the only reason to close one is the roll). Needs no
        look-ahead; structure state is knowable at every instant.
        On any error, returns `default`. 🔴 CND.11 — the except returned True
        UNCONDITIONALLY and ignored `default`, so the stop path, which passes
        default=False precisely so an error leaves the 15% stop ARMED, got
        True instead: the stop was SUPPRESSED on a lone vertical whenever the
        probe failed — the stopless ride its own comment calls the worse loss.
        Found by OTV4TEST's audit (shared). True stays the default for a TP
        caller, where wrongly TPing a condor leg is the costlier mistake.
        """
        try:
            from database.trade_logger import get_trade_logger
            tl = get_trade_logger()
            if tl is None:
                return False
            me = record.get("option_side", "")
            for t in tl.get_open_trades():
                if (t.get("is_condor_leg")
                        and t.get("symbol") == record.get("symbol")
                        and t.get("trade_id") != record.get("trade_id")
                        and t.get("option_side") and t.get("option_side") != me):
                    return True
            return False
        except Exception:
            return default

    def _condor_sibling_id(self, record) -> str:
        """v4.4 — trade_id of the open complementary leg, '' if none/unknown.
        Forensics only; never raises, never drives the suppression decision
        (that is `_condor_sibling_open`)."""
        try:
            from database.trade_logger import get_trade_logger
            tl = get_trade_logger()
            if tl is None:
                return ""
            me = record.get("option_side", "")
            for t in tl.get_open_trades():
                if (t.get("is_condor_leg")
                        and t.get("symbol") == record.get("symbol")
                        and t.get("trade_id") != record.get("trade_id")
                        and t.get("option_side") and t.get("option_side") != me):
                    return str(t.get("trade_id") or "")
            return ""
        except Exception:                                       # noqa: BLE001
            return ""

    def _sync_stop_suppression(self, record, hedged: bool) -> None:
        """v4.4 — edge-triggered bookkeeping for the condor stop suppression.

        Writes stop_suppressed_ts / stop_suppressed_by on the SUPPRESS edge
        and clears them on the RE-ARM edge. NEW FIELDS, not a mutation of
        stop_premium — trade_logger v3.1 records why overwriting the floor
        mislabels exits, and this must not re-create that bug in a new
        disguise. Edge detection reads the persisted field itself, so it is
        restart-safe with no in-memory state (same reasoning as F4). A
        suppression and a re-arm are decisions with money attached: both are
        announced at INFO, once per flip. Bookkeeping failure must never kill
        the exit evaluation — everything here is best-effort."""
        try:
            suppressed = bool(record.get("stop_suppressed_ts"))
            if hedged and not suppressed:
                from utils.time_utils import ET
                ts  = datetime.now(ET).isoformat(timespec="seconds")
                sib = self._condor_sibling_id(record)
                record["stop_suppressed_ts"] = ts
                record["stop_suppressed_by"] = sib
                if self._trade_logger:
                    self._trade_logger.update_fields(
                        record["trade_id"],
                        stop_suppressed_ts=ts, stop_suppressed_by=sib)
                logger.info(
                    "CONDOR STOP SUPPRESSED %s: complement %s open — per-leg "
                    "premium stop off (operator ruling 2026-08-24); structure "
                    "managed by roll / nickel / 15:45 close",
                    str(record.get("trade_id", ""))[:8], (sib or "?")[:8])
            elif (not hedged) and suppressed:
                record["stop_suppressed_ts"] = ""
                record["stop_suppressed_by"] = ""
                if self._trade_logger:
                    self._trade_logger.update_fields(
                        record["trade_id"],
                        stop_suppressed_ts="", stop_suppressed_by="")
                logger.info(
                    "CONDOR STOP RE-ARMED %s: leg is alone again — lone stop "
                    "floor active", str(record.get("trade_id", ""))[:8])
        except Exception as exc:                                # noqa: BLE001
            logger.debug("stop-suppression bookkeeping: %s", exc)

    def _evaluate_condor_leg(self, record: TradeRecord,
                              current_premium: float,
                              df_1m=None) -> ExitDecision:
        """
        Iron condor leg exit logic.
        Each leg is a credit spread — rising spread value = losing money.

          - Call spread: only exit on TRENDING_BULL or BREAKOUT_VOLATILE
            (price moving toward short calls). TRENDING_BEAR is favorable — hold.
          - Put spread: only exit on TRENDING_BEAR or BREAKOUT_VOLATILE
            (price moving toward short puts). TRENDING_BULL is favorable — hold.
          - Leg 2 cancellation on favorable flips handled by check_leg_triggers().

        """
        # v4.5: the CONDOR_RATCHET_* imports are gone with the ratchet. A dead
        # import is this repo's most-repeated bug shape — a guard outliving the
        # thing it guarded — so it goes in the same commit, not the next one.
        from config import (CONDOR_NICKEL_CLOSE,
                            VERTICAL_HOLD_TO_ET, VERTICAL_HOLD_TO_CLOSE)
        from utils.time_utils import ET

        decision    = ExitDecision()
        trade_id    = record["trade_id"]
        entry_prem  = record["entry_premium"]
        option_side = record.get("option_side", "")

        pnl_pct = (entry_prem - current_premium) / entry_prem if entry_prem > 0 else 0
        pnl_usd = (entry_prem - current_premium) * record["contracts"] * CONTRACT_MULTIPLIER
        decision.current_pnl_pct = pnl_pct
        decision.current_pnl_usd = pnl_usd

        # v4.17 — CREDIT VERTICALS ARE EXEMPT FROM THE 15:40 LADDER.
        # `is_hard_close_time()` opens at FLATTEN_WINDOW_OPEN (15:40) so a DEBIT
        # position gets a mark-limit phase before the 15:45 cross — and that
        # ladder is why it is NOT moved globally: opening it at 15:45 would
        # force every EOD exit marketable, the exact failure time_utils v3.8
        # fixed. A SHORT VERTICAL HAS THE OPPOSITE SIGN. It decays TOWARD the
        # holder, so 15:40-15:45 is the steepest part of its curve.
        # 🔴 r149 — SUPERSEDED BY EOD.1: a credit vertical is assignment risk, so it
        # RESTS at its best case from 15:45 and crosses at 15:55 (_eod_due).
        # 🔴 r71 — THIS BOUND MOVED TO 15:50 BY THE OPERATOR'S RULING, and the
        # original reasoning is STRUCK RATHER THAN DELETED (r240: a line a later
        # ruling contradicts is a wrong answer, not history).
        # ⚠️ ~~HELD TO 15:45 AND NOT PAST IT.~~ Every instrument except SPX is
        # American-style and physically settled, so a spread finishing BETWEEN
        # the strikes assigns the short and leaves an unhedged overnight stock
        # position — "defined risk" is true at settlement, not through
        # assignment. The paper engine has no assignment model and would show a
        # clean result that does not survive going live.
        # 🔑 HE WAS SHOWN THAT PARAGRAPH VERBATIM BEFORE THE CHANGE AND
        # REAFFIRMED. His counter-argument is the substance of the ruling:
        # *"It's still defined risk, even on assignment."* He is right about the
        # OPTION legs — a vertical through both strikes loses the width and no
        # more. What he is accepting is the STOCK left behind on a
        # between-strikes finish.
        # ⚠️ AND THE EXPOSURE IS A FAILED FLATTEN, NOT A HELD POSITION: 15:50
        # still exits before the 16:00 expiry, so what this spends is MARGIN —
        # the final reconcile sweep is 15:57, so 7 minutes after the close
        # attempt instead of 12, in the thinnest liquidity of the day.
        _vert_close = _eod_due(record)                         # r149: 15:45, resting best case
        if _vert_close:
            decision.should_exit = True
            # 🔴 r71 — THE LABEL IS DERIVED FROM THE CONSTANT, NEVER TYPED. It
            # read "hard_close_15:45_ET" on a branch whose bound is
            # VERTICAL_HOLD_TO_ET, so the moment that constant moved the reason
            # string would have named a time that did not fire. That is what
            # r44 paid for when a hunt exit carried the runaway's label and
            # cost a wrong diagnosis inside the same session.
            # r149 — EVERY end-of-day label in this file now derives from the
            # EOD schedule via _eod_label(); none is typed any more.
            decision.exit_reason = _eod_label(record)          # r149: hard_close_resting_15:45_ET
            return decision

        # r230 — ORCS legs are condor legs here, VERBATIM (the operator, 2026-10-03; PLAN_SPEC §41.11).
        # r204's early return for them is gone.

        # RETIRE.3 (r88) — the TC.6 breach-or-15%-of-credit branch is deleted with the TCS (the operator,
        # 2026-11-08: "Delete"); it answered only a TrendCreditSpread row.

        # ── 🔴 v4.1 (2026-08-21) — CONDOR-LEG ADVERSE EXIT DELETED (3/3) ─────
        # Same shape as the butterfly exit above: a membership test against
        # trending LABELS, which v4 never assigns. The adverse-move exit for a
        # short call spread into a bull trend, and for a short put spread into
        # a bear trend, has never fired. The leg rode to its stop instead.
        # Rebuild on measured direction if it is wanted, never on a label.

        # ── RATCHETING STOP (v4.1) ────────────────────────────────────────
        # Every stopped leg in the 07-07..07-22 sample was GREEN FIRST (median
        # peak +24% pre-fix / +31% post) then round-tripped into the -25% stop.
        # Nothing existed between entry and the $0.05 nickel close to keep any
        # of it. This moves the STOP and never closes the leg, so the position
        # stays alive to reach the far band and complete the structure.
        # ⚠️ AUDIT F6 (2026-08-20): the stop was FLAT 25% from birth. TRADES.md
        # §5 is explicit — "BEFORE LEG 2 FILLS — leg 1 manages exactly like the
        # sweep credit spread: a 15% stop" — and names the 25% as "never
        # validated... calibrated for a complete structure collecting credit on
        # both sides — not for one naked leg" (condor_stop measured 16 trades,
        # 19% win, −$1,156). check_condor_spec stayed green because it asserted
        # a stub of its own (see its v4.1 entry). The threshold is derived at
        # EVALUATE time from hedge state; stop_premium in the row remains the
        # widest bound and is not rewritten. Fail direction: sibling probe
        # error → default False → the TIGHTER stop on a lone leg — less loss,
        # stated per AUDIT.md 5.2.
        # ── v4.4 (2026-08-24) — PER-LEG PREMIUM STOP: LONE VERTICAL ONLY ──
        # Operator ruling: "The 25% stop should only apply to a lone vertical
        # spread — never the condor." The offset is the whole reason
        # full-sizing is safe (risk_manager.compute_condor_leg_size): the pair
        # cannot lose max on both ends, and a stop that closes one end
        # converts the structure back into a single full-sized directional
        # position with the hedge gone — 5 of 14 condor symbol-days had BOTH
        # sides stopped on a whipsaw. So while a complement is open the
        # per-leg premium stop (and its ratchet) is SUPPRESSED, and it RE-ARMS
        # the moment the leg is alone again — one-way suppression would leave
        # a naked full-sized position with no premium stop.
        # ⚠️ SUPPRESSED IS NOT UNMANAGED: the formed structure keeps the 15:45
        # close above, the nickel close below, and the roll.
        # 🔴 SETTLED 2026-09-05 (r269) — DO NOT RE-OPEN. There is NO further
        # loss boundary on a formed condor, and that is a decision rather than
        # an omission. Operator: *"The current architecture covers all condor
        # management. It's a settled issue."* The reasoning is `risk_manager
        # .compute_condor_leg_size`'s own: the two verticals CANNOT both reach
        # max loss at expiry because price can only be at one extreme, so a
        # stop on the tested side converts a structurally hedged position into
        # a directional one at the worst possible moment. Precedent: the trend
        # credit spread carries `stop_premium=0.0` for the same reason.
        # ⚠️ NOTHING HERE INVENTS ONE, and nothing should ADD one without a new
        # ruling — this comment is the record that it was asked and answered.
        # Suppress/re-arm persist on the row as stop_suppressed_ts /
        # stop_suppressed_by (NEW FIELDS, trade_logger v4.3 — stop_premium
        # stays the immutable entry-time floor, per the v3.1 trail lesson) and
        # are announced edge-triggered in the log. Fail direction: sibling
        # probe error → default False → treated as LONE → the 15% stop stays
        # armed; a spurious stop on a formed leg loses less than a stopless
        # ride toward max loss (AUDIT.md 5.2: state the fail direction).
        _hedged = self._condor_sibling_open(record, default=False)
        self._sync_stop_suppression(record, _hedged)
        # r11 — final form: one floor for the whole structure, from where it stands
        _ff = self._final_form_floor(record, current_premium)
        if _ff:
            decision.should_exit = True
            decision.exit_reason = _ff
            return decision
        if not _hedged:
          # Lone calibration is 15%, UNCHANGED — TRADES.md §5 ("leg 1 manages
          # exactly like the sweep credit spread: a 15% stop"), applied by
          # AUDIT F6. The ruling removes the stop from the CONDOR; it does not
          # re-litigate the lone number.
          # 🔴 THE RATCHET IS GONE — v4.5, 2026-08-24, operator: "I didn't
          # request any ratchet... the standalone vertical spread had a stop
          # Floor, but I don't recall anything about spec'ing a ratchet in
          # there."
          # ⚠️ SPEC.1 CLASS: AN ENCODING NOBODY CHOSE. Traced before removing —
          # `CONDOR_RATCHET_*` dates to "Condor leg management, v2"
          # (2026-07-23) and its comment justifies a ratchet OVER a take-profit,
          # which answers a question the operator never asked. No directive is
          # cited anywhere. It is not a TC.6 remnant either: TC.6 postdates it
          # and explicitly carries NO premium stop and NO ratchet.
          # ⚠️ AND IT WAS THE MECHANISM BEHIND THE DOUBLE-STOP. The ratchet
          # tightens the UNTESTED leg precisely BECAUSE it is winning, so a
          # reversal stopped the tested leg on the floor and the untested leg on
          # its ratchet — "a leg price never went near, closed by a stop that
          # exists only because it was profitable." Scoping it to standalones
          # narrowed that; deleting it ends it.
          # THE SPEC, in full: a STANDALONE vertical has a stop FLOOR and
          # nothing else. A FORMED condor has no premium stop at all — it rolls
          # the untested side, failing that inverts, failing that closes.
          # ── 🔴 r155 — THE STOP IS A FRACTION OF THE RISK, NOT THE CREDIT ──
          # Operator, 2026-08-27, after CVX entered the same 197.5/192.5 spread
          # SEVENTEEN times in twelve minutes, each dead inside a minute:
          # *"We need to fix the structure that that loop was exploiting."*
          #
          # ⚠️ WHAT IT WAS: `entry_prem * 1.15` — fifteen percent of the CREDIT.
          # That is INVERTED. The less credit collected, the TIGHTER the stop in
          # dollars, so the structures with the least premium got the least room:
          #     credit $0.58 -> stop distance $0.087   <- the CVX loop
          #     credit $1.50 -> stop distance $0.225
          #     credit $3.00 -> stop distance $0.450
          # A thin credit means the short strike is FAR OUT and the position is
          # LESS threatened, and it was handed a stop a single tick clears.
          # Eight cents of tolerance against $442 of risk.
          #
          # ⚠️ THE RISK IS WHAT IS ACTUALLY AT STAKE, and it does not shrink as
          # the credit shrinks: `width - credit`. Same 15%, anchored to that:
          #     5-wide, $0.58 credit -> risk $4.42 -> $0.66 of room
          #     5-wide, $3.00 credit -> risk $2.00 -> $0.30 of room
          # Room now scales with exposure instead of inversely to it.
          #
          # ⚠️ THIS IS NOT THE R HURDLE AND IS NOT MUTED BY RELAXED. R is a
          # RATIO judged at entry (economics — relaxed mutes it deliberately, to
          # collect the population it would refuse). This uses only R's
          # DENOMINATOR as a DISTANCE, continuously, to decide when to leave. A
          # relaxed R-0.11 trade is still taken; it simply lives long enough to
          # produce an outcome. **A trade stopped by noise is not an
          # observation** — today's sixteen CVX rows said nothing about whether
          # selling that level works, because none survived to find out.
          #
          # ⚠️ FALLS BACK TO THE OLD RULE IF THE WIDTH IS MISSING, and says so.
          # A stop that cannot be computed must not silently become no stop.
          _w = 0.0
          try:
              _w = float(record.get("spread_width") or 0.0)
          except (TypeError, ValueError):
              _w = 0.0
          _risk = _w - entry_prem if _w > 0 else 0.0
          if _risk > 0:
              stop_level = entry_prem + _risk * LONE_STOP_PCT_OF_RISK
              tier = ""
          else:
              stop_level = entry_prem * (1 + LONE_STOP_PCT_OF_RISK)
              tier = " [no width — credit-anchored fallback]"
              logger.warning(
                  "[exit] %s has no spread_width; the lone stop fell back to "
                  "%.0f%% OF CREDIT, which is the inverted rule r155 replaced. "
                  "The trade will stop on noise.",
                  str(record.get("trade_id", ""))[:8],
                  LONE_STOP_PCT_OF_RISK * 100)

          if current_premium >= stop_level:
              decision.should_exit = True
              decision.exit_reason = (
                  f"condor_stop pnl={pnl_pct:.1%}{tier} "
                  f"(lone {LONE_STOP_PCT_OF_RISK:.0%} of risk, "
                  f"stop {stop_level:.2f})")
              return decision

        # ── 🔴 r106 — THE TAKE-PROFIT IS RETIRED ─────────────────────────
        # TRADES.md §5: "No take-profit, no trail, no BOS, ever." Measured: on
        # 18 lone verticals a TP@25% turned −$242.77 into −$8.43, and on 28
        # paired legs a TP was worse AT EVERY LEVEL. A credit vertical is
        # EARNING from decay; closing it early buys back the theta it was
        # opened to collect. The nickel close is always available — that is a
        # win, not an abandonment.
        # ⚠️ AND ITS GATE WAS THE GIVEAWAY. `not _condor_sibling_open(record)`
        # read as "only on a standalone", written when a lone vertical was
        # understood as HALF OF A PLANNED CONDOR waiting for its partner.
        # Operator, 2026-08-24: "There is no longer a 'standalone leg' — we
        # manage the 1st leg as an individual vertical spread now. There is no
        # condor implied, it is merely PERMITTED." Under that reading the gate
        # is true for essentially every vertical, so this was not a rare arm
        # for an unusual case — it was the ordinary exit for the ordinary trade,
        # and it contradicted the measurement it sat next to.
        # CONDOR_TP_PCT / CONDOR_ENTRY_CUTOFF_ET / CONDOR_TP_MIN_HOLD_MIN are no
        # longer read here; the import is trimmed with the arm, in the same
        # commit, because a guard outliving the thing it guarded is this repo's
        # most-repeated bug shape.

        if current_premium <= CONDOR_NICKEL_CLOSE:
            decision.should_exit = True
            decision.exit_reason = f"nickel_close pnl={pnl_pct:.1%}"
            return decision

        return decision

    def _evaluate_tent(self, record: TradeRecord,
                       current_premium: float) -> ExitDecision:
        """r106 — THE TENT HAS EXACTLY ONE ADJUSTMENT LEFT.

        Operator, 2026-08-24: "The only remaining adjustment after that should be
        a 15% floor of the total credit collected. If we can't achieve that,
        close the entire structure."

        ⚠️ NO TP, NO TRAIL, NO NICKEL. Those belong to a vertical still
        collecting decay. This structure has already been rolled once and
        adjusted again; it is being held to a floor, not farmed.
        ⚠️ THE BASIS IS CUMULATIVE CREDIT — original credit + every roll − the
        hedge debit — which `entry_premium` carries (condor_roll writes it that
        way). Measuring the floor against the ORIGINAL condor credit would move
        the stop every time a roll added credit, which is the opposite of what a
        floor is.
        ⚠️ AND 15:45 STILL APPLIES. It is a credit structure: it decays toward
        the holder and is held to the bell, then closed.
        """
        from config import (TENT_FLOOR_PCT, VERTICAL_HOLD_TO_ET,
                            VERTICAL_HOLD_TO_CLOSE)

        decision   = ExitDecision()
        entry_prem = float(record.get("entry_premium", 0.0) or 0.0)
        pnl_pct = ((entry_prem - current_premium) / entry_prem
                   if entry_prem > 0 else 0.0)
        decision.current_pnl_pct = pnl_pct
        decision.current_pnl_usd = ((entry_prem - current_premium)
                                    * record["contracts"] * CONTRACT_MULTIPLIER)

        if _eod_due(record):                                   # r149: 15:45, resting best case
            decision.should_exit = True
            decision.exit_reason = _eod_label(record)
            return decision

        if entry_prem > 0 and current_premium >= entry_prem * (1 + TENT_FLOOR_PCT):
            decision.should_exit = True
            decision.exit_reason = (
                f"tent_floor pnl={pnl_pct:.1%} "
                f"({TENT_FLOOR_PCT:.0%} from the structure as formed, basis "
                f"{entry_prem:.2f}; cumulative credit {float(record.get('cumulative_credit') or 0.0):.2f})")
            return decision

        return decision

    def _evaluate_adopted(self, record: TradeRecord,
                          current_premium: float) -> ExitDecision:
        """
        Exit logic for an ADOPTED position — one discovered open at the broker on
        a LIVE restart with no DB plan (see broker_reconcile). The original setup
        is unknown, so it is managed by the universal core of our rules:
          - sign-correct max-loss stop (already on the record as stop_premium:
            long = entry*(1-ADOPTED_STOP_PCT); short = entry*(1+ADOPTED_STOP_PCT)),
          - long positions also trail to lock gains (standard trail helper),
          - the 15:45 hard close applies like everything else.
        A position already past its stop when adopted exits on the first tick; a
        healthy one rides. That is the "if red exit, if green manage" behaviour,
        via the normal exit path — no strategy-specific context required.

        A lone adopted SHORT (an anomaly per the account's margin reality) is
        held on a fixed protective stop + hard close only; no ratcheting trail.
        """
        decision   = ExitDecision()
        trade_id   = record["trade_id"]
        entry_prem = record.get("entry_premium", 0) or 0
        stop_prem  = record.get("stop_premium", 0) or 0
        contracts  = record.get("contracts", 0) or 0
        is_short   = bool(record.get("is_short_position", 0))

        # sign-correct P&L: a long gains as premium rises, a short as it falls
        if is_short:
            pnl_pct = (entry_prem - current_premium) / entry_prem if entry_prem > 0 else 0
            pnl_usd = (entry_prem - current_premium) * contracts * CONTRACT_MULTIPLIER
        else:
            pnl_pct = (current_premium - entry_prem) / entry_prem if entry_prem > 0 else 0
            pnl_usd = (current_premium - entry_prem) * contracts * CONTRACT_MULTIPLIER
        decision.current_pnl_pct = pnl_pct
        decision.current_pnl_usd = pnl_usd

        # 1. HARD CLOSE (also enforced by the 15:45 flatten — belt & suspenders)
        if _eod_due(record):                                   # r149: per-position EOD clock
            decision.should_exit = True
            decision.exit_reason = _eod_label(record)
            return decision

        # 2. MAX-LOSS STOP (sign-correct)
        if is_short:
            if stop_prem > 0 and current_premium >= stop_prem:
                decision.should_exit = True
                decision.exit_reason = f"adopted_stop_short pnl={pnl_pct:.1%}"
            # anomalous short: fixed stop + hard close only, no ratcheting trail
            return decision

        if stop_prem > 0 and current_premium <= stop_prem:
            decision.should_exit = True
            decision.exit_reason = f"adopted_stop_long pnl={pnl_pct:.1%}"
            return decision

        # 3. LONG PROFIT TRAIL — once up TRAIL_ACTIVATION_PCT, arm a ratcheting
        #    stop that locks gains and PERSISTS: a pullback to the locked level
        #    exits (unlike the shared _update_trail, which de-arms below the
        #    activation threshold). Ratchets to TRAIL_LOCK_PCT below the high.
        if (not self._trail_active.get(trade_id, False)
                and pnl_pct >= TRAIL_ACTIVATION_PCT):
            self._trail_active[trade_id] = True
            self._trail_stops[trade_id] = entry_prem * (1 + TRAIL_LOCK_PCT)

        if self._trail_active.get(trade_id, False):
            ratchet = current_premium * (1 - TRAIL_LOCK_PCT)
            trail   = max(self._trail_stops.get(trade_id, stop_prem), ratchet)
            self._trail_stops[trade_id] = trail
            decision.new_trail_stop = trail
            if current_premium <= trail:
                decision.should_exit = True
                decision.exit_reason = f"adopted_trail pnl={pnl_pct:.1%}"

        return decision

    def trail_armed(self, record) -> bool:
        """r54 (BRK.16) - may this trade's TRAIL govern? True for every strategy but Breakout (unchanged). A Breakout's
        trail governs once armed (the underlying reached the edge +/- 0.5W, latched per trade), when the record holds a
        persisted trail_stop > 0 (a restart: only an armed trail writes one), or when the record has no readable arm
        level (it then arms from entry, as before r54). No side effects. Never raises."""
        try:
            if str(record.get("strategy") or "") not in BRK_TRAIL_ARM_STRATEGIES:
                return True
            if (getattr(self, "_brk_trail_armed", None) or {}).get(str(record.get("trade_id") or "")):
                return True
            if float(record.get("trail_stop") or 0.0) > 0:      # only an armed trail writes one (restart)
                return True
            return isinstance(breakout_trail_arm(record), str)
        except Exception:                                       # noqa: BLE001
            return True

    def _breakout_trail_gate(self, record, current_premium: float, df_1m) -> bool:
        """r54 (BRK.16) - True when a Breakout's trail is ARMED this tick; False keeps the trail, its FVG lock and the
        post-target runner trail inert. Arms (latched) the first tick the underlying reaches the edge +/- 0.5W, and
        SEEDS the trail there at max(stop_premium, peak mark since entry x (1 - TRAIL_LOCK_PCT)).

        🔑 The operator, 2026-10-29: "I want the trailing stop activation to occur at 1/2 W." Before that the
        structure stop (and the hard stop, delta par, delta floor, no-progress, exhaustion, EOD) protect the trade.
        ⚠️ A RECORD WITH NO READABLE RANGE OR DIRECTION ARMS FROM ENTRY, AS BEFORE r54, warned once per trade: the
        trail can only close a trade sooner than the structure stop would, never later, so an arm level the record
        cannot supply must not take that protection away.
        ⚠️ A RESTART: a persisted trail_stop > 0 on a Breakout was written only by an armed trail (no TRAIL intent
        exists before the arm; the column defaults to 0.0), so it re-arms - and keeps the recovered level."""
        tid = str(record.get("trade_id") or "")
        armed = self.__dict__.setdefault("_brk_trail_armed", {})
        if armed.get(tid):
            return True
        arm = breakout_trail_arm(record)
        if isinstance(arm, str):
            if tid not in _BRK_ARM_UNREADABLE_SAID:
                _BRK_ARM_UNREADABLE_SAID.add(tid)
                logger.warning(f"[exit] Breakout {tid[:8]}: the 0.5W trail arm level is unreadable ({arm}) - "
                               f"the trail arms from entry as before r54 (BRK.16)")
            armed[tid] = True
            return True
        try:
            persisted = float(record.get("trail_stop") or 0.0)
        except (TypeError, ValueError):
            persisted = 0.0
        if persisted > 0:
            armed[tid] = True
            self._trail_active[tid] = True
            self._trail_stops.setdefault(tid, persisted)
            logger.info(f"[exit] Breakout {tid[:8]}: trail re-armed from trades.db (trail_stop {persisted:.2f}; "
                        f"BRK.16)")
            return True
        level, d = arm
        px = None
        try:
            px = float(record.get("current_price") or 0.0) or None
        except (TypeError, ValueError):
            px = None
        if px is None:
            try:
                if df_1m is not None and len(df_1m):
                    px = float(df_1m["close"].iloc[-1])           # the forming bar's last price, as decide() reads it
            except Exception:                                   # noqa: BLE001
                px = None
        if px is None or px != px:
            return False                                        # unmeasured this tick: stays unarmed
        if not (px >= level if d == "long" else px <= level):
            return False

        def _p(v):
            try:
                v = float(v)
                return v if v == v and v > 0 else 0.0
            except (TypeError, ValueError):
                return 0.0
        peak = max(_p(record.get("entry_premium")), _p(record.get("mfe_premium")),
                   _p(record.get("max_premium_seen")), _p(current_premium))
        seed = max(_p(record.get("stop_premium")), peak * (1.0 - TRAIL_LOCK_PCT))
        armed[tid] = True
        self._trail_active[tid] = True
        self._trail_stops[tid] = seed
        logger.info(f"TRAIL ARMED (BRK.16): {tid[:8]} underlying {px:.2f} reached the 0.5W arm {level:.2f} ({d}); "
                    f"seed ${seed:.2f} = max(stop {_p(record.get('stop_premium')):.2f}, peak {peak:.2f} x "
                    f"{1.0 - TRAIL_LOCK_PCT:.2f})")
        return True

    def _update_trail(self, trade_id: str,
                       current: float, entry: float,
                       trail_activation: float,
                       hard_stop: float,
                       structure_trail: bool = False) -> Optional[float]:
        """The premium trail. `structure_trail` selects the r91 variant.

        🔴 r91 — THE GEOMETRY-SIZED DEBITS TRAIL FROM ENTRY, NOT FROM +50%.
        Operator, 2026-09-22: *"I don't want the 25% premium stop anymore. Put
        a 25% trailing stop on it that follows the move. If it doesn't move the
        structure stop will catch it and if it does move the 25% trailing stop
        will lock it in."* And on the arm point: *"currently the trail
        activation is at the 50. But I want it from the start."*

        Two things change, and ONLY for ORB and Breakout:
          · the initial trail is the STRUCTURE STOP, not `entry x 1.25`. Arming
            from entry with the old initial would lock +25% before the trade
            had made +25% and stop it out instantly.
          · the ratchet is `current x (1 - TRAIL_LOCK_PCT)` — 25% behind the
            move. Because it only ever moves UP, the effective value is
            `peak x 0.75` without needing to store a peak.

        🔴 WHY THE STRUCTURE FLOOR IS LOAD-BEARING AND NOT A DETAIL. r44
        replaced exactly this `current * 0.75` formula because a fraction of
        PREMIUM can sit BELOW ENTRY: measured on S3 over 210 trail-exited fleet
        trades, TEN finished NEGATIVE with the trail armed — arming it could
        guarantee a loss. Seeding `_trail_stops` with the structure stop and
        only ever raising it makes that arithmetically impossible here, which
        is the only reason this formula is safe to bring back.
        ⚠️ EVERY OTHER STRATEGY IS UNTOUCHED — `_gain_floor` still governs them
        and r44's finding still protects them. The flag is passed by the two
        call sites from the RECORD, never inferred inside this method.
        """
        if current < trail_activation:
            return None

        if not self._trail_active.get(trade_id, False):
            self._trail_active[trade_id] = True
            if structure_trail:
                # the entry-time structural floor; the move has to earn its way
                # above this before the trail means anything
                seed = hard_stop
            else:
                seed = max(entry * (1 + TRAIL_LOCK_PCT), entry)
            # r232 (EXIT.7 mirror of otv4 r497): the entry x 1.25 seed never LOWERS a stored trail (the FVG trail
            # written first on this tick, a post-target trail, a restart's level); the higher governs. Keep this
            # argument order. The structure-floor seed (r91, Breakout) is unchanged, as in r497.
            held = None if structure_trail else self._trail_stops.get(trade_id)   # r497's scope: the 1.25 seed
            initial_trail = max(seed, held) if held is not None else seed
            self._trail_stops[trade_id] = initial_trail
            logger.info(
                f"TRAIL ACTIVATED: {trade_id[:8]} "
                f"initial_trail=${initial_trail:.2f}"
                f"{' (structure floor)' if structure_trail else ''}"
                + (f" (kept the stored trail over the ${seed:.2f} seed)" if initial_trail > seed else "")
            )

        current_trail = self._trail_stops.get(trade_id, hard_stop)
        if structure_trail:
            # 25% behind the move; the ratchet below makes this `peak x 0.75`
            new_trail = current * (1.0 - TRAIL_LOCK_PCT)
        else:
            # r44 — was `current * 0.75`: a fraction of PREMIUM, which can sit
            # below entry. See `_gain_floor` for the S3 measurement behind this.
            new_trail = _gain_floor(entry, current, TRAIL_GAIN_LOCK)
        if new_trail > current_trail:
            self._trail_stops[trade_id] = new_trail

        return self._trail_stops[trade_id]

    # ─── Continuation (trend-pullback) Exit — EXHAUSTION-BASED ────────────────
    #
    # This is where the continuation trade lives or dies. Entry is deliberately a
    # low bar; the intelligence is here. The move is ridden while it has energy
    # and cut when it's SPENT — which is a different question than "was I proven
    #
    #   (1) EXTENSION-FROM-MIDLINE  — price stretched an abnormal distance from
    #       the BB midline (its mean). Cheap, early, stateless. FIRST TIER:
    #       tightens the trail hard (protect the stretched gain) but does NOT
    #       exit — a strong trend can stay extended.
    #   (2) MOMENTUM DIVERGENCE     — price prints a new run-favorable extreme
    #       while momentum (5m rate-of-change) is WEAKER than at the prior
    #       extreme: the move is continuing on fumes. CONFIRMATION: exits.
    #
    # COMBINE MODE (v1 = two-stage): extension tightens, divergence exits.
    #   ── NOTE TO FUTURE-SELF ─────────────────────────────────────────────
    #   A stricter "mode 3" was discussed and intentionally deferred: require
    #   BOTH signals to agree before exiting (divergence AND extension), which
    #   maps closer to how the operator actually trades — you don't bail on
    #   divergence alone if the move isn't also stretched. v1 ships the safer
    #   two-stage form (divergence-alone can exit). If you're reading this
    #   because you're reconsidering exits: the hook is the `_exhausted` combine
    #   step below — gate the exit on (divergence and extended) instead of
    #   (divergence) to become mode 3. Left as a code change, not a live flag,
    #   by the operator's request (they don't expect to touch it).
    #   ────────────────────────────────────────────────────────────────────
    #
    # ENGINE STATE: prefers the live vol_state/trend threaded from main.py (exact
    # — same midline/momentum the entry judged against). Falls back to values
    # RECOMPUTED from df_5m when the state isn't available (restart recovery,
    # adopted positions) so this NEVER raises — it only degrades precision.
    def _midline_atr(self, vol_state, df_5m):
        """Prefer live vol_state; else recompute midline (20-SMA 5m close) + ATR."""
        midline = None
        atr = None
        if vol_state is not None:
            midline = getattr(vol_state, "bb_middle", None) or None
            atr = getattr(vol_state, "atr_current", None) or None
        if (midline is None or atr is None) and df_5m is not None and len(df_5m) >= 20:
            try:
                midline = float(df_5m["close"].tail(20).mean())
                tr = (df_5m["high"] - df_5m["low"]).tail(14)
                atr = float(tr.mean())
            except Exception:
                pass
        return midline, atr

    def _momentum_divergence(self, trade_id, record, underlying, direction,
                             trend, df_5m) -> bool:
        """
        True when price makes a NEW run-favorable extreme but momentum is weaker
        than it was at the prior extreme. Momentum = live trend reading if given,
        else 5m rate-of-change. State (last extreme + its momentum) is carried in
        self._exhaust_state per trade_id.
        """
        try:                                                       # r55 (BRK.17): record only
            self.__dict__.setdefault("_exhaust_last", {}).pop(trade_id, None)
        except Exception:                                           # noqa: BLE001
            pass
        if underlying is None:
            return False
        # momentum reading: prefer a numeric from df_5m ROC (comparable across
        # extremes); the live `trend` object gives a categorical we can't diff.
        mom = None
        n_sess = None
        if df_5m is not None and len(df_5m) >= 6:
            # r62 (BRK.18): the ROC5's base row must be TODAY's - never the prior session's (2026-10-30 AMZN / NFLX)
            n_sess = _bars_in_session(df_5m)
        if n_sess is not None and n_sess >= 6:
            try:
                c = df_5m["close"]
                mom = float(c.iloc[-1] - c.iloc[-6])  # 5-bar ROC
            except Exception:
                mom = None
        if mom is None:
            return False

        st = self._exhaust_state.setdefault(trade_id, {"ext": None, "mom": None})
        favorable_new_extreme = (
            st["ext"] is None or
            (direction == "long"  and underlying > st["ext"]) or
            (direction == "short" and underlying < st["ext"])
        )
        diverged = False
        if favorable_new_extreme:
            prior_ext, prior_mom = st["ext"], st["mom"]          # r55 (BRK.17): read before the update
            # new extreme: does momentum confirm or diverge vs the prior extreme?
            if st["mom"] is not None:
                if direction == "long":
                    diverged = mom < st["mom"] and mom <= 0
                else:
                    diverged = mom > st["mom"] and mom >= 0
            st["ext"] = underlying
            st["mom"] = mom
            self._exhaust_note(trade_id, direction, underlying, mom, prior_ext, prior_mom, diverged, df_5m,
                               bars_in_session=n_sess)
        return diverged

    def _exhaust_note(self, trade_id, direction, new_ext, new_roc, prior_ext, prior_roc,
                      diverged, df_5m, bars_in_session=None) -> None:
        """r55 (BRK.17) — RECORD ONLY: keep the readings behind one new-extreme comparison.
        Never raises and returns nothing, so _momentum_divergence's verdict cannot move."""
        try:
            last = self.__dict__.setdefault("_exhaust_last", {})
            bar_ts = base_ts = bar_state = None
            try:
                start = df_5m.index[-1]
                bar_ts = start.isoformat() if hasattr(start, "isoformat") else str(start)
                b0 = df_5m.index[-6]
                base_ts = b0.isoformat() if hasattr(b0, "isoformat") else str(b0)
                s0, t = _bar_epoch(start), _bar_epoch(now_et())
                if s0 is not None and t is not None and t >= s0:
                    bar_state = "closed" if s0 + 300.0 <= t else "forming"
            except Exception:                                       # noqa: BLE001
                pass
            last[trade_id] = {
                "direction": direction, "new_ext": float(new_ext), "new_roc": float(new_roc),
                "prior_ext": None if prior_ext is None else float(prior_ext),
                "prior_roc": None if prior_roc is None else float(prior_roc),
                "diverged": bool(diverged), "bar_ts": bar_ts, "bar_state": bar_state,
                "base_ts": base_ts, "bars_in_session": bars_in_session}
        except Exception:                                           # noqa: BLE001
            pass

    def exhaust_reading(self, trade_id) -> Optional[dict]:
        """r55 (BRK.17) — the reading the LAST _momentum_divergence call for this trade
        stored: a dict when that call saw a new favourable extreme, else None."""
        return (self.__dict__.get("_exhaust_last") or {}).get(trade_id)

    def place_exit_order(self, record: TradeRecord, reason: str,
                         mark_price: Optional[float] = None) -> FillResult:
        """Place a closing order and return a FillResult (the shared paper/live
        contract). NEVER returns a bare success bool anymore: a close is only
        'done' when FillResult.confirmed is True AND fill_price is a real price.

        mark_price is the last-known mark for this position (spread value for a
        condor leg, net debit for a butterfly, single mark otherwise), supplied
        by position_manager. In PAPER it becomes the simulated fill price. In
        LIVE it is context only — the booked price MUST be the broker's actual
        fill, never this mark.
        """
        mode      = "PAPER" if self.paper_trading else "LIVE"
        trade_id  = record["trade_id"]
        contracts = record["contracts"]

        logger.info(f"[{mode}] CLOSING {trade_id[:8]}: {reason} contracts={contracts}")
        self.latch_exit(record, reason)                       # r189 (EXIT.8): the decision is made; never un-made

        # ── N.5 (v4.11) — latency telemetry, log-only ────────────────────────
        # Stamped BEFORE dispatch so the submit instant is the submit instant,
        # not a value reconstructed after the fact. Set once per close attempt
        # and kept on the RECORD: a live close is multi-tick and the next tick
        # resumes the same order, so this must survive the pass boundary.
        if not record.get("_exit_submit_ts"):
            record["_exit_submit_ts"] = ts_for_db()
            record["_exit_submit_mono"] = time.monotonic()
            # The mark at TRIGGER — the price the exit decision saw. This is
            # the number the ladder's cost is measured against; None when no
            # mark was available, which is honest and must not become 0.0.
            record["_exit_mark_at_trigger"] = (
                float(mark_price) if mark_price is not None and mark_price >= 0
                else None)
        record["_exit_passes"] = int(record.get("_exit_passes", 0)) + 1
        # ESCALATED means the close needed more than a plain limit-at-mark post.
        # Two disjoint causes, either sufficient: the 15:45 hard-close market
        # cross, or the live loop hitting its deadline and cancelling (set at
        # that branch). Both are "the ladder did not simply fill".
        try:
            if hard_close_order_mode(now_et()) == "market":
                record["_exit_escalated"] = 1
        except Exception as exc:                             # noqa: BLE001
            # W.2: this sat in TIER 1 (risk/orders/record) as a bare `pass` —
            # the census's whole purpose. DEBUG, once per process, so a broken
            # escalation flag is findable without ever touching the close.
            if "n5-escalation" not in _telemetry_logged:
                _telemetry_logged.add("n5-escalation")
                logger.debug("N.5 escalation flag failed (%s: %s) — telemetry "
                             "only, the close is unaffected",
                             type(exc).__name__, exc)

        # ── PAPER: simulate the fill at the last-known mark and CONFIRM it ──────
        # A simulated close always succeeds on the first pass — there is no
        # broker, nothing to poll, nothing to reuse. If we have no mark we cannot
        # invent a price, so we decline (confirmed=False) rather than book a fake
        # one; the caller will try again next tick with a fresh mark.
        if self.paper_trading:
            if mark_price is None or mark_price < 0:
                logger.warning(f"[PAPER] {trade_id[:8]}: no mark available — "
                               f"cannot simulate a fill this pass, will retry")
                return FillResult(confirmed=False, detail="paper: no mark yet")
            # r149 (EOD.1) — THE OPERATOR'S PAPER RULE, 2026-09-26: "On paper exits,
            # use latest possible close allowed by code. Ie, the 'end of the ladder'
            # when we walk it (worst-case) or best-case available when deep ITM
            # (par, nickel)", and "I want to be accustomed to seeing late closing
            # orders". Paper cannot see whether a resting or laddered order would
            # have filled, so EVERY end-of-day close is booked as late as the code
            # allows — the 15:55 cross. The PRICE there is the mark (the ladder's
            # last rung), unless the outcome is already settled (_eod_determined),
            # which books its best case (nickel / parity - tick). Other exits are
            # unchanged: their walk already ends at the mark, where paper fills them.
            _hd_flat = _is_half_day_flatten(reason)            # r227 (HALF.2): the 12:00 half-day flatten books the mark now
            if "hard_close" in (reason or "").lower():
                if hard_close_order_mode(now_et()) != "market" and not _hd_flat:
                    return FillResult(confirmed=False, held=True,
                                      detail="paper: EOD close held to the 15:55 cross (latest possible close)")
                det = self._eod_determined(record) if not _hd_flat else None
                if det is not None:
                    lim, side, _w = det
                    logger.info(f"[PAPER] EOD settled close {trade_id[:8]} @ {lim:.2f} at the cross ({_w})")
                    self._latch_release(record)               # r189 (EXIT.8)
                    return self._stamp_exit_latency(record, FillResult(
                        confirmed=True, fill_price=float(lim), detail="paper eod settled best case"))
            # r181 (PAPER.1) — every single-leg close but the 15:55 cross fills only when the market reaches its price.
            if ("hard_close" not in (reason or "").lower() and self._paper_strict_shape(record)
                    and not _PF.INSTANT):                       # INSTANT: a check pinning the pre-r181 paper close
                self._paper_watch_begin(record)                  # r197 (PAPER.3): alert only, never raises
                _res = self._paper_close_strict(record, reason, float(mark_price))
                self._paper_watch_end(record, _res, reason, mark_price)   # r197 (PAPER.3): alert only, never raises
                if _res.confirmed:
                    self._latch_release(record)               # r189 (EXIT.8): filled - nothing left to pursue
                return self._stamp_exit_latency(record, _res)
            # r177 (ROUND.1) — a SINGLE-LEG paper close books what live posts at the mark: the mark on the grid,
            # TOWARD THE FILL SIDE (a sale DOWN, a buy-back UP, never past the opposite quote). Spreads / tents as before.
            mark_price = self._paper_close_price(record, float(mark_price))
            logger.info(f"[PAPER] Simulated fill {trade_id[:8]} @ {mark_price:.2f}")
            self._latch_release(record)                       # r189 (EXIT.8)
            return self._stamp_exit_latency(
                record,
                FillResult(confirmed=True, fill_price=float(mark_price),
                           detail="paper simulated fill"))

        # ── LIVE: submit, then book ONLY on broker-confirmed fill ──────────────
        # v3.5: implemented. Places the order, captures its id, polls the broker
        # to a bounded deadline, and returns confirmed=True with the REAL net
        # fill price — or confirmed=False (position stays open, retries and
        # escalates). See _confirm_and_book_live_exit and the Fable spec.
        try:
            self._close_watch_begin(record)                   # r171 (ROUTE.3): alert only, never touches the close
        except Exception:                                      # noqa: BLE001
            pass
        _res = self._confirm_and_book_live_exit(record, reason, mark_price)
        try:
            self._close_watch_end(record, _res, reason, mark_price)
        except Exception:                                      # noqa: BLE001
            pass
        return self._stamp_exit_latency(record, _res)

    # r171 (ROUTE.3) — the 90 s net. Reads and writes only the record's in-memory _close_watch_* keys; never raises.
    def _close_watch_begin(self, record: TradeRecord) -> None:
        try:
            if self.paper_trading:
                return
            now = _epoch_now()
            first = record.get("_close_watch_first")
            last = record.get("_close_watch_last")
            if first is None or (last is not None and now - float(last) > CLOSE_WATCH_GAP_S):
                record["_close_watch_first"] = now
        except Exception:                                      # noqa: BLE001
            pass

    def _close_watch_end(self, record: TradeRecord, result, reason: str, mark_price) -> None:
        try:
            if self.paper_trading:
                return
            if result is not None and getattr(result, "confirmed", False):
                record.pop("_close_watch_first", None)
                record.pop("_close_watch_last", None)
                return
            now = _epoch_now()
            record["_close_watch_last"] = now
            first = record.get("_close_watch_first")
            if first is None or now - float(first) < STILL_UNFILLED_S:
                return
            tid = str(record.get("trade_id") or "")
            if not tid or (tid, "still-unfilled") in self._live_exit_alerted:
                return
            total = int(record.get("contracts") or 0)
            done = sum(float(q) for q, _ in (record.get("_live_exit_fills") or []))
            ids = [str(x) for x in (record.get("_live_exit_posted_ids") or [])]
            cur = record.get("_live_exit_order_id")
            if cur is not None and str(cur) not in ids:
                ids.append(str(cur))
            lim = record.get("_exit_last_limit")
            mk = ("%.2f" % float(mark_price)) if mark_price is not None else "none"
            when = datetime.fromtimestamp(float(first), _ET).strftime("%H:%M:%S")
            self._alert_live_exit_once(
                tid, "still-unfilled",
                f"LIVE close STILL NOT FILLED after {STILL_UNFILLED_S:.0f} s {tid[:8]} ({reason}): "
                f"{total - int(done)} of {total} contract(s) still OPEN; close order(s) "
                f"{', '.join(ids) if ids else 'none posted'}; mark {mk}"
                f"{'; last limit %.2f' % float(lim) if lim else ''}; first attempt {when} ET "
                f"({now - float(first):.0f} s ago); the box keeps retrying")
        except Exception as exc:                               # noqa: BLE001
            logger.warning(f"close watch failed ({type(exc).__name__}) - alert only, the close is unaffected")

    # r197 (PAPER.3; alert only; REC-20261210-6) — THE 90 s NET ON A PAPER CLOSE. r171's net (_close_watch_*) returns on
    # paper by design, so CVX's 161-minute paper close on 12-10 paged nothing. These two mirror it for the r181 strict
    # paper close, on their own in-memory keys (_paper_watch_first / _paper_watch_last), and page ONCE per trade
    # "PAPER close STILL NOT FILLED at 90 s ..." - worded so it does NOT match the cash-critical "STILL NOT FILLED after"
    # phrase (alert_route CRITICAL_RE, dtp alert_triage / alert_router, kept in exact parity): a paper close is routed
    # through control and triaged, never sent direct as an emergency. The live methods above are byte-for-byte unchanged.
    # Reads and writes only those keys; never touches the close, its price or its orders; never raises.
    def _paper_watch_begin(self, record: TradeRecord) -> None:
        try:
            if not self.paper_trading:
                return
            now = _epoch_now()
            first = record.get("_paper_watch_first")
            last = record.get("_paper_watch_last")
            if first is None or (last is not None and now - float(last) > CLOSE_WATCH_GAP_S):
                record["_paper_watch_first"] = now
        except Exception:                                      # noqa: BLE001
            pass

    def _paper_watch_end(self, record: TradeRecord, result, reason: str, mark_price) -> None:
        try:
            if not self.paper_trading:
                return
            if result is not None and getattr(result, "confirmed", False):
                record.pop("_paper_watch_first", None)
                record.pop("_paper_watch_last", None)
                return
            now = _epoch_now()
            record["_paper_watch_last"] = now
            first = record.get("_paper_watch_first")
            if first is None or now - float(first) < STILL_UNFILLED_S:
                return
            tid = str(record.get("trade_id") or "")
            if not tid or (tid, "paper-still-unfilled") in self._live_exit_alerted:
                return
            total = int(record.get("contracts") or 0)
            lim = record.get("_exit_last_limit")
            mk = ("%.2f" % float(mark_price)) if mark_price is not None else "none"
            when = datetime.fromtimestamp(float(first), _ET).strftime("%H:%M:%S")
            self._alert_live_exit_once(
                tid, "paper-still-unfilled",
                f"PAPER close STILL NOT FILLED at {STILL_UNFILLED_S:.0f} s {tid[:8]} ({reason}): "
                f"{total} contract(s) still OPEN on paper; mark {mk}"
                f"{'; last limit %.2f' % float(lim) if lim else ''}; first attempt {when} ET "
                f"({now - float(first):.0f} s ago); the box keeps re-posting at the mark")
        except Exception as exc:                               # noqa: BLE001
            logger.warning(f"paper close watch failed ({type(exc).__name__}) - alert only, the close is unaffected")

    def _stamp_exit_latency(self, record: TradeRecord,
                            result: FillResult) -> FillResult:
        """N.5 (v4.11) — write the ladder telemetry, then return the result
        UNCHANGED. Log-only: it is a pass-through by construction, so no exit
        path can be altered by it even if it fails.

        Writes ONLY on a confirmed close. An unconfirmed pass leaves the state
        on the record so the NEXT pass keeps accumulating against the same
        submit instant — that is the whole point of a ladder measurement, and
        booking a row per unconfirmed pass would report the fast half of every
        slow close.
        """
        try:
            if not result or not result.confirmed:
                return result
            submit_ts = record.get("_exit_submit_ts")
            if not submit_ts:
                return result
            mono = record.get("_exit_submit_mono")
            latency_ms = int(max(0.0, (time.monotonic() - mono)) * 1000) if mono else 0
            wrote = self._trade_logger.set_exit_latency(
                trade_id       = record.get("trade_id", ""),
                submit_ts      = submit_ts,
                fill_ts        = ts_for_db(),
                latency_ms     = latency_ms,
                ladder_steps   = int(record.get("_exit_passes", 1)),
                escalated      = bool(record.get("_exit_escalated", 0)),
                mark_at_trigger= record.get("_exit_mark_at_trigger"),
            )
            if not wrote and "latency-write" not in self._live_exit_alerted:
                # Once per process, not once per close: a per-exit warning is
                # spam and gets filtered, which is how a dead capture hides.
                self._live_exit_alerted.add("latency-write")
                logger.warning(
                    "N.5 exit-latency row NOT written for %s — these closes "
                    "cannot enter the TC.2 stop-trigger dataset (logged once "
                    "per process)", record.get("trade_id", "")[:8])
        except Exception as exc:                             # noqa: BLE001
            logger.warning("N.5 exit-latency capture failed (%s: %s) — the "
                           "close itself is unaffected",
                           type(exc).__name__, exc)
        return result

    # ── LIVE FILL-CONFIRMATION (v3.5) ────────────────────────────────────────
    # States in which an order is still working at the broker.
    _WORKING_STATES = {
        OrderStatus.RECEIVED, OrderStatus.ROUTED, OrderStatus.IN_FLIGHT,
        OrderStatus.LIVE, OrderStatus.CONTINGENT,
        OrderStatus.CANCEL_REQUESTED, OrderStatus.REPLACE_REQUESTED,
    }
    # Terminal states that are NOT a full fill (may still carry partial fills).
    _DEAD_STATES = {
        OrderStatus.CANCELLED, OrderStatus.EXPIRED,
        OrderStatus.REMOVED, OrderStatus.PARTIALLY_REMOVED,
    }

    # ── B3 (r467) — PARTIAL-EXIT MEMORY LIVES IN THE ROW ────────────────────
    def _exit_state_load(self, record: TradeRecord) -> None:
        """After a restart the record has no in-memory exit state; adopt what the
        row kept: the filled portions and the order that may still be working."""
        raw = record.get("live_exit_state")
        if raw and "_stop_unfilled" not in record:
            # r139 (EXIT.15): the stop's attempt count and the reason it counts for survive a restart.
            try:
                _st = json.loads(raw) or {}
                if int(_st.get("stop_unfilled") or 0) > 0:
                    record["_stop_unfilled"] = int(_st["stop_unfilled"])
                    record["_stop_reason"] = str(_st.get("stop_reason") or "")
            except Exception:                                  # noqa: BLE001
                pass                                           # the unreadable-state page below says it
        if raw and "_exit_latch" not in record:               # r189 (EXIT.8): a fired exit survives a restart
            _lt = self._latch_from_row(record)
            if _lt:
                record["_exit_latch"] = _lt
        if "_live_exit_fills" in record or "_live_exit_order_id" in record:
            return
        if not raw:
            return
        try:
            st = json.loads(raw)
            fills = [(float(q), float(p)) for q, p in (st.get("fills") or [])]
        except Exception as exc:                               # noqa: BLE001
            self._alert_live_exit_once(
                record.get("trade_id", ""), "state-unreadable",
                f"LIVE exit {str(record.get('trade_id', ''))[:8]}: kept partial-exit "
                f"state unreadable ({exc}) — check the broker before the next close")
            return
        if fills:
            record["_live_exit_fills"] = fills
        for k in ("order_id", "last_order_id"):
            if st.get(k):
                record[f"_live_exit_{k}"] = st[k]
        if st.get("posted_ids"):                               # r128 (ERC.1)
            record["_live_exit_posted_ids"] = [str(x) for x in st["posted_ids"]]
        if st.get("fill_ids"):                                 # r192 (REC.3): record only
            record["_live_exit_fill_ids"] = [str(x) for x in st["fill_ids"]]
        if st.get("held_check"):                               # r138 (EXIT.14)
            record["_live_exit_held_check"] = 1
        if st.get("replaced"):                                 # r214 (EXIT.21)
            record["_live_exit_replaced"] = [str(x) for x in st["replaced"]]
        if st.get("reason"):                                   # r138 (EXIT.13): the started close's own reason
            record["_live_exit_reason"] = str(st["reason"])
            if st.get("pricing") in ("floor", "walk"):
                record["_live_exit_pricing"] = st["pricing"]
        if fills or st.get("order_id"):                       # r139: a stop count alone is not a partial exit
            logger.warning(f"LIVE exit {record['trade_id'][:8]}: restored partial-exit "
                           f"state from the row — {sum(q for q, _ in fills):g} already "
                           f"closed, order {st.get('order_id')}")

    def _exit_state_save(self, record: TradeRecord) -> None:
        """Write the in-memory exit state to the row; NULL once nothing is left."""
        fills = [[q, p] for q, p in (record.get("_live_exit_fills") or [])]
        oid = record.get("_live_exit_order_id")
        st = None
        if fills or oid is not None:
            st = {"fills": fills,
                  "order_id": str(oid) if oid is not None else None,
                  "last_order_id": (str(record["_live_exit_last_order_id"])
                                    if record.get("_live_exit_last_order_id")
                                    is not None else None)}
            if record.get("_live_exit_fill_ids"):         # r192 (REC.3): record only - the fills' broker ids
                st["fill_ids"] = [str(x) for x in record["_live_exit_fill_ids"]]
            if record.get("_live_exit_posted_ids"):       # r128 (ERC.1): a lost close never adopts one of these
                st["posted_ids"] = [str(x) for x in record["_live_exit_posted_ids"]]
            if record.get("_live_exit_held_check"):       # r138 (EXIT.14): fresh closes sized from the positions
                st["held_check"] = 1
            if record.get("_live_exit_replaced"):         # r214 (EXIT.21): replaced orders whose fills are not final
                st["replaced"] = [str(x) for x in record["_live_exit_replaced"]]
            if record.get("_live_exit_reason"):           # r138 (EXIT.13): a restart finishes under the same reason
                st["reason"] = str(record["_live_exit_reason"])
                if record.get("_live_exit_pricing") in ("floor", "walk"):
                    st["pricing"] = record["_live_exit_pricing"]
        _n = int(record.get("_stop_unfilled") or 0)
        if _n > 0:                                         # r139 (EXIT.15): a restart continues the stop's count
            st = st if st is not None else {}
            st["stop_unfilled"] = _n
            st["stop_reason"] = str(record.get("_stop_reason") or "")
        _lt = record.get("_exit_latch")
        if isinstance(_lt, dict) and _lt.get("reason"):    # r189 (EXIT.8): the fired exit is kept with the close
            st = st if st is not None else {}
            st["latch"] = {"reason": str(_lt["reason"]),
                           "pricing": _lt.get("pricing") if _lt.get("pricing") in ("floor", "walk") else None}
            if _lt.get("kept"):                            # r200 (LOG.7 c): the fizzle a floor finishes, label only
                st["latch"]["kept"] = str(_lt["kept"])
        if st is not None:
            st = json.dumps(st)
        if record.get("live_exit_state") == st:
            return
        record["live_exit_state"] = st
        try:
            self._trade_logger.update_fields(record["trade_id"], live_exit_state=st)
        except Exception as exc:                               # noqa: BLE001
            self._alert_live_exit_once(
                record.get("trade_id", ""), "state-write",
                f"LIVE exit {str(record.get('trade_id', ''))[:8]}: partial-exit state "
                f"NOT saved ({exc}) — a restart now would forget it")

    STARTED_CLOSE_FALLBACK_REASON = "started_close_resume"

    def started_close(self, record: TradeRecord) -> Optional[Tuple[str, Optional[str]]]:
        """r138 (EXIT.13, M3) — (reason, declared pricing or None) when this LIVE record holds a close that has STARTED
        and is not finished: partial-close fills, or a kept close-order id (a working order, a lost reply, or a FILLED
        order whose fills have not read yet). None otherwise, and always None on paper. The state comes from memory or,
        after a restart, from the row's live_exit_state (_exit_state_load). Reads no broker; never raises. The caller
        keeps closing the record under that reason until it is flat (the operator, 2026-11-21: "I don't want partial
        opens or partial closes to be the norm")."""
        if self.paper_trading:
            return None
        try:
            self._exit_state_load(record)
            fills = record.get("_live_exit_fills") or []
            if not fills and record.get("_live_exit_order_id") is None:
                return None
            reason = str(record.get("_live_exit_reason") or "") or self.STARTED_CLOSE_FALLBACK_REASON
            pricing = record.get("_live_exit_pricing")
            return reason, (pricing if pricing in ("floor", "walk") else None)
        except Exception as exc:                               # noqa: BLE001
            logger.warning(f"started-close read failed for {str(record.get('trade_id', ''))[:8]} ({exc})")
            return None

    # ─── r189 (EXIT.8) — A FIRED EXIT STAYS WORKING UNTIL IT FILLS ──────────
    # The operator's rule (patient exits stay at the mark; losing exits post the anticipated mark): once an exit is
    # decided it is pursued at the mark, never abandoned and re-decided bar by bar. place_exit_order latches the reason
    # (and the pricing a management intent declared for it) on a SINGLE-LEG record, paper and live; position_manager
    # keeps closing under latched_exit() while the trigger says HOLD. A fresh exit decision re-latches under its own
    # reason (the hard floor / EOD close escalate as before). Released at the confirmed close. Prices nothing.
    def latch_exit(self, record: TradeRecord, reason: str) -> None:
        """Latch `reason` on the record (memory and row). Single-leg records only; never raises."""
        try:
            if not reason or not self._paper_strict_shape(record):
                return
            if not self.paper_trading:
                self._exit_state_load(record)                  # adopt the row's kept close first; never overwrite it
            _decl = record.get("_exit_pricing")
            pricing = (_decl[1] if isinstance(_decl, tuple) and len(_decl) == 2 and _decl[0] == reason
                       and _decl[1] in ("floor", "walk") else None)
            new = {"reason": str(reason), "pricing": pricing}
            old = record.get("_exit_latch")
            _kept = self._kept_fizzle(old if old else self._latch_from_row(record), reason)   # r200 (LOG.7 c)
            if _kept:
                new["kept"] = _kept
                record["_exit_reason_kept"] = (str(reason), _kept)
            else:
                record.pop("_exit_reason_kept", None)
            if old == new:
                return
            record["_exit_latch"] = new
            if not old:
                logger.info(f"EXIT LATCHED {str(record.get('trade_id', ''))[:8]}: {reason} - the close keeps "
                            f"working each pass until it fills")
            self._exit_state_save(record)
        except Exception as exc:                               # noqa: BLE001
            logger.warning(f"exit latch not set for {str(record.get('trade_id', ''))[:8]} ({exc})")

    @staticmethod
    def _latch_from_row(record: TradeRecord) -> Optional[dict]:
        try:
            raw = record.get("live_exit_state")
            if not raw:
                return None
            lt = (json.loads(raw) or {}).get("latch")
            if isinstance(lt, dict) and lt.get("reason"):
                out = {"reason": str(lt["reason"]),
                       "pricing": lt.get("pricing") if lt.get("pricing") in ("floor", "walk") else None}
                if lt.get("kept"):                             # r200 (LOG.7 c)
                    out["kept"] = str(lt["kept"])
                return out
        except Exception:                                      # noqa: BLE001
            pass
        return None

    # r200 (LOG.7 c; label only, REC-20261214-2) — A FLOOR THAT FINISHES A LATCHED FIZZLE BOOKS THE FIZZLE. 12-14 GOOGL
    # 25f428e0: runaway_fizzle fired and latched 09:46, its mark closes missed, and the -35% floor that fired on a later
    # pass filled the same close - the row read runaway_floor_35 (the 12-10 stop-label artifact). The floor still
    # decides, re-latches and prices exactly as before; only the reason BOOKED keeps the fizzle (booked_reason).
    _KEEP_LATCHED = ("runaway_fizzle",)
    _KEEP_UNDER = ("runaway_floor_", "hard_stop_")

    @classmethod
    def _kept_fizzle(cls, old, reason) -> Optional[str]:
        """The latched fizzle reason a floor `reason` finishes (carried across re-latches), else None. Never raises."""
        try:
            if not str(reason or "").startswith(cls._KEEP_UNDER) or not isinstance(old, dict):
                return None
            if old.get("kept"):
                return str(old["kept"])
            r = str(old.get("reason") or "")
            return r if r.startswith(cls._KEEP_LATCHED) else None
        except Exception:                                      # noqa: BLE001
            return None

    @staticmethod
    def booked_reason(record: TradeRecord, reason: str) -> str:
        """The exit_reason to BOOK for a close decided as `reason`: the latched fizzle when a floor finished it, else
        `reason` unchanged. Reads the record only; never raises."""
        try:
            k = record.get("_exit_reason_kept") if isinstance(record, dict) else None
            if isinstance(k, tuple) and len(k) == 2 and k[0] == reason and k[1]:
                return str(k[1])
        except Exception:                                      # noqa: BLE001
            pass
        return reason

    def latched_exit(self, record: TradeRecord) -> Optional[Tuple[str, Optional[str]]]:
        """(reason, declared pricing or None) of the exit latched on this open single-leg record - in memory or, after a
        restart, in the row's live_exit_state - else None. Reads no broker; never raises."""
        try:
            if str(record.get("status") or "open") != "open" or not self._paper_strict_shape(record):
                return None
            lt = record.get("_exit_latch")
            if not (isinstance(lt, dict) and lt.get("reason")):
                lt = self._latch_from_row(record)
                if not lt:
                    return None
                record["_exit_latch"] = lt
            return str(lt["reason"]), lt.get("pricing")
        except Exception as exc:                               # noqa: BLE001
            logger.warning(f"exit latch read failed for {str(record.get('trade_id', ''))[:8]} ({exc})")
            return None

    def _latch_release(self, record: TradeRecord) -> None:
        """The close is confirmed: drop the latch from memory and the row. Never raises."""
        try:
            had = record.pop("_exit_latch", None) is not None or self._latch_from_row(record) is not None
            if not had:
                return
            if self.paper_trading:                             # paper keeps no other close state in the row
                record["live_exit_state"] = None
                self._trade_logger.update_fields(record["trade_id"], live_exit_state=None)
            else:
                self._exit_state_save(record)
        except Exception as exc:                               # noqa: BLE001
            logger.warning(f"exit latch release failed for {str(record.get('trade_id', ''))[:8]} ({exc})")

    def _confirm_and_book_live_exit(self, record: TradeRecord, reason: str,
                                    mark_price: Optional[float]) -> FillResult:
        """B3 (r467) — the live close, with its partial-exit memory loaded from
        and saved to the trade row around every pass."""
        self._exit_state_load(record)
        # 🔴 r139 (EXIT.15, audit S2): the stop escalation counts the attempts of ONE stop. A different exit reason
        # (numbers aside, _stop_key) starts its count again; the same reason, a restart included, continues it.
        _key = _stop_key(reason)
        _prev = record.get("_stop_reason")
        self._stop_carry = (not _prev) or _prev == _key       # a kept attempt that died since counts for this stop
        if _prev != _key:
            if int(record.get("_stop_unfilled") or 0) > 0:
                logger.info(f"LIVE exit {str(record.get('trade_id', ''))[:8]}: exit reason changed "
                            f"({record.get('_stop_reason')!r} -> {_key!r}) - the stop's attempt count starts again")
            record["_stop_unfilled"] = 0
            record["_stop_reason"] = _key
        # r138 (EXIT.13): the reason this pass closes under (and the pricing a management intent declared for it), kept
        # with the close's state so a close that has started finishes under it even when the trigger flips back.
        record["_live_exit_reason"] = reason
        _decl = record.get("_exit_pricing")
        if isinstance(_decl, tuple) and len(_decl) == 2 and _decl[0] == reason and _decl[1] in ("floor", "walk"):
            record["_live_exit_pricing"] = _decl[1]
        else:
            record.pop("_live_exit_pricing", None)
        try:
            if self._mark_priced(record):
                return self._mark_close_loop(record, reason, mark_price)   # r178 (MARK.2)
            return self._confirm_and_book_live_exit_pass(record, reason, mark_price)
        finally:
            self._exit_state_save(record)

    # ─── r178 (MARK.2) — RAPID MARK CLOSES ────────────────────────────────────
    # A mark-priced plan's single-leg close (PRICING = "mark" in its plan file: Runaway, PARK), EVERY exit reason, the
    # stops included: post at the CURRENT mark (_post_mark: a quote under 2 s old, re-read; _exit_limit: the mark toward
    # the fill side), rest MARK_ORDER_DEADLINE_S = 2 s, cancel and resolve the race in the unchanged pass, then post
    # again AT ONCE at the new mark - inside this one call, until it fills or a stop hands the close back to the next
    # tick: a kept order (cancel unconfirmed / unreadable / a lost reply), a rejection or refusal, no fresh quote, the
    # end-of-day hold, the tick budget (one POLL_INTERVAL_SECONDS) or MAX_ORDERS_PER_TICK. No walk, no LIVE.6 bid or
    # MARKET step (_stop_escalation is off); the 90 s still-unfilled CRITICAL page (_close_watch_end) is unchanged and
    # the 15:55 cross still crosses. Broker calls per order: one place, <= 4 status reads, one cancel.
    @staticmethod
    def _mark_priced(record: TradeRecord) -> bool:
        """r178 — True for a SINGLE-LEG record whose strategy's plan file says PRICING = "mark". Never raises."""
        try:
            if (is_tent(record) or bool(record.get("is_condor_leg"))
                    or record.get("strategy") == "IronCondorStrategy"
                    or (record.get("short_symbol") and record.get("long_symbol"))):
                return False
            return _MO.is_mark(record.get("strategy"))
        except Exception:                                      # noqa: BLE001
            return False

    def _mark_close_loop(self, record: TradeRecord, reason: str,
                         mark_price: Optional[float]) -> FillResult:
        t0 = time.monotonic()
        try:
            budget = float(getattr(_cfg, "POLL_INTERVAL_SECONDS", 15) or 15)
        except (TypeError, ValueError):
            budget = 15.0
        poll = max(0.0, float(getattr(_cfg, "LIVE_FILL_POLL_SECONDS", 2.0)))
        tid = str(record.get("trade_id", ""))[:8]
        # r214 (EXIT.21): the tick's orders are counted on `ctl` - every REPLACE inside the pass is one more order
        # (ctl.n), and ctl.may() is this loop's own ceiling / budget test, asked by the pass before each replace.
        ctl = SimpleNamespace(n=0)
        ctl.may = lambda: (ctl.n < _MO.MAX_ORDERS_PER_TICK
                           and time.monotonic() - t0 + _MO.MARK_ORDER_DEADLINE_S + poll <= budget)
        while True:
            ctl.n += 1
            res = self._confirm_and_book_live_exit_pass(record, reason, mark_price,
                                                        deadline_s=_MO.MARK_ORDER_DEADLINE_S, reprice=ctl)
            n = ctl.n
            if res.confirmed:
                return res
            det = str(res.detail or "")
            dead = det.startswith("not filled") or det.startswith("partial ")
            if not dead or record.get("_live_exit_order_id") is not None:
                return res                                     # a kept order, a refusal, no quote, a hold: next tick
            used = time.monotonic() - t0
            if n >= _MO.MAX_ORDERS_PER_TICK or used + _MO.MARK_ORDER_DEADLINE_S + poll > budget:
                logger.info(f"[mark] {tid}: close order {n} unfilled ({det}); "
                            f"{'the per-tick ceiling' if n >= _MO.MAX_ORDERS_PER_TICK else 'the tick budget'} "
                            f"({used:.0f} s of {budget:.0f} s) - the next mark order on the next tick")
                return res
            _hb_touch("mark close")
            logger.info(f"[mark] {tid}: close order {n} unfilled ({det}) - re-posting now at the current mark")
            if record.get("_mark_legs"):
                mark_price = None                              # _post_mark re-reads the store; no tick mark carries

    def _confirm_and_book_live_exit_pass(self, record: TradeRecord, reason: str,
                                         mark_price: Optional[float],
                                         deadline_s: Optional[float] = None, reprice=None) -> FillResult:
        """LIVE close with broker fill-confirmation.

        Books ONLY on a broker-confirmed fill at the broker's actual fill price.
        An unconfirmed close returns confirmed=False and the position STAYS
        OPEN — the caller (flatten_all 15:45→16:00 loop / _manage_one next
        tick) retries, and failures page once per trade per failure kind.

        PARTIAL-FILL POLICY (spec §4 — documented hybrid of (a)+(b)):
        a partial that completes within the deadline books as one fill. A
        partial still working at the deadline is cancelled; the filled portion
        is stashed on the record (in-memory: `_live_exit_fills`) and
        confirmed=False, partial=True is returned. The NEXT retry tick
        resubmits ONLY the remaining quantity at a fresh mark, and booking
        happens once — when cumulative fills cover the full position — at the
        quantity-weighted average net price. A partial is never booked as
        whole. 🔴 B3 (r467): the stash and the working order id are KEPT IN
        THE TRADE ROW (`live_exit_state`), so a restart mid-close resumes
        with the remainder, never the full size — see _confirm_and_book_live_exit.

        IDEMPOTENCY / anti-double-submit: the working order id is stashed on
        the record (`_live_exit_order_id`). If a retry tick re-enters while a
        prior order is still working (e.g. cancel failed, or a prior pass
        errored mid-poll), we RESUME polling that order instead of submitting
        a second close against the same position.
        """
        trade_id = record["trade_id"]
        total    = int(record["contracts"])
        prior: List[Tuple[float, float]] = list(record.get("_live_exit_fills") or [])
        done_qty  = sum(q for q, _ in prior)
        remaining = total - int(done_qty)
        if remaining <= 0:
            # Everything already filled across prior partials — book it.
            return self._book_from_fills(record, prior, total,
                                         record.get("_live_exit_last_order_id"))

        try:
            session = get_session()
            account = get_account()
        except Exception as e:
            logger.error(f"LIVE exit {trade_id[:8]}: broker session unavailable: {e}")
            return FillResult(confirmed=False, detail=f"broker session unavailable: {e}")

        # r214 (EXIT.21): an order this close REPLACED whose own fills were not yet final when it was replaced is read
        # again now; its fills join the record once it reads terminal (never assumed: until then nothing new posts).
        if record.get("_live_exit_replaced"):
            self._harvest_replaced(record, session, account)
            prior = list(record.get("_live_exit_fills") or [])
            done_qty = sum(q for q, _ in prior)
            remaining = total - int(done_qty)
            if remaining <= 0:
                return self._book_from_fills(record, prior, total, record.get("_live_exit_last_order_id"))

        # ── 1. Resume a still-working prior order, else submit fresh ─────────
        order_id = record.get("_live_exit_order_id")
        placed   = None
        if _is_lost_close_id(order_id):
            # r128 (ERC.1): a prior post's reply was lost. Read the book: adopt the order, or post fresh ONLY when the
            # book shows none and the broker still holds the position.
            placed, why = self._resolve_lost_close(record, session, account, order_id, remaining)
            if placed is None and why:
                return FillResult(confirmed=False, partial=done_qty > 0, detail=why)
            order_id = placed.id if placed is not None else None
            if order_id is None:
                record.pop("_live_exit_order_id", None)
            else:
                record["_live_exit_order_id"] = order_id
                record["_live_exit_last_order_id"] = order_id
                self._exit_state_save(record)
        elif order_id is not None:
            try:
                placed = sdk_result(account.get_order(session, order_id))   # B0
                logger.info(f"LIVE exit {trade_id[:8]}: resuming order {order_id} "
                            f"(status={placed.status})")
                if placed.status in self._DEAD_STATES and getattr(placed, "replacing_order_id", None):
                    # r214 (EXIT.21): the kept order was REPLACED (a replace whose reply was lost): its fills are
                    # harvested and the replacement is adopted - never orphaned, never a second close beside it.
                    _fw = self._follow_replacement(record, session, account, placed, trade_id)
                    if isinstance(_fw, FillResult):
                        return _fw
                    placed, order_id = _fw, _fw.id
                    prior = list(record.get("_live_exit_fills") or [])
                    done_qty = sum(q for q, _ in prior)
                    remaining = total - int(done_qty)
            except Exception as e:
                # 🔴 r138 (EXIT.11, M1): the kept order may still be WORKING; an unreadable read (429, timeout, 5xx,
                # anything) is not a dead order. Keep its id, post NOTHING this pass, and re-read it on the next one
                # (the spirit of r128's lost-close rule). At r137 the id was dropped here and a fresh full close
                # posted beside the live one: two closes for one position.
                self._alert_live_exit_once(
                    trade_id, "resume-read",
                    f"LIVE close {trade_id[:8]}: the kept close order {order_id} could not be read ({e}) — "
                    f"nothing posted; it is re-read next pass, position stays OPEN")
                if not self._kept_read_give_up_due(record, reason):
                    return FillResult(confirmed=False, partial=done_qty > 0, order_id=str(order_id),
                                      detail="kept close order unreadable; nothing posted; re-read next pass")
                # r138 (EXIT.14): the end-of-day close has begun - the order's own read no longer decides; the
                # broker's book and positions do (cancel every working order on the contract, confirm each dead,
                # then close what the broker still holds, so the 15:55 cross still happens).
                res = self._give_up_kept_order(record, session, account, order_id, prior, total, trade_id)
                if isinstance(res, FillResult):
                    return res
                prior = list(record.get("_live_exit_fills") or [])
                done_qty = sum(q for q, _ in prior)
                remaining = int(res)
                order_id, placed = None, None

        if placed is not None and placed.status in self._DEAD_STATES:
            # Prior order died between passes — harvest any partial it made.
            fill = self._net_fill_price(record, placed)
            record.pop("_live_exit_order_id", None)
            order_id, placed = None, None
            if fill is not None and fill[0] > 0:
                prior.append(fill)
                record["_live_exit_fills"] = prior
                done_qty  = sum(q for q, _ in prior)
                remaining = total - int(done_qty)
                if remaining <= 0:
                    return self._book_from_fills(record, prior, total,
                                                 record.get("_live_exit_last_order_id"))
            if getattr(self, "_stop_carry", True):
                self._count_stop_attempt(record, reason)     # r139 (EXIT.15): that attempt ended unfilled

        if placed is None and record.get("_live_exit_held_check"):
            # r138 (EXIT.14): after a give-up found the broker holding LESS than the record's remainder, every fresh
            # close is sized from the broker's positions (never more than it holds: no short), nothing when gone.
            held = self._held_qty(record, session, account)
            if held is None or held <= 0:
                self._alert_live_exit_once(
                    trade_id, "giveup-gone",
                    f"LIVE close {trade_id[:8]}: the broker holds none of this position (or its positions are "
                    f"unreadable) — NO new close; the reconcile settles the row. Check the broker.")
                return FillResult(confirmed=False, partial=done_qty > 0,
                                  detail="give-up: the broker holds none (or unreadable); nothing posted")
            remaining = min(remaining, int(held))
        if placed is None and record.get("_live_exit_replaced"):
            # r214 (EXIT.21): a replaced order's fills are not final yet - its quantity is unknown, so nothing posts.
            return FillResult(confirmed=False, partial=done_qty > 0,
                              detail=f"replaced order {record['_live_exit_replaced'][0]} not yet terminal; its fills "
                                     f"decide the remainder; nothing posted")
        if placed is None:
            # 🔴 r139 (EXIT.17, audit S3): the close is priced off the feed store's marks as they stand NOW (a local
            # read, no broker call), and only when the quote itself is under EXIT_QUOTE_MAX_AGE_S old. No fresh mark
            # -> the no-mark close (before the cross nothing posts and it pages once; at the cross it crosses).
            mark_price = self._post_mark(record, mark_price)
            _stale = record.pop("_exit_quote_stale", None)          # r178 (MARK.2): a mark close's 2 s quote rule
            if _stale and mark_price is None and hard_close_order_mode(now_et()) != "market":
                logger.info(f"[mark] {trade_id[:8]}: close not posted - {_stale}; the next pass re-reads")
                return FillResult(confirmed=False, partial=done_qty > 0,
                                  detail=f"mark: no quote under {_MO.MARK_QUOTE_MAX_AGE_S:.0f} s old ({_stale}); "
                                         f"nothing posted")
            # 🔴 r214 (EXIT.21) — THE HARD CAP: this close plus every other working close on the contract never
            # exceeds what the broker holds (an over-fill on a put close is a real short put; no naked calls). Read
            # only when an order can post (a single leg with no mark before the cross posts nothing: no read).
            _can_post = (mark_price is not None or hard_close_order_mode(now_et()) == "market"
                         or not self._paper_strict_shape(record))
            room = self._close_room(record, session, account) if _can_post else None
            if room is not None and room < remaining:
                if room <= 0:
                    self._alert_live_exit_once(
                        trade_id, "close-cap",
                        f"LIVE close {trade_id[:8]}: HARD CAP - the broker-held position less the other working "
                        f"closes on the contract leaves {room} to close; the record expects {remaining} — NOTHING "
                        f"posted (a close past the position opens a short). Check the broker.")
                    return FillResult(confirmed=False, partial=done_qty > 0,
                                      detail=f"hard cap: room {room} < {remaining}; nothing posted")
                self._alert_live_exit_once(
                    trade_id, "close-cap",
                    f"LIVE close {trade_id[:8]}: HARD CAP - the broker-held position less the other working closes "
                    f"on the contract leaves {room}; the record expects {remaining} — closing {room} only")
                remaining = room
            placed = self._submit_live_close(record, remaining, mark_price,
                                             reason=reason)
            _refused = record.pop("_exit_refused", None)
            if placed is None and _refused:
                # r139 (EXIT.16, audit S1): the broker answered and said no - nothing is working. The rung is
                # refused, the attempt counts toward a stop's escalation, the broker's reason pages once per reason.
                self._on_refusal(record, reason, _refused, trade_id)
                return FillResult(confirmed=False, partial=done_qty > 0, detail=f"refused: {_refused}")
            if placed is None and record.pop("_exit_nomark_hold", None):
                return FillResult(confirmed=False, detail="no mark before the cross; nothing posted")   # F3
            if placed is None and _is_lost_close_id(record.get("_live_exit_order_id")):
                return FillResult(confirmed=False, partial=done_qty > 0,
                                  detail="close reply lost; the broker's book is read before any new close")   # r128
            if placed is None:
                self._alert_live_exit_once(
                    trade_id, "submit",
                    f"LIVE close SUBMIT FAILED {trade_id[:8]} — position stays "
                    f"OPEN; retry loop engaged")
                return FillResult(confirmed=False, detail="submit failed")
            order_id = placed.id
            record["_live_exit_order_id"]      = order_id
            record["_live_exit_last_order_id"] = order_id
            record.setdefault("_live_exit_posted_ids", []).append(str(order_id))   # r128: never adopted twice
            self._exit_state_save(record)    # B3: a kill mid-poll resumes THIS order
            logger.info(f"LIVE exit {trade_id[:8]}: close submitted, order "
                        f"{order_id}, qty={remaining} — awaiting broker fill")

        # ── 2. Poll to a bounded deadline; cancel-and-resolve on timeout ─────
        poll     = max(0.0, float(getattr(_cfg, "LIVE_FILL_POLL_SECONDS", 2.0)))
        deadline = time.monotonic() + float(deadline_s if deadline_s is not None      # r178: a mark order's 2 s
                                            else getattr(_cfg, "LIVE_FILL_DEADLINE_SECONDS", 30.0))
        cancel_requested = False
        _pre_read = None                     # r139 (EXIT.18): the read taken after a cancel that raised
        _no_replace = False                  # r214 (EXIT.21): an over-covering replacement is cancelled, never re-priced
        _cap_note = None                     # r239 (PAGE.3): a HARD CAP refusal's page head, sent with its outcome
        # r216 (LEAD.5): a LED mark close (reprice given, the lead on the record) rests at least the class's measured
        # post -> rest time, polls every lead_matrix.POLL_S, and is REPLACED only when its led price moves to another
        # row (one option tick); an unchanged row keeps resting. Anything else: r214's 2 s cadence, unchanged.
        _led = reprice is not None and record.get("_exit_lead") is not None
        if _led:
            from execution import lead_matrix as _LM
            _life = _LM.min_life_s(str(record.get("symbol", "") or ""))
            poll = _LM.POLL_S
            deadline = time.monotonic() + _life
        while True:
            _hb_touch("live-exit poll")      # r295 (LIVE.2): the watchdog must not read a laddering bot as hung
            if _pre_read is not None:
                placed, _pre_read = _pre_read, None
            else:
                try:
                    placed = sdk_result(account.get_order(session, order_id))   # B0
                except Exception as e:
                    logger.warning(f"LIVE exit {trade_id[:8]}: poll error ({e}) — retrying")
            status = placed.status

            if status == OrderStatus.FILLED:
                fill = self._net_fill_price(record, placed)
                if _cap_note:                                  # r239 (PAGE.3): the refused order had filled
                    self._cap_outcome(trade_id, _cap_note, (
                        "the order reads FILLED (its fills unreadable)" if fill is None or fill[0] <= 0 else
                        f"the order had already FILLED {fill[0]:g} of {self._order_qty(placed)} at {fill[1]:.2f}")
                        + " — nothing cancelled, nothing re-posted")
                    _cap_note = None
                if fill is None or fill[0] <= 0:
                    # Broker says filled but fills unreadable — refuse to book
                    # fiction. 🔴 r138 (EXIT.12, M2): KEEP the order id (it stays in the row's live_exit_state), so
                    # the next pass re-reads THIS order's fills and books them once, and never posts a second
                    # close on a position the broker already closed. At r137 the id was dropped here and the next
                    # pass posted a fresh sell-to-close. One page per trade.
                    self._alert_live_exit_once(
                        trade_id, "fills-unreadable",
                        f"LIVE close {trade_id[:8]}: order {order_id} reads FILLED but its fills are unreadable — "
                        f"NOT booked, nothing new posted; its fills are re-read each pass until they read")
                    return FillResult(confirmed=False, partial=done_qty > 0, order_id=str(order_id),
                                      detail="filled but fills unreadable; refusing to book; re-read next pass")
                record.pop("_live_exit_order_id", None)
                prior.append(fill)
                record["_live_exit_fills"] = prior
                if sum(q for q, _ in prior) >= total:
                    return self._book_from_fills(record, prior, total, order_id)
                # Defensive: FILLED for less than requested → treat as partial.
                return self._partial_result(record, prior, total, order_id, trade_id)

            if status == OrderStatus.REJECTED:
                if _cap_note:                                  # r239 (PAGE.3)
                    self._cap_outcome(trade_id, _cap_note, "the order was REJECTED — nothing re-posted this pass")
                    _cap_note = None
                record.pop("_live_exit_order_id", None)
                self._count_stop_attempt(record, reason)     # r139 (EXIT.15): a rejected stop attempt counts
                why = getattr(placed, "reject_reason", None) or "unknown"
                self._alert_live_exit_once(
                    trade_id, "reject",
                    f"LIVE close REJECTED {trade_id[:8]} order {order_id}: {why} "
                    f"— position stays OPEN; retry loop engaged")
                return FillResult(confirmed=False, order_id=str(order_id),
                                  detail=f"rejected: {why}")

            if status in self._DEAD_STATES:
                if _cap_note:                                  # r239 (PAGE.3): cancelled - the re-post is within the cap
                    _pf = self._net_fill_price(record, placed)
                    self._cap_outcome(trade_id, _cap_note, "cancelled and re-posted within the cap" + (
                        f" ({_pf[0]:g} of {self._order_qty(placed)} filled first at {_pf[1]:.2f})"
                        if _pf is not None and _pf[0] > 0 else ""))
                    _cap_note = None
                if getattr(placed, "replacing_order_id", None) and not cancel_requested:
                    # r214 (EXIT.21): replaced (a replace whose reply was lost): harvest it, adopt the replacement.
                    _fw = self._follow_replacement(record, session, account, placed, trade_id)
                    if isinstance(_fw, FillResult):
                        return _fw
                    placed, order_id = _fw, _fw.id
                    prior = list(record.get("_live_exit_fills") or [])
                    done_qty = sum(q for q, _ in prior)
                    _pre_read = placed
                    continue
                return self._resolve_dead_order(record, placed, prior, total,
                                                order_id, trade_id, reason=reason)

            # Still working.
            if time.monotonic() >= deadline:
                if (_led and not cancel_requested and not _no_replace and reprice.may()
                        and record.get("_exit_lead") is not None):
                    # r216 (LEAD.5): the same row -> keep resting (no broker write); another row -> the replace below.
                    _sd = "buy" if record.get("is_short_position") else "sell"
                    _npx, _nhow = self._close_px_now(record, _sd, reason)
                    _wk = record.get("_exit_last_limit")
                    if _npx is not None and _wk is not None:
                        _qb, _qa = self._exit_quote(record)
                        _nr = self._round_to_tick(_npx, record, single_leg=True, side=_sd,
                                                  bid=self._snap_bid(record, _qb), ask=_qa)
                        if abs(float(_nr) - float(_wk)) < 1e-6:
                            deadline = time.monotonic() + poll
                            time.sleep(poll)
                            continue
                        logger.info(f"LIVE exit {trade_id[:8]}: led row moved - working {float(_wk):.2f}, now "
                                    f"{float(_nr):.2f} ({_nhow}) - replacing")
                if not cancel_requested and reprice is not None and not _no_replace and reprice.may():
                    # 🔴 r214 (EXIT.21) — A RE-PRICE IS A REPLACE: the broker swaps the price on the working close in
                    # one call (exactly one working close, no cancel-confirm-dead wait). Any refusal / error / a
                    # condition not met -> rep.kind "legacy" and the cancel below runs exactly as before.
                    rep = self._replace_close(record, session, account, placed, order_id, prior, total,
                                              mark_price, reason, trade_id)
                    if rep.kind == "legacy" and getattr(rep, "cap_note", None):
                        _cap_note = rep.cap_note               # r239 (PAGE.3): paged with the cancel's outcome
                    if rep.kind == "result":
                        return rep.res
                    if rep.kind in ("replaced", "resolve"):
                        if rep.kind == "replaced":
                            reprice.n += 1
                            order_id = rep.order.id
                            prior = list(record.get("_live_exit_fills") or [])
                            done_qty = sum(q for q, _ in prior)
                            deadline = time.monotonic() + float(deadline_s if deadline_s is not None
                                                                else _MO.MARK_ORDER_DEADLINE_S)
                            if _led:
                                deadline = time.monotonic() + _life     # r216: a replacement rests its own life
                            if rep.overcover:
                                _no_replace = True
                                deadline = 0.0         # cancel the over-covering replacement now (the path below)
                        _pre_read = rep.order
                        continue
                if not cancel_requested:
                    try:
                        sdk_result(account.delete_order(session, order_id))   # B0
                        cancel_requested = True
                        record["_exit_escalated"] = 1        # N.5: ladder did not simply fill
                        # Short grace window to resolve the cancel/fill race:
                        # the order may have filled while the cancel was in
                        # flight — the next polls tell us which won.
                        deadline = time.monotonic() + max(3 * poll, 6.0)
                        logger.warning(f"LIVE exit {trade_id[:8]}: deadline hit — "
                                       f"cancel requested for order {order_id}; "
                                       f"resolving race")
                        continue
                    except Exception as e:
                        # 🔴 r139 (EXIT.18, audit S4): a cancel the broker refused because the order JUST FILLED (or
                        # died) is not an unfilled close. Read the order once - only on this path - and let the
                        # loop book or resolve it now; still working (or unreadable) -> as before.
                        try:
                            _after = sdk_result(account.get_order(session, order_id))   # B0
                        except Exception:                              # noqa: BLE001
                            _after = None
                        if _after is not None and (getattr(_after, "status", None) == OrderStatus.FILLED
                                                   or getattr(_after, "status", None) in self._DEAD_STATES
                                                   or getattr(_after, "status", None) == OrderStatus.REJECTED):
                            logger.info(f"LIVE exit {trade_id[:8]}: cancel of {order_id} raised ({e}); the order "
                                        f"reads {_after.status} - resolved this pass")
                            _pre_read = _after
                            continue
                        # Cancel failed — the order may still be working. Keep
                        # the order id on the record so the NEXT tick RESUMES
                        # this order rather than double-submitting.
                        if _cap_note:                          # r239 (PAGE.3)
                            self._cap_outcome(trade_id, _cap_note, "the cancel failed — nothing re-posted; the same "
                                                                   "order resumes next tick")
                            _cap_note = None
                        self._alert_live_exit_once(
                            trade_id, "deadline",
                            f"LIVE close UNFILLED at deadline {trade_id[:8]} "
                            f"order {order_id}; cancel failed ({e}) — resuming "
                            f"same order next tick, position stays OPEN")
                        return FillResult(confirmed=False, partial=done_qty > 0,
                                          order_id=str(order_id),
                                          detail="deadline; cancel failed; resuming next tick")
                else:
                    # Cancel didn't resolve within the grace window either.
                    if _cap_note:                              # r239 (PAGE.3)
                        self._cap_outcome(trade_id, _cap_note, "the cancel is still pending — nothing re-posted; the "
                                                               "same order resumes next tick")
                        _cap_note = None
                    self._alert_live_exit_once(
                        trade_id, "deadline",
                        f"LIVE close UNRESOLVED {trade_id[:8]} order {order_id} "
                        f"(cancel pending) — resuming next tick, position OPEN")
                    return FillResult(confirmed=False, partial=done_qty > 0,
                                      order_id=str(order_id),
                                      detail="deadline; cancel unresolved; resuming next tick")
            time.sleep(poll)

    @staticmethod
    def _kept_read_give_up_due(record: TradeRecord, reason: str) -> bool:
        """r138 (EXIT.14) — when an unreadable kept close order stops blocking: once the END-OF-DAY close drives it
        (a hard_close reason, which flatten_all sends from 15:45 for assignment risk and 15:50 for everything else,
        and the 15:55 cross), or this position's EOD close has begun by the clock (_eod_due). The operator's own
        schedule; no new number. Before then nothing posts beside the kept order (EXIT.11)."""
        try:
            return "hard_close" in (reason or "").lower() or bool(_eod_due(record))
        except Exception:                                      # noqa: BLE001
            return "hard_close" in (reason or "").lower()

    def _leg_symbols(self, record):
        syms = {str(record.get(k) or "").strip() for k in
                ("option_symbol", "short_symbol", "long_symbol", "lower_symbol", "center_symbol", "upper_symbol")}
        syms.discard("")
        return syms

    def _held_qty(self, record, session, account) -> Optional[float]:
        """r138 (EXIT.14) — the broker-reported quantity still held on EVERY leg (the smallest), None if unreadable."""
        syms = self._leg_symbols(record)
        try:
            held = {}
            for p in (sdk_result(account.get_positions(session)) or []):
                sy = str(getattr(p, "symbol", "") or "").strip()
                if sy in syms:
                    held[sy] = held.get(sy, 0.0) + abs(float(getattr(p, "quantity", 0) or 0))
        except Exception:                                      # noqa: BLE001
            return None
        return min(held.get(sy, 0.0) for sy in syms) if syms else None

    # ─── r214 (EXIT.21) — RE-PRICE BY REPLACE; THE CLOSE HARD CAP ─────────────
    # The operator 2026-12-21: "When we're closing, there is no harm done in stacking close-to-cover orders. The only
    # danger is buy to open." The account may hold cash-secured puts but no naked calls, so a close that fills past
    # the position is the one real danger (a put close over-filled is a real short put). So: a mark close's re-price
    # REPLACES the working order (tastytrade Account.replace_order, PUT /accounts/{n}/orders/{id}: same legs, the new
    # price; the broker answers with the replacement order) - one working close at all times, no cancel-confirm-dead
    # wait; and NO close is sent (new or replace) whose quantity plus every other working close on the contract
    # exceeds what the broker holds. Anything unexpected falls back to r178's cancel-confirm-dead-then-new path.
    _REPLACEABLE = {OrderStatus.LIVE, OrderStatus.RECEIVED, OrderStatus.ROUTED}

    @staticmethod
    def _order_left(o) -> int:
        """The quantity an order still works (the smallest leg's remaining_quantity, else its quantity less its
        fills); 0 when unreadable. Read from the broker's own order state, never assumed."""
        try:
            out = None
            for lg in (getattr(o, "legs", None) or []):
                rq = getattr(lg, "remaining_quantity", None)
                if rq is None:
                    q = float(getattr(lg, "quantity", 0) or 0)
                    rq = q - sum(float(f.quantity) for f in (getattr(lg, "fills", None) or []))
                rq = max(0, int(round(float(rq))))
                out = rq if out is None else min(out, rq)
            return int(out or 0)
        except Exception:                                      # noqa: BLE001
            return 0

    @staticmethod
    def _order_qty(o):
        """r239 (PAGE.3) — the order's own quantity (the smallest leg's), for a page; "?" when unreadable."""
        try:
            q = min(float(getattr(lg, "quantity", 0) or 0) for lg in (getattr(o, "legs", None) or []))
            return f"{q:g}" if q > 0 else "?"
        except Exception:                                      # noqa: BLE001
            return "?"

    def _cap_outcome(self, trade_id, note, outcome) -> None:
        """r239 (PAGE.3; REC-20261228-4) — the ONE close-cap page of a HARD CAP refusal, sent once the cancel's outcome
        is known: its head (order, works, room, record remainder, NOT replaced) and what the bot actually did. Text only;
        no broker call. Never raises."""
        try:
            self._alert_live_exit_once(trade_id, "close-cap", f"{note}; {outcome}")
        except Exception:                                      # noqa: BLE001
            pass

    def _close_room(self, record, session, account, exclude=()) -> Optional[int]:
        """r214 (EXIT.21) — how many contracts a close may still work: the broker-held quantity less the remaining
        quantity of every OTHER working close order on the contract (each leg; the smallest). The book is read before
        the positions, so a fill between the two reads can only understate the room. None when either read fails or
        the record has no legs (the caller then keeps the record's own remainder, today's rule)."""
        syms = self._leg_symbols(record)
        if not syms:
            return None
        ex = {str(x) for x in exclude}
        try:
            orders = sdk_result(account.get_live_orders(session)) or []
            held = {}
            for p in (sdk_result(account.get_positions(session)) or []):
                sy = str(getattr(p, "symbol", "") or "").strip()
                if sy in syms:
                    held[sy] = held.get(sy, 0.0) + abs(float(getattr(p, "quantity", 0) or 0))
            work = {sy: 0.0 for sy in syms}
            for o in orders:
                if str(getattr(o, "id", "")) in ex or getattr(o, "status", None) not in self._WORKING_STATES:
                    continue
                for lg in (getattr(o, "legs", None) or []):
                    sy = str(getattr(lg, "symbol", "") or "").strip()
                    a = getattr(lg, "action", "")
                    a = str(getattr(a, "value", None) or getattr(a, "name", None) or a).upper().replace(" ", "_")
                    if sy not in syms or "CLOSE" not in a:
                        continue
                    rq = getattr(lg, "remaining_quantity", None)
                    work[sy] += abs(float(rq if rq is not None else (getattr(lg, "quantity", 0) or 0)))
        except Exception as exc:                               # noqa: BLE001
            logger.warning(f"LIVE exit {str(record.get('trade_id', ''))[:8]}: close cap unreadable ({exc}) - the "
                           f"record's own remainder bounds the close")
            return None
        return int(min(held.get(sy, 0.0) - work[sy] for sy in syms))

    def _replace_close(self, record, session, account, placed, order_id, prior, total, mark_price, reason,
                       trade_id):
        """r214 (EXIT.21) — re-price the working mark close by REPLACING it. Returns SimpleNamespace(kind, ...):
        "replaced" (order = the replacement, now the one working close; overcover = it works more than the record or
        the cap allows, so the caller cancels it at once), "resolve" (order = the old order, which FILLED or died
        first: the caller's loop books / resolves it), "result" (res: nothing more this pass, e.g. a replace whose
        reply was lost: the LOST tag makes the next pass read the book first, r128) or "legacy" (the replace was not
        tried or did not take: the caller cancels as before). Never raises."""
        tid = str(trade_id)[:8]
        legacy = SimpleNamespace(kind="legacy")
        try:
            done = sum(q for q, _ in prior)
            left = self._order_left(placed)
            if (getattr(placed, "status", None) not in self._REPLACEABLE or getattr(placed, "editable", True) is False
                    or left <= 0 or record.get("_live_exit_replaced")):
                return legacy
            if not callable(getattr(account, "replace_order", None)):
                return legacy
            if getattr(placed, "order_type", None) == OrderType.MARKET or (
                    "hard_close" in (reason or "").lower() and hard_close_order_mode(now_et()) == "market"):
                return legacy                                  # the 15:55 cross: a MARKET close is never re-priced
            m = self._post_mark(record, None if record.get("_mark_legs") else mark_price)   # local, no broker call
            if record.pop("_exit_quote_stale", None) or m is None or m <= 0:
                return legacy
            room = self._close_room(record, session, account, exclude=(order_id,))
            if (room is not None and left > room) or left > total - int(done):
                # r239 (PAGE.3): the page waits for the cancel's outcome (the poll loop sends it via _cap_outcome).
                return SimpleNamespace(kind="legacy", cap_note=(
                    f"LIVE close {tid}: HARD CAP - order {order_id} works {left}, room {room}, record remainder "
                    f"{total - int(done)} — NOT replaced"))
        except Exception as exc:                               # noqa: BLE001
            logger.warning(f"LIVE exit {tid}: replace pre-check failed ({exc}) - cancel and re-post")
            return legacy
        old_limit = record.get("_exit_last_limit")
        self._replace_of = order_id
        self._replace_refusal = None
        new, err = None, None
        try:
            new = self._close_single_leg(session, account, record, left, m, False, reason=reason)
        except Exception as exc:                               # noqa: BLE001
            err = exc
        finally:
            self._replace_of = None
        if new is not None and getattr(new, "id", None) is not None and str(new.id) != str(order_id):
            return self._after_replace(record, session, account, order_id, new, total, room, trade_id, reason,
                                       old_limit)
        # The replace raised, was refused, or answered with no order: read the old order to learn what happened.
        why = (getattr(self, "_replace_refusal", None) or (_broker_refusal(err) if err is not None else None)
               or ("not a replaceable order" if err is None and new is None else None))
        try:
            old = sdk_result(account.get_order(session, order_id))
        except Exception as exc:                               # noqa: BLE001
            # EXIT.11: unreadable is not dead - keep the old id, post nothing, re-read next pass.
            self._alert_live_exit_once(trade_id, "replace-unread",
                                       f"LIVE close {tid}: replace of {order_id} failed ({err or why}) and the "
                                       f"order is unreadable ({exc}) — nothing posted; re-read next pass")
            return SimpleNamespace(kind="result", res=FillResult(
                confirmed=False, partial=bool(prior), order_id=str(order_id),
                detail="replace failed; kept close order unreadable; nothing posted; re-read next pass"))
        st = getattr(old, "status", None)
        if getattr(old, "replacing_order_id", None):
            _fw = self._follow_replacement(record, session, account, old, trade_id)
            if isinstance(_fw, FillResult):
                return SimpleNamespace(kind="result", res=_fw)
            return SimpleNamespace(kind="replaced", order=_fw, overcover=self._order_left(_fw) > max(
                0, total - int(sum(q for q, _ in (record.get("_live_exit_fills") or [])))))
        if st == OrderStatus.FILLED or st == OrderStatus.REJECTED or st in self._DEAD_STATES:
            if st in self._DEAD_STATES and why is None:
                # the replace may have been accepted with its reply lost: book what the old order filled, then read
                # the broker's book before any new close (r128's lost-close path adopts the replacement).
                fill = self._net_fill_price(record, old)
                if fill is not None and fill[0] > 0:
                    record["_live_exit_fills"] = list(record.get("_live_exit_fills") or []) + [fill]
                    if sum(q for q, _ in record["_live_exit_fills"]) >= total:
                        return SimpleNamespace(kind="result", res=self._book_from_fills(
                            record, record["_live_exit_fills"], total, order_id))
                record["_live_exit_order_id"] = f"{LOST_CLOSE_TAG}{_epoch_now():.3f}"
                self._exit_state_save(record)
                self._alert_live_exit_once(trade_id, "replace-lost",
                                           f"LIVE close {tid}: the replace of {order_id} raised ({err}) and the order "
                                           f"reads {st} — the replacement may be working; NO new close until the "
                                           f"broker's book is read")
                return SimpleNamespace(kind="result", res=FillResult(
                    confirmed=False, partial=bool(record.get("_live_exit_fills")),
                    detail="replace reply lost; the broker's book is read before any new close"))
            return SimpleNamespace(kind="resolve", order=old)
        logger.info(f"[mark] {tid}: replace of {order_id} did not take ({why or err}) - cancel and re-post")
        return legacy

    def _after_replace(self, record, session, account, old_id, new, total, room, trade_id, reason, old_limit=None):
        """The broker accepted the replace: `new` is the one working close. The old order's fills (a partial before
        the replace) are read from the broker and harvested; the replacement's quantity is read from its reply. If
        it works more than the record's remainder or the cap, it is cancelled at once (overcover)."""
        tid = str(trade_id)[:8]
        done0 = sum(q for q, _ in (record.get("_live_exit_fills") or []))
        record["_live_exit_order_id"] = new.id
        record["_live_exit_last_order_id"] = new.id
        record.setdefault("_live_exit_posted_ids", []).append(str(new.id))
        record.setdefault("_live_exit_replaced", []).append(str(old_id))
        self._exit_state_save(record)
        for _i in range(REPLACE_SETTLE_READS):         # the replaced order reads terminal at once or within ~0.5 s
            if self._harvest_replaced(record, session, account):
                break
            time.sleep(REPLACE_SETTLE_STEP_S)
        record["_exit_escalated"] = 1                          # N.5: the close did not simply fill
        self._count_stop_attempt(record, reason)               # the replaced price ended unfilled
        try:
            if old_limit is not None:
                _new_limit = record.get("_exit_last_limit")
                self._exit_walk_refused(record, float(old_limit))   # the REPLACED price ended unfilled
                record["_exit_last_limit"] = _new_limit
        except Exception:                                      # noqa: BLE001
            pass
        done = sum(q for q, _ in (record.get("_live_exit_fills") or []))
        old_fill = done - done0
        left = self._order_left(new)
        cap = total - int(done)
        if room is not None:
            cap = min(cap, int(room - max(0.0, old_fill)))
        over = left > cap or bool(record.get("_live_exit_replaced"))
        logger.info(f"[mark] {tid}: close order {old_id} unfilled - REPLACED by order {new.id} @ "
                    f"{float(record.get('_exit_last_limit') or 0):.2f} (works {left}; {done:g}/{total} filled; one "
                    f"working close)")
        if over:
            self._alert_live_exit_once(
                trade_id, "replace-overcover",
                f"LIVE close {tid}: replacement {new.id} works {left} but only {max(cap, 0)} may "
                f"{'(the replaced order is not yet terminal)' if record.get('_live_exit_replaced') else ''}"
                f"— cancelling it now; the remainder re-posts within the cap")
        return SimpleNamespace(kind="replaced", order=new, overcover=over)

    def _harvest_replaced(self, record, session, account) -> bool:
        """Read every order this close replaced; one that reads terminal adds its fills to the record (once) and is
        dropped from the list. True when none is left pending. Never raises."""
        pend = [str(x) for x in (record.get("_live_exit_replaced") or [])]
        keep = []
        for oid in pend:
            try:
                o = sdk_result(account.get_order(session, oid))
            except Exception:                                  # noqa: BLE001
                keep.append(oid)
                continue
            if getattr(o, "status", None) in self._WORKING_STATES:
                keep.append(oid)                               # a fill may still land on it: not final
                continue
            fill = self._net_fill_price(record, o)
            if fill is not None and fill[0] > 0:
                record["_live_exit_fills"] = list(record.get("_live_exit_fills") or []) + [fill]
                logger.warning(f"LIVE exit {str(record.get('trade_id', ''))[:8]}: replaced order {oid} filled "
                               f"{fill[0]:g} @ {fill[1]:.4f} before the replace - counted")
        if keep:
            record["_live_exit_replaced"] = keep
        else:
            record.pop("_live_exit_replaced", None)
        self._exit_state_save(record)
        return not keep

    def _follow_replacement(self, record, session, account, old, trade_id):
        """A dead order that names its replacement (replacing_order_id): harvest the old order's fills and adopt the
        replacement as the working close. Returns the replacement order, or a FillResult when it cannot be read (its
        id is kept: the next pass resumes it; nothing new posts)."""
        new_id = getattr(old, "replacing_order_id", None)
        fill = self._net_fill_price(record, old)
        if fill is not None and fill[0] > 0:
            record["_live_exit_fills"] = list(record.get("_live_exit_fills") or []) + [fill]
        record["_live_exit_order_id"] = new_id
        record["_live_exit_last_order_id"] = new_id
        if str(new_id) not in [str(x) for x in (record.get("_live_exit_posted_ids") or [])]:
            record.setdefault("_live_exit_posted_ids", []).append(str(new_id))
        self._exit_state_save(record)
        logger.warning(f"LIVE exit {str(trade_id)[:8]}: order {old.id} was REPLACED by {new_id} - adopted")
        try:
            return sdk_result(account.get_order(session, new_id))
        except Exception as exc:                               # noqa: BLE001
            return FillResult(confirmed=False, partial=bool(record.get("_live_exit_fills")), order_id=str(new_id),
                              detail=f"replacement {new_id} unreadable ({exc}); re-read next pass")

    def _give_up_kept_order(self, record, session, account, order_id, prior, total, trade_id):
        """r138 (EXIT.14) — the kept close order cannot be read and the end-of-day close has begun. Resolve from the
        broker's OWN book instead of the order: read the live orders, cancel EVERY working order on the contract and
        confirm each dead (the same grace as the deadline cancel), read the positions, harvest the kept order's
        fills from the book's copy (a kept order FILLED there books once and posts nothing), and return the
        quantity to close - the broker-reported remainder, never more than it holds. Returns a FillResult when nothing may post
        this pass (the book or the positions unreadable: today's behaviour, page once; a cancel unconfirmed; the
        position gone). Runs only on this abnormal path; never raises."""
        syms = self._leg_symbols(record)

        def _book():
            return sdk_result(account.get_live_orders(session)) or []

        def _on_contract(o):
            return any(str(getattr(lg, "symbol", "") or "").strip() in syms for lg in (getattr(o, "legs", None) or []))
        try:
            orders = _book()
        except Exception as e:                                 # noqa: BLE001
            self._alert_live_exit_once(trade_id, "giveup-book",
                                       f"LIVE close {trade_id[:8]}: the kept close order {order_id} is unreadable at "
                                       f"the end-of-day close and the broker's book is UNREADABLE too ({e}) — nothing "
                                       f"posts until one reads; position may still be OPEN. Check the broker.")
            return FillResult(confirmed=False, partial=bool(prior), order_id=str(order_id),
                              detail=f"give-up: book unreadable ({e}); nothing posted")
        kept = next((o for o in orders if str(getattr(o, "id", "")) == str(order_id)), None)
        working = [o for o in orders if _on_contract(o) and getattr(o, "status", None) in self._WORKING_STATES]
        for o in working:
            try:
                sdk_result(account.delete_order(session, o.id))
            except Exception as e:                             # noqa: BLE001
                logger.warning(f"LIVE exit {trade_id[:8]}: give-up cancel of {o.id} raised ({e}); the book decides")
        if working:
            poll = max(0.0, float(getattr(_cfg, "LIVE_FILL_POLL_SECONDS", 2.0)))
            until = time.monotonic() + max(3 * poll, 6.0)
            while True:
                try:
                    orders = _book()
                except Exception:                              # noqa: BLE001
                    orders = None
                if orders is not None and not any(_on_contract(o) and getattr(o, "status", None)
                                                  in self._WORKING_STATES for o in orders):
                    break
                if time.monotonic() >= until:
                    self._alert_live_exit_once(trade_id, "giveup-cancel",
                                               f"LIVE close {trade_id[:8]}: give-up could not confirm every working "
                                               f"order on the contract dead — nothing posted; retried next pass")
                    return FillResult(confirmed=False, partial=bool(prior), order_id=str(order_id),
                                      detail="give-up: a working order on the contract is not confirmed dead; "
                                             "nothing posted")
                time.sleep(poll)
            kept = next((o for o in orders if str(getattr(o, "id", "")) == str(order_id)), kept)
        held = self._held_qty(record, session, account)
        if held is None:
            self._alert_live_exit_once(trade_id, "giveup-pos",
                                       f"LIVE close {trade_id[:8]}: give-up cannot read the positions — nothing "
                                       f"posted; retried next pass")
            return FillResult(confirmed=False, partial=bool(prior), order_id=str(order_id),
                              detail="give-up: positions unreadable; nothing posted")
        # Every order on the contract is dead: the kept order is finished. What it filled (the book's copy):
        kfill = self._net_fill_price(record, kept) if kept is not None else None
        kfill = kfill if (kfill is not None and kfill[0] > 0) else None
        remaining = total - int(sum(q for q, _ in prior) + (kfill[0] if kfill else 0))
        if remaining > 0 and held <= 0:
            # Nothing held and the fills do not explain it: post NOTHING (never a short). The kept id stays (with
            # held_check, in the row too), so every later pass ends here, or sizes from the positions.
            record["_live_exit_held_check"] = 1
            self._alert_live_exit_once(trade_id, "giveup-gone",
                                       f"LIVE close {trade_id[:8]}: the kept order {order_id} is dead and the broker "
                                       f"holds none of the position — NO new close; the reconcile settles the row. "
                                       f"Check the broker.")
            return FillResult(confirmed=False, partial=bool(prior), order_id=str(order_id),
                              detail="give-up: the broker holds none; nothing posted")
        record.pop("_live_exit_order_id", None)
        if kfill:
            prior.append(kfill)
            record["_live_exit_fills"] = prior
        if remaining <= 0:
            return self._book_from_fills(record, prior, total, order_id)
        if held < remaining:
            record["_live_exit_held_check"] = 1
            self._alert_live_exit_once(trade_id, "giveup-short",
                                       f"LIVE close {trade_id[:8]}: the broker holds {held:g}, the record expects "
                                       f"{remaining} — closing {held:g} only (never a short); check the broker")
        logger.warning(f"LIVE exit {trade_id[:8]}: kept order {order_id} unreadable at the end-of-day close — every "
                       f"order on the contract confirmed dead; closing the broker-held {min(remaining, int(held))}")
        return min(remaining, int(held))

    def _resolve_lost_close(self, record, session, account, lost_id, remaining):
        """r128 (ERC.1) — a prior close post's reply was lost. Returns (order, "") to ADOPT a close the broker holds,
        (None, "") when the book shows none and the broker still holds the position (post fresh), or (None, why) when
        nothing may post this pass (an order may still be in flight, the book or the positions are unreadable, or the
        position is gone). Never raises."""
        from execution.order_guard import _opened_ts, _has_fills
        tid = str(record.get("trade_id", ""))
        try:
            t0 = float(str(lost_id)[len(LOST_CLOSE_TAG):])
        except (TypeError, ValueError):
            t0 = 0.0                                           # no instant: every close order on the legs counts
        syms = {str(record.get(k) or "").strip() for k in
                ("option_symbol", "short_symbol", "long_symbol", "lower_symbol", "center_symbol", "upper_symbol")}
        syms.discard("")
        known = {str(x) for x in (record.get("_live_exit_posted_ids") or [])}
        if record.get("_live_exit_last_order_id") is not None:
            known.add(str(record["_live_exit_last_order_id"]))
        try:
            orders = sdk_result(account.get_live_orders(session)) or []
        except Exception as e:                                 # noqa: BLE001
            self._alert_live_exit_once(tid, "lost-book",
                                       f"LIVE close {tid[:8]}: reply lost and the broker's book is UNREADABLE ({e}) "
                                       f"— nothing posts until it reads; position stays OPEN")
            return None, f"lost close: book unreadable ({e}); nothing posted"
        cands = []
        for o in orders:
            oid = str(getattr(o, "id", "") or "")
            legs = getattr(o, "legs", None) or []
            if not oid or oid in known or not legs:
                continue
            if not any(str(getattr(lg, "symbol", "") or "").strip() in syms for lg in legs):
                continue
            acts = [getattr(lg, "action", "") for lg in legs]
            acts = [str(getattr(a, "value", None) or getattr(a, "name", None) or a).upper().replace(" ", "_")
                    for a in acts]
            if not all("CLOSE" in a for a in acts):
                continue                                       # an opening order is the entry guard's, never a close
            ts = _opened_ts(o)
            if ts is not None and t0 and ts < t0 - LOST_CLOSE_SLACK_S:
                continue
            if getattr(o, "status", None) in self._DEAD_STATES | {OrderStatus.REJECTED} and not _has_fills(o):
                continue                                       # died with nothing filled: not a close
            cands.append(o)
        if cands:
            cands.sort(key=lambda o: _opened_ts(o) or 0.0)
            live = [o for o in cands if getattr(o, "status", None) not in self._DEAD_STATES | {OrderStatus.FILLED}]
            pick = (live or cands)[-1]
            if len(cands) > 1:
                self._alert_live_exit_once(tid, "lost-many",
                                           f"LIVE close {tid[:8]}: reply lost and the book holds {len(cands)} close "
                                           f"orders on its legs ({', '.join(str(o.id) for o in cands)}) — adopting "
                                           f"{pick.id}; check the broker")
            logger.warning(f"LIVE exit {tid[:8]}: the lost close is order {pick.id} "
                           f"(status={getattr(pick, 'status', None)}) — ADOPTED, no new close posted")
            return pick, ""
        age = _epoch_now() - t0 if t0 else LOST_CLOSE_GRACE_S          # r169 (CLOCK.1)
        if age < LOST_CLOSE_GRACE_S:
            return None, (f"lost close: no order in the book yet, waiting "
                          f"{LOST_CLOSE_GRACE_S - age:.0f}s more; nothing posted")
        try:
            held = {}
            for p in (sdk_result(account.get_positions(session)) or []):
                s = str(getattr(p, "symbol", "") or "").strip()
                if s in syms:
                    held[s] = held.get(s, 0.0) + abs(float(getattr(p, "quantity", 0) or 0))
        except Exception as e:                                 # noqa: BLE001
            self._alert_live_exit_once(tid, "lost-pos",
                                       f"LIVE close {tid[:8]}: reply lost, no order in the book, and the positions "
                                       f"are UNREADABLE ({e}) — nothing posts until they read; position stays OPEN")
            return None, f"lost close: positions unreadable ({e}); nothing posted"
        short = sorted(s for s in syms if held.get(s, 0.0) < remaining)
        if short:
            self._alert_live_exit_once(tid, "lost-gone",
                                       f"LIVE close {tid[:8]}: reply lost, no close order in the book, and the broker "
                                       f"no longer holds {remaining} of {', '.join(short)} — NO new close (it could "
                                       f"open a short); the reconcile settles the row. Check the broker.")
            return None, "lost close: no order in the book and the position is not held; nothing posted"
        logger.warning(f"LIVE exit {tid[:8]}: the lost close left no order at the broker and the position is still "
                       f"held — a fresh close posts")
        return None, ""

    def _resolve_dead_order(self, record, placed, prior, total,
                            order_id, trade_id, reason=None) -> FillResult:
        """A close order reached a terminal non-FILLED state. Harvest whatever
        partial fills it made, then either book (if cumulative fills now cover
        the position — the cancel/fill race can end here), report a partial, or
        report a clean miss. Never books a partial as whole."""
        record.pop("_live_exit_order_id", None)
        fill = self._net_fill_price(record, placed)
        if fill is not None and fill[0] > 0:
            prior.append(fill)
            record["_live_exit_fills"] = prior
            if sum(q for q, _ in prior) >= total:
                return self._book_from_fills(record, prior, total, order_id)
            self._count_stop_attempt(record, reason)     # r112 (AM.2): a partial escalates too
            return self._partial_result(record, prior, total, order_id, trade_id)
        # r112 (AM.2): one more unfilled pass - a floor-policy stop escalates on it (_close_single_leg).
        # r139 (EXIT.15): only an attempt made under a floor-policy reason counts (a walk's misses never do).
        self._count_stop_attempt(record, reason)
        # r105 — the rung did not fill: refuse it so the next tick posts the
        # NEXT rung rather than re-offering a price the book already declined.
        try:
            self._exit_walk_refused(record, float(record.get("_exit_last_limit") or 0.0))
        except Exception:                                      # noqa: BLE001
            pass
        if self._mark_priced(record):
            # r178 (MARK.2): a 2 s mark order that missed is the rapid loop's normal step, not news; the 90 s
            # still-unfilled net (_close_watch_end, CRITICAL) pages a close that keeps missing.
            logger.info(f"[mark] {trade_id[:8]}: close order {order_id} ended {placed.status}, zero fills")
        else:
            self._alert_live_exit_once(
                trade_id, "unfilled",
                f"LIVE close NOT FILLED by deadline {trade_id[:8]} (order {order_id} "
                f"ended {placed.status}, zero fills) — position stays OPEN; "
                f"re-pricing and retrying")
        return FillResult(confirmed=False, order_id=str(order_id),
                          detail=f"not filled ({placed.status}); re-price and retry")

    def _count_stop_attempt(self, record: TradeRecord, reason) -> None:
        """r139 (EXIT.15, audit S2) — one more attempt of a STOP that did not close the position (unfilled, partial,
        rejected or refused). Counted only under a floor-policy reason (_exit_policy, the declared pricing included),
        for that reason (_stop_key); kept in live_exit_state, so a restart continues the count."""
        if reason is None:
            reason = record.get("_live_exit_reason") or ""
        try:
            if self._exit_policy(record, reason) != "floor":
                return
        except Exception:                                      # noqa: BLE001
            return
        record["_stop_unfilled"] = int(record.get("_stop_unfilled") or 0) + 1
        record["_stop_reason"] = _stop_key(reason)

    def _on_refusal(self, record: TradeRecord, reason: str, why: str, trade_id: str) -> None:
        """r139 (EXIT.16, audit S1) — the broker refused the close post (its parsed error, or a reply carrying
        errors). Nothing is working, so no LOST tag. The rung is refused (the next pass posts the next one), a
        stop's attempt counts, and the broker's reason pages once per distinct reason per trade."""
        try:
            self._exit_walk_refused(record, float(record.get("_exit_last_limit") or 0.0))
        except Exception:                                      # noqa: BLE001
            pass
        self._count_stop_attempt(record, reason)
        self._alert_live_exit_once(
            trade_id, f"refused:{_stop_key(why)[:80]}",
            f"LIVE close REFUSED {trade_id[:8]} by the broker: {why} — nothing working; position stays OPEN; "
            f"the next pass re-prices and retries")

    def _post_mark(self, record: TradeRecord, mark_price: Optional[float]) -> Optional[float]:
        """r139 (EXIT.17, audit S3) — the mark this close posts at, re-read from the feed store just before it posts.

        position_manager stamps a priced record with the legs behind its mark (_mark_legs: [(streamer symbol, sign)])
        and the quote's OWN update time (_mark_epoch, the store's updated_epoch; a REST mark: the read's time). Here
        the legs are re-read from chain_marks (local, read-only; no broker call) and the FRESHEST stored mark is used,
        whatever the tick copied. dxFeed is event-driven, so an unchanged quote is still the current quote: the mark
        is treated as missing (today's no-mark close) only when its real age exceeds the feed's own staleness rule,
        options_chain.OT_CHAIN_STALE_S (120 s, the rule _read_marks applies; no new threshold). The re-read two-sided
        quote is re-stashed for the walk and the stop's touch step. The quote's age is logged on every post
        (_exit_mark_age_s rides the post's [ladder] line). A mark with no stamp (a hand-built record) is used as
        before."""
        record.pop("_exit_mark_age_s", None)
        legs = record.get("_mark_legs")
        ep = record.get("_mark_epoch")
        if not legs and ep is None:
            return mark_price
        try:
            from data.options_chain import OT_CHAIN_STALE_S as _limit
        except Exception:                                      # noqa: BLE001
            _limit = 120.0
        # r178 (MARK.2): a mark-priced close takes only a quote under MARK_QUOTE_MAX_AGE_S (2 s; an unchanged row on a
        # live stream passes - mark_order.quote_fresh), re-read MARK_QUOTE_REREADS times MARK_REREAD_SLEEP_S apart;
        # still old -> _exit_quote_stale is set and nothing posts this pass (the pass returns, no NO MARK page).
        _mk = self._mark_priced(record)
        tid = str(record.get("trade_id", ""))[:8]
        _why = ""
        for _attempt in range(1 + (_MO.MARK_QUOTE_REREADS if _mk else 0)):
            if _attempt:
                time.sleep(_MO.MARK_REREAD_SLEEP_S)
            now = _epoch_now()                                 # r169 (CLOCK.1)
            if legs:
                rows = _stored_marks([s for s, _ in legs])
                try:
                    got = []
                    for sym, coef in legs:
                        r = rows.get(sym)
                        if r is None:
                            got = None
                            break
                        bid, ask, upd = float(r[0] or 0.0), float(r[1] or 0.0), float(r[2] or 0.0)
                        m = (bid + ask) / 2 if bid > 0 and ask > 0 else (bid or ask)
                        if not (0 < m < 1e6):
                            got = None
                            break
                        got.append((float(coef), bid, ask, m, upd))
                except (TypeError, ValueError):
                    got = None
                if got:
                    oldest = min(g[4] for g in got)
                    age = max(0.0, now - oldest)
                    if _mk:
                        _ok, _why = _MO.quote_fresh(oldest, _MO.stream_epoch(), now)
                    else:
                        _ok = age <= _limit
                    if _ok:
                        mark = sum(c * m for c, _, _, m, _ in got)
                        bid = sum(c * (b if c > 0 else a) for c, b, a, _, _ in got)
                        ask = sum(c * (a if c > 0 else b) for c, b, a, _, _ in got)
                        if len(got) > 1:
                            bid, ask = max(0.0, bid), max(0.0, ask)
                        if ask > 0:
                            record["_exit_bid"], record["_exit_ask"] = round(bid, 4), round(ask, 4)
                            record["_exit_q_seq"] = int(record.get("_px_seq") or 0)
                            record["_exit_q_mono"] = time.monotonic()
                        record["_mark_epoch"] = oldest
                        record["_exit_mark_age_s"] = round(age, 1)
                        logger.info(f"[ladder] {tid}: close priced off the stored mark {mark:.4f} (quote {age:.1f} s old; "
                                    f"the tick priced {mark_price})" + (f" [mark: {_why}]" if _mk else ""))
                        return float(mark)
                elif _mk:
                    _why = "no stored quote for the close's legs"
            try:
                if ep is not None and 0 <= now - float(ep) <= _limit and mark_price is not None:
                    if _mk:
                        _ok, _why = _MO.quote_fresh(float(ep), _MO.stream_epoch(), now)
                    else:
                        _ok = True
                    if _ok:
                        record["_exit_mark_age_s"] = round(now - float(ep), 1)
                        logger.info(f"[ladder] {tid}: close priced off the tick's mark {mark_price} "
                                    f"(quote {now - float(ep):.1f} s old; no newer stored row)"
                                    + (f" [mark: {_why}]" if _mk else ""))
                        return mark_price
                elif not _mk and ep is not None and 0 <= now - float(ep) <= _limit:
                    record["_exit_mark_age_s"] = round(now - float(ep), 1)
                    logger.info(f"[ladder] {tid}: close priced off the tick's mark {mark_price} "
                                f"(quote {now - float(ep):.1f} s old; no newer stored row)")
                    return mark_price
                age_txt = f"{now - float(ep):.1f} s old" if ep is not None else "no quote time"
            except (TypeError, ValueError):
                age_txt = "unreadable quote time"
        if _mk:
            record["_exit_quote_stale"] = _why or age_txt
            logger.info(f"[mark] {tid}: no close quote under {_MO.MARK_QUOTE_MAX_AGE_S:.0f} s old after "
                        f"{_MO.MARK_QUOTE_REREADS} re-reads ({_why or age_txt})")
            return None
        if ("stale-mark", tid) not in _telemetry_logged:
            _telemetry_logged.add(("stale-mark", tid))
            logger.warning(f"[ladder] {tid}: no current mark for the close ({age_txt}, over the feed's "
                           f"{_limit:.0f} s staleness rule) - routed as a no-mark close")
        return None

    def _partial_result(self, record, prior, total, order_id, trade_id) -> FillResult:
        done = sum(q for q, _ in prior)
        record["_live_exit_fills"] = prior
        self._alert_live_exit_once(
            trade_id, "partial",
            f"LIVE close PARTIAL {trade_id[:8]}: {done:g}/{total} filled — "
            f"remainder resubmits next tick; booking deferred until fully closed")
        return FillResult(confirmed=False, partial=True, order_id=str(order_id),
                          detail=f"partial {done:g}/{total}; remainder resubmits next tick")

    def _book_from_fills(self, record, fills, total, order_id) -> FillResult:
        """All contracts confirmed closed — return the quantity-weighted net
        fill price (the broker's, never the mark) and clear the exit state.
        r214 (EXIT.21): never more contracts than the trade opened - an over-fill books `total` (the first fills in
        order) and pages loudly; the extra contracts are a position the broker now holds the other way."""
        qty = sum(q for q, _ in fills)
        if qty > total + 1e-9:
            tid = str(record.get("trade_id", ""))
            kept, left = [], float(total)
            for q, p in fills:
                if left <= 0:
                    break
                kept.append((min(q, left), p))
                left -= min(q, left)
            _put = "P" in str(record.get("option_symbol") or "")[-9:-8]
            logger.critical(f"LIVE exit {tid[:8]}: OVER-FILL - the broker filled {qty:g} closing contracts against "
                            f"{total} opened; booking {total}")
            self._alert_live_exit_once(
                tid, "overfill",
                f"LIVE close OVER-FILL {tid[:8]}: {qty:g} contracts filled against {total} opened — booked {total}; "
                f"the extra {qty - total:g} is now a position the other way"
                f"{' (a SHORT PUT)' if _put else ''} — CHECK THE BROKER NOW")
            fills = kept
            qty = sum(q for q, _ in fills)
        wavg = sum(q * p for q, p in fills) / qty
        _fids = [str(x) for x in (record.get("_live_exit_fill_ids") or [])] or None   # r192 (REC.3): record only
        for k in ("_live_exit_fills", "_live_exit_order_id", "_live_exit_last_order_id",
                  "_live_exit_fill_ids",                                  # r192 (REC.3)
                  "_exit_last_limit", "_live_exit_posted_ids",
                  "_live_exit_reason", "_live_exit_pricing",             # r138 (EXIT.13)
                  "_live_exit_held_check",                                # r138 (EXIT.14)
                  "_live_exit_replaced",                                  # r214 (EXIT.21)
                  "_stop_unfilled", "_stop_reason",                       # r139 (EXIT.15)
                  "_exit_latch"):                                         # r189 (EXIT.8)
            record.pop(k, None)
        self._exit_walk_done(record)      # r105 — no stale ratchet outlives a fill
        logger.info(f"LIVE exit {record['trade_id'][:8]}: CONFIRMED fill "
                    f"{qty:g}/{total} @ net {wavg:.4f} (order {order_id})")
        return FillResult(confirmed=True, fill_price=round(float(wavg), 4),
                          order_id=str(order_id) if order_id is not None else None,
                          detail=f"broker-confirmed fill, {len(fills)} order(s)", fill_ids=_fids)

    def _alert_live_exit_once(self, trade_id: str, kind: str, msg: str):
        logger.error(msg)
        if (trade_id, kind) in self._live_exit_alerted:
            return
        self._live_exit_alerted.add((trade_id, kind))
        try:
            from notifications.alert_manager import get_alert_manager
            get_alert_manager()._send(f"\U0001F6A8 {msg}")
        except Exception as e:
            logger.warning(f"Live-exit alert failed to send: {e}")

    # ── Order construction / submission (live only) ──────────────────────────

    # ═══════════════════════════════════════════════════════════════════════
    # r105 — THE EXIT LADDER. TRADES.md §6, per-transaction policy.
    # ═══════════════════════════════════════════════════════════════════════
    # Every close has posted a single limit at mark since v3.8 and re-priced it
    # each tick. That is right for SOME exits and wrong for others, and §6 says
    # which is which:
    #
    #   structural / profit-side close   FULL WALK
    #   15% floor stop                   STRAIGHT TO MARK, re-priced at mark
    #   debit hard close (15:50)         the flatten ladder, crosses at 15:55   (r149)
    #   assignment-risk close (15:45)    RESTS at its best case, crosses at 15:55 (r149)
    #   ~~credit hard close (15:45)      NICKEL, else ASSIGNMENT — never cross~~  (r105, superseded)
    #
    # ⚠️ THE FLOOR DOES NOT WALK, AND THAT IS A RISK RULING NOT AN OPTIMISATION.
    # Operator: a thesis-invalidated stop that spends six ticks hunting a better
    # fill has turned a floor into a negotiation.
    # 🔴 r149 — THE PARAGRAPH BELOW IS SUPERSEDED BY THE OPERATOR'S END OF DAY
    # (2026-09-26): assignment risk rests at its best case from 15:45 and
    # CROSSES at 15:55 like everything else. Kept as the record of r105.
    # ⚠️ AND THE CREDIT CROSS IS REVERSED. `hard_close_order_mode` returns
    # 'market' from 15:45 — "the position MUST close; cross and be done". For a
    # CREDIT vertical the operator's ruling replaces that: "I'll take assignment
    # over a shitty market order fill." The overnight/margin cost is accepted
    # with the price known. DEBITS KEEP THE CROSS: a long that does not close
    # does not assign, it EXPIRES WORTHLESS — there is no assignment tradeoff
    # to take, so paying the spread beats losing the premium.
    # 🔴 r144 (EXIT.19, the before-cash audit 2026-11-22 F1) — A THESIS-INVALIDATED EXIT IS PRICED AS A STOP. The
    # operator, 2026-11-22: "I agree with your recommendation on thesis dead". Until r143 only the premium and structure
    # stops matched here; Runaway's and the Hunt's thesis line (runaway_thesis_dead / hunt_thesis_dead), their
    # structure backstop (runaway_backstop) and the rejected-pool handoff ("handoff: pool ...") walked, and on a
    # one-tick book (QQQ 1.00 / 1.01) the walk's terminal sell rung is the ask, re-offered every pass. Now they post at
    # the mark and escalate as a stop does (the mark, the mark, the bid, MARKET; _stop_escalation). The keys are the
    # narrowest substrings that catch exactly those reasons: "thesis_dead" (both labels), "runaway_backstop" (written
    # for Runaway and Hunt rows alike) and "handoff:" (the reason's own prefix). Profit locks and trails (park_lock,
    # ogap_lock, ogap_trail, orb_trail_stop, orb_fvg_trail_stop, the Hunt's hunt_target_wicked), runaway_fizzle,
    # theta_bleed, decay, target_hit, PARK's delta floor and close, OGAP's sweep and close keep the walk; the hard
    # closes are decided above this table and are unchanged.
    # 🔴 r166 (PARK.6) — PARK's X1 underlying stop ("park_stop: ...") is a stop and is priced as one (the sealed study
    # scored it so: mark, mark, bid, MARKET). The key matches no other reason (park_lock, park_delta_floor, park_close).
    # r190 (STRUCTURE.1) — the Runaway's structure exits and its -35% floor are stops and post as stops post today.
    _FLOOR_REASONS = ("condor_stop", "hard_stop", "stop_hit", "adopted_stop",
                      "structure_stop", "orb_structure_stop",        # r199 (GATE.12): dead tcs_breach out
                      "thesis_dead", "runaway_backstop", "handoff:", "park_stop",
                      "runaway_structure_", "runaway_floor_", "runaway_profit_lock")

    @classmethod
    def _exit_policy(cls, record: TradeRecord, reason: str) -> str:
        """'floor' | 'eod_resting' | 'eod_cross' | 'debit_hard_close' | 'walk'.

        r149: an assignment-risk close RESTS at its best case until 15:55, then
        CROSSES like everything else (r105's never-cross is superseded)."""
        r = (reason or "").lower()
        if _is_half_day_flatten(r):                     # r227 (HALF.2): a blanket flatten at the mark, then the cross
            return "eod_cross" if hard_close_order_mode(now_et()) == "market" else "debit_hard_close"
        if "hard_close" in r:
            if has_assignment_risk(record):
                return ("eod_cross" if hard_close_order_mode(now_et()) == "market"
                        else "eod_resting")
            return "debit_hard_close"
        # r209 — a management intent DECLARES its pricing; honoured only for its own reason
        _decl = record.get("_exit_pricing") if hasattr(record, "get") else None
        if (isinstance(_decl, tuple) and len(_decl) == 2 and _decl[0] == reason
                and _decl[1] in ("floor", "walk")):
            return _decl[1]
        if any(k in r for k in cls._FLOOR_REASONS):
            return "floor"
        return "walk"

    @classmethod
    def _eod_legs(cls, record: TradeRecord):
        """r149 — [(occ_symbol, signed qty per unit)], +1 long / -1 short, or None."""
        g = record.get
        if is_tent(record):
            return [(g("short_symbol"), -1), (g("long_symbol"), 1), (g("lower_symbol"), 1)]
        if g("short_symbol") and g("long_symbol"):
            return [(g("short_symbol"), -1), (g("long_symbol"), 1)]
        if g("option_symbol"):
            return [(g("option_symbol"), -1 if g("is_short_position") else 1)]
        return None

    @classmethod
    def _eod_best_case(cls, record: TradeRecord):
        """r149 (EOD.1) — the operator's "best case on the trajectory", estimated
        BY 15:55 (his refinement): what the position should be worth at the cross
        if spot holds where it is now — each leg priced by Black-Scholes (r = 0)
        with the minutes then left to the 16:00 expiry, at its own chain IV
        (`_eod_iv`, stamped by position_manager; the chain's ATM IV when a leg has
        none). No IV at all -> the leg's intrinsic value (the expiry value), so
        the estimate degrades toward the old rule, never toward an invented
        number. -> (limit, side, why) or None.

        A structure we are SHORT (credit vertical, tent, short single) is bought
        back: limit = max(expiry cost, a nickel) — the nickel close when it is
        worthless. A structure we are LONG (butterfly, long single) is sold:
        limit = max(expiry value - one tick, one tick) — at a pin a fly rests
        near its width; deep ITM (~1 delta) a single rests at parity. Spot is
        the `_eod_spot` position_manager stamps each EOD tick; absent -> None,
        and the caller falls back to the mark rather than invent a price."""
        try:
            spot = float(record.get("_eod_spot") or 0.0)
            legs = cls._eod_legs(record)
            if spot <= 0 or not legs:
                return None
            from execution.broker_reconcile import parse_occ
            from config import EOD_CROSS_AT_ET as _X
            import math
            mins_left = max(0.0, 16 * 60 - (_X[0] * 60 + _X[1]))          # 5 at 15:55
            # 🔴 EOD.3 (r42) — EACH LEG IS PRICED TO ITS OWN EXPIRY, not to today's 16:00.
            # The 5 minutes above are only the time left on a 0DTE leg. A leg expiring
            # on a later day keeps those days of time value: CVX 2026-10-27, a 10-30
            # 230P priced with 5 minutes left came out at its intrinsic 1.26, was judged
            # "settled", and paper booked it at 1.25 against a 3.70 bid (-$1,448
            # instead of about +$976 at the mark).
            _today = now_et().date()
            def _t_yrs(exp_iso):
                try:
                    days = (date.fromisoformat(str(exp_iso)[:10]) - _today).days
                except (TypeError, ValueError):
                    days = 0
                return (max(0, days) * 24 * 60 + mins_left) / (365.0 * 24 * 60)
            ivs = record.get("_eod_iv") or {}
            iv_default = float(record.get("_eod_iv_atm") or 0.0)
            def _n(x):
                return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))
            def _px(k, call, iv, t_yrs):
                intrinsic = max(spot - k, 0.0) if call else max(k - spot, 0.0)
                if iv <= 0 or t_yrs <= 0:
                    return intrinsic
                sd = iv * math.sqrt(t_yrs)
                d1 = (math.log(spot / k) + 0.5 * sd * sd) / sd
                d2 = d1 - sd
                c = spot * _n(d1) - k * _n(d2)
                return max(c if call else c - spot + k, intrinsic)
            val = 0.0; used_iv = []
            for sym, q in legs:
                o = parse_occ(sym or "")
                if not o:
                    return None
                iv = float(ivs.get(sym, 0.0) or 0.0) or iv_default
                used_iv.append(iv)
                val += q * _px(float(o["strike"]), o["option_side"] == "call", iv,
                               _t_yrs(o.get("expiry")))
            tick = cls._tick_for(record)
            if val <= 0:          # we are net SHORT: buy it back
                cost = -val
                limit = cls._round_to_tick(max(cost, 0.05), record, side="buy")
                return limit, "buy", f"15:55 cost {cost:.2f} at spot {spot:.2f} (iv {max(used_iv):.2f}), nickel floor"
            limit = cls._round_to_tick(max(val - tick, tick), record, side="sell")
            return limit, "sell", f"15:55 value {val:.2f} at spot {spot:.2f} (iv {max(used_iv):.2f}), less a tick"
        except Exception as exc:                               # noqa: BLE001
            logger.warning("[eod] best-case price failed for %s (%s) — mark",
                           str(record.get("trade_id", ""))[:8], exc)
            return None

    @classmethod
    def _eod_determined(cls, record: TradeRecord):
        """r149 (EOD.1) — the operator's paper rule: "best-case available when deep
        ITM (par, nickel)". A position whose outcome is already SETTLED — its
        15:55 estimate (with IV) prices to the same tick as its expiry value, so
        no time value is left to lose — gets its best case: a worthless short at
        the nickel, a deep-ITM long at parity less a tick. -> (limit, side, why)
        or None. WITHOUT IV nothing can show the outcome is settled (the estimate
        IS the expiry value), so None: the position waits for the cross."""
        if not ((record.get("_eod_iv") or {}) or float(record.get("_eod_iv_atm") or 0.0) > 0):
            return None
        est = cls._eod_best_case(record)
        if est is None:
            return None
        bare = dict(record); bare["_eod_iv"] = {}; bare["_eod_iv_atm"] = 0.0
        exp = cls._eod_best_case(bare)
        if exp is None or (exp[0], exp[1]) != (est[0], est[1]):
            return None
        return est[0], est[1], f"settled — {est[2]}"

    @staticmethod
    def _exit_quote(record: TradeRecord) -> Tuple[float, float]:
        """The two-sided quote position_manager stashed THIS pricing pass, or (0,0) (r48: a stale one is (0,0))."""
        return _fresh_quote(record, "_exit_bid", "_exit_ask")

    def _exit_limit(self, record: TradeRecord, reason: str, mark: float,
                    side: str, structure: str, quote=None) -> Tuple[float, str]:
        """The price to post for THIS close attempt, and why.

        `side` is what we are doing to the STRUCTURE: closing a short vertical
        or a long single is a 'buy' of it back / a 'sell' of it out.
        """
        policy = self._exit_policy(record, reason)
        if policy == "eod_resting":
            best = self._eod_best_case(record)
            if best is not None:
                return best[0], f"eod resting — best case {best[0]:.2f} ({best[2]})"
            return limit_at_mark(mark, floor=self._tick_for(record), side=side), "eod resting — no spot/legs, mark"
        bid, ask = quote if quote is not None else self._exit_quote(record)   # r48: a fly passes its own
        # 🔴 TICK.2 — a SINGLE-LEG mark limit goes through the venue grid
        # (tick_size.snap via limit_at_mark's symbol), exactly as the walk path
        # and the entry side already do. Without the symbol, limit_at_mark only
        # rounded to cents, so a floor stop on a nickel/dime-grid name posted an
        # invalid increment LIVE. Spreads and flies keep the old rounding until
        # the complex-order increment rule is measured.
        _grid = dict(symbol=str(record.get("symbol", "") or ""), side=side,
                     bid=bid or 0.0, ask=ask or 0.0) if structure == "single" else dict(side=side)
        if self._mark_priced(record):
            # r178 (MARK.2): a mark-priced plan's close - every reason, the stops included - is the CURRENT mark
            # toward the fill side (a sale DOWN, never below the bid). No walk, no opener. The price is
            # mark_order.mark_limit of the two-sided quote - (bid + ask) / 2, a zero bid included - so paper
            # (_paper_close_price) and live price one function of one quote; no usable quote -> limit_at_mark(mark).
            px = (_MO.mark_limit(bid, ask, side, str(record.get("symbol", "") or ""))
                  if structure == "single" and ask > 0 else None)
            if px is None:
                record.pop("_exit_lead", None)                 # r216b: no lead / stop carries to this price
                px = limit_at_mark(mark, floor=self._tick_for(record), **_grid)
                return px, f"{policy} — mark (rapid mark order)"
            # r216b (LEAD.6): an INDEX STOP-CLASS close (lead_matrix.is_stop_reason: the floor, the r190 structure exit,
            # the hard / level stops, the delta floors) posts ONE marketable limit one tick under the fresh bid
            # (lead_matrix.stop_limit); off the index list, a stale read or a wide book -> the r216 led close.
            from execution import lead_matrix as _LMs
            if _LMs.is_stop_reason(reason):
                _spx, _shw = self._stop_close_px(record, side)
                if _spx is not None:
                    return _spx, f"{policy} — {_shw} (marketable stop)"
            # r216 (LEAD.5): THE LED CLOSE - the exit matrix's row at the underlying expected at rest (lead_matrix),
            # never under the fresh bid, never further from the fill than the mark price above; no fresh read -> it.
            _lpx, _lhow = self._led_close_px(record, side)
            if _lpx is not None:
                return _lpx, f"{policy} — {_lhow} (led mark order)"
            return px, f"{policy} — mark (rapid mark order; {_lhow})"
        if policy == "floor" or ask <= 0:
            # No walk: mark, re-priced at mark every tick until it fills.
            return limit_at_mark(mark, floor=self._tick_for(record), **_grid),                 f"{policy} — mark, no walk"
        try:
            from execution import ladder_registry as _lr
            key = _lr.intent_key(str(record.get("trade_id", ""))[:12],
                                 "close", structure)
            got = _lr.price_for(key, side, bid, ask,
                                str(record.get("symbol", "")))
            if got:
                record["_exit_walk_key"] = key
                return float(got[0]), f"{policy} — {got[1]}"
        except Exception as exc:                               # noqa: BLE001
            logger.warning("[ladder] exit pricing failed (%s) — mark", exc)
        return limit_at_mark(mark, floor=self._tick_for(record), **_grid), f"{policy} — mark"

    @classmethod
    def _stop_close_px(cls, record: TradeRecord, side: str):
        """r216b (LEAD.6) - (price, how) of an INDEX STOP-CLASS single-leg SELL close: lead_matrix.stop_limit on one local
        read of the leg's freshest quote (lead_entry.read_book + the existing lead_entry.fresh); price None (how says
        why) otherwise - the caller takes the r216 led close. On a price the read's bid / ask are re-stashed and
        record["_exit_lead"] carries stop True (the tick snap may then sit under the bid; the row-move replace applies:
        a new bid is a new price). No broker call. Never raises."""
        try:
            legs = record.get("_mark_legs") or []
            if side != "sell" or len(legs) != 1 or float(legs[0][1]) != 1.0:
                record.pop("_exit_lead", None)
                return None, "no index stop: not a single long sell"
            from execution import lead_matrix as _LM
            from execution import lead_entry as _LE
            sym = str(record.get("symbol", "") or "")
            if sym.upper() not in _LM.STOP_SYMBOLS:
                record.pop("_exit_lead", None)
                return None, f"no index stop: {sym}"
            now = _epoch_now()
            book = _LE.read_book(str(legs[0][0]), str(getattr(_cfg, "INSTRUMENT", "") or sym), now)
            ok, fwhy = _LE.fresh(book, now)
            if book is None or not ok:
                record.pop("_exit_lead", None)
                return None, f"no index stop: no fresh read ({fwhy})"
            px, how = _LM.stop_limit(book, sym)
            if px is None:
                record.pop("_exit_lead", None)
                return None, f"no index stop: {how}"
            record["_exit_bid"], record["_exit_ask"] = round(float(book.bid), 4), round(float(book.ask), 4)
            record["_exit_q_mono"] = time.monotonic()
            record["_exit_lead"] = {"px": float(px), "row": None, "bound": "bid-1", "stop": True}
            return float(px), how
        except Exception as exc:                               # noqa: BLE001
            record.pop("_exit_lead", None)
            return None, f"no index stop ({type(exc).__name__}: {exc})"

    def _close_px_now(self, record: TradeRecord, side: str, reason: str):
        """r216b - the poll loop's re-read: the index stop price for a stop-class reason, else the r216 led price."""
        try:
            from execution import lead_matrix as _LMs
            if _LMs.is_stop_reason(reason):
                px, how = self._stop_close_px(record, side)
                if px is not None:
                    return px, how
        except Exception:                                      # noqa: BLE001
            pass
        return self._led_close_px(record, side)

    @staticmethod
    def _snap_bid(record: TradeRecord, bid: float) -> float:
        """r216b - the bid the tick snap clamps to: 0 (no clamp) for an index stop's marketable price, else the bid."""
        return 0.0 if (record.get("_exit_lead") or {}).get("stop") else bid

    @classmethod
    def _led_close_px(cls, record: TradeRecord, side: str):
        """r216 (LEAD.5) - (price, how) of a SINGLE-LEG mark close led by the exit matrix (execution/lead_matrix): one
        local read of the leg's freshest quote (lead_entry.read_book + the existing lead_entry.fresh rule); price None
        (how says why) on a non-single, an unreadable leg or a stale / unusable read - the caller keeps the mark price.
        On a led price the read's bid / ask are re-stashed as the exit quote (the tick snap and the log agree with
        it) and the lead is kept on the record (_exit_lead) for the replace rule. No broker call. Never raises."""
        try:
            legs = record.get("_mark_legs") or []
            if len(legs) != 1 or float(legs[0][1]) != 1.0:
                return None, "no lead: not a single long leg"
            from execution import lead_matrix as _LM
            sym = str(record.get("symbol", "") or "")
            px, how, lead, book = _LM.read_led(str(legs[0][0]), str(getattr(_cfg, "INSTRUMENT", "") or sym),
                                               side, sym, _epoch_now())
            if px is None or book is None or lead is None or lead.row is None:
                record.pop("_exit_lead", None)                 # no map move: the r178 / r214 mark close, unchanged
                return None, (how if str(how).startswith("no lead") else f"no lead: {how}")
            record["_exit_bid"], record["_exit_ask"] = round(float(book.bid), 4), round(float(book.ask), 4)
            record["_exit_q_mono"] = time.monotonic()
            record["_exit_lead"] = {"px": float(px), "row": lead.row, "bound": lead.bound, "S_rest": lead.S_rest}
            return float(px), how
        except Exception as exc:                               # noqa: BLE001
            record.pop("_exit_lead", None)
            return None, f"no lead ({type(exc).__name__}: {exc})"

    def _exit_walk_refused(self, record: TradeRecord, price: float) -> None:
        key = record.get("_exit_walk_key")
        if not key:
            return
        try:
            from execution import ladder_registry as _lr
            _lr.refuse(key, price)
        except Exception as exc:                               # noqa: BLE001
            logger.debug("[ladder] exit refuse failed: %s", exc)

    def _exit_walk_done(self, record: TradeRecord) -> None:
        key = record.pop("_exit_walk_key", None)
        if not key:
            return
        try:
            from execution import ladder_registry as _lr
            _lr.clear(key)
        except Exception as exc:                               # noqa: BLE001
            logger.debug("[ladder] exit clear failed: %s", exc)

    def _submit_live_close(self, record: TradeRecord, contracts: int,
                           mark_price: Optional[float],
                           reason: str = "") -> Optional["object"]:
        """Order SUBMISSION only (no fill confirmation) — returns the broker
        PlacedOrder (carrying .id for polling) on submit success, else None.
        Submission is not a fill; only _confirm_and_book_live_exit may book.

        Routing (v3.5): condor legs are two-legged VERTICALS and now close as
        a single 2-leg spread order via _close_vertical — previously they fell
        through to _close_single_leg, which SELL_TO_CLOSEd only the short
        symbol (wrong action for a short, long leg orphaned at the broker).
        """
        # v3.8: MARK-LIMIT policy. Closes post AT THE MARK and are re-priced to
        # a fresh mark on every retry tick — we never pay the spread. The ONE
        # exception is the end-of-day close: from the 15:55 cross (config
        # EOD_SCHEDULE) the position MUST close (an unfilled 0DTE at the bell is
        # an expiry / assignment, not an overnight hold), so force_market crosses.
        # Before it, assignment risk RESTS at its best case (from 15:45) and
        # debits ladder (from 15:50). See execution/limit_ladder.py.
        # r149 — r105's "the cross is for debits only" is SUPERSEDED: every
        # structure crosses at 15:55. See _exit_policy.
        force_market = ("hard_close" in (reason or "").lower()
                        and hard_close_order_mode(now_et()) == "market")   # r149: credits cross too
        self._close_post_t0 = None
        self._close_refusal = None           # r139 (EXIT.16): the broker's own "no" to this post, when it said one
        placed = None
        try:
            session = get_session()
            account = get_account()
            if is_tent(record):
                placed = self._close_tent(session, account, record, contracts,
                                          mark_price, reason=reason)
            elif (bool(record.get("is_condor_leg"))
                  or record.get("strategy") == "IronCondorStrategy"
                  or (record.get("short_symbol") and record.get("long_symbol"))):
                placed = self._close_vertical(session, account, record,
                                              contracts, mark_price, force_market,
                                              reason=reason)
            else:
                placed = self._close_single_leg(session, account, record, contracts,
                                                mark_price, force_market, reason=reason)
        except Exception as e:
            logger.error(f"Live close submit failed for {record['trade_id'][:8]}: {e}")
            placed = None
            # 🔴 r139 (EXIT.16, audit S1): the SDK raises on every non-2xx. A PARSED 4xx broker error is a REFUSAL
            # (nothing working at the broker): no LOST tag. A timeout, a connection error, a 5xx or an unparseable
            # reply keeps r128's lost-reply path below.
            _why = _broker_refusal(e) if getattr(self, "_close_post_t0", None) is not None else None
            if _why:
                self._close_post_t0 = None
                self._close_refusal = _why
        if placed is None and getattr(self, "_close_refusal", None):
            record["_exit_refused"] = self._close_refusal
        self._close_refusal = None
        # 🔴 r128 (ERC.1 / FA.2) — place_order RAISED (a lost reply) or answered with no order id: the close may be
        # working at the broker with no id here. Stamp the record LOST (persisted by _exit_state_save) so the next pass
        # reads the broker's book before it posts anything (_resolve_lost_close).
        t0 = getattr(self, "_close_post_t0", None)
        self._close_post_t0 = None
        if placed is None and t0 is not None:
            record["_live_exit_order_id"] = f"{LOST_CLOSE_TAG}{t0:.3f}"
            self._alert_live_exit_once(
                record.get("trade_id", ""), "lost-close",
                f"LIVE close {str(record.get('trade_id', ''))[:8]}: the close order's reply was LOST — it may be "
                f"working at the broker; NO new close posts until the broker's book is read (adopt, or confirmed "
                f"absent with the position still held)")
        return placed

    # ─── r181 (PAPER.1) — THE PAPER CLOSE, STRICT FILL ───────────────────────
    @staticmethod
    def _paper_strict_shape(record: TradeRecord) -> bool:
        """True for a single-leg record (the shape every paper close but a spread / tent has). Never raises."""
        try:
            return not (is_tent(record) or bool(record.get("is_condor_leg"))
                        or record.get("strategy") == "IronCondorStrategy"
                        or (record.get("short_symbol") and record.get("long_symbol")))
        except Exception:                                      # noqa: BLE001
            return False

    def _paper_post_price(self, record: TradeRecord, reason: str, mark: float, side: str):
        """(price, why, crossing) a paper single-leg close posts THIS order: _close_single_leg's own pricing -
        _exit_limit then _round_to_tick on the stashed quote. A ladder plan's stop after LIVE_STOP_AT_BID_AFTER
        unfilled orders posts the touch (bid / ask), after LIVE_STOP_MARKET_AFTER it crosses (paper: at the touch, the
        price a market order meets); a mark plan never escalates (r178). No page. price None: nothing to post."""
        qb, qa = self._exit_quote(record)
        if not self._mark_priced(record):
            try:
                if self._exit_policy(record, reason) == "floor":
                    n = int(record.get("_stop_unfilled") or 0)
                    if n >= int(getattr(_cfg, "LIVE_STOP_AT_BID_AFTER", 2)):
                        touch = qb if side == "sell" else qa
                        mkt = n >= int(getattr(_cfg, "LIVE_STOP_MARKET_AFTER", 3))
                        if not touch or touch <= 0:
                            return None, f"stop escalation: {n} unfilled, no {'bid' if side == 'sell' else 'ask'}", mkt
                        return float(touch), (f"stop escalation: {n} unfilled - "
                                              f"{'MARKET (at the touch)' if mkt else 'at the touch'} {touch:.2f}"), mkt
            except Exception as exc:                           # noqa: BLE001
                logger.debug("[PAPER] stop escalation unreadable (%s) - posting as before", exc)
        lim, why = self._exit_limit(record, reason, mark, side, "single")
        return (self._round_to_tick(lim, record, single_leg=True, side=side, bid=self._snap_bid(record, qb), ask=qa),
                why, False)

    def _paper_close_strict(self, record: TradeRecord, reason: str, mark_price: Optional[float]) -> FillResult:
        """r181 (PAPER.1) — post at live's price, rest on live's clock, fill only when the market reaches the price
        (execution/paper_fill). A mark plan re-posts at once inside this pass under _mark_close_loop's limits; a ladder
        plan posts one order per pass. Unfilled: confirmed=False, the position stays open. Never posts on a stale quote.
        r203 (PAPER.4): the close's 3rd post (counted across passes) fills at its posted price unless touched first."""
        tid = str(record.get("trade_id", ""))[:8]
        side = "buy" if record.get("is_short_position") else "sell"
        mk = self._mark_priced(record)
        _key = _stop_key(reason)
        if record.get("_stop_reason") != _key:                 # LIVE.6's count is per stop reason (r139 EXIT.15)
            record["_stop_unfilled"] = 0
            record["_stop_reason"] = _key
        try:
            budget = float(getattr(_cfg, "POLL_INTERVAL_SECONDS", 15) or 15)
        except (TypeError, ValueError):
            budget = 15.0
        poll = max(0.0, float(getattr(_cfg, "LIVE_FILL_POLL_SECONDS", 2.0)))
        deadline = (_MO.MARK_ORDER_DEADLINE_S if mk
                    else float(getattr(_cfg, "LIVE_FILL_DEADLINE_SECONDS", 8.0)))
        legs = record.get("_mark_legs") or []
        sym = str(legs[0][0]) if len(legs) == 1 else ""
        pricing = "mark" if mk else "ladder"
        t0 = time.monotonic()
        n = 0
        # r214 (EXIT.21): live REPLACES a missed mark close (one working close, no cancel-confirm-dead wait), so paper
        # re-posts at once too and decides each replaced order's race on what is stored NOW: `undecided` holds the
        # replaced orders whose window is not yet fully stored, oldest first. A quote that reached one books THAT
        # order (live: it filled before the replace landed, and the replacement was never live); once its window is
        # stored with no touch its miss row is written. The pass's LAST order is cancelled (live: the legacy cancel at
        # the tick's end) and settled with the wait, as before.
        undecided = []

        def _decide():
            """(order, outcome) of the oldest replaced order a stored quote reached, else None; drops the misses."""
            for o in list(undecided):
                ph = _PF.settle(o.window, time, wait=False)
                if ph is not None:
                    return o, ph
                if _PF.flushed_through() >= o.window.t_cancel:
                    _row(o, o.out)
                    undecided.remove(o)
            return None

        def _row(o, outcome):
            _PF.record("exit", side, o.posted, (o.bid, o.ask), o.why, outcome, o.n, o.deadline,
                       strategy=str(record.get("strategy") or ""), option_symbol=str(record.get("option_symbol") or ""),
                       trade_id=str(record.get("trade_id") or ""), reason=reason, pricing=pricing, order_id=o.oid,
                       symbol=str(record.get("symbol") or ""))

        def _booked(o, outcome):
            _row(o, outcome)
            self._exit_walk_done(record)
            record.pop("_paper_close_posts", None)              # r203 (PAPER.4): the close is done
            px = float(getattr(outcome, "fill_price", None) or o.posted)   # r186: the touch, capped at the limit
            _rule = getattr(outcome, "rule", _PF.RULE_TOUCH)
            logger.info(f"[PAPER] close {tid} filled @ {px:.2f} (limit {o.posted:.2f}), {outcome.seconds:.1f} s "
                        f"after its post ({outcome.detail})")
            return FillResult(confirmed=True, fill_price=px,
                              detail=(f"paper liquid-chain fill: {outcome.detail}" if _rule == _PF.RULE_FORCED
                                      else f"paper strict fill: {outcome.detail}"))

        def _missed(detail):
            """The pass ends unfilled: every replaced order's race and the last order's cancel race are settled first
            (oldest first; one may have filled)."""
            for i, o in enumerate(list(undecided)):
                ph = _PF.settle(o.window, time, wait=True)
                if ph is not None:
                    return _booked(o, ph)
                _row(o, o.out)
                if not mk and i == len(undecided) - 1:
                    self._exit_walk_refused(record, o.posted)
                    self._count_stop_attempt(record, reason)
            undecided.clear()
            return FillResult(confirmed=False, detail=detail)

        while True:
            n += 1
            m = self._post_mark(record, mark_price)
            stale = record.pop("_exit_quote_stale", None)
            if m is None or m <= 0:
                why = (f"no quote under {_MO.MARK_QUOTE_MAX_AGE_S:.0f} s old ({stale})" if stale else "no mark")
                logger.info(f"[PAPER] {tid}: close not posted - {why}; the next pass re-reads")
                return _missed(f"paper: {why}; nothing posted")
            posted, why, crossing = self._paper_post_price(record, reason, float(m), side)
            qb, qa = self._exit_quote(record)
            if posted is None:
                logger.info(f"[PAPER] {tid}: close not posted - {why}")
                return _missed(f"paper: {why}; nothing posted")
            got = _decide()             # before the next post: did a replaced order fill before its replace?
            if got is not None:
                return _booked(*got)
            cur = SimpleNamespace(posted=float(posted), bid=qb, ask=qa, why=why, n=n,
                                  deadline=(0.0 if crossing else deadline),
                                  oid=f"PAPER-{uuid.uuid4().hex[:8].upper()}", window=None, out=None)
            record["_exit_last_limit"] = posted
            post_n = int(record.get("_paper_close_posts") or 0) + 1     # r203 (PAPER.4): this close's posts, all passes
            record["_paper_close_posts"] = post_n
            logger.info(f"[PAPER] single CLOSE {tid} {side.upper()} @ {posted:.2f} — {why} (bid {qb:.2f} / ask "
                        f"{qa:.2f})" + (f" [order {n} of this pass]" if n > 1 else "")
                        + (f" [post {post_n} of this close: fills at its price unless touched first (liquid-chain "
                           f"model)]" if _PF.forced("exit", post_n) else ""))
            out = _PF.rest(side, posted, (qb, qa), cur.deadline, streamer_symbol=sym, clock=time,
                           reread=lambda: self._exit_quote(record), touch=lambda: _hb_touch("paper close"),
                           prior=undecided[-1].window if undecided else None, post_n=post_n, kind="exit")
            last = undecided[-1] if undecided else None
            got = _decide()             # no wait: the replace model (r214)
            if got is None and out.prior_hit is not None and last is not None:
                got = (last, out.prior_hit)
            if got is not None:         # live filled that order before its replace: the newer ones never worked
                return _booked(*got)
            if out.filled:
                return _booked(cur, out)
            record["_exit_escalated"] = 1                       # N.5: the close did not simply fill
            cur.window, cur.out = out.window, out
            undecided.append(cur)
            if not mk:
                logger.info(f"[PAPER] close {tid} @ {posted:.2f} not filled ({out.detail}) - the next pass re-prices")
                return _missed(out.detail)
            used = time.monotonic() - t0
            if n >= _MO.MAX_ORDERS_PER_TICK or used + _MO.MARK_ORDER_DEADLINE_S + poll > budget:
                logger.info(f"[PAPER mark] {tid}: close order {n} not filled ({out.detail}); "
                            f"{'the per-tick ceiling' if n >= _MO.MAX_ORDERS_PER_TICK else 'the tick budget'} - "
                            f"the next mark order on the next tick")
                return _missed(out.detail)
            _hb_touch("paper mark close")
            logger.info(f"[PAPER mark] {tid}: close order {n} not filled - re-posting now at the current mark")
            if legs:
                mark_price = None                              # _post_mark re-reads the store; no tick mark carries

    @classmethod
    def _paper_close_price(cls, record: TradeRecord, mark: float) -> float:
        """r177 (ROUND.1) — the paper single-leg close: limit_at_mark's price (the mark on the grid toward the fill
        side, the grid symbol's tick, the exit quote's clamp) then _round_to_tick, exactly as _close_single_leg posts
        a 'mark' close live. Spreads, tents and anything unreadable return the mark unchanged. Never raises."""
        try:
            if (is_tent(record) or bool(record.get("is_condor_leg"))
                    or record.get("strategy") == "IronCondorStrategy"
                    or (record.get("short_symbol") and record.get("long_symbol")) or mark <= 0):
                return mark
            side = "buy" if record.get("is_short_position") else "sell"
            b, a = cls._exit_quote(record)
            px = None
            if cls._mark_priced(record) and a > 0:
                # r178 (MARK.2): a mark-priced plan books what its rapid mark order posts (_exit_limit's mark_limit).
                px = _MO.mark_limit(b, a, side, str(record.get("symbol", "") or ""))
            if px is None:
                px = limit_at_mark(mark, floor=cls._tick_for(record), symbol=str(record.get("symbol", "") or ""),
                                   side=side, bid=b or 0.0, ask=a or 0.0)
            return cls._round_to_tick(px, record, single_leg=True, side=side, bid=b or 0.0, ask=a or 0.0)
        except Exception as exc:                               # noqa: BLE001
            logger.debug("[PAPER] close price snap skipped (%s) - the mark", exc)
            return mark

    @staticmethod
    def _tick_for(record: TradeRecord) -> float:
        """Price increment for close limits: SPX-family trades in nickels."""
        sym = str(record.get("symbol", "") or "").upper()
        return 0.05 if sym in ("SPX", "SPXW", "XSP") else 0.01

    @classmethod
    def _round_to_tick(cls, price: float, record: TradeRecord,
                       single_leg: bool = False, side: str = "",
                       bid: float = 0.0, ask: float = 0.0) -> float:
        tick = cls._tick_for(record)
        # 🔴 TICK.1 — Cboe SPX/SPXW series trade in $0.05 below $3.00 and in
        # $0.10 AT OR ABOVE it. A single-leg close limit like 12.35 is an
        # invalid price LIVE (paper fills at the mark and never shows it).
        # Scoped to the SINGLE-LEG close, the case measured; spreads, flies and
        # XSP are unchanged until their own increment rules are measured.
        sym = str(record.get("symbol", "") or "").upper()
        if single_leg and sym in ("SPX", "SPXW") and price >= 3.0:
            tick = 0.10
        # r177 (ROUND.1) — TOWARD THE FILL SIDE through the one helper (a buy-back UP, a sale DOWN, never past the
        # opposite quote); was NEAREST. side is required: snap_fill raises on anything but "buy" / "sell".
        from execution.tick_size import snap_fill
        return max(tick, snap_fill(price, side, inc=tick, bid=bid, ask=ask))

    def _place(self, session, account, order, what: str) -> Optional["object"]:
        _rid = getattr(self, "_replace_of", None)
        if _rid is not None:
            # r214 (EXIT.21): a mark close's re-price - REPLACE the working order (same legs, this price). Only a LIMIT
            # replaces (a MARKET / cross never does: the caller cancels and posts it). The SDK's reply is the
            # replacement order itself; a reply carrying errors is a refusal (nothing replaced). Raises propagate.
            if getattr(order, "order_type", None) != OrderType.LIMIT:
                return None
            resp = sdk_result(account.replace_order(session, _rid, order))
            if getattr(resp, "errors", None):
                self._replace_refusal = str(resp.errors)[:240] or "replace errors"
                logger.error(f"{what} replace of {_rid} refused: {resp.errors}")
                return None
            return getattr(resp, "order", None) if getattr(resp, "id", None) is None else resp
        # r128 (ERC.1): the post's start instant, kept until the broker's reply is read. Still set when
        # _submit_live_close ends (place_order raised, or a reply with no order id) -> the close may be LIVE.
        self._close_post_t0 = _epoch_now()                 # r169 (CLOCK.1)
        response = sdk_result(account.place_order(session, order, dry_run=False))   # B0
        if getattr(response, "errors", None):
            self._close_post_t0 = None                     # the broker answered: refused, nothing working
            logger.error(f"{what} order errors: {response.errors}")
            self._close_refusal = str(response.errors)[:240] or "order errors"   # r139 (EXIT.16)
            return None
        placed = getattr(response, "order", None)
        if placed is None or getattr(placed, "id", None) is None:
            logger.error(f"{what} order: no order id in response — cannot poll; "
                         f"treating as a LOST close (r128): the broker is read before any new close")
            return None
        self._close_post_t0 = None
        return placed

    def _nomark_hold(self, record, mark_price, symbol: str) -> bool:
        """r48 (LIVE.7 b) — F3's no-mark rule for a RESTING structure: with no mark before the cross and
        no best case to rest at, post NOTHING (page once, retry each tick); the 15:55 cross closes it."""
        if mark_price is not None or hard_close_order_mode(now_et()) == "market":
            return False
        if self._eod_best_case(record) is not None:
            return False
        record["_exit_nomark_hold"] = 1
        self._alert_live_exit_once(
            record.get("trade_id", ""), "nomark",
            f"LIVE close {str(record.get('trade_id', ''))[:8]}: NO MARK and no best case for {symbol} — "
            f"nothing posted before the cross; retrying each tick, position stays OPEN")
        return True

    def _stop_escalation(self, record: TradeRecord, reason: str, side: str):
        """r112 (AM.2 / LIVE.6) — None (post as before), ("touch", price, why) or ("market", None, why) for a LIVE
        single-leg close. Only a floor-policy close (a stop) escalates: after config.LIVE_STOP_AT_BID_AFTER unfilled
        passes it posts AT THE BID (a sale) / THE ASK (a buy-back); after config.LIVE_STOP_MARKET_AFTER, or at the
        touch step with no fresh quote, it crosses. Pages once per trade when it escalates. Never raises."""
        try:
            if self._exit_policy(record, reason) != "floor":
                return None
            if self._mark_priced(record):
                return None        # r178 (MARK.2): a mark-priced stop re-posts at the mark; never the bid, never MARKET
            n = int(record.get("_stop_unfilled") or 0)
            at_bid = int(getattr(_cfg, "LIVE_STOP_AT_BID_AFTER", 2))
            at_mkt = int(getattr(_cfg, "LIVE_STOP_MARKET_AFTER", 3))
            if n < at_bid:
                return None
            tid = str(record.get("trade_id", ""))
            if n >= at_mkt:
                why = f"stop escalation: {n} unfilled passes - MARKET"
                self._alert_live_exit_once(tid, "stop-market",
                                           f"LIVE stop {tid[:8]} ({reason}): {n} passes unfilled - crossing with a "
                                           f"MARKET order (LIVE.6)")
                return ("market", None, why)
            bid, ask = self._exit_quote(record)
            touch = bid if side == "sell" else ask
            if not touch or touch <= 0:
                why = f"stop escalation: {n} unfilled passes, no fresh {('bid' if side == 'sell' else 'ask')} - MARKET"
                self._alert_live_exit_once(tid, "stop-market", f"LIVE stop {tid[:8]} ({reason}): {why} (LIVE.6)")
                return ("market", None, why)
            why = f"stop escalation: {n} unfilled passes - at the {('bid' if side == 'sell' else 'ask')} {touch:.2f}"
            self._alert_live_exit_once(tid, "stop-touch", f"LIVE stop {tid[:8]} ({reason}): {why} (LIVE.6)")
            return ("touch", float(touch), why)
        except Exception as exc:                               # noqa: BLE001
            logger.warning("[ladder] stop escalation unreadable (%s) - posting as before", exc)
            return None

    def _close_single_leg(self, session, account, record, contracts,
                          mark_price: Optional[float] = None,
                          force_market: bool = False, reason: str = ""):
        """v3.8: posts a LIMIT AT THE MARK, not a market order.

        A single-leg market order paid the touch on every exit — combined with
        the market-order ENTRY that was ~25% of premium round-trip on a $0.20
        0DTE with a $0.05 spread, larger than the edge being traded. We now post
        at the mark and let the retry loop re-price against a fresh mark each
        tick, which chases a falling contract instead of parking at a stale
        price. force_market crosses, and is set ONLY by the end-of-day cross (15:55)."""
        symbol = record.get("option_symbol", "")
        if not symbol:
            logger.error("Cannot close: no option_symbol in record")
            return None
        # v3.5: an adopted SHORT leg must BUY to close, not sell more short.
        action = (OrderAction.BUY_TO_CLOSE if record.get("is_short_position")
                  else OrderAction.SELL_TO_CLOSE)
        leg = Leg(
            instrument_type = InstrumentType.EQUITY_OPTION,
            symbol          = symbol,
            action          = action,
            quantity        = contracts,
        )
        _no_mark = mark_price is None or mark_price <= 0
        if _no_mark and not force_market and hard_close_order_mode(now_et()) != "market":
            # 🔴 r256 / F3 (otv4 r475) — no mark before the cross: post NOTHING, page once, retry next tick.
            record["_exit_nomark_hold"] = 1
            self._alert_live_exit_once(
                record.get("trade_id", ""), "nomark",
                f"LIVE close {str(record.get('trade_id', ''))[:8]}: NO MARK for {symbol} — "
                f"nothing posted before the cross (no market order into an unknown book); "
                f"retrying each tick, position stays OPEN")
            return None
        record.pop("_exit_nomark_hold", None)
        _side = "buy" if action == OrderAction.BUY_TO_CLOSE else "sell"
        # r112 (AM.2 / LIVE.6): a floor-policy stop that has gone unfilled steps to the bid, then crosses.
        _esc = self._stop_escalation(record, reason, _side)
        if _esc is not None and _esc[0] == "market":
            force_market = True
        if force_market or _no_mark:
            # the end-of-day cross, or no mark at/after it — cross and be done.
            order = NewOrder(
                time_in_force = OrderTimeInForce.DAY,
                order_type    = OrderType.MARKET,   # single-leg market is accepted
                legs          = [leg],
            )
            why = (_esc[2] if _esc is not None and _esc[0] == "market"
                   else ("hard-close cross" if force_market else "no mark, at/after the cross"))
            return self._place(session, account, order,
                               f"Single-leg close (MARKET — {why})")
        tick  = self._tick_for(record)
        # r105 — selling a long OUT is the ladder's "sell" side: start 25% in
        # from the ask, walk down toward mark, never accept below mark. A FLOOR
        # stop skips the walk and goes to mark (see _exit_limit).
        # 🔴 r470 / BBK.1 — the side FOLLOWS THE ACTION. This was the literal
        # "sell", so an adopted short's BUY_TO_CLOSE walked down from the ask and
        # snapped up: a buy-back paying above its mark.
        if _esc is not None and _esc[0] == "touch":
            _lim, _why = _esc[1], _esc[2]
        else:
            _lim, _why = self._exit_limit(record, reason, mark_price, _side, "single")
        _qb, _qa = self._exit_quote(record)
        limit = self._round_to_tick(_lim, record, single_leg=True, side=_side, bid=self._snap_bid(record, _qb),
                                    ask=_qa)   # TICK.1; r177 fill side; r216b: an index stop may sit under the bid
        record["_exit_last_limit"] = limit
        logger.info("[ladder] single CLOSE %s @ %.2f — %s; quote age %s",
                    str(record.get("trade_id", ""))[:8], limit, _why,
                    f"{record['_exit_mark_age_s']:.1f} s" if record.get("_exit_mark_age_s") is not None
                    else "unknown")
        # SDK signed convention: SELL_TO_CLOSE receives a CREDIT (positive);
        # BUY_TO_CLOSE on an adopted short PAYS a debit (negative).
        signed = limit if action == OrderAction.SELL_TO_CLOSE else -limit
        order = NewOrder(
            time_in_force = OrderTimeInForce.DAY,
            order_type    = OrderType.LIMIT,
            price         = Decimal(str(signed)),
            legs          = [leg],
        )
        return self._place(session, account, order,
                           f"Single-leg close (LIMIT @ mark {limit:.2f})")

    def _close_vertical(self, session, account, record, contracts,
                        mark_price: Optional[float],
                        force_market: bool = False, reason: str = ""):
        """Close a condor-leg vertical as ONE 2-leg spread order: BUY_TO_CLOSE
        the short strike, SELL_TO_CLOSE the long strike. tastytrade rejects
        MARKET on spreads, so this is a marketable LIMIT: debit capped at the
        spread width (a vertical can never be worth more than its width), so
        even with no mark the order is bounded and safe.

        SDK NOTE (verified v13.x): NewOrder.price is SIGNED — negative=debit,
        positive=credit. price_effect on NewOrder is ignored by current SDKs.
        Closing a short vertical PAYS a debit → price must be NEGATIVE.
        """
        short_sym = record.get("short_symbol", "")
        long_sym  = record.get("long_symbol", "")
        if not short_sym or not long_sym:
            logger.error("Cannot close vertical: missing short/long symbols")
            return None
        width  = float(record.get("spread_width") or 0.0)
        # v3.8: post AT THE MARK (was mark + a fixed $0.10 buffer, i.e. paying
        # up on every close). tastytrade rejects MARKET on spreads, so the
        # 15:45 "market order" for a vertical is a maximally-marketable limit:
        # the debit capped at the spread WIDTH, which a vertical can never
        # exceed — guaranteed to fill, bounded, and safe.
        _policy = self._exit_policy(record, reason)
        _why = _policy
        if _policy == "eod_resting" and self._nomark_hold(record, mark_price, short_sym):
            return None                        # r48 (LIVE.7 b): no mark, no best case, before the cross
        if _policy == "eod_resting":
            # r149 (EOD.1) — RESTING BEST CASE, re-priced each tick, until 15:55
            # crosses (force_market). Supersedes r105's nickel-or-assignment.
            limit, _why = self._exit_limit(record, reason, float(mark_price or 0.0), "buy", "vertical")
            if width > 0:
                limit = min(limit, width)
        # r149 — r105's credit branch ("nickel, else assignment, never cross") is
        # SUPERSEDED by the operator's 2026-09-26 schedule: rest at the best case
        # (above) until 15:55, then cross like every structure (below).
        elif force_market:
            if width <= 0:
                logger.error("Hard-close vertical: no spread_width to bound the "
                             "cross — cannot price")
                return None
            limit = width
            _why = "debit hard close — bounded cross"
        elif mark_price is not None and mark_price >= 0:
            # r105 — closing a short vertical BUYS it back: the ladder's "buy"
            # side, starting 25% in from the bid and never paying above mark.
            limit, _why = self._exit_limit(record, reason, mark_price,
                                           "buy", "vertical")
            if width > 0:
                limit = min(limit, width)      # a vertical cannot exceed its width
        elif width > 0:
            limit = width   # max possible value of the vertical — bounded marketable
            _why = "no mark — bounded marketable"
        else:
            logger.error("Cannot price vertical close: no mark and no spread_width")
            return None
        limit = self._round_to_tick(limit, record, side="buy")      # r177 (ROUND.1): a buy-back, toward the fill side
        record["_exit_last_limit"] = limit
        logger.info("[ladder] vertical CLOSE %s @ %.2f — %s; quote age %s",
                    str(record.get("trade_id", ""))[:8], limit, _why,
                    f"{record['_exit_mark_age_s']:.1f} s" if record.get("_exit_mark_age_s") is not None
                    else "unknown")
        legs = [
            Leg(instrument_type=InstrumentType.EQUITY_OPTION,
                symbol=short_sym, action=OrderAction.BUY_TO_CLOSE,  quantity=contracts),
            Leg(instrument_type=InstrumentType.EQUITY_OPTION,
                symbol=long_sym,  action=OrderAction.SELL_TO_CLOSE, quantity=contracts),
        ]
        order = NewOrder(
            time_in_force = OrderTimeInForce.DAY,
            order_type    = OrderType.LIMIT,
            price         = Decimal(str(-limit)),   # negative = DEBIT paid to close
            legs          = legs,
        )
        return self._place(session, account, order,
                           f"Vertical close ({'MARKET-equiv @ width' if force_market else 'LIMIT @ mark'} "
                           f"{limit:.2f})")

    def _close_tent(self, session, account, record, contracts,
                    mark_price: Optional[float], reason: str = ""):
        """r106 — close all three legs as ONE order: buy back the short, sell
        the same-type wing, sell the opposite-type hedge.

        ⚠️ ONE ORDER, NOT THREE. Legging out of a hedged structure re-opens the
        risk it was built to cap: sell the hedge first and the short is bare on
        the breached side for however long the rest takes.
        ⚠️ AND IT NEVER CROSSES. Closing the tent PAYS a debit (we buy back a
        short worth more than the two longs we sell, or we collect — either way
        the sign is carried by the price). The ladder walks it; the floor stop
        goes to mark. tastytrade rejects MARKET on spreads regardless.
        """
        short_sym = record.get("short_symbol", "")
        long_sym  = record.get("long_symbol", "")
        hedge_sym = record.get("lower_symbol", "")     # r106: the hedge leg
        if not all([short_sym, long_sym, hedge_sym]):
            logger.error("Cannot close tent: missing leg symbols "
                         "(short=%s long=%s hedge=%s)",
                         short_sym, long_sym, hedge_sym)
            return None
        _best = (self._eod_best_case(record)
                 if mark_price is None and "hard_close" in (reason or "").lower() else None)
        if mark_price is None and _best is None:
            logger.warning("Tent close: no mark this pass — declining, will "
                           "retry with a fresh mark")
            return None
        if _best is not None:
            # r48 (LIVE.7 b) — the end-of-day close with no mark (flatten_all no longer hands on the
            # entry premium): rest at the tent's best case, the price a resting tent posts anyway.
            limit, _why = float(_best[0]), f"eod, no mark — best case {_best[0]:.2f} ({_best[2]})"
        else:
            limit, _why = self._exit_limit(record, reason, float(mark_price),
                                           "buy", "tent")
        limit = self._round_to_tick(limit, record, side="buy")      # r177 (ROUND.1): a buy-back, toward the fill side
        record["_exit_last_limit"] = limit
        logger.info("[ladder] TENT CLOSE %s @ %.2f — %s; quote age %s",
                    str(record.get("trade_id", ""))[:8], limit, _why,
                    f"{record['_exit_mark_age_s']:.1f} s" if record.get("_exit_mark_age_s") is not None
                    else "unknown")
        legs = [
            Leg(instrument_type=InstrumentType.EQUITY_OPTION,
                symbol=short_sym, action=OrderAction.BUY_TO_CLOSE,  quantity=contracts),
            Leg(instrument_type=InstrumentType.EQUITY_OPTION,
                symbol=long_sym,  action=OrderAction.SELL_TO_CLOSE, quantity=contracts),
            Leg(instrument_type=InstrumentType.EQUITY_OPTION,
                symbol=hedge_sym, action=OrderAction.SELL_TO_CLOSE, quantity=contracts),
        ]
        order = NewOrder(
            time_in_force = OrderTimeInForce.DAY,
            order_type    = OrderType.LIMIT,
            price         = Decimal(str(-limit)),   # negative = DEBIT paid to close
            legs          = legs,
        )
        return self._place(session, account, order,
                           f"Tent close (LIMIT {limit:.2f})")

    # ── Fill readback ─────────────────────────────────────────────────────────

    @staticmethod
    def _note_exit_fill_ids(record, placed) -> None:
        """r192 (REC.3; record only) — every fill id on the legs of a close order already read, appended once to
        record["_live_exit_fill_ids"] (read order). No broker call; never raises."""
        try:
            have = record.get("_live_exit_fill_ids") or []
            new = [str(f.fill_id) for leg in (getattr(placed, "legs", None) or [])
                   for f in (getattr(leg, "fills", None) or []) if getattr(f, "fill_id", None)]
            add = [x for x in new if x not in have]
            if add:
                record["_live_exit_fill_ids"] = list(have) + add
        except Exception:                                      # noqa: BLE001
            pass

    def _net_fill_price(self, record: TradeRecord,
                        placed) -> Optional[Tuple[float, float]]:
        """Read (closed_quantity, net_fill_price) from a PlacedOrder's per-leg
        fills. The net is on the SAME basis as the marks _fetch_current_premium
        produces, so _execute_exit's P&L math is untouched:
          vertical:   short_avg - long_avg          (mark: short_mark - long_mark)
          single leg: the leg's weighted avg fill
        closed_quantity is the min across legs of (filled / leg ratio) — legs of
        a complex order fill together, min() is the safe floor. Returns None if
        nothing readable filled.
        r192 (REC.3): first notes the order's broker fill ids on the record (record only, never raises)."""
        self._note_exit_fill_ids(record, placed)
        def leg_stats(sym: str) -> Tuple[float, Optional[float]]:
            for leg in (getattr(placed, "legs", None) or []):
                if getattr(leg, "symbol", None) == sym:
                    fills = getattr(leg, "fills", None) or []
                    q = sum(float(f.quantity) for f in fills)
                    if q <= 0:
                        return 0.0, None
                    p = sum(float(f.quantity) * float(f.fill_price) for f in fills) / q
                    return q, p
            return 0.0, None

        # 🔴 r106 — TENT FIRST, and on the SAME basis its mark uses:
        # short − wing − hedge. It would otherwise be claimed by the vertical
        # branch below (it has short_symbol and long_symbol), which would read
        # only two of its three legs and book a net that never existed.
        if is_tent(record):
            qs, ps = leg_stats(record.get("short_symbol", ""))
            ql, pl = leg_stats(record.get("long_symbol", ""))
            qh, ph = leg_stats(record.get("lower_symbol", ""))
            qty = min(qs, ql, qh)
            if qty <= 0 or None in (ps, pl, ph):
                return None
            return qty, round(ps - pl - ph, 4)

        if (record.get("is_condor_leg")
                or record.get("strategy") == "IronCondorStrategy"
                or (record.get("short_symbol") and record.get("long_symbol"))):
            qs, ps = leg_stats(record.get("short_symbol", ""))
            ql, pl = leg_stats(record.get("long_symbol", ""))
            qty = min(qs, ql)
            if qty <= 0 or None in (ps, pl):
                return None
            return qty, round(ps - pl, 4)

        q, p = leg_stats(record.get("option_symbol", ""))
        if q <= 0 or p is None:
            return None
        return q, round(p, 4)

    def clear_trail(self, trade_id: str):
        self._trail_stops.pop(trade_id, None)
        self._trail_active.pop(trade_id, None)
        self._bos_trackers.pop(trade_id, None)
        self._post_target_trail.pop(trade_id, None)


# Singleton
_exit_engine: Optional[ExitEngine] = None


# ⚠️ AUDIT F0 (2026-08-20) — THE CLASS WAS CUT IN HALF AND EVERY EXIT WAS DEAD.
# r38 landed `_track_excursion` as a module-level function PHYSICALLY INSIDE the
# class body region (column 0 at what was line 782). Python read it as the end
# of `class ExitEngine`; the ~2,000 lines below it — `evaluate` and all 33
# exit evaluators, indented as methods — silently became NESTED LOCAL FUNCTIONS
# of `_track_excursion`, created and discarded on each call, bound to nothing.
# The file compiled. `import main` passed. check_imports passed. Every checker
# passed, because NO CHECK EXECUTED AN EXIT. At runtime, the first
# `exit_eng.evaluate(...)` on any open position raised AttributeError into the
# loop's catch-all, every tick: no premium stop, no trail, no theta bleed, no
# nickel close, no condor ladder could ever fire — only the independent 15:45
# flatten_all() stood between an open position and the close. Found by the
# rewritten check_condor_spec (AUDIT F5), whose EXECUTING replacement raised
# the AttributeError its stub predecessor could never see. This function now
# lives where a module-level function belongs: BELOW the class it must not
# bisect. tests/check_exit_executes.py drives evaluate() so this class cannot
# fall apart silently again.
def _trail_was_armed(record, persisted: float) -> bool:
    """r493 / EXIT.6 — would an engine that never restarted hold this trade's
    percentage trail ARMED? _update_trail arms it the first tick the mark is at
    or above `trail_activation`, so the persisted peak (mfe_premium /
    max_premium_seen, both written while the position lives) answers it. A
    level below the activation seed with no peak is the FVG trail's alone
    (it arms earlier, at +20%), and the uninterrupted engine would still seed
    entry x (1 + TRAIL_LOCK_PCT) at activation, so it is left un-armed."""
    def _f(v):
        try:
            v = float(v)
            return v if v == v and v > 0 else None
        except (TypeError, ValueError):
            return None
    act = _f(record.get("trail_activation"))
    peaks = [p for p in (_f(record.get("mfe_premium")), _f(record.get("max_premium_seen")))
             if p is not None]
    if act is not None and peaks:
        return max(peaks) >= act
    entry = _f(record.get("entry_premium"))
    return entry is not None and persisted >= entry * (1 + TRAIL_LOCK_PCT)


def _track_excursion(record, current_premium: float) -> None:
    """Record the best and worst mark this position has seen, and WHEN.

    v4.0. ⚠️ THE DATA EXISTED AND WAS THROWN AWAY. `TrailState.peak_close`
    updates every tick to drive the trailing stop and dies with the process, so
    the book could not answer **"how long until a winner declared itself"** -
    which is the number the sideways-grinder stop is made of. Same defect as
    `pin_concentration` and `flat_angle_deg`: computed every tick, used for a
    decision, never recorded.

    ⚠️ AND IT IS NOT `max_profit`. That column is written ONCE at entry from
    `signal.max_profit` - the THEORETICAL maximum of a defined-risk structure,
    not a realized excursion. Reading it as MFE reads a plan as an outcome.

    ⚠️ BARS ARE COUNTED, NOT TIMED. A wall-clock delta would be wrong across a
    halt or a feed gap; the tick count is what the position actually saw.
    Failure here must never reach the exit decision - a telemetry write is not
    worth a missed stop - so everything is guarded.
    """
    try:
        # ⚠️ A NaN MARK BECAME THE PEAK. `px > best` is False for NaN, but the
        # FIRST call has no best, so `best is None` admitted it unconditionally
        # and mfe_premium was recorded as nan for the life of the position.
        from utils.math_utils import safe_float
        px = safe_float(current_premium)
        if px is None or px <= 0 or px > 1e6:
            return
        # r113 (AM.7): one tick per pricing pass - position_manager and evaluate() may both see the same pass.
        _seq = record.get("_px_seq")
        if _seq is not None and record.get("_exc_seq") == _seq:
            n = int(record.get("excursion_ticks") or 0) or 1
        else:
            n = int(record.get("excursion_ticks") or 0) + 1
            if _seq is not None:
                record["_exc_seq"] = _seq
        record["excursion_ticks"] = n
        # ⚠️ AUDIT F7 (2026-08-20): `n` is a 15-second TICK count and it was
        # being written into columns named *_bars — every consumer reading
        # "bars from entry to that peak" (the column's own comment) would have
        # mis-timed r38's question ("how long until a winner declares itself")
        # by 4×. A wrong number is worse than a crash. Bars ≈ minutes derived
        # from the poll cadence; tick-vs-wall drift on slow ticks is bounded
        # and preferable to a silent unit lie.
        from config import POLL_INTERVAL_SECONDS as _POLL_S
        bars = max(1, int(round(n * _POLL_S / 60.0)))
        best = record.get("mfe_premium")
        if best is None or px > float(best):
            record["mfe_premium"] = round(px, 4)
            record["mfe_bars"] = bars
        worst = record.get("mae_premium")
        if worst is None or px < float(worst):
            record["mae_premium"] = round(px, 4)
            record["mae_bars"] = bars
    except Exception:                                          # noqa: BLE001
        return


def get_exit_engine(paper_trading: bool = PAPER_TRADING) -> ExitEngine:
    global _exit_engine
    if _exit_engine is None:
        _exit_engine = ExitEngine(paper_trading)
    return _exit_engine
