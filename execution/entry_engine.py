"""
execution/entry_engine.py  v5.37
v5.37 2026-12-31  OTV5 r247 (PARK.12; the operator 2026-12-31: "I think the mark cap is a defect") — A PARK ONE-SHOT POSTS
      THE LED PRICE CAPPED AT THE LIVE ASK, NOT THE MARK. _oneshot_entry's r218 block (for lead_entry.MARK_CAP_STRATEGIES:
      limit = mark_cap(...), "PARK MARK CAP") is replaced, at the same place (after the limit-is-None refusal, before the
      post), by lead_entry.ask_cap for NEW lead_entry.ASK_CAP_STRATEGIES ("PARK"): limit = min(the led price, the fresh
      book's ask); the post line says "PARK ASK CAP <ask> (the live ask <ask>; led <led>)" when it binds. 12-31 QQQ 661P on
      1.65 / 1.67: led 1.72 (r185 TIGHT; its own ceiling is the ask + 15%, 1.92), r218 posted 1.66 and missed; now 1.67.
      NEW fire_spent(strategy) (reads _SPENT only, a pin seen within PIN_IDLE_S, never raises) for strategy/park_plan's
      one-SPENT-line latch. Runaway's path (staged and unstaged), the one order, the stale-quote guard, r185 TIGHT /
      map-led pricing, THESIS / WINDOW / TIMEOUT / RAN, the spent fire and one-per-session are unchanged.
v5.36 2026-12-29  OTV5 r240 (FILL.6; REC-20261228-9; record only) — A RAPID-SHOT FILL BOOKS ITS ENTRY TIMING. Since 12-21
      six Runaway rows carried NULL entry_fire_ts (and submit / fill / latency / steps): CVX 12-21, TSLA 12-21, CVX 12-23,
      TSLA 12-28, QQQ 12-28, SPX 12-28 - every one filled on RAPID SHOT 2 or 3. _rapid_shot cancels the missed shot
      through _cancel(gone "SHOT", defer_miss=True), whose last line _timing_end popped the walk's ledger entry, and then
      posts the next shot through _oneshot_entry directly (no enter(), so no new fire): the next rung, its outcome and the
      booking found no entry and wrote no timing. _cancel now ends the walk's timing only when no next shot follows
      (defer_miss False); _rapid_shot ends it itself when it posts no next shot or the walk ends with nothing resting and
      no fill. The booking then carries the fire's entry_fire_ts, the first shot's submit instant, the steps (one per
      shot) and the filling shot's quote. Ledger only: no order, price, size, timing or decision changes.
v5.35 2026-12-26  OTV5 r227 (HALF.2; study L-123) — the order choke point and the walk's re-offer let time_utils.HALF_DAY_ENTRY_SETUPS
      (RunawayContinuation) post an opening order on a 13:00 half day (its own window still applies, 10:30); every other
      setup is refused here as before. NEW _half_day_open(strategy), asked only after the module's entries_open() (the
      seam checks pin, so a stubbed clock behaves as before) said no: on a half day the per-setup answer. Full days
      unchanged.
v5.34 2026-12-24  OTV5 r219 (ENTRY.14; REC-20261218-5; the operator 2026-12-02: "I could live with a delay causing a lower
      risk (better priced) entry, but not a delayed higher risk entry") — A MATRIX_FAIL NO LONGER BURNS THE DAY'S RUNAWAY
      FIRE; IT LEAVES ONE BETTER-PRICED RE-ENTRY. 12-18 TSLA 09:40:19: three missed shots (382.5C 2.41 / 2.43 / 2.58)
      spent the fire and every re-fire to 09:56 logged "the fire is SPENT". Now the move's last miss (the 3rd RAN, or the
      3rd live-ask-cap refusal) records NEW _MOVE_POSTS[rk]["reentry"] = the last missed shot (contract, price, right, strike, its
      breakeven K + p for a call / K - p for a put, the ET day, the time) and leaves the fire UNSPENT. A later fire of
      the same plan and side that day (the plan's own staged row, built on the current bars after the fail) may post
      ONE order, only when its live price (the r209 live formula + r208 ask cap, on the fresh read) is STRICTLY better:
      the same contract -> a lower price; another strike -> a better breakeven (lower for a call, higher for a put);
      the other right -> never. Not better -> no post, the fire stays open (one INFO line, enter()'s notice). The
      re-entry posts with no rapid shots and outside the move's post ledger; if it ends unfilled for any reason the
      fire is SPENT for the rest of the day ("MATRIX_FAIL: the one re-entry is used"), whatever the idle time or move.
      A fill latches one-per-session as before. Every other path (shots 1-3, the ask cap, RAN / TIMEOUT / THESIS,
      PARK, the unstaged one-shot) is unchanged. NEW _reentry_of, _be_of, _reentry_better, _note_matrix_fail.
v5.33 2026-12-24  OTV5 r218 (PARK.8; REC-20261222-4; the operator 2026-10-30: "aggressive -> mark, never worse than mark")
      — A PARK ONE-SHOT NEVER POSTS ABOVE THE MARK. _oneshot_entry prices as before (r188 lead_limit; a staged price for
      Runaway) and then, for a plan in lead_entry.MARK_CAP_STRATEGIES ("PARK"), caps the BUY at lead_entry.mark_cap: the
      fresh quote's mid snapped up to the tick, never above the ask (r177's mark rung); the post line says "PARK MARK
      CAP". 12-22 QQQ 667P: 1.48 on 1.44 / 1.45 -> 1.45. Runaway, the one order, its rest, tend, cancel reasons, the
      spent fire and one-per-session are unchanged.
v5.32 2026-12-21  OTV5 r211 (ENTRY.13; the operator 2026-12-21: "it's important we figure that out. Today it was only one
      trade, in the future it will be more.") — A RAPID SHOT IS NO LONGER HELD BEHIND THE 2 s CANDLE FLUSH (paper) OR A
      2 s POST-CANCEL SLEEP (live). The 12-21 diagnosis: r209's miss test was fast (_marks_row reached, the traded
      contract's chain_marks row written within 0.0-0.3 s of each quote, the slice polling every SHOT_POLL_S - CVX's
      shot 2 was cancelled 0 s after its post), but the cancel then blocked: paper _cancel ran paper_fill.settle(wait=
      True), sleeping until quote_series (the 2 s flush) covered the cancel instant (CVX shot 3 posted 2.3 s after a miss
      read at +0.2 s; TSLA 1.8 s); live, confirm_order_fill re-reads once after delete_order and, unless the broker has
      already confirmed, sleeps LIVE_FILL_POLL_SECONDS 2 s (QQQ 12-03: 2 s). Paper: a SHOT cancel decides its race on what
      is stored at once (settle wait=False + the r205b mark-touch on the stored quotes) and posts the next shot; the rest of
      the cancelled window is decided when the flush stores it (NEW r.priors on the next shot, NEW _settle_priors from
      _tend): a quote that reached it books THAT order's fill (live would have filled it in its cancel race) and the newer
      shot is withdrawn as never posted; no quote -> its miss record is written then. Any other cancel of a shot with
      undecided priors settles them first with the old wait. Live: the SHOT cancel passes NEW SHOT_CANCEL_POLL_S 0.25 s
      to confirm_order_fill (order_confirm v5.4 poll_s; every other caller unchanged), broker reads only while a chase
      cancel is in flight (none idle). Gate NEW tests/check_shot_pace.py SP1-SP8.
v5.31 2026-12-20  OTV5 r209 (ENTRY.12; the operator 2026-12-20: "At the close event (trigger) use the next .25s read that
      comes in & pad it (lightly) over mark. Don't wait 1 or 2 seconds, and rapid fire if you have to chase. Our bot is
      faster than the tape.") — A STAGED RUNAWAY POST IS PRICED ON THE CONTRACT'S LIVE 0.25 s READ, NOT THE STAGED ROW.
      _live_ask_cap(..., live=True) (the staged branch of _oneshot_entry: the ARMED fire, rapid shots 2 / 3, the ready
      path's staged order): the SAME one read (lead_entry.read_book + lead_entry.fresh, r208) - and, only when that read
      is not usable, ONE more after the feed's next 0.25 s store write (LIVE_READ_WAIT_S 0.30 s at most, polled every
      0.05 s; never longer; still not usable -> r208's ASKCAP_REFUSED path unchanged) - then limit =
      runaway_plan.live_limit(live bid, live ask, the contract's tick) = min(mid + 0.5 x half-spread, ask - 1 tick), the
      mid snapped up when that is under the mid (one-tick market: the ask; locked: the ask = the mid), then r208's cap
      (never above the live ask snapped down). The ASK CAP line names the staged row price beside the live one ("staged
      X, live B / A, limit L (bound)"), so the matrix's projection error stays measured. RAPID FIRE at 0.25 s:
      _shot_tested also reads the contract's chain_marks row (written every 0.25 s; quote_series rides the 2 s flush) -
      a quote received after the post with mark AND ask above the resting limit is the miss; _rapid_shot then posts the
      next shot through the same staged branch, so its price is the live formula off the newest read (the keyed ladder
      row is logged as its staged price; the move's ledger, ARMED_MAX_POSTS 3, the 3rd miss the MATRIX_FAIL -
      unchanged; shots go to a post that carries pre-staged follow-ups, as before: every ARMED row and ready-path
      staged order does). Broker calls: none added (the post and the
      cancel only; every read is the local store).
v5.30 2026-12-18  OTV5 r208 (ENTRY.11; live safety; the operator 2026-12-18 "Yes" to the cash-gate read's C1; his
      standing rule 2026-12-10: "one entry order led to the predicted mark, capped at ask" - never bid off a stale
      quote) — EVERY STAGED RUNAWAY POST IS CAPPED AT THE LIVE ASK READ AT THE MOMENT OF THE POST. 12-18 SPX: the r205d
      ARMED row posted BUY 16.41 against a live 15.50 / 15.60 book (the staged row over-predicted the mark by 0.85; no
      quote was read at the post). _oneshot_entry's staged branch (the ARMED fire, rapid shots 2 and 3, the ready
      path's staged order - every staged post goes through it) now reads the contract's newest quote ONCE from the feed
      store the bot already reads (lead_entry.read_book on the candle feed's chain_marks / quote_series, written every
      0.25 s; a local read-only sqlite read - no broker call, no REST, no wait) and judges it with the existing
      freshness rule lead_entry.fresh (QUOTE_HARD_CAP_S 3.0 s own age, MAX_QUOTE_AGE_S 0.5 s info age - the rule every
      unstaged one-shot already posts under); NEW _live_ask_cap: limit = min(the staged price, the live ask snapped
      DOWN to the contract's tick (tick_size.snap_fill "sell" on entry_ladder._increment's tick, both imported at load:
      never above the ask)).
      A staged price at or under that cap posts unchanged. A missing, stale, crossed, zero-bid or zero-ask quote, or no
      grid price at or under the ask -> NO POST (NEW _ask_cap_refused): one WARNING with the reason, a MATRIX_MISS of
      kind ASKCAP_REFUSED (runaway_plan.matrix_miss: the WARNING line and the signal-journal row) recorded on the move's
      post ledger as one of its ARMED_MAX_POSTS posts - the 3rd is the MATRIX_FAIL that spends the fire; before that the
      fire is not spent and enter() logs the no-fresh-quote notice (_NOQUOTE) in place of the ERROR. One INFO line on
      every staged post: "[oneshot] `<occ>` ASK CAP: matrix X, live bid / ask, limit L, capped yes|no (quote age; read
      ms)". The BUY line and the resting record (bid / ask, the timing rung, the PRE.7 quote record) now carry the
      LIVE book; the SHOT_REST_S backstop band stays on the staged projected spread. STALE SHOT TEXT (12-18 report):
      a rapid shot's BUY line reprinted shot 1's projected book and limit derivation (the copied staged.book / lwhy);
      the order itself was right (price = the keyed shot's limit, size = the move's contracts). _rapid_shot now
      writes the shot's own lwhy ("RAPID SHOT n limit L: `<how>`") and leads its why with the shot ("RAPID SHOT n
      (`<how>`); shot 1 was `<shot 1's row>`"), and the book printed is the live one. Sizes, the
      shot keying, the lead, the tend, cancels, paper fills and every unstaged path are unchanged.
v5.29 2026-12-17  OTV5 r205 (ARMED; the operator 2026-12-16: "There should be no calculation when it fires, if you worked
      out the multi-point matrix ahead of it."; "We don't need a 'fresh' quote because we already know what the quote
      should be.") — A STAGED SIGNAL POSTS THE PLAN'S PRICE. _oneshot_entry: a signal carrying `staged` (strategy/
      runaway_plan: an ARMED matrix row looked up at the fire, or the ready path's staged order) posts staged.limit on
      staged's projected book at once - no _lead_book (no quote read, no freshness wait), no lead_limit - and its first
      tend is the read-and-book kind (judge=False: no RAN read on the fire path; the tick's tend judges). Everything
      after the post (resting, the tend, THESIS / WINDOW / TIMEOUT / RAN, the paper fill, the live guard, buying power,
      the cancel race, the booking) is unchanged. r204's FIRE-TIME REST SNAPSHOT LEAVES THE FIRE PATH (ENTRY.9 A): the
      _lead_book Runaway branch and _rest_book are removed; a signal without a staged price (any plan) waits on the
      stream exactly as PARK does (fresh(), FRESH_WAIT_S, never a post off a stale quote); the REST read is the plan's
      at BUILD time only (runaway_plan._basis). thesis_note takes withdraw=True: the plan asks for its resting order (one
      posted before that report) to be cancelled at the next tend, the observer slice's included
      (ONE_SHOT_GONE_WITHDRAWN with the plan's reason: an ARMED fire the bar's final close did not confirm); it does
      not spend the fire (_spends), so the next close beyond the 50 may post. r204 B / C / D stand. A Runaway
      ONE_SHOT_GONE_RAN cancel is a MATRIX_MISS (strategy/runaway_plan.matrix_miss_ran: one WARNING line, one
      signal-journal row); it still leaves the fire open - up to ARMED_MAX_POSTS (3) posts per accepted move (the
      operator 2026-12-17: "a second or third fire should catch it, or we need to work on that matrix"): each next post
      is the CURRENT tick's staged row; a 3rd RAN spends the fire and logs MATRIX_FAIL (runaway_plan.matrix_fail, all
      three posts' projected vs realised); a 4th post is refused. RAPID SHOTS: a staged post carrying pre-staged
      follow-ups (runaway_plan cell shots) rests SHOT_REST_S by its projected spread (<= 5%: 4.5 s, <= 15%: 3.0 s, wider:
      1.5 s), then the observer slice cancels it ONE_SHOT_GONE_SHOT (a MATRIX_MISS, not spent) and posts the next shot
      at once (NEW _rapid_shot) - never waiting for the 15 s tick.
      r205b (the fix-up before land; r205 as first built never landed) - THE PAPER SHOT FILL IS ONE NAMED LEVER WITH TWO
      SETTINGS, the operator's to choose (NEW PAPER_SHOT_FILL / PAPER_SHOT_FILLS, _is_shot, _mark_touch,
      _paper_mark_fill): "MARK_HOLD3" (the default until the operator rules) = r204's ENTRY.9 D rule for every paper
      one-shot BUY, byte for byte (3 consecutive quotes with mark <= limit; an ask touch first fills strictly);
      "MARK_TOUCH" = a paper SHOT (a staged Runaway post: the ARMED fire, a rapid follow-up, the ready path's staged
      order) fills AT ITS LIMIT on the first quote during its rest whose mark <= the limit (an ask touch first fills
      strictly), read by the tend and, for a touch no tend read before the cancel, in _cancel's paper race. Unstaged
      posts keep MARK_HOLD3 under either setting. Paper only: the live branches never read it (tests/
      check_paper_shot_fill S1-S7). Why a lever: SHOT_REST_S (4.5 / 3.0 / 1.5 s) is shorter than MARK_HOLD3 needs
      on a ~1.5 s quote lattice with gaps (UNH 12-16: no 340C quote 09:41:00.3-09:41:04.8), so under MARK_HOLD3 a
      wide-spread shot fills on paper only when the ask touches.
      r205c (the final build; the operator 2026-12-17 "Concur, on all points") - (1) PAPER_SHOT_FILL = "MARK_TOUCH" (the
      default; MARK_HOLD3 stays the other value): a paper shot fills at its limit when ONE quote shows mark <= limit.
      (2) QUOTE-DRIVEN SHOTS: a resting shot is replaced the moment a NEW quote (received after its post) shows it MISSED
      (NEW _shot_tested: mark and ask both above the limit) - never on a clock. While a shot rests the observer slice
      looks every SHOT_POLL_S 0.25 s (next_shot_due; a quote-store read, the live broker read kept at LIVE_SHOT_READ_S
      2 s); SHOT_REST_S is the BACKSTOP band only: a shot no quote has tested keeps resting past it (one log line,
      NEW _backstop_note) - never cancelled untested; THESIS / WINDOW / UNASKED / WITHDRAWN and r204's RAN / TIMEOUT
      cancel as before. ARMED_MAX_POSTS 3 per move: the 3rd (last) post has no shot after it, so a quote miss leaves it
      resting under the one-shot's rules and its RAN is the MATRIX_FAIL. The replacement does ZERO computation before
      the next shot rests: _rapid_shot cancels with defer_miss (the MATRIX_MISS record - a book read - and the quote
      path are written right after the next post: NEW _record_miss / _owed_miss) and posts the pre-staged r.shots[n]
      (tests/check_armed_fire F14 spies it). Remaining latency: the feed stores quotes on its 2 s flush, so a shot is
      replaced 0-2 s (+ <= 0.25 s) after the quote that tested it was received; the paper cancel race waits for the
      store as before.
      r205d (the operator's rule: "Whatever the freshest variable we have will line up with a row on our matrix... We act
      on the earliest clue of what row we're on.") - SHOTS 2 AND 3 ARE KEYED TO THE TESTED QUOTE'S ROW: NEW _keyed_shot
      looks the miss quote's mid up in the staged cell's pre-built ladder (strategy/runaway_plan._ladder /
      shot_from_ladder: each row's cell m* in the shot's column, the cell's limit min(m*, mid + 0.5 x half, ask - 1 tick)
      worked out at BUILD); a row not ahead of the current shot's row -> +1 row (r205c's step); no usable mid -> the
      freshest of the underlying's S / the delta (runaway_plan.fresh_obs, the fire's order); no ladder (the ready path's
      staged order) -> the pre-staged shot. The shot's log text carries one "RAPID SHOT n (how)" suffix (r205c repeated
      them). A lookup: tests/check_armed_fire v5.3 F14 spies it.
v5.28 2026-12-16  OTV5 r204 (ENTRY.9; trading code - the one-shot entry; the operator order 2026-12-16 18:46 ET: "We had a
      closed candle above the 50% and waited a half hour to participate. That is fucking broken & needs to be fixed
      tonight.") — A RUNAWAY ONE-SHOT IS CANCELLED ONLY WHEN ITS THESIS FAILS, AND ONLY A THESIS FAILURE SPENDS THE FIRE;
      A PAPER ENTRY FILLS AT ITS LIMIT ONCE THE MARK HOLDS AT OR UNDER IT. 12-16 UNH: the 50 (336.02) was accepted 09:41:03
      and held, but the plan's contract gate flickered (11 blocked / clear flips 09:41-10:08), each block stopped the asks,
      ASK_GRACE_S later the resting order was cancelled ONE_SHOT_GONE_THESIS and the fire SPENT; the entry came at
      10:08:06. (B) NEW _THESIS / thesis_note(strategy, direction, ok, why): a plan that reports its thesis every tick
      (strategy/runaway_plan v5.x: the 50 accepted AND held, the window, the break's re-validation) is judged on it -
      tend_resting cancels a resting order whose plan stopped asking ONLY when that report says the thesis is lost
      (ONE_SHOT_GONE_THESIS, with the plan's reason), when the window ended (WINDOW), or when the plan has reported nothing
      for ASK_GRACE_S (ONE_SHOT_GONE_UNASKED); a fresh "thesis holds" report keeps it resting (one INFO line per order:
      "the plan is not asking (a gate refused this tick) but its thesis holds"). (C) NEW _spends(r, gone): for such a
      plan only THESIS / WINDOW / UNASKED spend the fire; TIMEOUT (ONESHOT_MAX_REST_S) and RAN (RUNAWAY_PCT) still
      cancel the order but leave the fire open - the next fire posts again (one working order at a time, the same
      lead_limit price, no ladder). (D) the PAPER one-shot (paper only) fills AT ITS LIMIT once ENTRY_MARK_HOLDS (3)
      consecutive quote updates after the post have their mark at or under the limit, unless the ask touched first (the
      strict touch fill, never above the limit); never a better price than the limit (NEW _mark_hold). A plan that
      reports no thesis (PARK) keeps every rule exactly as before (THESIS on the ask grace, every cancel spends). Live
      order placement, prices, the cancel race and the booking are unchanged. (A) _lead_book(contract, strategy): a
      Runaway fire whose stored quote is not fresh takes ONE REST snapshot of the contract at once (NEW _rest_book;
      execution/lead_entry v5.3 rest_quote / snapshot_book, <= 1 s) and posts off it in the same tick; no reply -> no
      post this tick, the fire not spent. Every other plan waits on the stream exactly as before.
v5.27 2026-12-16  OTV5 r204 (LOG.8; log only; REC-20261216-5) — THE ONE-SHOT'S NO-FRESH-QUOTE PATH IS A NOTICE, NOT "Entry
      order failed". 12-16 UNH 09:41:05: "[oneshot] ... BUY not posted - no fresh quote (..); the next tick may fire
      again" was followed by enter()'s "Entry order failed — no confirmed fill, no position recorded" at ERROR, though no
      order was ever posted (by design: never bid off a stale quote). _oneshot_entry now notes that outcome for THIS
      fire (NEW _NOQUOTE, keyed like _RESTING / _SPENT; cleared at the top of every _oneshot_entry call, set only on the
      no-fresh-quote return) and NEW noquote_note (consumes it) gives enter() one INFO line in place of the ERROR:
      "[oneshot] `<strategy>` no entry - BUY not posted, no fresh quote (`<why>`); no order sent - no position recorded;
      the next tick may fire again". The LOG.5 RESTING and LOG.7 SPENT notices keep precedence; every other no-fill
      keeps the ERROR. Still no order off a stale quote: the quote read, the wait, the return value, the order, the
      price and the tend are unchanged.
v5.26 2026-12-15  OTV5 r200 (LOG.7; log only; REC-20261214-2 (a) + (b)) — THE ONE-SHOT'S OTHER TWO LINES SAY WHAT
      HAPPENED. (a) A fire that is SPENT (_SPENT holds its pin: ONE_SHOT_GONE_RAN / the order died / SKIP wide) and asks
      again got no fill back and no resting order, so enter() logged "Entry order failed — no confirmed fill, no
      position recorded" at ERROR (12-14: SOFI, AMZN, SPX, GOOGL, on paper entries that were never going to post). NEW
      spent_note: one INFO notice "[oneshot] <strategy> no entry - the fire is SPENT (<why>); one shot, no re-post - no
      position recorded" replaces it. (b) A re-ask while THIS fire's order rests logged "[MODE] DIRECTIONAL ENTRY: <side>
      <strike> N contract(s) mark=$x" as if a new order went out; NEW tending_note: "[MODE] DIRECTIONAL ENTRY re-ask:
      <strategy> tending the resting order - <occ> BUY n @ limit (order <id>, posted s ago); no new order" replaces it
      (r197's RESTING line still follows when the tend got no fill). Every other no-fill keeps the ERROR. Both read _RESTING /
      _SPENT only (no broker call, no state change) and never raise. Orders, prices, the tend and the booking are
      unchanged.
v5.25 2026-12-13  OTV5 r197 (LOG.5; log only; REC-20261210-8) — A RESTING ONE-SHOT IS SAID AS RESTING, NOT AS A FAILURE.
      12-10: enter() logged "Entry order failed — no confirmed fill, no position recorded" at ERROR on 7 of 7 entries,
      although each led order filled 0.19-1.31 s after its post and was booked by the tend. When no fill comes back and
      THIS fire's order rests (_RESTING holds its pin on this side), enter() now logs one INFO line from NEW
      resting_note: "[oneshot] <strategy> entry order RESTING - <occ> BUY <n> @ <limit> (order <id>, posted <s> s ago);
      no fill yet, it is booked when it fills - no position recorded until then". Every other no-fill keeps the ERROR.
      resting_note reads _RESTING only (no broker call, no state change) and never raises. Return values, orders, the
      tend and the booking are unchanged.
v5.24 2026-12-12  OTV5 r192 (REC.3; record only; REC-20261130-8 + REC-20261202-5 + REC-20261204-2) — THE TRADE ROW CARRIES THE QUOTE OF THE ORDER
      THAT FILLED, AND A GUARD LATE BOOKING KEEPS ITS FILL IDS. entry_mark_at_fire / entry_bid_at_fire /
      entry_ask_at_fire (and entry_slippage = fill - that mark) were the walk's FIRST fire's (SOFI 12-04: 0.055
      recorded, the filled fire at 14:50:05 had mark 0.10 and filled 0.10 = at the mark; CVX's row read rung 2's
      quote against rung 1's fill): _timing_outcome now keeps the filling order's event (its bid / ask as posted) and
      _timing_columns books that order's quote and its mark (the mid of that bid / ask; one tick of rounding is not
      applied) - paper and live, the one-shot, a ladder walk, a cancel-race fill; a guard late booking finds its
      order's event by the order id. No filling event known (an untimed walk, an id not on the ledger): the fire's
      values as before. The order guard's late booking hands the order's broker fill ids (order_guard v5.6) through
      the booking to _book_fill -> entry_fill_ids (was NULL on every guard booking; r171 left it out). entry_fire_ts
      and every timing column, price, order, poll and decision are unchanged.
v5.23 2026-12-12  OTV5 r191 (PRE.7; record only) — EVERY LIVE ENTRY ORDER POSTED IS A RUNG OF THE PREPARED-PLAN RECORD
      (contract v1.1b s5.1; re-cut from the unlanded r182 build onto r190). Since r184 a mark plan's live entry is the
      ONE resting one-shot order: _oneshot_entry takes the quote record of the book that priced it (quote_rec on the
      same streamer symbol) and submit_at / ack_at around account.place_order, and the order's fate is handed to
      utils/preempt_record.rung (walk id and rung from walk_post, rung 1 of a one-order walk) when it is known: FILLED
      / PARTIAL / NOFILL from _tend's read (_read_live_order's EntryFill now carries order_confirm's rec - the fills of
      the order it already read, no broker call added) or _cancel's confirm_order_fill, REJECTED on an error reply,
      UNCONFIRMED on a lost reply / no order id. A ladder plan's live walk (_place_single_leg) records every post as
      r182 built it. The suspect booking dict carries the post's walk id / rung for the order guard. _walk_done also
      ends the record's walk. Recording stays OUT of _book_fill (the CTL-0014 X1 seam). Paper posts no broker orders
      and records no rung. Every price, order, poll, cancel and return is unchanged; each call is wrapped.
v5.22 2026-12-11  OTV5 r188 (LEAD.4) — THE HYBRID ONE-SHOT: _oneshot_entry prices through lead_entry.lead_limit - a
      quote <= 5% of mid wide at r185's led_price exactly; a wider one at the price map's predicted arrival MARK + up to
      CUSHION_MAX (0.8) x the half-spread scaled by the tape's speed (|v| / 1 m ATR per s over SPEED_FULL 0.5), floored
      at the mid, one tick under the ask at most (the ask only on a <= 2-tick spread) and, above 2 ticks, at most the
      fresh mid + WIDE_CAP_FRAC 0.5 x half-spread (down to the tick). No skip at any width (a SKIP
      branch - one "[oneshot] SKIP wide quote ..." line, the fire SPENT as ONE_SHOT_SKIP_WIDE - runs only if
      lead_entry.SPREAD_SKIP_PCT is set). The [oneshot] post line carries mid, spread, predicted_mark, speed, cushion,
      limit. One order per fire; resting, THESIS / WINDOW / TIMEOUT / RAN / PARTIAL, freshness, paper fill-at-touch and
      the fast tend unchanged; RAN keeps its predicted-mark basis (now the map).
v5.21 2026-12-10  OTV5 r187 (LEAD.3) — A RESTING ONE-SHOT FILL IS BOOKED WITHIN ONE ~2 s OBSERVER SLICE, NOT THE NEXT
      15 s TICK. 12-10: all 7 fires were booked 12-15 s after their fill (QQQ posted 14:41:06.48, filled 0.19 s later,
      booked 14:41:18), unmanaged by the exit plan, hard stop and floor-watch until then. tend_resting(fills_only=True)
      is called by main from every slice of fill_observers.sleep_observing: it only READS and BOOKS (a fill, a live
      PARTIAL -> cancel the rest + book, a broker-dead order) through the same _book_fill -> post_fill
      (main._post_entry_fill) path; THESIS / WINDOW / TIMEOUT / RAN stay with the tick's tend (_tend judge=False).
      Nothing resting: no work, no broker call. Live: at most one get_order per slice, only while it rests and only
      before ONESHOT_MAX_REST_S (then the tick's TIMEOUT cancels). Re-entrancy: _TEND_LOCK (non-blocking; a nested or
      concurrent tend skips) and a record is tended only while _RESTING still holds that very order, so a fill is booked
      once. entry_time stays the booking instant (now <= ~2 s after the fill).
v5.20 2026-12-10  OTV5 r186 (PAPER.2) — A PAPER ENTRY BOOKS ITS FILL AT THE TRIGGERING ASK, CAPPED AT ITS LIMIT
      (paper_fill v5.2 fill_price: min(limit, ask)). _paper_fill_single's _booked, the one-shot's _paper_outcome / _tend
      / _cancel (cancel race) return and time the outcome's fill_price instead of the posted limit; the trigger, the
      resting rules and the record are unchanged (paper_orders.posted stays the limit).
v5.19 2026-12-10  OTV5 r184 (LEAD.1) — ONE SHOT, ONE KILL: A MARK-PRICED ENTRY (Runaway, PARK) POSTS ONE LED ORDER ON A
      FRESH QUOTE AND LETS IT REST. The operator, 2026-12-10: "Stop fucking bidding on stale quotes. We are supposed to be
      leading the mark. One shot, one kill." then "Lead it and let it rest. Don't chase it. Don't cancel it unless it's
      not coming back." _place_single_leg hands a mark plan's entry (paper and live) to NEW _oneshot_entry: the
      freshness guard and the led price are execution/lead_entry's (fresh: no newer quote for this contract more than
      0.5 s back, else wait <= 1 s, else post nothing; led_price: mid + delta x underlying move since the quote + delta
      x velocity x (underlying age + latency), up to the tick, floor mid, cap ask). ONE order posts and RESTS
      (_RESTING, per strategy / side / direction): never re-priced, never a second. Each enter() of the same fire and
      each tick's tend_resting() (main) read it (live: one get_order; paper: paper_fill strict fills on quotes received
      at or after the post) and cancel it ONLY when it is not coming back: ONE_SHOT_GONE_THESIS (the plan stopped asking
      for ASK_GRACE_S - its own validity checks said no), ONE_SHOT_GONE_WINDOW (the strategy's entry window ended),
      ONE_SHOT_GONE_TIMEOUT (not filled within ONESHOT_MAX_REST_S 60 s), ONE_SHOT_GONE_RAN (the predicted mark more than
      RUNAWAY_PCT 5% of premium above the limit: no late fills). A live PARTIAL fill cancels the remainder and books the
      filled quantity at once (ONE_SHOT_GONE_PARTIAL). While one entry rests no other entry posts on the box. A fill
      found on a later tick goes through main._post_entry_fill (the immediate fill's path). A cancel
      resolves the race (confirm_order_fill / paper_fill.settle) and spends the fire (_SPENT: nothing posts again while
      the plan keeps asking; PIN_IDLE_S idle = a new fire). MARK.2's entry re-post loop no longer runs (exits keep
      MARK.2). Ladder plans unchanged.
v5.18 2026-12-04  OTV5 r181 (PAPER.1; REC-20261204-4) — A PAPER ENTRY FILLS ONLY WHEN THE ASK REACHES ITS POSTED PRICE,
      AND AN UNFILLED PAPER ORDER TAKES LIVE'S UNFILLED PATH. _paper_fill_single no longer books at once: it prices
      exactly as the live walk does (a mark plan: _mark_quote + mark_order.mark_limit, nothing posted on a stale quote;
      a ladder plan: _fresh_quote + _walk_price on a PAPER: registry key, refused rungs, the terminal mark rung), rests
      each order on live's clock through execution/paper_fill.rest (MARK_ORDER_DEADLINE_S / _rung_deadline, the 2 s
      poll, the cancel race) against the streamed quote tape, books it AT THE POSTED PRICE only when an ask <= that
      price arrived at or after the post (paper_fill.strict_fills), and otherwise re-posts under the SAME _walk_stop
      (window, MAX_ORDERS_PER_TICK, tick budget) and hands back to the next tick (None, "", 0 - enter() records
      nothing, as for a live miss). One paper_orders row per order (paper_fill.record). The timing ledger now times a
      paper walk like a live one (_timing_rung / _timing_outcome; _timing_columns books the paper walk's real submit
      instant and steps). Partial fills are not modelled. _place_single_leg's live body is byte-identical.
v5.17 2026-12-04  OTV5 r178 (MARK.2) — A MARK-PRICED PLAN'S LIVE ENTRY IS RAPID MARK ORDERS, NOT THE LADDER (the operator,
      2026-12-04: "I think rapid firing Mark orders to open and close is better than what we're doing"). When the
      signal's plan file says PRICING = "mark" (execution/mark_order.pricing_for: Runaway, PARK), _place_single_leg
      prices every order at mark_order.mark_limit (the current mark, snapped toward the fill side by r177's snap_fill:
      a buy UP, never above the ask) of a quote under 2 s old (_mark_quote: refused and re-read twice 0.5 s apart; an
      unchanged row passes only on a live stream), rests it MARK_ORDER_DEADLINE_S = 2 s through the unchanged
      confirm_order_fill (cancel + race), and re-posts AT ONCE at the new mark until it fills or a stop ends the call:
      a rejection / no id, an unconfirmed cancel (the order guard), the entry window ending (the walk cleared), no
      fresh quote, the tick budget (2 s + one poll per order) or MAX_ORDERS_PER_TICK = 4. No opener, no rung, no ratchet
      (the registry is not touched), no 'mark rung refused' hand-back. One balance read per call, re-read only when a
      re-post needs more than it covered. Paper books mark_limit of the same quote. A "ladder" plan (and every
      strategy with no plan pricing) walks exactly as v5.16. The re-fire / expiry logic, the one-per-session latch, the
      D3 pin, the guard, the lost-post path and the timing ledger are unchanged. Gate tests/check_mark_rapid.py.
v5.16 2026-12-04  OTV5 r177 (ROUND.1) — THE ENTRY'S MARK PRICES SNAP TOWARD THE FILL SIDE (a buy UP to the tick, never
      above the ask) through tick_size.snap_fill, the one helper: _walk_price's no-quote fallback passes side, the grid
      symbol and the quote to limit_at_mark (was the cent grid, nearest), and the PAPER fill books
      paper_fill_price(entry_premium, side "buy", the grid symbol INSTRUMENT, the contract's bid / ask) - what live posts
      at the mark (was round(px, 2), nearest). REVERSES the 2026-08-24 "always round in our favour" rule: SOFI's live
      entry 2026-12-04 on 0.06 / 0.07 (mark 0.065) posted 0.06 and missed; the operator, 2026-12-04: "Yes, investigate
      it. Fix it." The walk, its timing and the ladder rules are entry_ladder's (v5.1). Gate
      tests/check_round_fill_side.py.
v5.15 2026-11-30  OTV5 r168 (FILL.5; REC-20261130-7; RECORD ONLY) — THE ENTRY IS TIMED AND ITS BROKER IDS ARE KEPT, so the
      first cash fills can be judged against the mark (the operator, 2026-11-30: "Yes to all. And if our fill rate &
      timing are eroding P&L it will be a top priority to improve it."). A module-level ledger _TIMING (in memory, per
      engine mode and walk key, idle after PIN_IDLE_S like the pin) holds, per walk: the fire (the walk's first enter()
      past its gates: ts_for_db, monotonic, the signal's mark and the contract's bid / ask), the first rung's submit
      instant, the rungs posted and one event per rung ([ts, order id, limit, bid, ask, outcome]); a fill adds the fill
      instant and EntryFill.fill_ids (order_confirm v5.2, read off the order the poll already holds). _book_fill writes
      the trades columns (trade_logger v5.12: entry_fire_ts .. entry_order_events) into the record it already builds; a
      booking with no ledger entry (a direct _book_fill, an ADOPTED row) writes none of them (NULL). Paper: fire at
      enter(), submit = fill = the simulated fill instant, 1 step, no broker ids. Every value is one the call already
      had in hand: NO broker call, no price, no rung, no wait and no decision changes; a failure in the ledger logs at
      DEBUG once and never touches the order or the booking.
v5.14 2026-11-26  OTV5 r166 (PARK.6) — _book_fill writes park_stop_level (PARK's X1 underlying stop level, set on the signal by
      strategy/park_plan at the fire, index only) onto the row when the signal carries one; a signal without one (every
      other strategy, an equity PARK) writes no key, so the column stays NULL. Live, paper and the paper wall all book
      here, so every exit engine and every restart reads the same level. the operator, 2026-11-26: "Yes to land". Nothing else changes.
v5.13 2026-11-26  OTV5 r162 (FILL.4; the before-cash audit 2026-11-22 F4, the cash-readiness review 2026-11-25; live only)
      — THE FIRST RUNG OF EVERY LIVE CALL IS PRICED ON THE STREAMED QUOTE AS IT STANDS AT POSTING, NOT THE TICK'S COPY.
      _place_single_leg priced its first rung from the contract's own bid / ask, copied when the tick built its chain
      and 2-6 s old by posting on every QQQ / SPX entry of 2026-11-25 (SPX PARK 7010P priced on 29.7 / 29.9 against a
      streamed 29.2 / 29.5: the rung was marketable and paid the 29.50 ask over the 29.35 mark; QQQ Runaway 606P on
      3.54 / 3.56 against 3.63 / 3.66: the rung could not fill and cost a rung deadline). It now re-reads _fresh_quote
      (feed_store.db chain_marks through OptionsChainFetcher._read_marks, the read the walk's later rungs already make;
      local, no broker call, its OT_CHAIN_STALE_S floor unchanged) immediately before the first rung and the whole walk
      (the rung table, the mark cap, the mark-rung stop) is built on it. No fresh streamed quote -> nothing posts this
      call and the next tick offers it again (the walk's own rule after a refusal, unchanged). A contract with no
      streamer symbol keeps the tick's quote (the r132 shape). The ladder rules, sizing, paper and the wall
      (paper_trading returns first) are unchanged. The first rung's [ladder] line names the quote's age and the tick's
      quote. Gate tests/check_entry_fresh_rung1.py.
v5.12 2026-11-26  OTV5 r161 (LANE.1) — _book_fill asks execution/order_router.is_wall (the one reading of PAPER_WALL)
      whether this engine is the paper wall's (no after_cap tag, no cap counterfactual for a walled row). The same answer
      as before at both seams; no decision changes.
v5.11 2026-11-22  OTV5 r151 (CAP.11) — _book_fill writes after_cap = 1 on a PAPER entry (this engine's paper_trading True, not the walled PaperWallEntry) when risk_manager.after_cap_tag() says the daily catastrophic cap, counted as cash would count it, stands tripped: on a paper box the cap is record only (the operator, 2026-11-22: "there's no harm in letting paper run & we can just note if the breaker would have popped"), so paper keeps trading and the row says cash would not have opened it. Nothing else in the record changes; an untagged row carries no after_cap key at all (NULL), so every entry before a would-be trip is the r150 row. A live entry and a walled entry never read it. Never raises (a failed read leaves the row untagged).
v5.10  2026-11-22  OTV5 r150 (OGAP.5) — _book_fill skips the cap counterfactual (risk_manager.note_entry_risk, a study of
      the CASH cap) when the engine is execution/paper_wall's PaperWallEntry (PAPER_WALL True: OGAP on a live box, booked
      paper at the mark). Read as getattr(self, "PAPER_WALL", False) is True, so this engine and any stand-in behave as
      before; every paper and live entry books exactly as at r149.
v5.9  2026-11-22  OTV5 r146 (BLND.1, partial) — enter() refuses an opening order while utils/blind_reacquire holds (after a blind episode: the tick that first sees again, and until main.attempt_new_entry has had one full tick with sight on current 1m bars), after the entries_open gate, before any broker call: one "[entry-gate] ... HELD - reacquiring ..." line, None returned. With no blind episode the hold is '' and enter() is unchanged. No broker call, no config key. Gate tests/check_blind_reacquire.py.
v5.8  2026-11-21  OTV5 r136 (OGAP.3) — freeze_contract no longer re-stamps signal.ogap_ask: OGAP carries none (it sizes and exits on the mark, entry_premium, which the freeze already re-reads). The operator, 2026-11-20: "never pay the spread". Nothing else changes.
v5.7  2026-11-20  OTV5 r135 (GUARD.1; the live-readiness audit 2026-11-20 C3 + I3, live only) — A SUSPECT ENTRY ORDER IS
      BOOKED AS ITS OWN STRATEGY'S TRADE. enter()'s record-building tail moves, unchanged, into _book_fill (the one place a
      confirmed entry fill becomes a row), and _place_single_leg hands order_guard a booking (_suspect_booking: the
      single-leg basis and a closure over the firing signal) at each of its three suspect sites: the unconfirmed cancel
      or unreadable fills (after_failure), an error after placement (after_failure) and a lost reply (after_lost_post).
      When the guard reads that order's fill (whole, or a partial left by an unconfirmed cancel), the closure ends the
      walk and its pin and books it through _book_fill at the broker's fills, notes "entry fill confirmed by the order
      guard after the walk". While any suspect exists the guard refuses every opening post on the instrument, so a
      re-picked strike no longer posts beside it. The ladder, the walk loop, exits and paper are unchanged.
v5.6  2026-11-20  OTV5 r133 (D2 + D3; the forward-edge study 2026-11-20) — THE LIVE ENTRY WALK POSTS ITS NEXT RUNG AS SOON AS
      THE LAST ONE IS READ DEAD, NOT ON THE NEXT 15 s TICK, AND THE CONTRACT IS FROZEN FOR THE WALK'S LIFE. At r132 each rung
      rested ~5 s (_rung_deadline) and nothing was working for ~10 s until the next tick. _place_single_leg now loops, live
      only: rest (confirm_order_fill, 2 s polls, unchanged) -> cancel and read dead (the same call) -> refuse -> re-read the
      STREAMED quote (chain_marks via OptionsChainFetcher._read_marks, no broker call) -> next_price on the same LadderState
      and key -> post. It stops on a fill (a fill in the cancel race included, booked once), the mark rung refused (the
      terminal rung, which the next tick re-offers as before), a rejection, the strategy's window ending
      (config.ENTRY_WINDOWS; the walk is cleared), no fresh quote, an unconfirmed cancel (now held by order_guard
      .after_failure, so the next tick cannot post beside it), or one tick's budget (POLL_INTERVAL_SECONDS: no rung starts
      whose rest would end past it). Cancel-confirm-post, never replace. D3: module freeze_contract(), called by main
      before sizing, puts a signal that re-picked its strike back on the contract its walk is on (_PINS, per strategy /
      side / direction, idle after PIN_IDLE_S = 45 s). The ladder's rules (25% start, ratchet, mark cap after it, never
      worse than mark, the underlying's grid) are entry_ladder's, untouched; paper unchanged; exits untouched. In memory:
      a restart loses the ratchet and the pin; the boot sweep still cancels a working rung. Gate tests/check_entry_ladder_5s.py.
v5.5  2026-11-20  OTV5 r132 (TICK.3; the forward-edge study 2026-11-20, D1) — THE ENTRY LADDER'S TICK GRID IS LOOKED UP
      UNDER THE UNDERLYING (INSTRUMENT), AS EXITS DO, NOT UNDER THE OCC SYMBOL. _place_single_leg passed
      signal.contract.symbol to _walk_price -> ladder_registry.price_for -> entry_ladder._increment -> tick_size.resolve,
      and the venue rule is cached under the underlying (PENNY_CLASSES lists underlyings), so every live entry missed and
      priced on the non-penny grid: QQQ bid 3.40 / ask 3.50 walked [3.40] instead of [3.42, 3.43, 3.44, 3.45]. Only the
      grid symbol changes; the walk key (intent_key on the contract), the 25% start, the ratchet, the mark cap and the
      rounding in our favour are untouched. Paper unchanged (books the mark). Gate tests/check_entry_tick_grid.py.
v5.4  2026-11-16  OTV5 r127 (LOP.1, FA.1; the cold audit 2026-11-15, critical) — A single-leg place_order THAT RAISES now
      registers the intent with order_guard.after_lost_post (the order may be live at the broker with no id here), so the
      next tick cancels or blocks on what the broker's book shows instead of posting the next rung beside it. Before,
      the except ran after_failure only when a response had come back (_placed), and a lost reply left nothing behind.
      Live only (paper returns before this code). Gate tests/check_lost_post.py.
v5.3  2026-11-14  OTV5 r118 (HYG.23) — DOCSTRING ONLY: _record_kwargs no longer describes the standing-offer supervisor as a
      second caller (removed r76; its store and supervisor deleted r118). AST identical to r117.
v5.2  2026-11-11  OTV5 r107 (RETIRE.5 follow-up) — THE GENERIC BUTTERFLY ENTRY GOES with the fly strategy removed at r103: the enter() butterfly branch, the fly record fields (lower/center/upper strike and symbol, net_debit, max_profit), _place_butterfly, _paper_fill_butterfly and the fly-only _mark_cap. No live strategy emits a butterfly signal since r103; every entry takes the single-leg path, unchanged. The trades schema keeps its fly columns (history). The operator, 2026-11-07: "Running dead code and logging dead code activity is unnecessary drag."
v5.1  2026-11-08  OTV5 r76 (RETIRE.1) — THE ORB STANDING OFFER IS REMOVED with the ORB trade: _is_standing_offer, _place_standing_offer, _record_offer, _mark_orb_confirmation_spent, _session_date and the ORB latch after _place_single_leg. Every live single-leg entry already took the default path (paper fill / the ladder), unchanged. The operator, 2026-11-07: "Running dead code and logging dead code activity is unnecessary drag. Yes, I want all of those things fixed."
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v4.16 2026-10-14  OTV4TEST r283 (LIVE.1 F5, MIRROR OF otv4 r473 bfb0991, WA 38.2) — every live entry checks
      buying power before it posts (execution/buying_power.affordable, right after B2's clear_to_post):
      single leg at its limit, the standing ORB offer at its price, the butterfly at its mark cap, each
      x contracts x 100. Short or unreadable -> not posted. Code hunks verbatim from bfb0991. Paper unchanged.
v4.15 2026-10-04  OTV4TEST r244 (LIVE.1 B2, MIRROR OF otv4 r466 579354d, WA 38.2) — AN ERROR AFTER place_order NO LONGER FORGETS THE ORDER: execution/order_guard (after_failure cancels, records the order as suspect and pages; clear_to_post blocks the intent until the broker says CANCELLED/EXPIRED/REMOVED/PARTIALLY_REMOVED/REJECTED, pages once on FILLED, blocks when unreadable); the failed rung is refused. Code hunks applied verbatim; ONE hunk hand-placed: the butterfly guard sits after _fly_key and before this tree's r224 FLY.1 cap block (mainline's butterfly lines differ).
v4.14 2026-10-04  OTV4TEST r242 (LIVE.1 B0, MIRROR OF otv4 r463 c912ce7, WA 38.2) — every Account call goes through tasty_client.sdk_result: on tastytrade 13.x the Account methods are coroutines and a bare call placed and closed NOTHING live (paper never calls them). Hunks applied verbatim from c912ce7.
v4.13 2026-10-03  OTV4TEST r224 (FLY.1) — A BUTTERFLY ENTRY NEVER POSTS ABOVE ITS MARK. The operator, 2026-10-03: "They should still
      not exceed mark on ladder entries, even no bid quotes" and "We won't accept a disadvantaged entry just
      because there is low interest". Two live paths could: (1) the retry was posted at mid + LIMIT_IMPROVE_TICKS
      (one cent over, by design since v3.7); (2) the walk is priced on the structure's quote with its bid
      floored at zero, so when the true structure bid is negative (wide legs, no-bid wings) the ladder's own
      midpoint sits above the true mark. Now every attempt is capped at the mark (net_debit, floored to the
      cent), the retry re-posts at the cap, and a mark under one cent posts nothing. Paper is unchanged (it
      books the mark). Single-leg entries were measured: the ladder never passes the mark, bid or no bid.
v4.12 2026-10-03  OTV4TEST r210 (AUD.9) — the paper standing offer records the price it filled at (resting_orders.fill_price
      was 0 on every row: 16 of 16). One call beside close_out; nothing else moves.
v4.11 2026-10-03  OTV4TEST r208 (CAP.4) — after log_entry the record is handed to risk_manager.note_entry_risk: one
      log-only cap-counterfactual row per entry. Wrapped; it cannot affect the entry.
v4.10 2026-09-13  OTV4TEST r17 — PRE.1: `_record_kwargs` writes `option_symbol` from
      the signal's contract. The shared factory never has; 19 of 21 rows on this
      box carry NULL and no premium-path study can join them. Same one-line fix
      as mainline r340, in the same ONE LINEAGE factory, so both paths get it.
v4.9  2026-09-10  OTV4TEST r12 — the record carries `is_liquidity_hunt` (the slot rule
      reads the row, like `is_butterfly`).
v4.8  2026-09-04  r240 — 🔴 THE ORB BOUNDS ARE WRITTEN BY CAPABILITY,
      NOT BY NAME — rebuilding r226, which was cut on 2026-09-03 and NEVER
      LANDED (no commit on any branch; its BACKLOG entry reached git only
      because the backlog ships in every archive and r227 carried it).
      This read `if signal.is_orb`, literally `strategy_name == "ORBStrategy"`.
      The RUNAWAY populates `orb_range_high/low` too — it is a continuation of
      the same break — and the name check discarded them on every runaway fill.
      🔑 MEASURED: `calibrate_trend_strength` reported "no ORB boundary on the
      row : 182" — ALL 182 runaway trades unmeasurable, on the largest strategy
      in the book by count and by net. It blocks MOM.1 Stage 1, which r225
      filed as the stage every other stage anchors on.
      ⚠️ AND IT IS WHY THE STRUCTURE STOP LOOKS ABSENT ON THE RUNAWAY:
      `exit_engine`'s structure stop needs a bound on the record and skips
      silently without one, so ORB.7's "the -25% floor fires first" is, for the
      runaway, "the structure stop had nothing to fire against."
      ⚠️ BOTH BOUNDS REQUIRED, never one — a single bound is not geometry.
      ⚠️ r235's CONFIRMATION LATCH STILL KEYS ON `is_orb`, deliberately: only
      the ORB engine has a confirmation to spend, so that one IS an identity
      question. B3 pins it, because removing `is_orb` wholesale would have
      broken the fix that stopped one retest firing three orders.
v4.7  2026-09-04  r235 — 🔴 THE ORB LATCH WAS ONLY EVER SET ON THE
      STANDING-OFFER PATH. r207 installed `_mark_orb_confirmation_spent()`
      inside `_place_standing_offer` and its note says the latch is "a property
      of the CONFIRMATION, so it is mode-independent" — true of the FLAG, false
      of the CALL SITE. `_place_single_leg` is the DEFAULT placer and never
      called it, so `order_placed` stayed False for the life of the session,
      the engine sat in OPEN_* after the retest, and BOTH fire gates passed on
      every tick. C.40 A THIRD TIME: r195's `_orb_offer_working()` read a table
      paper never writes; this read a call site only one of two paths runs.
      Keyed on `order_id` (the placement) and `signal.is_orb`, matching r207's
      own rule that a placed-but-unfilled order still spends the confirmation.
v4.6  2026-09-01  r207 — PAPER GOES THROUGH THE SAME DOOR, AND THE
      CONFIRMATION IS SPENT AT PLACEMENT. `_place_single_leg` tested
      `self.paper_trading` ABOVE `_is_standing_offer`, so on a paper box the
      whole of r195 was unreachable: no offer was ever placed, no row was ever
      written, and `_orb_offer_working()` — the guard r195 installed when it
      removed `mark_triggered()` from the ORB dispatch — returned False on
      every tick of every session. Paper ran pre-r195 behaviour behind a green
      board, and on 2026-09-01 QQQ took two ORB shorts off one confirmation.
      ORB is now tested FIRST and reaches `_place_standing_offer` in both
      modes; paper records the offer, fills it WHOLE at the mark and closes it
      out FILLED, per the operator: "on a live order it places the number of
      contracts as a limit order at mark and in paper mode, they ALL fill."
      🔑 AND THE LATCH IS SET AT PLACEMENT, NOT AT FILL, because a live offer
      that has not filled is still an order against that confirmation — and
      because `enter()` returns None for BOTH a working offer and a sizing
      refusal, so main.py cannot tell them apart and this is the only site
      that can. `_record_offer` is shared by both modes so the frozen row
      cannot describe two different things.
v4.5  2026-08-30  r195 — ORB LEAVES THE LADDER AND POSTS A STANDING OFFER.
      Backlog ORB.2. One DAY limit at the mark for the geometry count, posted
      ONCE on the tick the setup fires, never re-priced. Every other strategy
      keeps the r104 walk untouched.
      🔑 WHY ONLY ORB. The ladder exists because of FRC.1 — gross edge
      +$2.70/trade against $126/trade of round-trip friction, so half the
      half-spread is worth ~$31/trade. Right for the credit spreads, the
      butterfly and the runaway. Wrong for ORB, because the walk buys that $31
      by SPENDING TICKS and a missed retest window costs the whole setup.
      Operator, verbatim: "I don't want to blow an entry trying to save $25 by
      dicking around over pennies." The edge is in being IN the break.
      🔴 THIS IS NOT "LET THE ORDER SIT" RESTORED. Before r195 an ORB entry
      posted ONE RUNG PER TICK on a ~5s per-rung deadline, was cancelled, and
      re-signalled next tick against a fresh quote — an active walk. The v3.8
      note below still describes the PRE-LADDER behaviour r104 superseded; it
      is history, not current, and reading it as current made me under-size
      this change once already.
      ⚠️ NO RECORD IS BORN HERE. A resting offer returns filled_qty=0 and
      enter() records NOTHING — the anti-orphan invariant is untouched. The
      position is created later by the supervisor from the BROKER's positions,
      the only thing the operator allows to declare an open trade.
v4.4  2026-08-24  r104 THE LADDER IS WIRED FOR ENTRIES. entry_ladder.py has
      been complete and UNCALLED since 2026-08-20 while every live fill posted a
      single limit at mark — by FRC.1 that is ~$31/trade given away against a
      +$2.70 gross edge. Single-leg and butterfly entries now post ONE RUNG per
      tick through ladder_registry (25% in from best, one venue increment toward
      mark, ratcheted, never worse than mark), with the walk keyed to the intent
      so the next tick resumes it. A refusal advances the rung; a fill clears
      the walk. Paper is untouched — limit_ladder stays the one paper authority.
v4.3  2026-08-24  r101: enter() refuses before ENTRY_OPEN_ET — the debit choke
      point for the 09:35 gate (single leg and butterfly). No broker call, no
      record; the strategy re-signals next tick.
v4.2  2026-08-25  r65 EXORCISM: every mention of the retired classification
      system removed - identifiers, comments, docstrings, schema. The word
      does not appear in this tree. Full accounting: REMOVAL_LOG (delivery).

Entry dispatch and slot assignment.

v4.1  2026-08-20  AUDIT F4: relaxed_entry copied signal -> record. Without it
      the column was DEFAULT 0 on every row while the schema claimed the
      relaxed population was separable.
v4.0  2026-08-19  Ported from options_trader_v3 at the OTV4 split.

INHERITED DOCTRINE
MEASUREMENTS AND CONSTRAINTS CARRIED FROM v3 - NOT A CHANGELOG.
Dated release framing and trivia are stripped; what remains is the
reasoning behind the thresholds, the design guarantees, and the
defects that recur when forgotten. WORKING_AGREEMENT 32 requires
this block be read before the file is edited.

execution/entry_engine.py — Options order placement via TastyTrade SDK.
DOC TRUTH + shared paper authority (audit defect T).
        v3.8 said paper "books the MARK", which was true only because the
        knob was being ignored here while condor legs still applied it. Paper
        debit fills still route through limit_ladder.paper_fill_price — no
        call-site change — but that helper (v1.3) now honours
        PAPER_FILL_SLIPPAGE_PCT for every path uniformly, default 0.0 = the
        mark. So the v3.8 behaviour is the DEFAULT, not a hardcode, and the
        knob is a fleet-wide stress lever again.
MARK-LIMIT ENTRIES. Single-leg entry was a MARKET order
        (paid the ask while the signal was scored on the mark). It now posts a
        LIMIT at the mark and lets it sit; unfilled orders are cancelled by
        confirm_order_fill and the strategy re-signals next tick against a
        fresh mark. Paper fills book the MARK for both single-leg and
        butterfly (was mark * (1 + PAPER_FILL_SLIPPAGE_PCT)) so paper and live
        trade on the same principle — the residual gap is no-fill risk, not
        slippage.
ENTRY FILL-CONFIRMATION (audit defect O, parts 2+3).
        Records are written ONLY for broker-confirmed fills at the broker's
        actual fill price, for the quantity that actually filled — never on
        submission, never at the signal mark, never at our limit.
        SINGLE LEG: still a MARKET order, but the fill price is now READ BACK
        from the order's fills via order_confirm (the old code booked
        `placed.price or signal.entry_premium` — a market order has no
        .price, so live entries were ALWAYS recorded at the signal mark).
        BUTTERFLY: rebuilt. (a) debit priced NEGATIVE per the SDK's signed
        convention (the old positive price demanded a CREDIT to open a debit
        fly — could never fill; price_effect is ignored by current SDKs and
        is gone); (b) fill detection is a bounded poll via
        confirm_order_fill, not an instant status peek (which always saw
        Received/Routed and churned place→cancel→place); (c) the
        double-position race is closed: a second attempt is placed ONLY after
        the first is confirmed dead with zero fills — an uncancellable order
        stops the ladder, pages, and is adopted by reconcile if it fills;
        (d) a PARTIAL fill is booked at its weighted net for the filled size.
        Butterfly records now persist lower/center/upper leg SYMBOLS —
        without them the v3.5 live close and reconcile leg-matching both fail.
        enter() sizes the record from the CONFIRMED quantity. Paper is
        unchanged in shape (fills at mark ± PAPER_FILL_SLIPPAGE_PCT in one
        pass) and returns the requested quantity — mirroring live as closely
        as a simulator without a book can.
v3.0 — original release
store orb_range_high/low in TradeRecord so exit_engine
        can detect ORB range violations on 1-min candle closes
repo-wide v3.0 bump: Yahoo-Finance purge & data stream
        mapping optimization (all market data now flows from the single
        shared TastyTrade candle feed — see data/candle_feed.py). No logic
        change in this file.
Order types:
  - Single-leg (ORB, SweepReversal): MARKET order, fill price read back from
    the broker's fills (bounded confirmation poll).
Paper mode (r181 PAPER.1): posts live's price and books it only when the ask
reaches it (execution/paper_fill, strict fill); unfilled orders take live's
re-post / give-up path. No real order.
"""
# v-obs2 (2026-07-24) — entry record now also stores swept_level_name + level_strength.



import copy
import json
import logging
import threading
import time
import uuid
from decimal import Decimal
from time import perf_counter as _perf                              # r208 (ENTRY.11): the ask cap's read time
from types import SimpleNamespace as _SN                            # r168 FILL.5
from typing import Optional, Tuple

from tastytrade.order import (
    NewOrder, Leg, OrderAction, OrderType, OrderTimeInForce,
    InstrumentType
)

from execution.order_confirm import confirm_order_fill
from execution.limit_ladder import limit_at_mark, paper_fill_price

from strategy.base_strategy import OptionsSignal
# ⚠️ r152 — the setup scorer is REMOVED. `score` is accepted as None so the
# call shape is unchanged for any caller not yet updated; the trade record
# keeps its setup_grade/setup_score columns and writes the constants below.
from risk.risk_manager import SizingResult
from database.trade_logger import TradeRecord, make_record, get_trade_logger
from data.tasty_client import get_session, get_account, TastyClientError, sdk_result
from execution import order_guard as _guard                          # B2
from execution import buying_power as _bp                            # F5
from execution import order_router as _router                       # r161 (LANE.1): the one paper / live decision
from execution import mark_order as _MO                              # r178 (MARK.2): rapid mark orders, plan-file choice
from execution import paper_fill as _PF                              # r181 (PAPER.1): paper fills only when reached
from execution import lead_entry as _LE                              # r184 (LEAD.1): fresh quote, led price, one shot
from execution.entry_ladder import _increment as _tick_of           # r208 (ENTRY.11): the live-ask cap's tick ...
from execution.tick_size import snap_fill as _snap_fill             # ... and its snap DOWN (loaded once, not at the post)
try:
    from utils import preempt_record as _PR                         # r191 (PRE.7): record only
except Exception:                                                   # noqa: BLE001
    _PR = None


def _rec_wall():
    """r191 (PRE.7; record only) — time.time(), or None under a stand-in clock. Never raises."""
    try:
        return float(time.time())
    except Exception:                                               # noqa: BLE001
        return None
from config import (
    PAPER_TRADING, PAPER_FILL_SLIPPAGE_PCT,
    CONTRACT_MULTIPLIER, INSTRUMENT,
    LIMIT_IMPROVE_TICKS
)
from utils.time_utils import ts_for_db, fmt_et_short, entries_open, now_et


def _half_day_open(strategy) -> bool:
    """r227 (HALF.2) — asked only when entries_open() (this module's name: the seam every check pins) said no: on a 13:00
    half day, where entries_open() is False for every caller, time_utils.entries_open(strategy=) - True only for
    time_utils.HALF_DAY_ENTRY_SETUPS (RunawayContinuation). Fails closed. Full days: False, so entries_open() decides."""
    try:
        from utils import time_utils as _tu
        return bool(_tu.is_half_day_session()) and bool(_tu.entries_open(strategy=strategy))
    except Exception:                                          # noqa: BLE001
        return False
from utils.heartbeat import touch as _hb_touch                     # r133 D2: never raises


def _cfg_entry_open():
    """The configured entry-open time, read at CALL time so an env change needs
    no restart of this module and a test can move the clock."""
    try:
        import config as _c
        return tuple(getattr(_c, "ENTRY_OPEN_ET", (9, 35)))[:2]
    except Exception:                                          # noqa: BLE001
        return (9, 35)

logger = logging.getLogger(__name__)

# r133 D3 — the contract each strategy is walking, live only, in memory (lost on a restart, like the walk itself).
# (strategy_name, option_side, direction) -> {"contract", "key", "seen" (monotonic, the last rung posted)}.
_PINS: dict = {}
# A pin with no rung posted for three ticks (3 x POLL_INTERVAL_SECONDS) is a walk the strategy stopped asking for.
PIN_IDLE_S = 45.0
# r162 (FILL.4) — streamer symbol -> the chain_marks updated_epoch of the last quote _fresh_quote returned for it (0.0
# unknown). Read only by the first rung's [ladder] line (its quote age); nothing decides on it.
_FRESH_EPOCH: dict = {}
# OTV5 r168 (FILL.5) — THE ENTRY TIMING LEDGER, record only. "<L|P>|<walk key>" -> {fire_ts, fire_mono, mark, bid, ask,
# submit_ts, submit_mono, steps, events, seen, fill_ts, fill_mono, fill_ids}. A walk idle past PIN_IDLE_S starts a new
# fire. _FILLED holds a filled walk's entry from the fill to its booking (the walk itself is cleared at the fill).
_TIMING: dict = {}
_FILLED: dict = {}
_TIMING_WARNED: set = set()


def _timing_warn(where: str, exc) -> None:
    """The ledger is record only: a failure logs once per site at DEBUG and never reaches the order or the row."""
    if where not in _TIMING_WARNED:
        _TIMING_WARNED.add(where)
        logger.debug("entry timing (%s) skipped: %s: %s - record only, the entry is unaffected",
                     where, type(exc).__name__, exc)


def _pin_id(signal) -> tuple:
    return (str(getattr(signal, "strategy_name", "") or ""),
            str(getattr(signal, "option_side", "") or "").lower(),
            str(getattr(signal, "direction", "") or "").lower())


class EntryEngine:
    """Places orders for all strategy types and returns a populated TradeRecord."""

    def __init__(self, paper_trading: bool = PAPER_TRADING):
        self.paper_trading = paper_trading
        self._trade_logger = get_trade_logger()

    # ── OTV5 r168 (FILL.5) — THE ENTRY TIMING LEDGER, record only ──────────────
    def _timing_key(self, signal) -> str:
        from execution import ladder_registry as _lrk
        sym = str(getattr(getattr(signal, "contract", None), "symbol", "") or "")
        return ("P|" if self.paper_trading else "L|") + _lrk.intent_key(sym, "open", "single")

    def _timing_fire(self, signal) -> None:
        """The walk's fire: the first enter() past its gates, or the first after the walk sat idle PIN_IDLE_S."""
        try:
            key, now_m = self._timing_key(signal), time.monotonic()
            for k in [k for k, v in _TIMING.items() if now_m - v.get("seen", now_m) > 3600.0]:
                _TIMING.pop(k, None)                            # an abandoned walk never grows the ledger
            t = _TIMING.get(key)
            if t is not None and now_m - t.get("seen", 0.0) <= PIN_IDLE_S:
                t["seen"] = now_m
                return
            bid, ask = self._quote_of(getattr(signal, "contract", None))
            mark = float(getattr(signal, "entry_premium", 0.0) or 0.0)
            _TIMING[key] = {"fire_ts": ts_for_db(), "fire_mono": now_m, "seen": now_m,
                            "mark": mark if mark > 0 else None,
                            "bid": bid if ask > 0 else None, "ask": ask if ask > 0 else None,
                            "submit_ts": None, "submit_mono": None, "steps": 0, "events": []}
        except Exception as exc:                                # noqa: BLE001
            _timing_warn("fire", exc)

    def _timing_rung(self, signal, order_id, limit, bid, ask) -> None:
        """A rung posted (live): the first sets the submit instant; every one is counted and kept as an event."""
        try:
            t = _TIMING.get(self._timing_key(signal))
            if t is None:
                return
            now_m = time.monotonic()
            if t.get("submit_mono") is None:
                t["submit_ts"], t["submit_mono"] = ts_for_db(), now_m
            t["steps"] = int(t.get("steps") or 0) + 1
            t["seen"] = now_m
            t["events"].append([ts_for_db(), None if order_id is None else str(order_id),
                                None if limit is None else float(limit), float(bid), float(ask), None])
        except Exception as exc:                                # noqa: BLE001
            _timing_warn("rung", exc)

    def _timing_outcome(self, signal, fill) -> None:
        """The rung's outcome (live): the fill's detail on the last event; a fill moves the walk to _FILLED."""
        try:
            key = self._timing_key(signal)
            t = _TIMING.get(key)
            if t is None:
                return
            if t["events"]:
                t["events"][-1][5] = str(getattr(fill, "detail", "") or "")[:80]
            if getattr(fill, "filled", False) and getattr(fill, "net_price", None) is not None:
                t["fill_ts"], t["fill_mono"] = ts_for_db(), time.monotonic()
                if t["events"]:                                 # r192 (REC.3): the order that filled is the last posted
                    t["fill_ev"] = list(t["events"][-1])
                ids = getattr(fill, "fill_ids", None)
                t["fill_ids"] = [str(i) for i in ids] if ids else None
                _FILLED[key] = _TIMING.pop(key)
        except Exception as exc:                                # noqa: BLE001
            _timing_warn("outcome", exc)

    def _timing_unpost(self, signal) -> None:
        """r181 (PAPER.1) — a paper order that live would never have posted (the previous order filled in its cancel
        race, seen late): its event and step come off the ledger."""
        try:
            t = _TIMING.get(self._timing_key(signal))
            if t is None:
                return
            if t["events"]:
                t["events"].pop()
            t["steps"] = max(0, int(t.get("steps") or 0) - 1)
        except Exception as exc:                                # noqa: BLE001
            _timing_warn("unpost", exc)

    def _timing_end(self, signal) -> None:
        """The walk is over without a fill (its window ended): its fire does not carry to a later walk."""
        try:
            _TIMING.pop(self._timing_key(signal), None)
        except Exception as exc:                                # noqa: BLE001
            _timing_warn("end", exc)

    def _timing_columns(self, signal, fill_premium, order_id=None, fill_ids=None) -> dict:
        """The trades columns for this booking, from the ledger; {} when the walk was never timed (NULL columns).
        Paper: submit = fill = now, one step, no broker ids. Live: the fill instant read at the fill, or now (the
        order guard's late booking). r192 (REC.3): the mark / bid / ask are the FILLING order's (its ledger event:
        kept at the fill, else the event carrying order_id), else the fire's; fill_ids (a guard late booking's)
        fill entry_fill_ids when the ledger has none."""
        try:
            key = self._timing_key(signal)
            t = _FILLED.pop(key, None) or _TIMING.pop(key, None)
            if t is None:
                if fill_ids and not self.paper_trading:         # r192: an untimed guard booking keeps its fill ids
                    return {"entry_fill_ids": json.dumps([str(i) for i in fill_ids])}
                return {}
            if fill_ids and not t.get("fill_ids"):
                t["fill_ids"] = [str(i) for i in fill_ids]
            now_ts, now_m = ts_for_db(), time.monotonic()
            fill_ts, fill_m = t.get("fill_ts") or now_ts, t.get("fill_mono") or now_m
            if self.paper_trading and t.get("submit_mono") is None:
                sub_ts, sub_m, steps = fill_ts, fill_m, 1
            elif self.paper_trading:                            # r181 (PAPER.1): a strict paper walk is timed as live
                sub_ts, sub_m, steps = t.get("submit_ts"), t.get("submit_mono"), int(t.get("steps") or 0)
            else:
                sub_ts, sub_m, steps = t.get("submit_ts"), t.get("submit_mono"), int(t.get("steps") or 0)
            mark, q_bid, q_ask = t.get("mark"), t.get("bid"), t.get("ask")
            ev = self._timing_fill_event(t, order_id)           # r192 (REC.3): the order that filled
            if ev is not None:
                mark, q_bid, q_ask = ev
            out = {
                "entry_fire_ts":           t["fire_ts"],
                "entry_submit_ts":         sub_ts,
                "entry_fill_ts":           fill_ts,
                "entry_latency_ms":        int(max(0.0, fill_m - t["fire_mono"]) * 1000),
                "entry_submit_latency_ms": (int(max(0.0, fill_m - sub_m) * 1000) if sub_m is not None else None),
                "entry_ladder_steps":      steps,
                "entry_mark_at_fire":      mark,
                "entry_bid_at_fire":       q_bid,
                "entry_ask_at_fire":       q_ask,
                "entry_slippage":          (round(float(fill_premium) - float(mark), 4)
                                            if mark is not None and fill_premium is not None else None),
                "entry_fill_ids":          None,
                "entry_order_events":      None,
            }
            if not self.paper_trading:
                if t.get("fill_ids"):
                    out["entry_fill_ids"] = json.dumps(t["fill_ids"])
                if t.get("events"):
                    out["entry_order_events"] = json.dumps(t["events"])
            return out
        except Exception as exc:                                # noqa: BLE001
            _timing_warn("columns", exc)
            return {}

    @staticmethod
    def _timing_fill_event(t, order_id=None):
        """r192 (REC.3; record only) — (mark, bid, ask) of the order that filled: the event kept at the fill
        (fill_ev), else the newest event whose order id is order_id (a guard late booking); mark = the mid of the bid /
        ask that order was posted on, 4 dp. None when unknown or the quote is not two-sided. Never raises."""
        try:
            ev = t.get("fill_ev")
            if ev is None and order_id:
                for e in reversed(t.get("events") or []):
                    if e[1] is not None and str(e[1]) == str(order_id):
                        ev = e
                        break
            if ev is None:
                return None
            bid, ask = float(ev[3]), float(ev[4])
            if not (ask > 0 and bid >= 0 and ask >= bid):
                return None
            return round((bid + ask) / 2.0, 4), bid, ask
        except Exception:                                      # noqa: BLE001
            return None

    def enter(self,
              signal:  OptionsSignal,
              sizing:  SizingResult,
              score=None) -> Optional[TradeRecord]:
        """
        Place entry order and record the trade.
        Returns TradeRecord on success, None on failure.
        """
        mode = "PAPER" if self.paper_trading else "LIVE"

        # ── 🔴 r101 — NOTHING OPENS BEFORE ENTRY_OPEN_ET (09:35 ET) ─────────
        # Operator, 2026-08-24: the deciding logic runs as long as the service
        # is up; ONE gate stops it placing until the opening range exists.
        # ⚠️ IT SITS HERE, AT THE ORDER, AND NOT IN THE STRATEGIES. A gate per
        # strategy is a gate the NEXT strategy does not have — the AFD.1 shape,
        # twice over. Two choke points cover every opening in the system: this
        # one (single leg + butterfly) and `main._execute_condor_leg` (all four
        # credit verticals).
        # ⚠️ AND IT REFUSES BEFORE THE ORDER, NOT AFTER THE FILL. Returning None
        # here means no broker call, no record, no position — the caller logs a
        # no-trade and the strategy re-signals next tick.
        if not entries_open() and not _half_day_open(getattr(signal, "strategy_name", None)):   # r227 (HALF.2)
            _h, _m = _cfg_entry_open()
            logger.info(
                "[entry-gate] %s %s HELD — entries open at %02d:%02d ET "
                "(opening range not established). The setup was fully formed; "
                "it re-signals next tick.", mode, signal.strategy_name, _h, _m)
            return None
        # r146 (BLND.1) — AFTER A BLIND EPISODE, nothing opens while the episode stands: the tick that first sees again,
        # and any later tick until main.attempt_new_entry has seen one full tick on current 1m bars and ended it. That
        # call already holds every setup (nothing is asked); this is the belt at the debit order for any other caller.
        # '' = no episode: nothing changes. Zero broker calls.
        from utils import blind_reacquire as _blind_reacq
        _reacq = _blind_reacq.hold(now_et().timestamp())
        if _reacq:
            logger.info("[entry-gate] %s %s HELD - %s", mode, signal.strategy_name, _reacq)
            return None
        self._timing_fire(signal)                               # r168 FILL.5: record only, never raises

        _tending = tending_note(self.paper_trading, signal)     # r200 (LOG.7): log only, never raises
        if _tending:
            logger.info(f"[{mode}] DIRECTIONAL ENTRY re-ask: {_tending}")
        else:
            logger.info(
                f"[{mode}] DIRECTIONAL ENTRY: "
                f"{signal.option_side.upper()} {signal.strike} "
                f"{sizing.contracts} contract(s) "
                f"mark=${signal.entry_premium:.2f} "
                ""
            )
        fill_premium, order_id, filled_qty = self._place_single_leg(
            signal, sizing.contracts)

        if fill_premium is None or filled_qty <= 0:
            _rest = resting_note(self.paper_trading, signal)    # r197 (LOG.5): log only, never raises
            _spent = "" if _rest else spent_note(self.paper_trading, signal)   # r200 (LOG.7): log only
            _noq = "" if (_rest or _spent) else noquote_note(self.paper_trading, signal)   # r204 (LOG.8): log only
            if _rest:
                logger.info(_rest)
            elif _spent:
                logger.info(_spent)
            elif _noq:                                          # r204 (LOG.8)
                logger.info(_noq)                               # r204 (LOG.8)
            else:
                logger.error("Entry order failed — no confirmed fill, no position recorded")
            return None
        return self._book_fill(signal, fill_premium, order_id, filled_qty, sizing.contracts)

    def _book_fill(self, signal: OptionsSignal, fill_premium: float, order_id: str,
                   filled_qty: int, planned: int, how: str = "", fill_ids=None) -> TradeRecord:
        """THE ONE PLACE A CONFIRMED ENTRY FILL BECOMES A ROW. r135 (GUARD.1): enter() books here as it always did,
        and so does order_guard's resolution of a suspect (an unconfirmed cancel, a lost reply, unreadable fills),
        through the booking handed to it by _place_single_leg, so a late fill carries its own strategy's plan
        (stop, trail, target, setup) instead of becoming ADOPTED. `how` is appended to the row's notes."""
        mode = "PAPER" if self.paper_trading else "LIVE"
        if filled_qty < planned:
            logger.warning(
                f"[{mode}] Entry PARTIAL: {filled_qty}/{planned} "
                f"filled — recording the filled size")

        total_cost = fill_premium * filled_qty * CONTRACT_MULTIPLIER

        record = make_record(
            **self._record_kwargs(signal),
            trade_id          = str(uuid.uuid4()),
            # ⚠️ r152 — columns retained (the DB schema and every dashboard
            # read them); the SELECTOR that filled them is gone. UNGRADED is a
            # marker, not a verdict.
            setup_grade       = "UNGRADED",
            setup_score       = None,
            option_side       = signal.option_side,
            is_liquidity_hunt = bool(getattr(signal, "is_liquidity_hunt", False)),   # r12 (hunt)
            strike            = signal.strike,
            expiry            = signal.expiry,
            contracts         = filled_qty,
            entry_premium     = fill_premium,
            total_cost        = total_cost,
            max_loss          = total_cost,
            stop_premium      = signal.stop_premium(),
            trail_activation  = signal.trail_activation_premium(),
            target_premium    = signal.target_premium(),
            adx_at_entry      = getattr(signal, 'adx_at_signal', 0.0),
            flat_angle_deg    = getattr(signal, 'flat_angle_deg', 0.0),
            swept_level_name  = getattr(signal, 'swept_level_name', ''),
            level_strength    = getattr(signal, 'level_strength', 0.0),
            order_id          = order_id,
            paper_trade       = 1 if self.paper_trading else 0,
            # ⚠️ AUDIT F4 (2026-08-20): relaxed.tag() sets this on the SIGNAL
            # and this kwarg list is the only bridge to the row — without the
            # line below, `relaxed_entry` was DEFAULT 0 on every trade ever
            # written while the schema, the migration and the doctrine all
            # claimed the population was separable. Exactly the failure the
            # audit handoff predicted: tag set on the signal, dropped before
            # the insert. The `_relaxed` setup suffix survived only by riding
            # setup_type. Copy the tag, always.
            relaxed_entry     = int(getattr(signal, "relaxed_entry", 0) or 0),
            status            = "open",
            notes             = (f"{signal.notes} | {how}" if signal.notes else how) if how else signal.notes,
        )

        # ── ORB range boundaries — persisted for exit_engine range violation ──
        # exit_engine checks if 1-min close goes back inside the ORB range
        # 🔴 r240 (rebuilding r226, which was cut and NEVER LANDED) — A
        # CAPABILITY CHECK, NOT AN IDENTITY CHECK. This read `signal.is_orb`,
        # which is literally `strategy_name == "ORBStrategy"`. The RUNAWAY
        # populates `orb_range_high/low` too — it is a continuation of the same
        # break — and the name check discarded them on every runaway fill.
        # 🔴 MEASURED: `calibrate_trend_strength` reported "no ORB boundary on
        # the row : 182" — ALL 182 runaway trades unmeasurable, on the largest
        # strategy in the book by both count and net.
        # ⚠️ IT BLOCKS MOM.1 STAGE 1, which r225 filed as the stage every other
        # stage anchors on: strength calibrates against the break-to-50 path,
        # and the boundary is exactly what was being thrown away.
        # ⚠️ AND IT IS WHY THE ORB STRUCTURE STOP LOOKS ABSENT ON THE RUNAWAY.
        # `exit_engine`'s structure stop needs a bound on the record and skips
        # silently without one, so ORB.7's "the -25% floor fires first" is, for
        # the runaway, "the structure stop had nothing to fire against."
        # 🔑 THE TEST IS WHETHER THE SIGNAL CARRIES THE GEOMETRY, not what it is
        # called. A name check is a list, and r35's allow-list rot is what
        # happens to lists: the next strategy that computes an ORB boundary is
        # covered by HAVING one, not by being remembered here.
        _orb_hi = getattr(signal, "orb_range_high", None)
        _orb_lo = getattr(signal, "orb_range_low", None)
        if _orb_hi and _orb_lo:
            record["orb_range_high"] = _orb_hi
            record["orb_range_low"]  = _orb_lo
            # ── r119 — THE SETUP'S GEOMETRY, MEASURED AT FIRE ──────────────
            # Operator, 2026-08-25, watching TSLA and PLTR stop out structurally
            # within five minutes: "the closer to the range boundary the
            # impulsive candle (stop location) sits, the lower the risk & higher
            # the R-value." Both ratios are knowable HERE and nowhere later —
            # the ORB range is the one this fire confirmed against, and by the
            # time a postmortem runs the engine has moved on.
            # ⚠️ RECORDED, NOT GRADED. Operator: "observe first." Nothing reads
            # these. They exist so the bands can be FITTED in a few weeks, and
            # so the real question is answerable: do deep-break setups FAIL more
            # often, or merely COST more when they fail? A gate answers the
            # first; a size answers the second, and guessing picks wrong.
            # ⚠️ WHY GRADING WOULD NOT HAVE WORKED ANYWAY: the operator's point
            # that ORB survivors are "all structurally A unless we start grading
            # how deep the impulsive candle sits inside the range" is visible in
            # the data — PLTR 51 A-grades, TSLA 30, AVGO 29. The letter carries
            # no information for this strategy today, so this ratio is not AN
            # input to the grade, it is the ONLY discriminator ORB has left.
            _u_entry = float(record.get("underlying_entry") or 0.0)
            _u_stop  = float(record.get("underlying_stop")   or 0.0)
            _u_tgt   = float(record.get("underlying_target") or 0.0)
            _width   = abs(float(signal.orb_range_high or 0.0)
                           - float(signal.orb_range_low or 0.0))
            _risk    = abs(_u_entry - _u_stop)
            # Left NULL when a leg is missing — see the schema note. A ratio of
            # zero is impossible; a MISSING one is ordinary, and the two must
            # stay distinguishable.
            if _width > 0 and _risk > 0:
                record["stop_width_pct"] = round(_risk / _width, 4)
            if _risk > 0 and _u_tgt and _u_entry:
                record["planned_r"] = round(abs(_u_tgt - _u_entry) / _risk, 3)
            # ── r120 — THE TAPE AT THE LEVEL, while it was contested ───────
            # Wrapped whole: this is an observation, and an observation must
            # never be the reason a confirmed fill fails to record.
            try:
                from analysis.tape_at_level import measure as _tape
                _lvl = (float(signal.orb_range_high or 0.0)
                        if (signal.direction or "").upper() in ("LONG", "BULLISH")
                        else float(signal.orb_range_low or 0.0))
                _since = float(getattr(signal, "orb_break_ts", 0.0) or 0.0)
                record.update(_tape(
                    symbol=str(record.get("symbol") or ""),
                    level=_lvl,
                    since_epoch=_since or (time.time() - 900),
                    until_epoch=time.time(),
                    atr=float(getattr(signal, "atr_at_signal", 0.0) or 0.0) or None))
            except Exception as exc:                            # noqa: BLE001
                logger.debug("tape-at-level skipped: %s", exc)
            logger.info("[orb-geom] stop_width=%s of range  planned_r=%s "
                        "tape_vol=%s buy_frac=%s",
                        f"{record.get('stop_width_pct'):.1%}"
                        if record.get("stop_width_pct") is not None else "n/a",
                        f"{record.get('planned_r'):.2f}"
                        if record.get("planned_r") is not None else "n/a",
                        record.get("tape_vol_at_level", "n/a"),
                        record.get("tape_buy_frac_at_level", "n/a"))

        # r166 (PARK.6): PARK's X1 underlying stop level rides on the signal (strategy/park_plan, index only) to its row,
        # so every exit engine - live, paper, the paper wall - and every restart reads the same level. A signal without
        # one (every other strategy, an equity PARK) writes no key: the column stays NULL.
        _psl = getattr(signal, "park_stop_level", None)
        if _psl:
            record["park_stop_level"] = float(_psl)

        # r168 FILL.5 — the entry's timing and broker ids (record only): entry_fire_ts, entry_submit_ts, entry_fill_ts,
        # entry_latency_ms, entry_submit_latency_ms, entry_ladder_steps, entry_mark_at_fire, entry_bid_at_fire,
        # entry_ask_at_fire, entry_slippage, entry_fill_ids, entry_order_events. A walk never timed writes no key (NULL).
        for _tk, _tv in self._timing_columns(signal, fill_premium, order_id=order_id, fill_ids=fill_ids).items():
            if _tv is not None:
                record[_tk] = _tv

        # r151 (CAP.11): a PAPER box's cap is record only. A paper entry opened while it stands tripped (counted as cash
        # would count it) is tagged after_cap = 1; any other row carries no key (NULL), exactly the r150 record.
        if self.paper_trading is True and not _router.is_wall(self):
            try:
                from risk.risk_manager import get_risk_manager as _grm_ac
                if _grm_ac().after_cap_tag() is True:
                    record["after_cap"] = 1
            except Exception as _ace:                           # noqa: BLE001
                logger.warning("after_cap tag skipped: %s", _ace)
        self._trade_logger.log_entry(record)
        try:                                                    # r208 (CAP.4): log-only, never affects the entry
            if not _router.is_wall(self):                       # r150 (OGAP.5): a walled paper row is not the cash cap's
                from risk.risk_manager import get_risk_manager as _grm
                _grm().note_entry_risk(record)
        except Exception as _cfe:                               # noqa: BLE001
            logger.warning("cap counterfactual skipped: %s", _cfe)

        logger.info(
            f"✅ Entry confirmed [{mode}]: "
            f"ID={record['trade_id'][:8]} "
            f"fill=${fill_premium:.2f}/share "
            f"total=${total_cost:.2f}"
        )
        return record

    # ─── THE LADDER (r104) ────────────────────────────────────────────────────
    # 🔴 `execution/entry_ladder.py` HAS BEEN COMPLETE AND UNCALLED SINCE
    # 2026-08-20. Every live fill has posted a single limit at mark and walked
    # away. By FRC.1 the fleet's gross edge is +$2.70/trade against $126/trade
    # of round-trip friction; capturing half the half-spread is worth on the
    # order of $31/trade — an order of magnitude more than anything on the
    # trade-selection list. The file's own header says so and nothing read it.
    #
    # ⚠️ ONE RUNG PER TICK, AND THAT IS WHY A REGISTRY EXISTS. The walk is
    # multi-tick by construction: this method posts ONE price, gives it a short
    # deadline, and returns unfilled. The strategy re-signals next tick and the
    # walk RESUMES at the next rung against a FRESH quote — repricing (rule 2)
    # and ratcheting (rule 1) both come out of that. A ladder that restarted
    # every tick would re-offer rung 1 forever, which is v3's exact defect.
    #
    # ⚠️ THE DEADLINE IS PER RUNG, NOT PER ENTRY. LIVE_ENTRY_DEADLINE_SECONDS
    # (20s) was sized for a single mark-limit that either fills or is abandoned.
    # Spending all of it on rung 1 would mean one rung per 20s against a 15s
    # tick — the walk would never reach mark inside a fill window. Each rung
    # gets a slice; the ladder collapses to mark on its own when the market
    # moves our way (rule 3), so the terminal rung is reached by price, not by
    # waiting.
    #
    # ⚠️ PAPER NEVER TOUCHES THIS. Paper pricing stays limit_ladder.paper_fill_*
    # — one paper authority. A ladder in paper would model fills we have no
    # evidence for, and the ladder's value is measured in LIVE fills or not at
    # all (ladder_registry's header).
    @staticmethod
    def _rung_deadline() -> float:
        """Seconds to give ONE rung. A slice of the entry deadline, floored so a
        rung is never so short that a fillable price is abandoned unseen."""
        try:
            import config as _c
            total = float(getattr(_c, "LIVE_ENTRY_DEADLINE_SECONDS", 20.0))
        except Exception:                                      # noqa: BLE001
            total = 20.0
        return max(4.0, total / 4.0)

    @staticmethod
    def _quote_of(contract) -> Tuple[float, float]:
        """(bid, ask) off a contract, 0.0 when absent. A zero BID is a real,
        routine 0DTE quote and the ladder handles it (r98/r99); a missing ASK
        is what makes a quote unusable."""
        try:
            return (float(getattr(contract, "bid", 0.0) or 0.0),
                    float(getattr(contract, "ask", 0.0) or 0.0))
        except (TypeError, ValueError):
            return (0.0, 0.0)

    def _walk_price(self, key: str, side: str, bid: float, ask: float,
                    symbol: str, mark_fallback: float) -> Tuple[float, str]:
        """The price to post THIS attempt, and why. Falls back to the mark when
        the quote is unusable — never to a guess, and never worse than mark.

        `symbol` is the GRID symbol — the UNDERLYING (INSTRUMENT), the name the
        venue rule is cached under — never the OCC contract (r132 TICK.3)."""
        try:
            from execution import ladder_registry as _lr
            got = _lr.price_for(key, side, bid, ask, symbol)
            if got:
                return float(got[0]), str(got[1])
        except Exception as exc:                               # noqa: BLE001
            logger.warning("[ladder] pricing failed (%s) — posting at mark", exc)
        return (limit_at_mark(mark_fallback, floor=0.01, symbol=symbol, side=side, bid=bid or 0.0, ask=ask or 0.0),
                "mark (no usable quote)")                          # r177 (ROUND.1): toward the fill side

    @staticmethod
    def _walk_refused(key: str, price: float) -> None:
        """Record that this rung did not COMPLETELY fill. The next tick resumes
        one rung further in and never re-offers this price."""
        try:
            from execution import ladder_registry as _lr
            _lr.refuse(key, price)
        except Exception as exc:                               # noqa: BLE001
            logger.debug("[ladder] refuse failed: %s", exc)

    @staticmethod
    def _walk_done(key: str) -> None:
        """Filled or abandoned — never leave a walk to rot (stale ratchet)."""
        try:
            from execution import ladder_registry as _lr
            _lr.clear(key)
        except Exception as exc:                               # noqa: BLE001
            logger.debug("[ladder] clear failed: %s", exc)
        try:                                                    # r191 (PRE.7): the record's walk ends with it
            if _PR is not None:
                _PR.walk_end(key)
        except Exception:                                       # noqa: BLE001
            pass

    # ─── r133 D2 / D3 — THE 5-SECOND WALK, ON A CONTRACT FROZEN FOR ITS LIFE ──
    # 🔴 THE DUTY CYCLE WAS A THIRD. Each rung rested ~5 s (_rung_deadline) and
    # then NOTHING was working until the next 15 s tick: the forward-edge study
    # 2026-11-20 (D2, ~/reviews/studies/forward_edge_20261120/REPORT.md) measured
    # strict-touch fills 79% at 36 s mean, and 89% at 21 s with the gap removed.
    # The operator, 2026-11-20: "If the ladder was fast enough to update every 5
    # seconds, I would prefer that" and "Yes to both".
    # 🔑 THE LOOP, live only: post a rung, rest it on the 2 s poll grid
    # (confirm_order_fill, unchanged), CANCEL it and READ IT DEAD (the same call:
    # it returns only on a broker status of Filled, Rejected or dead, or with
    # working_order_id set when the cancel could not be confirmed), refuse it,
    # re-read the STREAMED quote (feed_store.db chain_marks — the store the tick's
    # chain is built from; a local read, no broker quote call), price the next
    # rung with the SAME LadderState under the SAME key, and post it.
    # ⚠️ NO LADDER RULE CHANGES. next_price is called exactly as a tick calls it;
    # the 25% start, the ratchet, the mark cap after the ratchet, never worse than
    # mark and the venue grid are entry_ladder's, untouched. Only WHEN the next
    # rung is asked for changes: now, instead of in ~10 s.
    # ⚠️ IT STOPS, AND HANDS THE WALK BACK TO THE TICK, on: a fill (any quantity —
    # a partial is booked, as before); the MARK RUNG REFUSED (the walk's terminal
    # rung: the rung a tick re-offers forever, so the next tick resumes it exactly
    # as before); a rejection or no order id; the strategy's entry window ending
    # (config.ENTRY_WINDOWS, the admission table's own source; the walk is then
    # cleared); no fresh streamed quote; an unconfirmed cancel (the order guard
    # then holds the intent until the broker reads it dead); or the TICK BUDGET.
    # ⚠️ THE BUDGET IS ONE TICK. No rung starts unless its rest ends inside
    # POLL_INTERVAL_SECONDS (15 s) of the call's start, so one call posts at most
    # two rungs (~6-7 s apart on the 2 s poll grid) and an open position's next
    # manage pass is late by at most one tick. The heartbeat is touched on every
    # poll (confirm_order_fill) and between rungs; the watchdog's floor is 180 s.
    # ⚠️ ORDER RATE: per rung one place, one balance read, ~5 status reads and
    # one cancel — about 1.2 requests a second for a walking box. tastytrade
    # publishes no limit; a raising place_order ends the loop through the r127
    # lost-post guard (the intent is held at least LOST_GRACE_S, 10 s), a raising
    # poll retries on the 2 s grid, a raising cancel at most three times.
    # ⚠️ A RESTART MID-WALK LOSES THE RATCHET AND THE FREEZE (both in memory, as
    # ladder_registry's header records); the boot sweep (r495 B4) still cancels
    # any working rung before anything posts.

    @staticmethod
    def _walk_budget_s() -> float:
        """Wall seconds one call may walk: one main-loop tick (config.POLL_INTERVAL_SECONDS)."""
        try:
            import config as _c
            return float(getattr(_c, "POLL_INTERVAL_SECONDS", 15) or 15)
        except Exception:                                      # noqa: BLE001
            return 15.0

    @staticmethod
    def _fresh_quote(contract) -> Optional[Tuple[float, float]]:
        """(bid, ask) re-read from the streamed store the tick's chain comes from (chain_marks through
        OptionsChainFetcher._read_marks, its OT_CHAIN_STALE_S floor unchanged). None when the contract has no
        streamer symbol, the row is missing or stale, the book is unusable, or the read fails."""
        sym = str(getattr(contract, "streamer_symbol", "") or "")
        if not sym:
            return None
        try:
            from data.options_chain import get_chain_fetcher
            _greeks, quotes = get_chain_fetcher()._read_marks([sym])
            q = quotes.get(sym)
            if q is None:
                return None
            b, a = float(q.bid_price or 0.0), float(q.ask_price or 0.0)
            ep = float(getattr(q, "updated_epoch", 0.0) or 0.0)        # r162 (FILL.4): for the age line only
        except Exception as exc:                               # noqa: BLE001
            logger.debug("[ladder] streamed quote unreadable for %s: %s", sym, exc)
            return None
        if a <= 0 or b < 0 or a < b:
            return None
        _FRESH_EPOCH[sym] = ep
        return b, a

    @staticmethod
    def _age_txt(epoch) -> str:
        """r162 (FILL.4) — '1.2 s old' from a chain_marks updated_epoch, 'age unknown' for 0 / unreadable. Log text only."""
        try:
            ep = float(epoch or 0.0)
            return f"{max(0.0, time.time() - ep):.1f} s old" if ep > 0 else "age unknown"
        except (TypeError, ValueError):
            return "age unknown"

    @staticmethod
    def _window_open(strategy_name) -> Tuple[bool, str]:
        """(open, why). The strategy's entry window from config.ENTRY_WINDOWS (half-open, the admission table's
        own source) and entries_open(). A strategy with no row there has no window to read: closed, so its
        walk keeps one rung per call."""
        try:
            import config as _c
            win = (getattr(_c, "ENTRY_WINDOWS", None) or {}).get(str(strategy_name or ""))
            if not win:
                return False, f"no entry window on record for {strategy_name!r}"
            if not entries_open() and not _half_day_open(strategy_name):   # r227 (HALF.2): per setup on a half day
                return False, "entries are closed"
            n = now_et()
            (sh, sm), (eh, em) = win
            t = n.hour * 60 + n.minute
            if not (sh * 60 + sm <= t < eh * 60 + em):
                return False, f"its entry window {sh}:{sm:02d}-{eh}:{em:02d} ET has ended"
            return True, ""
        except Exception as exc:                               # noqa: BLE001
            return False, f"entry window unreadable ({type(exc).__name__})"

    @staticmethod
    def _is_mark_rung(price: float, why: str, bid: float, ask: float) -> bool:
        """True when `price` was the walk's TERMINAL rung on its quote: the mark snapped in our favour (the
        table's last rung, or next_price's mark clamp), or the one-increment $0.00 exception. Unreadable: True."""
        if str(why or "").startswith("mark"):
            return True
        try:
            from execution.entry_ladder import rungs
            table = rungs(bid, ask, "buy", INSTRUMENT)
        except Exception:                                      # noqa: BLE001
            return True
        return (not table) or float(price) >= float(table[-1]) - 1e-9

    # ─── Order Placement ──────────────────────────────────────────────────────

    def _place_single_leg(self, signal: OptionsSignal,
                           contracts: int) -> Tuple[Optional[float], str, int]:
        """Returns (fill_price, order_id, filled_qty). Live fill price is READ
        BACK from the broker's fills — a market order has no .price, so the
        old `placed.price or signal.entry_premium` always booked the signal
        mark. filled_qty==0 means record NOTHING.

        r133 (D2): live, it walks rung after rung inside this call until a stop
        (see the block above); paper is unchanged and returns first."""
        # r184 (LEAD.1): a mark plan's entry is ONE led order that rests (paper and live); the ladder below is unchanged
        if _MO.is_mark(getattr(signal, "strategy_name", "")) and not (self.paper_trading and _PF.INSTANT):
            return self._oneshot_entry(signal, contracts)
        _rb = resting_block(self.paper_trading)                         # r184: one working entry per box
        if _rb:
            logger.warning("[oneshot] %s entry NOT posted - %s", getattr(signal, "strategy_name", "?"), _rb)
            return None, "", 0
        if self.paper_trading:
            return self._paper_fill_single(signal, contracts)

        _placed = _key = limit = _booking = None                        # B2 (r135: + the suspect booking)
        _posting = False                                                # r127 LOP.1
        try:
            session  = get_session()
            account  = get_account()
            symbol   = signal.contract.symbol

            leg = Leg(
                instrument_type = InstrumentType.EQUITY_OPTION,
                symbol          = symbol,
                action          = OrderAction.BUY_TO_OPEN,
                quantity        = contracts,
            )
            # v3.8: MARK-LIMIT ENTRY (was MARKET). A market entry paid the ask
            # while the signal that justified the trade was scored on the mark —
            # on a $0.20 0DTE with a $0.05 spread that is ~12% of premium before
            # the position even moves. We post AT THE MARK and let it sit. An
            # entry that does not fill costs NOTHING: confirm_order_fill cancels
            # and we walk away, and the strategy re-signals next tick against a
            # FRESH mark (that re-anchoring is what tracks a moving market —
            # there is no stale resting order). Debit paid -> price NEGATIVE per
            # the SDK signed convention.
            mid = float(signal.entry_premium or 0.0)
            if mid <= 0:
                logger.warning("Single-leg entry: no mark to price the limit — "
                               "skipping this pass")
                return None, "", 0
            # r104 — THE RUNG, NOT THE MARK. Buying a debit: start 25% in from
            # the BID, step one venue increment toward mark, never pay worse
            # than mark. The walk is keyed to the INTENT (this contract, opened)
            # so the next tick resumes it rather than restarting at rung 1.
            from execution import ladder_registry as _lr
            _bid, _ask = self._quote_of(signal.contract)
            # 🔴 r162 (FILL.4; the before-cash audit F4) — THE TICK'S QUOTE IS 2-6 s OLD BY NOW. It was copied when the
            # tick built its chain; the strategies, sizing and the gates ran since. A book that moved down made this
            # rung marketable above the current mark (SPX 7010P 2026-11-25: 29.70 on a 29.2 / 29.5 book, filled at the
            # 29.50 ask); one that moved up made it unfillable. Re-read the streamed store (the read every later rung
            # already makes; local, no broker call) and build the walk on it. None: nothing posts this call - the
            # walk's own rule when a fresh quote is missing after a refusal. No streamer symbol: the tick's (r132).
            _sym = str(getattr(signal.contract, "streamer_symbol", "") or "")
            # r178 (MARK.2): the plan file decides - "mark" posts rapid mark orders (no opener, no rungs), "ladder" walks.
            _mark = _MO.is_mark(getattr(signal, "strategy_name", ""))
            if _mark:
                _q = self._mark_quote(signal.contract)
                if _q is None:
                    logger.info("[mark] %s BUY not posted — no quote under %.0f s old (re-read %d x); the next tick "
                                "offers it again", symbol, _MO.MARK_QUOTE_MAX_AGE_S, _MO.MARK_QUOTE_REREADS)
                    return None, "", 0
                _bid, _ask, _qwhy = _q
                mid = round((_bid + _ask) / 2.0, 4)
                logger.info("[mark] %s priced on the streamed quote %.2f / %.2f (%s)", symbol, _bid, _ask, _qwhy)
            elif _sym:
                _tq = (_bid, _ask, self._age_txt(getattr(signal.contract, "quote_epoch", 0.0)))
                _q = self._fresh_quote(signal.contract)
                if _q is None:
                    logger.info("[ladder] %s BUY not posted — no fresh streamed quote (the tick's %.2f / %.2f, %s, "
                                "is not priced on); the next tick offers it again", symbol, _tq[0], _tq[1], _tq[2])
                    return None, "", 0
                _bid, _ask = _q
                mid = round((_bid + _ask) / 2.0, 4)
                logger.info("[ladder] %s first rung priced on the streamed quote %.2f / %.2f (%s; the tick's "
                            "%.2f / %.2f, %s)", symbol, _bid, _ask, self._age_txt(_FRESH_EPOCH.get(_sym)),
                            _tq[0], _tq[1], _tq[2])
            _key = _lr.intent_key(symbol, "open", "single")
            _pid = _pin_id(signal)                                      # r133 D3
            _booking = self._suspect_booking(signal, contracts, symbol, _key, _pid)   # r135 GUARD.1
            _t0 = time.monotonic()                                      # r133 D2: the call's budget clock
            _budget = self._walk_budget_s()
            _n = 0
            _bp_ok = 0.0                                                # r178 (MARK.2): the largest need the last read covered
            while True:                                                 # r133 D2: rung after rung, bounded
                _n += 1
                _ok, _gwhy = _guard.clear_to_post(_key, session, account)   # B2
                if not _ok:
                    logger.warning("[guard] single-leg %s not posted: %s", symbol, _gwhy)
                    return None, "", 0
                # 🔴 r132 TICK.3 — THE GRID IS THE UNDERLYING'S, NOT THE CONTRACT'S. The venue
                # rule is cached under the underlying (options_chain._get_chain_structure) and
                # PENNY_CLASSES lists underlyings, so the OCC symbol always missed and priced
                # every entry on the non-penny grid (QQQ 3.40/3.50: [3.40], not [3.42..3.45]).
                # Exits pass record["symbol"] = INSTRUMENT; the entry now does too. The walk
                # KEY above stays the contract's.
                if _mark:
                    # r178 (MARK.2): THE CURRENT MARK, toward the fill side (a buy UP, never above the ask) - no opener.
                    limit, _why = _MO.mark_limit(_bid, _ask, "buy", INSTRUMENT), "mark (rapid mark order)"
                    if limit is None:
                        logger.info("[mark] %s BUY not posted — unusable quote %.2f / %.2f", symbol, _bid, _ask)
                        return None, "", 0
                else:
                    limit, _why = self._walk_price(_key, "buy", _bid, _ask, INSTRUMENT, mid)
                _need = float(limit) * int(contracts) * 100.0
                if not (_mark and _bp_ok > 0 and _need <= _bp_ok + 1e-9):   # r178: a re-post the last read covers
                    _bok, _bwhy = _bp.affordable(_need, session, account, f"single-leg {symbol}")   # F5
                    if not _bok:
                        logger.warning("[bp] single-leg %s not posted: %s", symbol, _bwhy)
                        return None, "", 0
                    _bp_ok = _need
                logger.info("[%s] %s BUY %s @ %.2f — %s (bid %.2f / ask %.2f)%s",
                            "mark" if _mark else "ladder", symbol, "single", limit, _why, _bid, _ask,
                            f" [{'order' if _mark else 'rung'} {_n} of this tick]" if _n > 1 else "")
                order = NewOrder(
                    time_in_force = OrderTimeInForce.DAY,
                    order_type    = OrderType.LIMIT,
                    price         = Decimal(str(-limit)),   # - = DEBIT paid to open
                    legs          = [leg],
                )
                _rec = self._rec_rung_open(_key, _mark, _sym, _bid, _ask, _booking)   # r191 (PRE.7): record only
                _posting = True                                         # r127 LOP.1
                _rec["submit_at"] = _rec_wall()
                response = sdk_result(account.place_order(session, order, dry_run=False))   # B0
                _posting = False
                _rec["ack_at"] = _rec_wall()
                if response.errors:
                    logger.error(f"Order errors: {response.errors}")
                    self._rec_rung(signal, _rec, limit, _why, getattr(response, "order", None), None, contracts,
                                   outcome="REJECTED")                  # r191 (PRE.7)
                    return None, "", 0
                _placed = response.order                                # B2
                self._timing_rung(signal, getattr(_placed, "id", None), limit, _bid, _ask)   # r168 FILL.5
                _PINS[_pid] = {"contract": signal.contract, "key": _key,
                               "seen": time.monotonic()}                # r133 D3: the walk's contract

                fill = confirm_order_fill(session, account, response.order,
                                          [(symbol, 1, +1)],
                                          what=f"single-leg entry ({'MARK' if _mark else 'LADDER'} {limit:.2f} — {_why})",
                                          deadline_s=(_MO.MARK_ORDER_DEADLINE_S if _mark
                                                      else self._rung_deadline()))   # r178: 2 s per mark order
                self._timing_outcome(signal, fill)                      # r168 FILL.5: record only
                self._rec_rung(signal, _rec, limit, _why, _placed, fill, contracts)   # r191 (PRE.7): record only
                if fill.filled and fill.net_price is not None:
                    # A fill — during the rest OR during the cancel race — is the
                    # walk's end: booked once, at the broker's own fills.
                    self._walk_done(_key)
                    _PINS.pop(_pid, None)
                    return fill.net_price, fill.order_id or "", fill.quantity
                self._page_if_working(fill, "single-leg entry")
                # ⚠️ A REFUSAL, NOT AN ABANDONMENT. The rung did not fill, so
                # it is off the table for good (rule 1) and the next rung is
                # priced against a fresh quote (rule 2). An entry that never
                # fills still costs nothing.
                if not _mark:
                    self._walk_refused(_key, limit)                     # r178: a mark order has no rung to refuse
                _dead, _placed = _placed, None
                if fill.working_order_id:
                    # r133 — THE CANCEL WAS NOT CONFIRMED (or the fills were unreadable):
                    # the order may still be live or filled. Nothing posts beside it —
                    # not in this call, and not next tick: the order guard holds the
                    # intent until the broker reads that order dead (B2).
                    _guard.after_failure(_key, _dead, session, account,
                                         "single-leg entry (cancel unconfirmed)", booking=_booking)
                    logger.info("[ladder] %s rung %.2f REFUSED (%s) — cancel unconfirmed; "
                                "the instrument is held by the order guard", symbol, limit, fill.detail)
                    return None, "", 0
                _stop, _end = self._walk_stop(signal, limit, _why, _bid, _ask, fill, _t0, _budget,
                                              mark=_mark, n=_n)
                if _stop:
                    if _end:
                        self._walk_done(_key)
                        _PINS.pop(_pid, None)
                        self._timing_end(signal)                        # r168 FILL.5
                    logger.info("[%s] %s %s %.2f REFUSED (%s) — %s; %s", "mark" if _mark else "ladder", symbol,
                                "order" if _mark else "rung", limit, fill.detail, _stop,
                                "the walk is over" if _end else
                                ("the next mark order on the next tick" if _mark else "next rung on the next tick"))
                    return None, "", 0
                _hb_touch("entry ladder")
                if _mark:
                    # r178 (MARK.2): RE-POST AT ONCE at the NEW current mark, from a quote under 2 s old.
                    _mq = self._mark_quote(signal.contract)
                    if _mq is None:
                        logger.info("[mark] %s order %.2f REFUSED (%s) — no quote under %.0f s old; the next mark "
                                    "order on the next tick", symbol, limit, fill.detail, _MO.MARK_QUOTE_MAX_AGE_S)
                        return None, "", 0
                    logger.info("[mark] %s order %.2f REFUSED (%s) — re-posting now at the mark of %.2f / %.2f (%s)",
                                symbol, limit, fill.detail, _mq[0], _mq[1], _mq[2])
                    _bid, _ask = _mq[0], _mq[1]
                    mid = round((_bid + _ask) / 2.0, 4)
                    continue
                _q = self._fresh_quote(signal.contract)
                if _q is None:
                    logger.info("[ladder] %s rung %.2f REFUSED (%s) — no fresh streamed quote; "
                                "next rung on the next tick", symbol, limit, fill.detail)
                    return None, "", 0
                logger.info("[ladder] %s rung %.2f REFUSED (%s) — next rung now, on the streamed "
                            "quote %.2f / %.2f", symbol, limit, fill.detail, _q[0], _q[1])
                _bid, _ask = _q
                mid = round((_bid + _ask) / 2.0, 4)

        except Exception as e:
            logger.error(f"Single-leg order failed: {e}")
            try:                                                        # r191 (PRE.7): record only, the post's fate
                _r0 = locals().get("_rec")
                if _r0 is not None and _r0.get("submit_at") is not None and not _r0.get("done"):
                    if _placed is None and _posting:
                        _r0["ack_at"] = None
                    self._rec_rung(signal, _r0, limit, locals().get("_why", ""), _placed, None, contracts,
                                   outcome="UNCONFIRMED")
            except Exception:                                           # noqa: BLE001
                pass
            if _placed is not None:                                     # B2
                self._walk_refused(_key, limit)
                _guard.after_failure(_key, _placed, session, account, "single-leg entry",
                                     booking=_booking)                  # r135 GUARD.1
            elif _posting:                                              # r127 LOP.1
                self._timing_rung(signal, None, limit, _bid, _ask)      # r168 FILL.5: the post whose reply was lost
                self._timing_outcome(signal, _SN(detail=f"reply lost: {type(e).__name__}"))
                _guard.after_lost_post(_key, [symbol], session, account, "single-leg entry", e,
                                       booking=_booking)                # r135 GUARD.1
            return None, "", 0

    # ── r191 (PRE.7) — the prepared-plan record's rungs, record only (never inside _book_fill) ─────────────────
    @staticmethod
    def _rec_rung_open(key, mark, sym, bid, ask, booking) -> dict:
        """Before a live post: the quote record of the read that priced it and the walk's ladder rung. Never raises."""
        out = {"key": key, "q": None, "lrung": None, "submit_at": None, "ack_at": None, "booking": booking}
        try:
            if _PR is None:
                return out
            out["q"] = _PR.quote_rec(sym, bid, ask)
            if not mark:
                from execution import ladder_registry as _lr
                st = _lr._WALKS.get(key)
                out["lrung"] = int(st[0].rung) if st is not None else None
        except Exception:                                       # noqa: BLE001
            pass
        return out

    @staticmethod
    def _rec_rung(signal, rec, limit, why, placed, fill, contracts, outcome=None) -> None:
        """A live post's fate known: one entry_rung row (and its fills) to utils/preempt_record. Never raises."""
        try:
            if _PR is None or rec is None or rec.get("done") or rec.get("submit_at") is None:
                return
            rec["done"] = True
            wid, rn = _PR.walk_post(rec["key"], rec["submit_at"], rec.get("lrung"))
            b = rec.get("booking")
            if isinstance(b, dict):
                b["rec_walk_id"], b["rec_rung"] = wid, rn
            oc = outcome or _PR.rung_outcome(fill, contracts)
            _PR.rung(getattr(signal, "strategy_name", ""), wid, rn, getattr(placed, "id", None), why,
                     rec["submit_at"], limit, rec.get("q"), ack_at=rec.get("ack_at"),
                     received_at=getattr(placed, "received_at", None), fill=fill, outcome=oc)
        except Exception:                                       # noqa: BLE001
            pass

    def _suspect_booking(self, signal, contracts: int, symbol: str, key: str, pid: tuple) -> dict:
        """r135 (GUARD.1) — what order_guard needs to book a suspect order's fill as THIS entry: the single-leg
        basis and a closure over the signal that fired it. The closure ends the walk and its pin, then books
        through _book_fill exactly as a confirmed entry is booked."""
        sig = copy.copy(signal)
        out = {"basis": [(symbol, 1, +1)], "strategy": str(getattr(signal, "strategy_name", "") or "")}

        def _fn(price: float, qty: int, oid: str):
            self._walk_done(key)
            _PINS.pop(pid, None)
            return self._book_fill(sig, float(price), str(oid or ""), int(qty), int(contracts),
                                   how="entry fill confirmed by the order guard after the walk",
                                   fill_ids=out.get("fill_ids"))       # r192 (REC.3): set by order_guard, record only
        out["fn"] = _fn
        return out

    def _walk_stop(self, signal, limit, why, bid, ask, fill, t0, budget,
                   mark: bool = False, n: int = 0) -> Tuple[str, bool]:
        """(why the walk hands back to the tick, or "", and whether the walk is OVER). r133 D2.

        r178 (MARK.2) — mark=True (a rapid mark order): there is no terminal rung (every order IS the mark), so a
        refused order re-posts at the new mark; the rejection / no-id / window stops are the same; the tick budget
        counts one mark cycle (MARK_ORDER_DEADLINE_S rest + one poll for the cancel to read dead) and at most
        MAX_ORDERS_PER_TICK orders post per call."""
        detail = str(getattr(fill, "detail", "") or "")
        if detail.startswith("rejected"):
            return ("the broker rejected the order" if mark else "the broker rejected the rung"), False
        if not getattr(fill, "order_id", None):
            return "no order id came back", False
        if (not mark) and self._is_mark_rung(limit, why, bid, ask):
            return "the mark rung was refused (the terminal rung; the next tick re-offers it)", False
        ok, w = self._window_open(getattr(signal, "strategy_name", ""))
        if not ok:
            return w, w.startswith("its entry window")
        used = time.monotonic() - t0
        if mark:
            if n >= _MO.MAX_ORDERS_PER_TICK:
                return f"{n} mark orders this tick (the per-tick ceiling)", False
            cycle = _MO.MARK_ORDER_DEADLINE_S + self._poll_s()
            if used + cycle > budget:
                return f"the tick budget ({used:.0f} s of {budget:.0f} s used)", False
            return "", False
        if used + self._rung_deadline() > budget:
            return f"the tick budget ({used:.0f} s of {budget:.0f} s used)", False
        return "", False

    @staticmethod
    def _poll_s() -> float:
        """r178 — the broker poll grid (config.LIVE_FILL_POLL_SECONDS), read at call time."""
        try:
            import config as _c
            return max(0.0, float(getattr(_c, "LIVE_FILL_POLL_SECONDS", 2.0)))
        except Exception:                                      # noqa: BLE001
            return 2.0

    @staticmethod
    def _mark_quote(contract) -> Optional[Tuple[float, float, str]]:
        """r178 (MARK.2) — (bid, ask, why) of the freshest streamed quote, or None. A quote over MARK_QUOTE_MAX_AGE_S
        (2 s) old is refused and re-read MARK_QUOTE_REREADS times, MARK_REREAD_SLEEP_S apart (mark_order.quote_fresh:
        an unchanged row passes only while the stream itself is live). Local reads only (feed_store.db), no broker
        call. A contract with no streamer symbol is judged on the tick's own quote and its quote_epoch."""
        sym = str(getattr(contract, "streamer_symbol", "") or "")
        last = ""
        for attempt in range(1 + _MO.MARK_QUOTE_REREADS):
            if sym:
                q = EntryEngine._fresh_quote(contract)
                ep = _FRESH_EPOCH.get(sym, 0.0) if q is not None else 0.0
            else:
                b, a = EntryEngine._quote_of(contract)
                q = (b, a) if (a > 0 and 0 <= b <= a) else None
                ep = float(getattr(contract, "quote_epoch", 0.0) or 0.0)
            if q is not None:
                ok, why = _MO.quote_fresh(ep, _MO.stream_epoch(), time.time())
                if ok:
                    return float(q[0]), float(q[1]), why
                last = why
            else:
                last = "no usable streamed quote"
            if attempt < _MO.MARK_QUOTE_REREADS:
                time.sleep(_MO.MARK_REREAD_SLEEP_S)
        logger.info("[mark] %s quote refused: %s", sym or getattr(contract, "symbol", "?"), last)
        return None

    def _record_kwargs(self, signal) -> dict:
        """The record fields that come from the SIGNAL, not from the fill.

        🔑 ONE LINEAGE. `enter()` builds a record the moment a fill confirms.
        (The standing-offer path that also built one when its SUPERVISOR found
        a fill was removed at r76; its store and supervisor went at r118.) Any
        new construction site must call this too. A second
        construction site is WORKING_AGREEMENT 7's exact failure — two versions
        that look correct in isolation and drift on the field nobody compares.
        """
        return dict(
            symbol            = INSTRUMENT,
            # 🔴 PRE.1 (r17) — THE ROW NAMED NO OPTION. `symbol` is the UNDERLYING;
            # nothing here wrote the CONTRACT, so 19 of 21 rows in this box's
            # trades.db carry a NULL `option_symbol` (every ORB, every runaway,
            # all three hunts; only the credit path, which writes it on its own,
            # carried one). A row with no option symbol joins to no quote_series,
            # so every premium-path study REFUSES it — mainline measured
            # exit_replay refusing 301 of 337 and fixed it at r340. FORWARD-ONLY:
            # rows already in the book stay unreplayable. HUNT.1's first week
            # opens Monday and every hunt fill would land unjoinable without this.
            option_symbol     = str(getattr(getattr(signal, "contract", None), "symbol", "") or ""),
            strategy          = signal.strategy_name,
            setup_type        = signal.setup_type,
            direction         = signal.direction,
            underlying_entry  = signal.underlying_entry,
            underlying_stop   = signal.underlying_stop,
            underlying_target = signal.underlying_target,
            vix_at_entry      = signal.vix_at_signal,
            is_fed_day        = signal.is_fed_day,
        )

    @staticmethod
    def _page_if_working(fill, what: str):
        """An entry order that could not be cancelled may still fill — page
        once so it's watched. r135 (GUARD.1): the order guard books a late fill
        under its strategy; reconcile adopts it only after the guard gives up."""
        if not fill.working_order_id:
            return
        try:
            from notifications.alert_manager import get_alert_manager
            get_alert_manager()._send(
                f"\U0001F6A8 {what}: order {fill.working_order_id} could not "
                f"be cancelled (or its fills read) and may still fill. No new entry posts on "
                f"{INSTRUMENT} until the order guard resolves it: a fill is booked under its "
                f"strategy with its plan; reconcile adopts it only if the guard gives up "
                f"({_guard.RESOLVE_GIVEUP_S:.0f} s unresolved, or past the day's last entry window). ({fill.detail})")
        except Exception as e:
            logger.warning(f"Working-order page failed to send: {e}")

    def _paper_fill_single(self, signal: OptionsSignal,
                           contracts: int) -> Tuple[Optional[float], str, int]:
        """r181 (PAPER.1) — THE PAPER ENTRY, STRICT FILL. Returns (fill_price, order_id, filled_qty) like the live walk;
        (None, "", 0) = no fill this call (enter() records nothing and the strategy re-fires per its plan, as after a
        live miss).

        Priced as live prices (r177 / r178): a mark plan posts mark_order.mark_limit of a quote under 2 s old
        (_mark_quote; none -> nothing posts); a ladder plan walks _walk_price on its own PAPER: registry key from the
        streamed quote (_fresh_quote; a contract with no streamer symbol: the tick's quote). Each order rests on live's
        clock (paper_fill.rest: MARK_ORDER_DEADLINE_S or _rung_deadline, the LIVE_FILL_POLL_SECONDS grid, the cancel
        race) and FILLS, AT THE POSTED PRICE, only when an ask at or below it arrives at or after the post
        (paper_fill.strict_fills). A miss re-posts under live's own _walk_stop (window, MAX_ORDERS_PER_TICK, budget).
        Partial fills are not modelled: a paper order fills whole or not at all."""
        if _PF.INSTANT:                                         # a check pinning the pre-r181 instant paper fill
            return self._paper_fill_instant(signal, contracts)
        contract = getattr(signal, "contract", None)
        symbol = str(getattr(contract, "symbol", "") or "")
        strategy = str(getattr(signal, "strategy_name", "") or "")
        mid = float(signal.entry_premium or 0.0)
        if mid <= 0:
            logger.warning("[PAPER] single-leg entry: no mark to price the limit — skipping this pass")
            return None, "", 0
        _bid, _ask = self._quote_of(contract)
        _sym = str(getattr(contract, "streamer_symbol", "") or "")
        _mark = _MO.is_mark(strategy)
        _qwhy = "the tick's quote"
        if _mark:
            _q = self._mark_quote(contract)
            if _q is None:
                logger.info("[PAPER mark] %s BUY not posted — no quote under %.0f s old; the next tick offers it again",
                            symbol, _MO.MARK_QUOTE_MAX_AGE_S)
                return None, "", 0
            _bid, _ask, _qwhy = _q
        elif _sym:
            _q = self._fresh_quote(contract)
            if _q is None:
                logger.info("[PAPER ladder] %s BUY not posted — no fresh streamed quote; the next tick offers it again",
                            symbol)
                return None, "", 0
            _bid, _ask = _q
            _qwhy = "streamed quote " + self._age_txt(_FRESH_EPOCH.get(_sym))
        mid = round((_bid + _ask) / 2.0, 4) if _ask > 0 else mid
        from execution import ladder_registry as _lr
        _key = _lr.intent_key(_PF.PAPER_KEY_PREFIX + symbol, "open", "single")
        _t0 = time.monotonic()
        _budget = self._walk_budget_s()
        _deadline = _MO.MARK_ORDER_DEADLINE_S if _mark else self._rung_deadline()
        _pricing = "mark" if _mark else "ladder"
        _n = 0
        pending = None                  # the last missed order, its cancel race not yet settled (paper_fill.settle)

        def _row(o, outcome):
            _PF.record("entry", "buy", o.limit, (o.bid, o.ask), o.qwhy, outcome, o.n, _deadline, strategy=strategy,
                       option_symbol=symbol, pricing=_pricing, order_id=o.oid)

        def _booked(o, outcome):
            _row(o, outcome)
            _px = float(getattr(outcome, "fill_price", None) or o.limit)   # r186: the touch, capped at the limit
            self._timing_outcome(signal, _SN(filled=True, net_price=_px, order_id=o.oid,
                                             quantity=int(contracts), detail=outcome.detail, working_order_id=None,
                                             fill_ids=None))
            self._walk_done(_key)
            logger.info("[PAPER] %s BUY filled @ %.2f (limit %.2f), %.1f s after its post (%s)", symbol, _px, o.limit,
                        outcome.seconds, outcome.detail)
            return _px, o.oid, int(contracts)

        while True:
            _n += 1
            if _mark:
                limit, _why = _MO.mark_limit(_bid, _ask, "buy", INSTRUMENT), "mark (rapid mark order)"
                if limit is None:
                    logger.info("[PAPER mark] %s BUY not posted — unusable quote %.2f / %.2f", symbol, _bid, _ask)
                    if pending is not None:
                        _ph = _PF.settle(pending.window, time, wait=True)
                        if _ph is not None:
                            return _booked(pending, _ph)
                        _row(pending, pending.out)
                    return None, "", 0
            else:
                limit, _why = self._walk_price(_key, "buy", _bid, _ask, INSTRUMENT, mid)
            if pending is not None:     # before the next post: did the last order fill in its cancel race?
                _ph = _PF.settle(pending.window, time, wait=False)
                if _ph is not None:
                    return _booked(pending, _ph)
            cur = _SN(limit=float(limit), bid=_bid, ask=_ask, qwhy=_qwhy, n=_n,
                      oid=f"PAPER-{uuid.uuid4().hex[:8].upper()}", window=None, out=None)
            logger.info("[PAPER %s] %s BUY %s @ %.2f — %s (bid %.2f / ask %.2f)%s", _pricing, symbol, "single", limit,
                        _why, _bid, _ask, f" [order {_n} of this tick]" if _n > 1 else "")
            self._timing_rung(signal, cur.oid, limit, _bid, _ask)
            out = _PF.rest("buy", limit, (_bid, _ask), _deadline, streamer_symbol=_sym, clock=time,
                           reread=lambda: self._quote_of(contract), touch=lambda: _hb_touch("paper entry"),
                           prior=pending.window if pending is not None else None)
            if pending is not None:
                _ph = out.prior_hit or _PF.settle(pending.window, time, wait=True)
                if _ph is not None:     # live filled the last order in its cancel race: this one was never posted
                    self._timing_unpost(signal)
                    return _booked(pending, _ph)
                _row(pending, pending.out)
                pending = None
            if out.filled:
                return _booked(cur, out)
            cur.window, cur.out = out.window, out
            fill = _SN(filled=False, net_price=None, order_id=cur.oid, quantity=0, detail=out.detail,
                       working_order_id=None, fill_ids=None)
            self._timing_outcome(signal, fill)
            if not _mark:
                self._walk_refused(_key, limit)
            pending = cur
            _stop, _end = self._walk_stop(signal, limit, _why, _bid, _ask, fill, _t0, _budget, mark=_mark, n=_n)
            if _stop:
                _ph = _PF.settle(pending.window, time, wait=True)
                if _ph is not None:
                    return _booked(pending, _ph)
                _row(pending, pending.out)
                if _end:
                    self._walk_done(_key)
                    self._timing_end(signal)
                logger.info("[PAPER %s] %s %s %.2f NOT FILLED (%s) — %s; %s", _pricing, symbol,
                            "order" if _mark else "rung", limit, out.detail, _stop,
                            "the walk is over" if _end else "the next order on the next tick")
                return None, "", 0
            _hb_touch("paper entry")
            if _mark:
                _mq = self._mark_quote(contract)
            else:
                _mq = self._fresh_quote(contract)
                if _mq is not None:
                    _mq = (_mq[0], _mq[1], "streamed quote " + self._age_txt(_FRESH_EPOCH.get(_sym)))
            if _mq is None:
                _ph = _PF.settle(pending.window, time, wait=True)
                if _ph is not None:
                    return _booked(pending, _ph)
                _row(pending, pending.out)
                logger.info("[PAPER %s] %s %s %.2f NOT FILLED — no fresh quote; the next order on the next tick",
                            _pricing, symbol, "order" if _mark else "rung", limit)
                return None, "", 0
            _bid, _ask, _qwhy = _mq
            mid = round((_bid + _ask) / 2.0, 4)

    def _paper_fill_instant(self, signal: OptionsSignal,
                            contracts: int) -> Tuple[float, str, int]:
        """r181 (PAPER.1): the pre-r181 paper entry, kept ONLY for checks that pin it (paper_fill.INSTANT = True;
        False on every box). v3.8: books the MARK, matching the live mark-limit entry.

        Was mark * (1 + PAPER_FILL_SLIPPAGE_PCT) — modelling the market order
        that live no longer sends. Under the mark-limit policy live either
        fills AT the mark or does not fill at all, so a slippage markup would
        now make paper PESSIMISTIC on price while still being optimistic on
        fill rate. The honest residual gap is no-fill risk, not slippage; see
        execution/limit_ladder.paper_fill_price."""
        # r177 (ROUND.1): the mark on the grid TOWARD THE FILL SIDE (a buy UP, never above the ask) - what live posts.
        _b, _a = self._quote_of(getattr(signal, "contract", None))
        fill_price = None
        if _MO.is_mark(getattr(signal, "strategy_name", "")):
            # r178 (MARK.2): a mark-priced plan books mark_limit() of the same quote - the price its live order posts.
            fill_price = _MO.mark_limit(_b, _a, "buy", INSTRUMENT)
        if fill_price is None:
            fill_price = paper_fill_price(float(signal.entry_premium or 0.0), floor=0.01,
                                          symbol=INSTRUMENT, side="buy", bid=_b, ask=_a)
        return fill_price, f"PAPER-{uuid.uuid4().hex[:8].upper()}", contracts


# ─── r184 (LEAD.1) — ONE SHOT, ONE KILL: ONE LED ENTRY ORDER THAT RESTS ───────────────────────────────────────────
# The operator, 2026-12-10: "Lead it and let it rest. Don't chase it. Don't cancel it unless it's not coming back."
# _RESTING: pin (strategy, side, direction) -> the ONE working entry order of that fire. _SPENT: pin -> a fire whose
# order was cancelled (or rejected): nothing posts again while the plan keeps asking; idle PIN_IDLE_S = a new fire.
_RESTING: dict = {}
_SPENT: dict = {}
_NOQUOTE: dict = {}     # r204 (LOG.8): log only; rk -> {"why", "occ"} when THIS call returned on "no fresh quote"
_THESIS: dict = {}      # r204 (ENTRY.9): strategy -> {"t" (monotonic), "dir", "ok", "why"}, the plan's own thesis report
# r205 (ARMED; the operator 2026-12-17: "A miss, yes. But a second or third fire should catch it, or we need to work on
# that matrix."): a Runaway accepted move gets at most ARMED_MAX_POSTS posts; each RAN cancel is a MATRIX_MISS and the
# next post is the CURRENT tick's staged row; a 3rd miss spends the fire (MATRIX_FAIL). rk -> {"key", "posts": [...]}
ARMED_MAX_POSTS = 3
_MOVE_POSTS: dict = {}
# r219 (ENTRY.14; the operator 2026-12-02: after a refusal only a better-priced later entry): a MATRIX_FAIL leaves the
# fire UNSPENT with ONE re-entry, posted only strictly better than the last missed shot, kept on the failed move's
# ledger: _MOVE_POSTS[rk]["reentry"] = {"day", "occ", "limit", "right", "strike", "be", "t", "used"}; while it exists
# no new move ledger is opened for rk; a new ET day forgets it.
# r205 (RAPID SHOTS; the operator 2026-12-17: "A wider spread may require a rapid second shot, god forbid a 3rd."): a
# staged Runaway post that carries pre-staged follow-ups is cancelled by the observer slice (ONE_SHOT_GONE_SHOT: a
# MATRIX_MISS, not spent) and the next pre-staged shot posts at once - r205c: on the quote that tests it (below), with
# SHOT_REST_S by its projected spread (spread / mid) as the backstop band (r205 / r205b: the rest itself).
# The quote stream resends on a ~1.5 s lattice (UNH 12-16): <= 5% wide 4.5 s = three quote updates (the paper mark-hold
# needs 3 consecutive marks under the limit); <= 15% 3.0 s = two; wider 1.5 s = one - a wide quote's mark that has not
# come to our limit within one update is running away from it, so the follow-up goes sooner.
SHOT_REST_S = ((0.05, 4.5), (0.15, 3.0), (None, 1.5))
# r205c (QUOTE-DRIVEN SHOTS; the operator 2026-12-17 "Concur, on all points"): the next pre-staged shot goes out the moment
# a NEW quote (received after the post) shows the resting shot MISSED - never on a clock. SHOT_REST_S is now the BACKSTOP
# band only: a shot no quote has tested within it keeps resting (one log line) - it is never cancelled untested; it is
# replaced only once a quote tested it, or cancelled on THESIS / WINDOW / UNASKED / WITHDRAWN (and r204's RAN / TIMEOUT,
# both unchanged). The move's last post (ARMED_MAX_POSTS) has no shot after it: a quote miss leaves it resting under the
# one-shot's ordinary rules, and its RAN cancel is the MATRIX_FAIL.
SHOT_POLL_S = 0.25          # while a shot rests the observer slice reads the quote store this often (a store read only)
LIVE_SHOT_READ_S = 2.0      # a LIVE shot's broker status read keeps the r187 slice cadence (no extra broker calls)
LIVE_READ_WAIT_S = 0.30     # r209: an unusable first read waits for the feed's next 0.25 s store write, never longer
LIVE_READ_POLL_S = 0.05     # r209: ... looked at this often (a local store read)
SHOT_CANCEL_POLL_S = 0.25   # r211 (ENTRY.13): a LIVE rapid shot's cancel is re-read this often (not the 2 s fill poll)


def shot_rest_s(bid, ask) -> float:
    """SHOT_REST_S for a quote (spread / mid); an unusable quote -> the shortest rest."""
    try:
        b, a = float(bid), float(ask)
        sp = (a - b) / (0.5 * (a + b))
    except Exception:                                          # noqa: BLE001
        return SHOT_REST_S[-1][1]
    for cut, rest in SHOT_REST_S:
        if cut is None or sp <= cut + 1e-12:
            return rest
    return SHOT_REST_S[-1][1]
ENTRY_MARK_HOLDS = 3    # r204 (ENTRY.9 D): a paper entry fills at its limit on the 3rd consecutive quote with mark <= limit
# r205b - THE PAPER SHOT FILL, ONE LEVER, TWO SETTINGS (the operator chooses; paper only - a live order is the broker's):
#   "MARK_HOLD3" - r204's rule for every paper one-shot BUY: the 3rd consecutive quote after the post with mark <= limit
#                  (or the ask touching first) fills it at its limit.
#   "MARK_TOUCH" - a paper SHOT (a staged Runaway post: the ARMED fire, its rapid follow-ups, the ready path's staged
#                  order) fills at its limit on the FIRST quote during its rest whose mark is <= the limit (or the ask
#                  touching first, at the touch price); every other paper one-shot keeps MARK_HOLD3.
# The operator 2026-12-16 (exits, PAPER.4): "It probably would've closed on the very first mark posting... we would
# probably get it by the second or the third." / "I don't want inflated results, but I don't want inherently bad ones
# either." r205c: the operator ruled MARK_TOUCH (2026-12-17, "Concur, on all points"); no config, env or configure.sh
# key: a fill model, not a dial.
PAPER_SHOT_FILLS = ("MARK_HOLD3", "MARK_TOUCH")
PAPER_SHOT_FILL = "MARK_TOUCH"   # r205c: the operator 2026-12-17 ("Concur, on all points"); MARK_HOLD3 = the other value
ASK_GRACE_S = 20.0          # the plan stopped asking for one 15 s tick + 5 s -> its own validity checks said no (THESIS)
RUNAWAY_PCT = 0.05          # ONE_SHOT_GONE_RAN: NO LATE FILLS - cancel at once when the predicted mark is more than this
                            # share of premium above our limit (ONESHOT_LATEFILL_20261210: 194 Runaway fires 10-26..12-08,
                            # late fills -$62/trade CI [-114, -8], 32% win; the no-fills are the runners)
ONESHOT_MAX_REST_S = 60.0   # ONE_SHOT_GONE_TIMEOUT: an entry not filled within 60 s is cancelled (mid + half spread fills
                            # 96-100% inside 60 s in the same study)


def thesis_note(strategy, direction, ok: bool, why: str = "", withdraw: bool = False) -> None:
    """r204 (ENTRY.9 B) - a plan's report of ITS THESIS this tick (Runaway: the 50 accepted and held now, inside the
    window, the break re-validated): ok True = the reason to be in the trade stands, whatever its contract / R gates
    said this tick; False = it is lost (why). Read by tend_resting when the plan stops asking. Never raises."""
    try:
        _THESIS[str(strategy or "")] = {"t": time.monotonic(), "dir": str(direction or "").lower(), "ok": bool(ok),
                                        "why": str(why or ""), "withdraw": bool(withdraw and not ok)}   # r205
    except Exception:                                          # noqa: BLE001
        pass


def next_shot_due():
    """r205c - while a pre-staged shot rests, the next look at the quote store (now + SHOT_POLL_S: the shot is replaced
    on the quote that tests it, not on a clock); main's sleep_observing due_fn. None when no shot rests."""
    try:
        if any(getattr(r, "shots", None) and r.t_post is not None
               and int(getattr(r, "shot_n", 0) or 0) < ARMED_MAX_POSTS for r in _RESTING.values()):
            return time.time() + SHOT_POLL_S                    # the move's last post has no shot to send: no poll
        return None
    except Exception:                                          # noqa: BLE001
        return None


def _shot_tested(r):
    """r205c - (ts, bid, ask) of the first stored quote received AFTER the post that shows the resting BUY shot MISSED (a
    usable quote whose mark and ask are both above the limit: no mark fill, no touch), else None. One read of the quote
    store (paper_fill.quotes_between); no pricing, no book."""
    try:
        if r.t_post is None or not r.sym:
            return None
        lim = float(r.limit) + 1e-9
        qs = list(_PF.quotes_between(r.sym, r.t_post + _PF.POST_EPS_S, time.time()))
        cm = _marks_row(r.sym)                                  # r209: the 0.25 s row (quote_series is the 2 s flush)
        if cm is not None and cm[0] > r.t_post + _PF.POST_EPS_S and (not qs or cm[0] > qs[-1][0]):
            qs.append(cm)
        for q in qs:
            b, a = float(q[1] or 0.0), float(q[2] or 0.0)
            if a <= 0 or b < 0 or a < b:
                continue
            if (a + b) / 2.0 > lim and a > lim:
                return float(q[0]), b, a
    except Exception:                                          # noqa: BLE001
        return None
    return None


def _marks_row(sym):
    """r209 - (updated_epoch, bid, ask) of the contract's chain_marks row (the feed upserts it every 0.25 s), else None.
    One local read-only store read; no broker call."""
    try:
        c = _LE._ro(None)
        try:
            q = c.execute("SELECT updated_epoch, bid, ask FROM chain_marks WHERE streamer_symbol = ?", (sym,)).fetchone()
        finally:
            c.close()
        if q and q[0] is not None:
            return float(q[0]), float(q[1] or 0.0), float(q[2] or 0.0)
    except Exception:                                          # noqa: BLE001
        return None
    return None


def _backstop_note(r) -> None:
    """r205c - a shot no quote has tested within its SHOT_REST_S band: say so once; it keeps resting (never cancelled
    untested)."""
    try:
        if (not getattr(r, "backstop_noted", False) and r.t_post is not None and getattr(r, "rest_s", None)
                and time.time() - r.t_post >= float(r.rest_s)):
            r.backstop_noted = True
            logger.info("[oneshot] %s shot %s @ %.2f: no new quote has tested it in %.1f s (the SHOT_REST_S backstop) - "
                        "it keeps resting until a quote tests it", r.occ, getattr(r, "shot_n", "?"), r.limit,
                        float(r.rest_s))
    except Exception:                                          # noqa: BLE001
        pass


def _rapid_shot(eng, r, tested=None):
    """r205 - the resting shot missed: cancel it (ONE_SHOT_GONE_SHOT - a MATRIX_MISS, the fire not spent) and post the
    next PRE-STAGED shot at once (r.shots[n], a lookup, the same signal and size). r205c: called only once a NEW quote
    showed the miss (`tested`, _shot_tested) and only while the move has a post left; the miss record (a book read) and
    the quote path are written AFTER the next shot is out - nothing is read or priced between the cancel and the post.
    Returns a fill raced in by the cancel, else what the new post's first tend returned."""
    n_before = len((_MOVE_POSTS.get(r.rk) or {}).get("posts") or [])
    r.tested_by = tested
    out = _cancel(eng, r, "SHOT", defer_miss=True)
    if out is not None and out[0] is not None:
        return out
    if r.rk in _SPENT or n_before >= ARMED_MAX_POSTS or not r.shots:
        _owed_miss(r)
        eng._timing_end(r.signal)                               # r240 (FILL.6): no next shot - the walk's timing ends
        return None
    k = min(n_before, len(r.shots) - 1)
    st = copy.copy(getattr(r.signal, "staged", None))
    if st is None or r.shots[k] is None:
        _owed_miss(r)
        eng._timing_end(r.signal)                               # r240 (FILL.6)
        return None
    pick = _keyed_shot(r, st, tested, n_before)                 # r205d: the tested quote's own matrix row (a lookup)
    if pick is not None:
        st.limit, st.S, how = float(pick[0]), pick[1], pick[2]
    else:
        st.limit, how = float(r.shots[k]), "the pre-staged next row (no keyed row)"
    how += "; posted at the live formula on the newest 0.25 s read"   # r209: _oneshot_entry's staged branch prices it
    base = getattr(st, "why_base", None) or str(getattr(st, "why", "") or "")
    st.why_base = base
    st.why = f"RAPID SHOT {n_before + 1} ({how}); shot 1 was {base}"   # r205d one suffix; r208: shot 1 named as such
    st.lwhy = f"RAPID SHOT {n_before + 1} limit {st.limit:.2f}: {how}"   # r208: its own text, not shot 1's derivation
    sig = copy.copy(r.signal)
    sig.staged = st
    _tq = tested or (None, None, None)
    logger.info("[oneshot] %s RAPID SHOT %d @ %.2f, %.1f s after shot %d @ %.2f (the quote %s / %s at +%.1f s tested it "
                "and missed; %s)", r.occ, n_before + 1, st.limit, time.time() - r.t_post, n_before, r.limit,
                _n2(_tq[1]), _n2(_tq[2]), (float(_tq[0]) - r.t_post) if _tq[0] is not None else float("nan"), how)
    hook = getattr(eng, "_post_fill_hook", None)
    eng._post_fill_hook = r.post_fill
    try:
        got = _oneshot_entry(eng, sig, int(r.contracts))
    finally:
        eng._post_fill_hook = hook
        _owed_miss(r)                                           # r205c: the missed shot's record, after the post
        if not r.live and (getattr(r, "race_win", None) is not None or getattr(r, "priors", None)):
            pend = list(getattr(r, "priors", None) or []) + ([r] if getattr(r, "race_win", None) is not None else [])
            r.priors = []
            nxt = _RESTING.get(r.rk)
            if nxt is not None and nxt is not r and (got is None or got[0] is None):
                nxt.priors = pend                               # r211: decided by the next shot once stored
            else:                                               # no next shot rests: decide now (the old wait)
                r.priors = pend
                pr = _settle_priors(eng, r, wait=True)
                if pr is not None:                              # the older order filled first: that is the booking
                    got = pr
    got = got if got is not None and got[0] is not None else None
    if got is None and _RESTING.get(r.rk) is None:              # r240 (FILL.6): nothing rests, nothing filled
        eng._timing_end(r.signal)
    return got


def _keyed_shot(r, st, tested, n_before):
    """r205d - the next shot's (limit, row S, how) from the staged cell's pre-built ladder (runaway_plan._ladder /
    shot_from_ladder): keyed by the mid of the quote that tested the resting shot; with no usable mid, by the freshest of
    the underlying's S / the delta (runaway_plan.fresh_obs, the fire's own order). Column = the first shot's column + the
    shots already posted (as the pre-staged shots). None -> the caller posts the pre-staged shot. A lookup; never raises."""
    try:
        lad = getattr(st, "ladder", None)
        if not lad:
            return None
        from strategy import runaway_plan as _RP
        cols = list(_RP.ARMED_ELAPSED_S)
        c0 = float(getattr(st, "col", cols[0]) or cols[0])
        col = cols[min((cols.index(c0) if c0 in cols else 0) + int(n_before), len(cols) - 1)]
        cur = getattr(st, "S", None)
        mid = None
        if tested is not None and tested[1] is not None and tested[2] is not None and tested[2] >= tested[1] > 0:
            mid = 0.5 * (float(tested[1]) + float(tested[2]))
        if mid is not None:
            got = _RP.shot_from_ladder(lad, col, cur, "mid", mid)
            if got is not None:
                return got
        obs = [o for o in _RP.fresh_obs(lad.get("sym_u", ""), r.sym, time.time()) if o[0] in ("S", "delta")]
        if obs:
            kind, val, _ts = max(obs, key=lambda o: o[2])
            return _RP.shot_from_ladder(lad, col, cur, kind, val)
    except Exception:                                          # noqa: BLE001
        return None
    return None


def _n2(v) -> str:
    return "-" if v is None else f"{float(v):.2f}"


def _record_miss(r, gone, t_end, fail) -> None:
    """r205 - a Runaway RAN / SHOT cancel is a MATRIX_MISS (runaway_plan.matrix_miss_ran: one WARNING, one journal row)
    on r's own post; fail (the move's last post) also logs MATRIX_FAIL. Never raises."""
    try:
        from strategy.runaway_plan import matrix_miss_ran, matrix_fail
        miss = matrix_miss_ran(r, now=t_end, kind=gone)
        mv = _MOVE_POSTS.get(r.rk)
        if mv is not None and mv["posts"]:
            k = int(getattr(r, "shot_n", 0) or len(mv["posts"])) - 1
            mv["posts"][min(max(k, 0), len(mv["posts"]) - 1)]["miss"] = miss
            if fail:
                matrix_fail(mv["posts"], occ=r.occ, now=t_end)
    except Exception:                                          # noqa: BLE001
        pass


def _owed_miss(r) -> None:
    """r205c - write a deferred SHOT miss (record + the quote path) once the next shot is out. Never raises."""
    try:
        t_end = getattr(r, "miss_owed", None)
        if t_end is None:
            return
        r.miss_owed = None
        _record_miss(r, "SHOT", t_end, False)
        logger.info("[oneshot] %s shot %s @ %.2f missed: quote path %s", r.occ, getattr(r, "shot_n", "?"), r.limit,
                    _quote_path(r.sym, r.t_post, t_end, r.limit))
    except Exception:                                          # noqa: BLE001
        pass


def _be_of(occ, px):
    """r219 - (right 'C' / 'P', strike, breakeven) of a BUY of `occ` at `px`: K + p for a call, K - p for a put (the
    price at the strike: lower is better for a call, higher for a put). None when the OCC symbol is unreadable."""
    try:
        o = "".join(str(occ).split())
        right, k = o[-9], int(o[-8:]) / 1000.0
        if right not in ("C", "P"):
            return None
        p = float(px)
        return right, k, round(k + p if right == "C" else k - p, 4)
    except Exception:                                          # noqa: BLE001
        return None


def _reentry_better(re_, occ, px):
    """r219 - (ok, detail): is a BUY of `occ` at `px` STRICTLY better than the last missed shot in re_? The same contract:
    a lower price; another strike of the same right: a better breakeven; the other right or an unreadable symbol: no."""
    try:
        b = _be_of(occ, px)
        if b is None or re_.get("be") is None:
            return False, f"unreadable contract {occ}"
        last = f"{re_['occ']} @ {float(re_['limit']):.2f}"
        if b[0] != re_["right"]:
            return False, f"{occ} is a {b[0]}, the last missed shot ({last}) a {re_['right']}"
        if " ".join(str(occ).split()) == " ".join(str(re_["occ"]).split()):
            ok = float(px) < float(re_["limit"]) - 1e-9
            return ok, (f"{float(px):.2f} {'<' if ok else '>='} the last missed shot {last} (same contract)")
        ok = (b[2] < re_["be"] - 1e-9) if b[0] == "C" else (b[2] > re_["be"] + 1e-9)
        return ok, (f"breakeven {b[2]:.2f} (K {b[1]:g} {'+' if b[0] == 'C' else '-'} {float(px):.2f}) "
                    f"{'better than' if ok else 'not better than'} {re_['be']:.2f} of the last missed shot {last}")
    except Exception as exc:                                   # noqa: BLE001
        return False, f"unreadable ({type(exc).__name__})"


def _reentry_of(rk):
    """r219 - today's re-entry record for rk, else None (a record from another ET day is dropped). Never raises."""
    try:
        mv = _MOVE_POSTS.get(rk)
        re_ = mv.get("reentry") if isinstance(mv, dict) else None
        if re_ is None:
            return None
        if re_.get("day") != now_et().date().isoformat():
            mv.pop("reentry", None)
            return None
        return re_
    except Exception:                                          # noqa: BLE001
        return None


def _note_matrix_fail(rk, posts, occ=None, limit=None) -> None:
    """r219 - the move's 3rd miss: remember the last missed shot (its contract and price) as rk's one re-entry, the fire
    left UNSPENT. Never raises."""
    try:
        last = (posts or [{}])[-1]
        o = str(occ or last.get("occ") or "")
        px = float(limit if limit is not None else last.get("limit"))
        b = _be_of(o, px)
        mv = _MOVE_POSTS.setdefault(rk, {"key": None, "posts": list(posts or [])})
        mv["reentry"] = {"day": now_et().date().isoformat(), "occ": o, "limit": px, "right": b[0] if b else None,
                        "strike": b[1] if b else None, "be": b[2] if b else None, "t": time.time(), "used": False}
        logger.warning("[oneshot] %s MATRIX_FAIL: the fire is NOT spent - ONE later re-entry may post, only strictly "
                       "better than the last missed shot %s @ %.2f (breakeven %s)", rk[1], o, px,
                       f"{b[2]:.2f}" if b else "?")
    except Exception:                                          # noqa: BLE001
        pass


def _move_of(rk, signal):
    """r205 - the accepted move's post ledger for a STAGED Runaway fire (None for every other plan and for an unstaged
    signal): keyed by the move's 50 (signal.underlying_tp50) and the ET day; a different 50 is a new move."""
    if str(rk[1]) != "RunawayContinuation" or getattr(signal, "staged", None) is None:
        return None                                             # the plan's staged posts only (every live Runaway fire)
    try:
        key = (round(float(getattr(signal, "underlying_tp50", 0.0) or 0.0), 2), now_et().date().isoformat())
    except Exception:                                          # noqa: BLE001
        key = (0.0, "")
    mv = _MOVE_POSTS.get(rk)
    if mv is None or mv["key"] != key:
        mv = _MOVE_POSTS[rk] = {"key": key, "posts": []}
    return mv


def _thesis_of(r):
    """None when r's strategy reports no thesis (every rule as before r204); else {"ok", "why", "age"} for r's direction
    (a report for the other direction, or none, is a lost thesis)."""
    try:
        th = _THESIS.get(str(r.pid[0]))
        if th is None:
            return None
        same = th["dir"] == str(r.pid[2]).lower()
        return {"ok": bool(th["ok"] and same), "age": time.monotonic() - float(th["t"]), "t": float(th["t"]),
                "why": th["why"] if same else f"the plan's thesis is now {th['dir'] or 'no direction'}, not {r.pid[2]}",
                "withdraw": bool(th.get("withdraw"))}
    except Exception:                                          # noqa: BLE001
        return None


def _spends(r, gone: str) -> bool:
    """r204 (ENTRY.9 C) - does ending r's order for `gone` spend the fire? A plan with no thesis report: always (as before).
    Otherwise only a real end of the thesis: THESIS, WINDOW (the plan's window ended) or UNASKED (no report for the ask
    grace); TIMEOUT / RAN / PARTIAL leave the fire open for the next one."""
    if _thesis_of(r) is None:
        return True
    return gone in ("THESIS", "WINDOW", "UNASKED")


def _mark_hold(r, quotes):
    """r204 (ENTRY.9 D; paper only) - (ts, bid, ask) of the ENTRY_MARK_HOLDS-th consecutive quote after the post whose mark
    is at or under the BUY limit (a quote whose mark is above it resets the count), or None."""
    n = 0
    for q in sorted(quotes, key=lambda x: float(x[0])):
        b, a = float(q[1] or 0.0), float(q[2] or 0.0)
        if a <= 0 or b < 0 or a < b:
            continue
        if (a + b) / 2.0 <= float(r.limit) + 1e-9:
            n += 1
            if n >= ENTRY_MARK_HOLDS:
                return float(q[0]), b, a
        else:
            n = 0
    return None


def _is_shot(r) -> bool:
    """r205b - a paper SHOT: the order posts a plan's staged price (signal.staged - the ARMED matrix row, a rapid
    follow-up, the ready path's staged order)."""
    return getattr(getattr(r, "signal", None), "staged", None) is not None


def _mark_touch(r, quotes):
    """r205b (PAPER_SHOT_FILL "MARK_TOUCH"; paper only) - (ts, bid, ask) of the FIRST quote after the post whose mark is
    at or under the BUY limit, or None."""
    for q in sorted(quotes, key=lambda x: float(x[0])):
        b, a = float(q[1] or 0.0), float(q[2] or 0.0)
        if a <= 0 or b < 0 or a < b:
            continue
        if (a + b) / 2.0 <= float(r.limit) + 1e-9:
            return float(q[0]), b, a
    return None


def _paper_mark_fill(r, quotes):
    """r205b - the paper mark fill in force for r: (hit (ts, bid, ask) or None, rule name, rule text). MARK_TOUCH applies
    to a shot only (_is_shot); everything else is r204's MARK_HOLD3 (_mark_hold)."""
    if PAPER_SHOT_FILL == "MARK_TOUCH" and _is_shot(r):
        return (_mark_touch(r, quotes), "mark-touch",
                "PAPER_SHOT_FILL MARK_TOUCH: the mark at or under the limit on a quote")
    return _mark_hold(r, quotes), "mark-hold", f"the mark at or under the limit for {ENTRY_MARK_HOLDS} quotes"


def _quote_path(sym: str, t0: float, t1: float, limit: float = 0.0) -> str:
    """'+0.0s 20.00/20.20, +1.3s 20.40/20.60 ...' - the contract's stored quotes since the post (log text only)."""
    try:
        qs = sorted(_PF.quotes_between(sym, t0, t1))
        if len(qs) > 12:
            qs = qs[:4] + qs[-8:]
        return ", ".join(f"+{q[0] - t0:.1f}s {q[1]:.2f}/{q[2]:.2f}" for q in qs) or "no quote stored since the post"
    except Exception:                                          # noqa: BLE001
        return "quote path unreadable"


def _lead_book(contract, strategy: str = ""):
    """(book, why): the freshest book once it passes lead_entry.fresh, re-read every FRESH_POLL_S for at most
    FRESH_WAIT_S; (None, why) when no fresh quote came. A contract with no streamer symbol is never priced.
    r205: every plan waits on the stream here (r204's fire-time REST snapshot left the fire path; a Runaway fire posts
    its plan's staged price and never comes here). `strategy` is kept for the callers' shape."""
    sym = str(getattr(contract, "streamer_symbol", "") or "")
    if not sym:
        return None, "the contract has no streamer symbol (no streamed quote to check)"
    t_end = time.monotonic() + _LE.FRESH_WAIT_S
    why = ""
    while True:
        now = time.time()
        book = _LE.read_book(sym, INSTRUMENT, now)
        ok, why = _LE.fresh(book, now)
        if ok:
            return book, why
        if time.monotonic() >= t_end:
            return None, why
        time.sleep(_LE.FRESH_POLL_S)


def _live_ask_cap(contract, staged, limit, symbol: str = "", live: bool = False):
    """r208 (ENTRY.11) - THE LIVE-ASK CAP of a staged post: (limit or None, live book or None, capped, why, ms).
    ONE read of the contract's newest quote from the feed store the bot already reads (lead_entry.read_book - local,
    read-only; no broker call, no REST, no wait), judged by lead_entry.fresh (the existing rule: QUOTE_HARD_CAP_S own
    age, MAX_QUOTE_AGE_S info age). limit = min(staged price, the live ask snapped DOWN to the contract's tick - never
    above the ask). None (with why) = no post: no usable / stale quote, crossed, zero bid or ask, no grid price at or
    under the ask. r209: live=True prices the post on that read (runaway_plan.live_limit: min(mid + 0.5 x half, ask - 1
    tick), never under the mid) before the cap, and an unusable first read gets ONE wait for the next 0.25 s store write
    (LIVE_READ_WAIT_S, polled every LIVE_READ_POLL_S). Never raises."""
    t0 = _perf()
    book = None
    try:
        sym = str(getattr(contract, "streamer_symbol", "") or getattr(staged, "sym", "") or "")
        if not sym:
            return None, None, False, "the contract has no streamer symbol (no live quote to cap at)", 0.0
        now = time.time()
        book = _LE.read_book(sym, INSTRUMENT, now)
        ok, fwhy = _LE.fresh(book, now)
        if live and not (ok and book is not None and float(book.ask) >= float(book.bid) > 0):
            t_end = now + LIVE_READ_WAIT_S                      # r209: the next 0.25 s write, never longer
            k0 = float(getattr(book, "known", 0.0) or 0.0) if book is not None else 0.0
            while time.time() < t_end:
                time.sleep(min(LIVE_READ_POLL_S, max(0.0, t_end - time.time())))
                if _LE.known_through() <= k0:
                    continue
                now = time.time()
                book = _LE.read_book(sym, INSTRUMENT, now)
                ok, fwhy = _LE.fresh(book, now)
                break
        ms = (_perf() - t0) * 1000.0
        if book is None:
            return None, None, False, f"no usable live quote ({_bad_quote_txt(sym, now)})", ms
        if not ok:
            return None, book, False, f"the live quote is stale ({fwhy})", ms
        b, a = float(book.bid), float(book.ask)
        if a <= 0:
            return None, book, False, f"zero ask on the live quote {b:.2f} / {a:.2f}", ms
        if b <= 0:
            return None, book, False, f"zero bid on the live quote {b:.2f} / {a:.2f}", ms
        if a < b:
            return None, book, False, f"crossed live quote {b:.2f} / {a:.2f}", ms
        inc = _tick_of(symbol or INSTRUMENT, a, b, a)
        cap = _snap_fill(a, "sell", inc=inc)                    # DOWN to the tick: never above the ask
        if cap > a + 1e-9 or cap <= 1e-9:
            return None, book, False, f"no {inc:.2f}-tick price at or under the live ask {a:.2f}", ms
        lim = float(limit)
        if live:                                                # r209: the live formula on this read
            from strategy.runaway_plan import live_limit as _ll
            _lv, _bd, _how = _ll(b, a, inc)
            if _lv is None:
                return None, book, False, _how, ms
            lim, fwhy = float(_lv), f"{fwhy}; {_how}"
        if lim > cap + 1e-9:
            return round(cap, 4), book, True, fwhy, ms
        return lim, book, False, fwhy, ms
    except Exception as exc:                                   # noqa: BLE001
        return None, book, False, f"the live quote read failed ({type(exc).__name__}: {exc})", (_perf() - t0) * 1000.0


def _bad_quote_txt(sym: str, now: float) -> str:
    """r208 (ENTRY.11) - why read_book found no usable quote (refusal path only, after the decision): the newer of the
    contract's chain_marks row and its newest stored quote event in the last 60 s (read_book's own choice), named
    missing / crossed / zero ask. Never raises."""
    try:
        c = _LE._ro(None)
        try:
            r = c.execute("SELECT updated_epoch, bid, ask FROM chain_marks WHERE streamer_symbol = ?", (sym,)).fetchone()
        finally:
            c.close()
        q = (_PF.quotes_between(sym, float(now) - 60.0, float(now)) or [None])[-1]
        if q is not None and (not r or float(q[0]) > float(r[0] or 0.0)):
            r = q
        if not r:
            return "no quote stored for the contract"
        b, a = float(r[1] or 0.0), float(r[2] or 0.0)
        if a <= 0:
            return f"zero ask {b:.2f} / {a:.2f}"
        if a < b:
            return f"crossed {b:.2f} / {a:.2f}"
        return f"stored {b:.2f} / {a:.2f} unusable"
    except Exception:                                          # noqa: BLE001
        return "missing, crossed or zero ask"


def _ask_cap_refused(eng, rk, signal, staged, mv, occ, limit, book, why, now_m) -> None:
    """r208 (ENTRY.11) - a staged post the live-ask cap refused: one WARNING, a MATRIX_MISS (kind ASKCAP_REFUSED) on the
    move's post ledger as one of its ARMED_MAX_POSTS posts (the 3rd -> MATRIX_FAIL, the fire spent); before that the
    fire stays open and enter() says the no-fresh-quote notice. Nothing is posted. Never raises."""
    try:
        logger.warning("[oneshot] %s BUY NOT posted - live-ask cap refused the staged %.2f: %s%s", occ, float(limit),
                       why, f" [post {len(mv['posts']) + 1} of {ARMED_MAX_POSTS} for this move]" if mv is not None
                       else "")
        miss = None
        try:
            from strategy.runaway_plan import matrix_miss
            mr = ar = us = None
            if book is not None:
                try:
                    us = book.u
                    if float(book.ask) > 0 and float(book.ask) >= float(book.bid):
                        mr, ar = 0.5 * (float(book.bid) + float(book.ask)), float(book.ask)
                except Exception:                              # noqa: BLE001
                    pass
            miss = matrix_miss("ASKCAP_REFUSED", occ=occ, row_S=getattr(staged, "S", None), real_S=us,
                               m_star=getattr(staged, "m_star", None), real_mark=mr,
                               ask_cap=getattr(staged, "ask_cap", None), real_ask=ar,
                               sigma=getattr(staged, "sigma", None), built_at=getattr(staged, "built_at", None),
                               now=time.time(), why=f"no post: {why}")
        except Exception:                                      # noqa: BLE001
            miss = None
        if mv is not None:
            mv["posts"].append({"n": len(mv["posts"]) + 1, "t": time.time(), "occ": occ, "limit": float(limit),
                                "row_S": getattr(staged, "S", None), "m_star": getattr(staged, "m_star", None),
                                "ask_cap": getattr(staged, "ask_cap", None), "miss": miss, "refused": why})
            if len(mv["posts"]) >= ARMED_MAX_POSTS:
                try:
                    from strategy.runaway_plan import matrix_fail
                    matrix_fail(mv["posts"], occ=occ, now=time.time())
                except Exception:                              # noqa: BLE001
                    pass
                _note_matrix_fail(rk, mv["posts"], occ, limit)  # r219 (ENTRY.14): not spent - one better re-entry
                eng._timing_end(signal)
                return
        _NOQUOTE[rk] = {"why": f"live-ask cap: {why}", "occ": occ}
    except Exception:                                          # noqa: BLE001
        pass


def _read_live_order(session, account, placed):
    """ONE status read of a resting live entry (no cancel): ('filled', EntryFill) | ('dead', EntryFill) |
    ('working', None). Unreadable -> working (the next tend reads again)."""
    from execution.order_confirm import OrderStatus, DEAD_STATES, net_from_fills, fill_ids_of, EntryFill
    try:
        o = sdk_result(account.get_order(session, placed.id))
    except Exception as exc:                                   # noqa: BLE001
        logger.warning("[oneshot] resting order %s unreadable (%s) - read again next tend", placed.id, exc)
        return "working", None
    basis = [(o.legs[0].symbol if getattr(o, "legs", None) else "", 1, +1)]
    st = getattr(o, "status", None)
    _rec = _oneshot_rec_of(o, basis, st)                       # r191 (PRE.7): record only - the order just read
    if st == OrderStatus.FILLED or st in DEAD_STATES or st == OrderStatus.REJECTED:
        got = net_from_fills(o, basis)
        if got is not None and got[0] > 0:
            return ("filled" if st == OrderStatus.FILLED else "dead"), EntryFill(
                filled=True, quantity=got[0], net_price=got[1], order_id=str(placed.id),
                detail=f"resting entry {st}", fill_ids=fill_ids_of(o, basis), rec=_rec)
        if st == OrderStatus.FILLED:                            # filled, fills unreadable: the guard books broker truth
            return "dead", EntryFill(filled=False, order_id=str(placed.id), working_order_id=str(placed.id),
                                     detail="filled but fills unreadable", rec=_rec)
        return "dead", EntryFill(filled=False, order_id=str(placed.id), detail=f"resting entry {st}", rec=_rec)
    try:                                                       # r184: a working order with SOME quantity filled
        got = net_from_fills(o, basis)
        if got is not None and got[0] > 0:
            return "partial", EntryFill(filled=True, quantity=got[0], net_price=got[1], order_id=str(placed.id),
                                        detail=f"partial {got[0]} filled, remainder working")
    except Exception:                                          # noqa: BLE001
        pass
    return "working", None


def _oneshot_rec_of(o, basis, st):
    """r191 (PRE.7; record only) — order_confirm's rec shape (cancel times + fills) from an order the one-shot already
    read: each fill of the basis's legs, and the broker's death time on a dead state. No broker call. Never raises."""
    try:
        from execution.order_confirm import _rec_seen, _rec_dead, _rec_out, OrderStatus, DEAD_STATES
        rec = {"cancel_req_at": None, "cancel_conf_at": None, "cancel_conf_src": None, "fills": [], "_ids": set()}
        now = _rec_wall()
        _rec_seen(rec, o, basis, now)
        if st in DEAD_STATES or st == OrderStatus.REJECTED:
            _rec_dead(rec, o, now)
        return _rec_out(rec)
    except Exception:                                          # noqa: BLE001
        return None


def _oneshot_rec_fate(eng, r, fill=None, outcome=None) -> None:
    """r191 (PRE.7; record only) — a live one-shot order's fate is known: its one entry_rung row (and fills).
    Never raises; paper and an order never posted record nothing."""
    try:
        if r is not None and r.live and getattr(r, "rec", None) is not None:
            if r.rec.get("q") is None and _PR is not None and not r.rec.get("done"):
                r.rec["q"] = _PR.quote_rec_book(r.rec.get("book"))   # after the post: the book that priced it
            eng._rec_rung(r.signal, r.rec, r.limit, r.why, r.placed, fill, r.contracts, outcome=outcome)
    except Exception:                                          # noqa: BLE001
        pass


def _oneshot_entry(eng, signal, contracts: int):
    """(fill_price, order_id, qty) - the mark plan's entry, paper and live (see the block above and lead_entry)."""
    pid = _pin_id(signal)
    rk = ("P" if eng.paper_trading else "L",) + pid             # paper and live never share a fire
    _NOQUOTE.pop(rk, None)                                     # r204 (LOG.8): only this call's outcome is noted
    now_m = time.monotonic()
    r = _RESTING.get(rk)
    if r is None:
        why = resting_block(eng.paper_trading, rk)
        if why:
            logger.warning("[oneshot] %s entry NOT posted - %s", pid[0], why)
            return None, "", 0
    if r is not None:                                          # the same fire asks again: tend its one order
        r.last_ask = now_m
        if r.live:
            _PINS[pid] = {"contract": r.contract, "key": r.key, "seen": now_m}
        with _TEND_LOCK:                                        # r187: never beside an observer slice's tend
            out = _tend(eng, r, asked=True) if _RESTING.get(rk) is r else None
        if out is not None and out[0] is not None:
            _as_fire(signal, r)                                 # booked as the order that filled (its contract / plan)
            return out[0], out[1], out[2]
        return None, "", 0
    sp = _SPENT.get(rk)
    if sp is not None:
        if now_m - sp["seen"] <= PIN_IDLE_S:
            sp["seen"] = now_m
            logger.info("[oneshot] %s %s: the fire is SPENT (%s) - one shot, no re-post", pid[0],
                        str(getattr(getattr(signal, "contract", None), "symbol", "")), sp["why"])
            eng._timing_end(signal)
            return None, "", 0
        _SPENT.pop(rk, None)
    contract = getattr(signal, "contract", None)
    occ = str(getattr(contract, "symbol", "") or "")
    _re = _reentry_of(rk)                                       # r219 (ENTRY.14): after a MATRIX_FAIL today
    if _re is not None:
        _st0 = getattr(signal, "staged", None)
        if _re["used"]:
            logger.info("[oneshot] %s %s: the fire is SPENT (MATRIX_FAIL: the one re-entry is used) - no re-post",
                        pid[0], occ)
            _SPENT[rk] = {"seen": now_m, "why": "MATRIX_FAIL: the one re-entry is used"}
            eng._timing_end(signal)
            return None, "", 0
        _bt = getattr(_st0, "built_at", None) if _st0 is not None else None
        if (_st0 is None or not getattr(_st0, "limit", None) or getattr(_st0, "book", None) is None
                or (_bt is not None and float(_bt) < float(_re["t"]))):
            logger.info("[oneshot] %s %s RE-ENTRY not posted - no staged row built on the bars after the MATRIX_FAIL; "
                        "the fire stays open", pid[0], occ)
            _NOQUOTE[rk] = {"why": "re-entry: no staged row after the MATRIX_FAIL", "occ": occ}
            return None, "", 0
        _mv = None                                              # the re-entry is outside the move's post ledger
    else:
        _mv = _move_of(rk, signal)                              # r205: the accepted move's posts (Runaway only)
    if _mv is not None and len(_mv["posts"]) >= ARMED_MAX_POSTS:
        logger.warning("[oneshot] %s %s: post %d refused - this move's %d posts are spent (MATRIX_FAIL)", pid[0], occ,
                       len(_mv["posts"]) + 1, ARMED_MAX_POSTS)
        _SPENT[rk] = {"seen": now_m, "why": "MATRIX_FAIL"}
        return None, "", 0
    _pbook = None                                               # r208 (ENTRY.11): a staged post's projected book
    staged = getattr(signal, "staged", None)                    # r205 (ARMED): the plan's price, worked out before
    if staged is not None and getattr(staged, "limit", None) and getattr(staged, "book", None) is not None:
        book, fwhy = staged.book, str(getattr(staged, "why", "") or "staged")
        now = time.time()
        limit, lwhy, scls = float(staged.limit), str(getattr(staged, "lwhy", "") or ""), "POST"
        _m0 = limit                                             # r208 (ENTRY.11): the live-ask cap, at the post
        _cl, _lb, _cap, _cwhy, _cms = _live_ask_cap(contract, staged, limit, live=True)   # r209: the live formula
        if _cl is None:
            _ask_cap_refused(eng, rk, signal, staged, _mv, occ, limit, _lb, _cwhy, now_m)
            return None, "", 0
        logger.info("[oneshot] %s ASK CAP: matrix %.2f (staged row), live %.2f / %.2f, limit %.2f (live formula), "
                    "capped %s (%s; read %.2f ms)",
                    occ, _m0, _lb.bid, _lb.ask, _cl, "yes" if _cap else "no", _cwhy, _cms)
        _pbook, book, limit = book, _lb, float(_cl)            # r208: the live book from here (the band: projected)
        lwhy = f"LIVE limit {_cl:.2f} (staged row {_m0:.2f}: {lwhy})"   # r209: the live price, the staged one beside it
        if _cap:
            lwhy = f"{lwhy}; CAPPED at the live ask {_cl:.2f} (matrix {_m0:.2f})"
    elif getattr(signal, "park_fallback", None) is not None:   # r247 (PARK.12): the ONE fallback, at the fresh ask
        staged = None
        _fb = signal.park_fallback
        book, fwhy = _fb.book, str(_fb.fwhy)
        now = time.time()
        limit, scls = float(book.ask), "POST"
        lwhy = f"FALLBACK at the fresh ask {float(book.ask):.2f} (quote age {float(_fb.age):.3f} s); {_fb.first}"
    else:
        staged = None
        book, fwhy = _lead_book(contract, pid[0])               # r205: the stream (r204's fire-time REST is gone)
        if book is None:
            logger.info("[oneshot] %s BUY not posted - no fresh quote (%s); the next tick may fire again", occ, fwhy)
            _NOQUOTE[rk] = {"why": fwhy, "occ": occ}           # r204 (LOG.8): enter() says it as a notice
            return None, "", 0
        now = time.time()
        limit, lwhy, scls = _LE.lead_limit(book, now, INSTRUMENT)   # r188 (LEAD.4): tape speed x quote width
    if scls == "SKIP":
        logger.warning("[oneshot] SKIP wide quote %s %s - no post, the fire is spent (no retry)", occ, lwhy)
        _SPENT[rk] = {"seen": now_m, "why": "ONE_SHOT_SKIP_WIDE"}
        eng._timing_end(signal)
        return None, "", 0
    if limit is None:
        logger.info("[oneshot] %s BUY not posted - %s", occ, lwhy)
        return None, "", 0
    if _re is not None:                                         # r219 (ENTRY.14): strictly better, or no post
        _ok, _rd = _reentry_better(_re, occ, limit)
        if not _ok:
            logger.info("[oneshot] %s %s RE-ENTRY not posted @ %.2f - %s; the fire stays open", pid[0], occ,
                        float(limit), _rd)
            _NOQUOTE[rk] = {"why": f"re-entry not better: {_rd}", "occ": occ}
            return None, "", 0
        lwhy = f"{lwhy}; RE-ENTRY after MATRIX_FAIL: {_rd}"
    if pid[0] in _LE.ASK_CAP_STRATEGIES:                       # r247 (PARK.12): the led price, never above the live ask
        _lim0 = float(limit)
        limit, _acap, _apx = _LE.ask_cap(book, limit)
        if _acap:
            lwhy = f"{lwhy}; {pid[0]} ASK CAP {float(limit):.2f} (the live ask {_apx:.2f}; led {_lim0:.2f})"
    from execution import ladder_registry as _lr
    key = _lr.intent_key((_PF.PAPER_KEY_PREFIX if eng.paper_trading else "") + occ, "open", "single")
    r = _SN(pid=pid, rk=rk, key=key, live=not eng.paper_trading, placed=None, oid="", limit=float(limit),
            contracts=int(contracts), sym=book.sym, occ=occ, contract=contract, signal=copy.copy(signal),
            t_post=None, last_ask=now_m, posted_m=now_m, ran_since=None, bid=book.bid, ask=book.ask, why=f"{fwhy}; {lwhy}",
            booking=None, session=None, account=None, post_fill=getattr(eng, "_post_fill_hook", None), rec=None)
    r.reentry = _re is not None                                 # r219: the one re-entry (no shots, no ledger)
    r.fallback = getattr(signal, "park_fallback", None) is not None   # r247: the one PARK fallback (never a third)
    if _mv is not None:                                         # r205: this move's post n (1..ARMED_MAX_POSTS)
        _st = staged or _SN()
        r.shots = list(getattr(_st, "shots", None) or []) or None   # the pre-staged follow-ups (rapid shots)
        _rb = _pbook if staged is not None else book            # r208: the backstop band stays the projected spread
        r.rest_s = shot_rest_s(_rb.bid, _rb.ask) if r.shots else None
        _mv["posts"].append({"n": len(_mv["posts"]) + 1, "t": time.time(), "occ": occ, "limit": float(limit),
                             "row_S": getattr(_st, "S", None), "m_star": getattr(_st, "m_star", None),
                             "ask_cap": getattr(_st, "ask_cap", None), "miss": None})
        r.shot_n = len(_mv["posts"])
    logger.info("[oneshot] %s BUY 1 order @ %.2f on %.2f / %.2f (%s; %s) - it rests until filled or not coming back%s",
                occ, limit, book.bid, book.ask, fwhy, lwhy,
                f" [post {r.shot_n} of {ARMED_MAX_POSTS} for this move]" if _mv is not None else "")
    if eng.paper_trading:
        r.t_post = time.time()
        r.oid = f"PAPER-{uuid.uuid4().hex[:8].upper()}"
        eng._timing_rung(signal, r.oid, limit, book.bid, book.ask)
        _RESTING[rk] = r
        if _re is not None:                                     # r219: the one re-entry is out
            _re["used"] = True
        out = _tend(eng, r, asked=True, judge=staged is None)  # r205: a staged post's first tend books only
        return (out[0], out[1], out[2]) if out is not None else (None, "", 0)
    _posting = False
    session = account = None
    try:
        session, account = get_session(), get_account()
        r.session, r.account = session, account
        ok, gwhy = _guard.clear_to_post(key, session, account)
        if not ok:
            logger.warning("[guard] single-leg %s not posted: %s", occ, gwhy)
            return None, "", 0
        need = float(limit) * int(contracts) * 100.0
        bok, bwhy = _bp.affordable(need, session, account, f"single-leg {occ}")
        if not bok:
            logger.warning("[bp] single-leg %s not posted: %s", occ, bwhy)
            return None, "", 0
        r.booking = eng._suspect_booking(signal, contracts, occ, key, pid)
        leg = Leg(instrument_type=InstrumentType.EQUITY_OPTION, symbol=occ, action=OrderAction.BUY_TO_OPEN,
                  quantity=contracts)
        order = NewOrder(time_in_force=OrderTimeInForce.DAY, order_type=OrderType.LIMIT,
                         price=Decimal(str(-float(limit))), legs=[leg])
        r.rec = {"key": key, "q": None, "lrung": None, "submit_at": None, "ack_at": None, "booking": r.booking,
                 "book": book}                                  # r191 (PRE.7): record only; quote read at the fate
        _posting = True
        r.rec["submit_at"] = _rec_wall()
        response = sdk_result(account.place_order(session, order, dry_run=False))
        _posting = False
        r.rec["ack_at"] = _rec_wall()
        if response.errors:
            logger.error(f"Order errors: {response.errors}")
            r.placed = getattr(response, "order", None)
            _oneshot_rec_fate(eng, r, outcome="REJECTED")      # r191 (PRE.7)
            return None, "", 0
        r.placed = response.order
        r.oid = str(getattr(r.placed, "id", "") or "")
        r.t_post = time.time()
        if not r.oid:
            logger.error("[oneshot] %s: no order id came back", occ)
            _oneshot_rec_fate(eng, r, outcome="UNCONFIRMED")   # r191 (PRE.7)
            return None, "", 0
        eng._timing_rung(signal, r.oid, limit, book.bid, book.ask)
        _PINS[pid] = {"contract": contract, "key": key, "seen": now_m}
        _RESTING[rk] = r
        if _re is not None:                                     # r219: the one re-entry is out
            _re["used"] = True
    except Exception as e:                                     # noqa: BLE001
        logger.error(f"Single-leg order failed: {e}")
        if r.rec is not None and r.rec.get("submit_at") is not None:   # r191 (PRE.7): record only, the post's fate
            if _posting:
                r.rec["ack_at"] = None
            _oneshot_rec_fate(eng, r, outcome="UNCONFIRMED")
        if _posting:
            eng._timing_rung(signal, None, limit, book.bid, book.ask)
            eng._timing_outcome(signal, _SN(detail=f"reply lost: {type(e).__name__}"))
            _guard.after_lost_post(key, [occ], session, account, "single-leg entry", e, booking=r.booking)
        return None, "", 0
    out = _tend(eng, r, asked=True, judge=staged is None)      # r205: a staged post's first tend books only
    return (out[0], out[1], out[2]) if out is not None else (None, "", 0)


def resting_block(paper: bool, rk=None) -> str:
    """r184 (LEAD.1): '' or why no other entry may post on this box - an entry order of another fire is resting."""
    for k, x in _RESTING.items():
        if k[0] == ("P" if paper else "L") and k != rk:
            return (f"a {k[1]} entry order is resting on this box ({x.occ} @ {x.limit:.2f}, posted "
                    f"{max(0.0, time.time() - (x.t_post or time.time())):.0f} s ago): one working entry per box")
    return ""


def resting_note(paper: bool, signal) -> str:
    """r197 (LOG.5; log only, REC-20261210-8) - '' or the line enter() logs when no fill came back because THIS fire's
    one-shot order is resting (_RESTING holds its pin on this side: paper / live). 12-10: r184's "Entry order failed"
    ERROR was logged on 7 of 7 entries although each order filled 0.19-1.31 s after its post and was booked by the
    tend. Reads _RESTING only: no broker call, no state change. Never raises ('' = the ERROR stays)."""
    try:
        pid = _pin_id(signal)
        r = _RESTING.get(("P" if paper else "L",) + pid)
        if r is None:
            return ""
        age = max(0.0, time.time() - (r.t_post or time.time()))
        return (f"[oneshot] {pid[0]} entry order RESTING - {r.occ} BUY {int(r.contracts)} @ {float(r.limit):.2f} "
                f"(order {r.oid or '?'}, posted {age:.1f} s ago); no fill yet, it is booked when it fills - "
                f"no position recorded until then")
    except Exception:                                          # noqa: BLE001
        return ""


def tending_note(paper: bool, signal) -> str:
    """r200 (LOG.7; log only, REC-20261214-2 (b)) - '' or what enter() logs IN PLACE OF "DIRECTIONAL ENTRY ... N
    contract(s)" when this fire's one-shot order is already resting (_RESTING holds its pin on this side): the re-ask
    tends that order and posts nothing new, so the line says so. Reads _RESTING only; never raises."""
    try:
        pid = _pin_id(signal)
        r = _RESTING.get(("P" if paper else "L",) + pid)
        if r is None:
            return ""
        age = max(0.0, time.time() - (r.t_post or time.time()))
        return (f"{pid[0]} tending the resting order - {r.occ} BUY {int(r.contracts)} @ {float(r.limit):.2f} "
                f"(order {r.oid or '?'}, posted {age:.1f} s ago); no new order")
    except Exception:                                          # noqa: BLE001
        return ""


def spent_note(paper: bool, signal) -> str:
    """r200 (LOG.7; log only, REC-20261214-2 (a)) - '' or the NOTICE enter() logs instead of the "Entry order failed"
    ERROR when this fire is SPENT (_SPENT holds its pin on this side: the one shot ran, died or was skipped, by design
    never re-posted). 12-14: SOFI / AMZN / SPX / GOOGL logged that ERROR on spent re-fires of paper entries. Reads
    _SPENT only; never raises ('' = the ERROR stays)."""
    try:
        pid = _pin_id(signal)
        sp = _SPENT.get(("P" if paper else "L",) + pid)
        if sp is None:
            return ""
        return (f"[oneshot] {pid[0]} no entry - the fire is SPENT ({sp.get('why', '?')}); one shot, no re-post - "
                f"no position recorded")
    except Exception:                                          # noqa: BLE001
        return ""


def fire_spent(strategy: str) -> str:
    """r247 (PARK.12) - '' or the reason a fire of `strategy` is SPENT on this box now (_SPENT holds a pin of that
    strategy, paper or live, seen within PIN_IDLE_S - the same idle rule _oneshot_entry applies, so an old pin (an
    earlier session's) is never read as today's: the one shot ran, died or was skipped - by design never re-posted).
    strategy/park_plan reads it to stop re-firing a spent PARK for the rest of the session. Reads _SPENT only; never
    raises."""
    try:
        now_m = time.monotonic()
        for k, v in list(_SPENT.items()):
            if (len(k) > 1 and k[1] == str(strategy or "") and isinstance(v, dict)
                    and now_m - float(v.get("seen", float("-inf"))) <= PIN_IDLE_S):
                return str(v.get("why") or "spent")
    except Exception:                                          # noqa: BLE001
        pass
    return ""


def noquote_note(paper: bool, signal) -> str:
    """r204 (LOG.8; log only, REC-20261216-5) - '' or the NOTICE enter() logs instead of the "Entry order failed" ERROR
    when THIS fire's one-shot returned without posting because no fresh quote came (_NOQUOTE holds its pin on this
    side; _oneshot_entry clears it at the top of every call and sets it only on that return). 12-16 UNH 09:41:05 logged
    the ERROR after "BUY not posted - no fresh quote". The note is consumed (popped from _NOQUOTE only): no broker call,
    no other state touched. Never raises ('' = the ERROR stays)."""
    try:
        pid = _pin_id(signal)
        nq = _NOQUOTE.pop(("P" if paper else "L",) + pid, None)
        if not isinstance(nq, dict):
            return ""
        return (f"[oneshot] {pid[0]} no entry - BUY not posted, no fresh quote ({nq.get('why') or '?'}); no order sent - "
                f"no position recorded; the next tick may fire again")
    except Exception:                                          # noqa: BLE001
        return ""


def _as_fire(signal, r) -> None:
    """Make `signal` the fire's own signal (its contract, strike, plan prices) so the booking names the order that
    filled, not a later re-pick. Never raises."""
    try:
        for k, v in vars(r.signal).items():
            setattr(signal, k, v)
    except Exception as exc:                                   # noqa: BLE001
        logger.warning("[oneshot] could not restore the fire's signal (%s) - booking on the asking one", exc)


def _end(eng, r, why: str, spent: bool) -> None:
    _RESTING.pop(r.rk, None)
    if r.live:
        _PINS.pop(r.pid, None)
    eng._walk_done(r.key)
    if spent:
        _SPENT[r.rk] = {"seen": time.monotonic(), "why": why}


def _paper_outcome(r, hit, t_end=None):
    if hit is not None:                                        # r186: fills at the triggering ask, capped at the limit
        px = _PF.fill_price("buy", r.limit, hit[1], hit[2])
        return _SN(filled=True, seconds=round(max(0.0, hit[0] - r.t_post), 3), fill_bid=hit[1], fill_ask=hit[2],
                   fill_price=px, detail=(f"paper strict fill @ {px:.2f} (limit {r.limit:.2f}; the market reached it: "
                                          f"{hit[1]:.2f} / {hit[2]:.2f})"), t_post=r.t_post)
    return _SN(filled=False, seconds=None, fill_bid=None, fill_ask=None, t_post=r.t_post,
               detail=f"not filled: cancelled after {float(t_end or time.time()) - r.t_post:.0f} s (paper strict fill)")


def _paper_record(r, outcome, reason=""):
    _PF.record("entry", "buy", r.limit, (r.bid, r.ask), r.why, outcome, 1, 0.0,
               strategy=str(getattr(r.signal, "strategy_name", "") or ""), option_symbol=r.occ, pricing="mark",
               order_id=r.oid, reason=reason)


def _ran(r) -> bool:
    """ONE_SHOT_GONE_RAN: the predicted mark (fresh book) more than RUNAWAY_PCT of premium above our limit - the price
    ran; a fill now could only be a late fill on its way back. An unreadable or stale book is not judged."""
    now = time.time()
    book = _LE.read_book(r.sym, INSTRUMENT, now)
    if book is None or not _LE.fresh(book, now)[0]:
        return False
    pred = _LE.predicted_mark(book, now)
    return bool(pred is not None and pred > r.limit * (1.0 + RUNAWAY_PCT) + 1e-9)


def _tend(eng, r, asked: bool, gone: str = "", judge: bool = True):
    """Read the resting order once; book a fill; cancel it when it is not coming back (gone = THESIS from
    tend_resting, else WINDOW / RAN judged here). (price, oid, qty) on a fill, None otherwise. r187 (LEAD.3):
    judge=False (the observer slice) reads and books only - no WINDOW / TIMEOUT / RAN judgement, no cancel."""
    sig = r.signal
    if r.live:
        st, f = _read_live_order(r.session, r.account, r.placed)
        if st == "filled" or (st == "dead" and f is not None and f.filled):
            eng._timing_outcome(sig, f)
            _oneshot_rec_fate(eng, r, f)                        # r191 (PRE.7): record only
            _end(eng, r, "filled", spent=False)
            logger.info("[oneshot] %s BUY @ %.2f FILLED %s @ %.2f, %.0f s after its post", r.occ, r.limit,
                        f.quantity, f.net_price, time.time() - r.t_post)
            return f.net_price, f.order_id or r.oid, f.quantity
        if st == "partial":                                    # book + protect the filled part NOW; cancel the rest
            logger.warning("[oneshot] %s BUY @ %.2f PARTIAL %s filled - cancelling the remainder and booking the "
                           "filled quantity at once (ONE_SHOT_PARTIAL)", r.occ, r.limit, f.quantity)
            return _cancel(eng, r, "PARTIAL")
        if st == "dead":
            _oneshot_rec_fate(eng, r, f, outcome=("REJECTED" if f is not None and "REJECTED" in str(f.detail).upper()
                                                  else None))   # r191 (PRE.7): record only
            if f is not None and f.working_order_id:
                _guard.after_failure(r.key, r.placed, r.session, r.account, "single-leg entry (fills unreadable)",
                                     booking=r.booking)
            _end(eng, r, f"the order died ({f.detail if f else '?'})", spent=True)
            logger.info("[oneshot] %s BUY @ %.2f ended by the broker (%s) - the fire is spent", r.occ, r.limit,
                        f.detail if f else "?")
            return None
    else:
        if getattr(r, "priors", None):                          # r211: an older shot's stored race first
            got = _settle_priors(eng, r, wait=False)
            if got is not None:
                return got
        if getattr(r, "priors", None):                          # r211: its window not stored yet - r's own fill waits
            _qs = []
        else:
            _qs = _PF.quotes_between(r.sym, r.t_post + _PF.POST_EPS_S, time.time())
        hit = _PF.first_touch("buy", r.limit, _qs)
        held, _rname, _rtext = _paper_mark_fill(r, _qs)         # r204 (ENTRY.9 D) mark-hold / r205b the shot lever
        if held is not None and (hit is None or held[0] < hit[0]):
            o = _SN(filled=True, seconds=round(max(0.0, held[0] - r.t_post), 3), fill_bid=held[1], fill_ask=held[2],
                    fill_price=float(r.limit), t_post=r.t_post,
                    detail=(f"paper {_rname} fill @ {r.limit:.2f} ({_rtext}: {held[1]:.2f} / {held[2]:.2f})"))
            hit = None
        else:
            o = None
        if hit is not None:
            o = _paper_outcome(r, hit)
        if o is not None:
            _paper_record(r, o)
            eng._timing_outcome(sig, _SN(filled=True, net_price=o.fill_price, order_id=r.oid, quantity=r.contracts,
                                         detail=o.detail, working_order_id=None, fill_ids=None))
            _end(eng, r, "filled", spent=False)
            logger.info("[PAPER oneshot] %s BUY filled @ %.2f (limit %.2f), %.1f s after its post (%s)", r.occ,
                        o.fill_price, r.limit, o.seconds, o.detail)
            return o.fill_price, r.oid, r.contracts
    if not judge:
        return None
    if not gone:
        ok, w = eng._window_open(getattr(sig, "strategy_name", ""))
        if not ok:
            gone = "WINDOW"
        elif r.t_post is not None and time.time() - r.t_post >= ONESHOT_MAX_REST_S:
            gone = "TIMEOUT"
        elif _ran(r):
            gone = "RAN"
    if not gone:
        return None
    return _cancel(eng, r, gone)


def _paper_race(r, t_end: float, wait: bool):
    """r211 (ENTRY.13) - the paper cancel race of r's window [post, t_end] (r205b's rule, unchanged): paper_fill.settle
    (wait: until the 2 s flush has stored the window, as before; no wait: what is stored now), and for a shot the
    MARK_TOUCH lever on the stored quotes. The filled outcome, or None. No pricing, no broker call. Never raises."""
    try:
        w = _SN(side="buy", posted=r.limit, t_post=r.t_post, t_cancel=t_end, sym=r.sym)
        ph = _PF.settle(w, time, wait=wait)
        if ph is None and PAPER_SHOT_FILL == "MARK_TOUCH" and _is_shot(r):   # r205b: the whole rest, to the cancel
            mt = _mark_touch(r, _PF.quotes_between(r.sym, r.t_post + _PF.POST_EPS_S, t_end))
            if mt is not None:
                return _SN(filled=True, seconds=round(max(0.0, mt[0] - r.t_post), 3), fill_bid=mt[1], fill_ask=mt[2],
                           fill_price=float(r.limit), t_post=r.t_post,
                           detail=(f"paper mark-touch fill @ {r.limit:.2f} (PAPER_SHOT_FILL MARK_TOUCH: the mark at or "
                                   f"under the limit on a quote: {mt[1]:.2f} / {mt[2]:.2f})"))
        if ph is not None:
            return _paper_outcome(r, (r.t_post + ph.seconds, ph.fill_bid, ph.fill_ask))
    except Exception:                                          # noqa: BLE001
        return None
    return None


def _settle_priors(eng, r, wait: bool):
    """r211 (ENTRY.13) - the cancelled shots before r (r.priors, oldest first) whose cancel race was decided on a partly
    stored window: once the flush has stored a window (or now, with wait), decide it. A quote that reached it -> THAT
    order filled in its cancel race (live: confirm_order_fill reads the fill and no newer shot is posted): its outcome is
    recorded, r and any newer prior are withdrawn as never posted, and (price, oid, qty) is returned for the booking.
    None -> its miss record is written; an undecided window (not stored yet, no wait) stays on r. Never raises."""
    try:
        pr = list(getattr(r, "priors", None) or [])
        while pr:
            p = pr[0]
            t_c = float(p.race_win.t_cancel)
            if not wait and _PF.flushed_through() < t_c:
                break
            pr.pop(0)
            r.priors = pr
            o = _paper_race(p, t_c, wait=wait)
            if o is None:
                _paper_record(p, _paper_outcome(p, None, t_c), reason=p.race_win.tag)
                continue
            _paper_record(p, o)
            r.priors = []
            try:                                                # the withdrawn shots' rungs leave the timing ledger
                t = _TIMING.get(eng._timing_key(p.signal))
                while t and t["events"] and t["events"][-1][1] != str(p.oid):
                    t["events"].pop()
            except Exception:                                  # noqa: BLE001
                pass
            eng._timing_outcome(p.signal, _SN(filled=True, net_price=o.fill_price, order_id=p.oid,
                                              quantity=p.contracts, detail=o.detail, working_order_id=None,
                                              fill_ids=None))
            mv = _MOVE_POSTS.get(r.rk)
            for e in ((mv or {}).get("posts") or []):
                if int(e.get("n") or 0) > int(getattr(p, "shot_n", 0) or 0):
                    e["withdrawn"] = f"shot {getattr(p, 'shot_n', '?')} filled in its cancel race"
            _end(eng, r, "filled", spent=False)
            logger.info("[PAPER oneshot] %s shot %s @ %.2f filled in its cancel race @ %.2f (%s; seen once the flush "
                        "stored its window)%s", p.occ, getattr(p, "shot_n", "?"), p.limit, o.fill_price, o.detail,
                        "" if r is p else f" - shot {getattr(r, 'shot_n', '?')} @ {r.limit:.2f} is withdrawn as never "
                                          f"posted")
            return o.fill_price, p.oid, p.contracts
    except Exception as exc:                                   # noqa: BLE001
        logger.error("[oneshot] %s prior shot race unreadable (%s: %s)", getattr(r, "occ", "?"), type(exc).__name__,
                     exc)
    return None


# r247 (PARK.12; the operator 2026-12-31: "If we miss on leading the mark, get a fresh millisecond quote while you're
# canceling the first order & bid the ask") - a PARK first order cancelled for RAN / TIMEOUT, its cancel confirmed with
# nothing filled and nothing working, posts ONE fallback BUY at the fresh ask (the stream's freshest quote under the
# stale-quote guard, else one REST snapshot), the same contracts, inside the CONT late window (signal.park_late_epoch);
# it rests and is judged like the first; when it ends unfilled the fire is SPENT - never a third order. A fill or a
# partial in the cancel race is booked and nothing else posts. Runaway never comes here.
FALLBACK_STRATEGIES = ("PARK",)
FALLBACK_ON = ("RAN", "TIMEOUT")


def _park_fallback(eng, r, tag: str):
    """r247 (PARK.12) - post the ONE fallback for r (its first order is cancelled, confirmed unfilled, not spent): the
    late window first, then the fresh quote (_lead_book: the stream under lead_entry.fresh; none -> one
    lead_entry.rest_quote snapshot), then _oneshot_entry with signal.park_fallback (limit = that quote's ask). Not posted
    for any reason -> the fire is SPENT (logged). Returns a fill's (price, oid, qty), else None. Never raises."""
    sig0 = r.signal
    why, book, fwhy = "", None, ""
    try:
        late = getattr(sig0, "park_late_epoch", None)
        if late is None:
            why = "no late-window deadline on the fire"
        elif time.time() > float(late):
            why = f"past the CONT late window ({time.time() - float(late):.0f} s after the trigger close + 180 s)"
        if not why:
            book, fwhy = _lead_book(r.contract, str(r.pid[0]))
            if book is None:
                q, lat = _LE.rest_quote(r.occ)
                if q is not None:
                    book = _LE.snapshot_book(None, r.sym, q[0], q[1], time.time())
                    fwhy = f"REST snapshot in {float(lat):.3f} s (stream: {fwhy})"
                else:
                    why = f"no fresh quote (stream: {fwhy}; REST: {lat})"
        if not why and time.time() > float(late):
            why = "past the CONT late window after the quote read"
        if not why:
            b, a = float(book.bid), float(book.ask)
            if a <= 0 or b < 0 or a < b:
                why = f"unusable quote {b:.2f} / {a:.2f}"
    except Exception as exc:                                   # noqa: BLE001
        why = f"fallback error {type(exc).__name__}: {exc}"
    if why:
        logger.info("[oneshot] %s FALLBACK not posted - %s; the fire is SPENT (one shot, no re-post)", r.occ, why)
        _SPENT[r.rk] = {"seen": time.monotonic(), "why": f"{tag}; FALLBACK not posted: {why}"}
        eng._timing_end(sig0)
        return None
    now = time.time()
    try:
        age = max(0.0, now - max(float(getattr(book, "q_rx", now) or now), float(getattr(book, "known", 0.0) or 0.0)))
    except (TypeError, ValueError):
        age = float("nan")
    sig = copy.copy(sig0)
    sig.park_fallback = _SN(book=book, fwhy=fwhy, age=age, first=f"FIRST led @ {r.limit:.2f} missed ({tag})")
    logger.info("[oneshot] %s FALLBACK @ the fresh ask %.2f on %.2f / %.2f (quote age %.3f s; %s) - %d contract(s), "
                "the one fallback", r.occ, float(book.ask), float(book.bid), float(book.ask), age, fwhy,
                int(r.contracts))
    hook = getattr(eng, "_post_fill_hook", None)
    eng._post_fill_hook = r.post_fill
    try:
        got = _oneshot_entry(eng, sig, int(r.contracts))
    except Exception as exc:                                   # noqa: BLE001
        logger.warning("[oneshot] %s FALLBACK failed: %s", r.occ, exc)
        got = None
    finally:
        eng._post_fill_hook = hook
    got = got if got is not None and got[0] is not None else None
    if got is None and _RESTING.get(r.rk) is None:
        if r.rk not in _SPENT:
            _SPENT[r.rk] = {"seen": time.monotonic(), "why": f"{tag}; FALLBACK not posted (refused at the post)"}
        eng._timing_end(sig0)
    return got


def _cancel(eng, r, gone: str, defer_miss: bool = False):
    """Cancel the resting order (ONE_SHOT_GONE_<gone>), resolve the race, spend the fire. r205c defer_miss (a rapid shot
    replacing r): the miss record and the quote path wait until the next shot is out (_owed_miss)."""
    sig = r.signal
    tag = f"ONE_SHOT_GONE_{gone}"
    t_end = time.time()
    path = "(written after the next shot)" if defer_miss else _quote_path(r.sym, r.t_post, t_end, r.limit)
    if r.live:
        fill = confirm_order_fill(r.session, r.account, r.placed, [(r.occ, 1, +1)],
                                  what=f"single-leg entry ({tag} {r.limit:.2f})", deadline_s=0.0,
                                  poll_s=SHOT_CANCEL_POLL_S if gone == "SHOT" else None)   # r211: no 2 s sleep
        eng._timing_outcome(sig, fill)
        _oneshot_rec_fate(eng, r, fill)                         # r191 (PRE.7): record only
        if fill.filled and fill.net_price is not None:
            _end(eng, r, "filled", spent=False)
            logger.info("[oneshot] %s %s: the cancel raced a fill - %s @ %.2f booked", r.occ, tag, fill.quantity,
                        fill.net_price)
            return fill.net_price, fill.order_id or r.oid, fill.quantity
        if fill.working_order_id:
            eng._page_if_working(fill, "single-leg entry")
            _guard.after_failure(r.key, r.placed, r.session, r.account, "single-leg entry (cancel unconfirmed)",
                                 booking=r.booking)
    else:
        if getattr(r, "priors", None) and not defer_miss:      # r211: an older shot's race first (the old wait)
            got = _settle_priors(eng, r, wait=True)
            if got is not None:
                return got
        o = _paper_race(r, t_end, wait=not defer_miss)          # r211: a SHOT cancel decides on what is stored now
        if o is not None:
            _paper_record(r, o)
            eng._timing_outcome(sig, _SN(filled=True, net_price=o.fill_price, order_id=r.oid, quantity=r.contracts,
                                         detail=o.detail, working_order_id=None, fill_ids=None))
            _end(eng, r, "filled", spent=False)
            logger.info("[PAPER oneshot] %s %s: filled in the cancel race @ %.2f (limit %.2f; %s)", r.occ, tag,
                        o.fill_price, r.limit, o.detail)
            return o.fill_price, r.oid, r.contracts
        if defer_miss:                                          # r211: the unstored tail is decided by the next shot
            r.race_win = _SN(t_cancel=t_end, tag=tag)
        else:
            _paper_record(r, _paper_outcome(r, None, t_end), reason=tag)
        eng._timing_outcome(sig, _SN(filled=False, net_price=None, order_id=r.oid, quantity=0, detail=tag,
                                     working_order_id=None, fill_ids=None))
    _fbk = (str(r.pid[0]) in FALLBACK_STRATEGIES and gone in FALLBACK_ON and not getattr(r, "fallback", False)
            and not getattr(r, "reentry", False)
            and not (r.live and fill.working_order_id))          # r247: only once the cancel is CONFIRMED unfilled
    if not defer_miss and not _fbk:                             # r240 (FILL.6): a rapid shot carries the walk's timing
        eng._timing_end(sig)                                    # r247: so does the PARK fallback (one walk, one ledger)
    if _fbk:                                                    # r247 (PARK.12): FIRST missed -> ONE fallback at the ask
        _end(eng, r, tag, spent=False)
        logger.info("[oneshot] %s FIRST led @ %.2f missed (%s, %.0f s after its post) -> cancel confirmed unfilled; "
                    "quote path: %s", r.occ, r.limit, tag, t_end - r.t_post, path)
        return _park_fallback(eng, r, tag)
    _fail = False
    _reent = bool(getattr(r, "reentry", False))                 # r219 (ENTRY.14): the one re-entry ended unfilled
    if gone in ("RAN", "SHOT") and str(r.pid[0]) == "RunawayContinuation" and not _reent:   # r205: outran the matrix
        mv = _MOVE_POSTS.get(r.rk)
        _fail = bool(mv is not None and mv["posts"] and len(mv["posts"]) >= ARMED_MAX_POSTS)
        if defer_miss and not _fail:
            r.miss_owed = t_end                                 # r205c: recorded after the next shot is out
        else:
            _record_miss(r, gone, t_end, _fail)
        if _fail:
            _note_matrix_fail(r.rk, mv["posts"], r.occ, r.limit)   # r219: NOT spent - one better-priced re-entry
    if _reent:
        spent = True                                            # r219: the re-entry was the last post of the day
        tag = tag + " RE-ENTRY"
    elif getattr(r, "fallback", False):
        spent = True                                            # r247: the fallback was the last order; no third
        tag = tag + " FALLBACK missed"
    else:
        spent = False if _fail else _spends(r, gone)            # r204 (ENTRY.9 C); r219: a 3rd miss no longer spends
    _end(eng, r, tag + (" MATRIX_FAIL" if _fail else ""), spent=spent)
    if _reent:
        _SPENT[r.rk] = {"seen": time.monotonic(), "why": "MATRIX_FAIL: the one re-entry is used"}
    why = getattr(r, "gone_why", "")
    logger.info("[oneshot] %s %s%s: BUY @ %.2f cancelled after %.0f s, %s; quote path: %s",
                r.occ, tag, f" ({why})" if why else "", r.limit, t_end - r.t_post,
                "never re-posted" if spent else ("the fire is NOT spent - ONE strictly better-priced re-entry may post"
                                                 if _fail else "the fire is NOT spent - the next fire may post again"),
                path)
    return None


_TEND_LOCK = threading.Lock()   # r187 (LEAD.3): one tend at a time; a nested / concurrent one skips (no double book)


def tend_resting(eng, fills_only: bool = False) -> list:
    """Every tick (main): each resting entry is read; a fill is BOOKED here (the TradeRecords returned, for the
    position manager); one the plan stopped asking for ASK_GRACE_S is cancelled ONE_SHOT_GONE_THESIS (or _WINDOW when
    its window has ended). r187 (LEAD.3) fills_only=True (every ~2 s observer slice): read and book only, no cancel
    judgement; a live order past ONESHOT_MAX_REST_S is left to the tick (no read). Nothing resting: no work.
    Never raises."""
    out = []
    if not _RESTING:
        return out
    if not _TEND_LOCK.acquire(blocking=False):
        return out
    try:
        return _tend_resting_locked(eng, fills_only, out)
    finally:
        _TEND_LOCK.release()


def _tend_resting_locked(eng, fills_only: bool, out: list) -> list:
    for pid, r in list(_RESTING.items()):
        if r.live == eng.paper_trading:
            continue
        if _RESTING.get(pid) is not r:                         # booked / cancelled since the snapshot: never twice
            continue
        try:
            gone = ""
            _th = _thesis_of(r)                                 # r205: the plan withdrew THIS order -> cancel now
            withdrawn = bool(_th is not None and _th.get("withdraw") and _th["age"] <= ASK_GRACE_S
                             and float(_th.get("t", 0.0)) >= float(getattr(r, "posted_m", 0.0) or 0.0))
            if withdrawn:
                gone = "WITHDRAWN"                              # cancelled now; NOT spent (_spends): the next close may fire
                r.gone_why = _th["why"]
            elif fills_only:
                if r.live and (r.t_post is None or time.time() - r.t_post >= ONESHOT_MAX_REST_S):
                    continue                                    # the tick's TIMEOUT owns it: no slice read
            elif time.monotonic() - r.last_ask > ASK_GRACE_S:
                ok, _w = eng._window_open(getattr(r.signal, "strategy_name", ""))
                th = _thesis_of(r) if ok else None               # r204 (ENTRY.9 B)
                if not ok:
                    gone = "WINDOW"
                elif th is None:
                    gone = "THESIS"                             # a plan with no thesis report: as before
                elif th["age"] > ASK_GRACE_S:
                    gone = "UNASKED"
                elif not th["ok"]:
                    gone = "THESIS"
                    r.gone_why = th["why"]
                elif not getattr(r, "held_noted", False):
                    r.held_noted = True
                    logger.info("[oneshot] %s BUY @ %.2f: the plan has not asked for %.0f s (a gate refused it) but "
                                "its thesis holds (%s) - the order keeps resting", r.occ, r.limit,
                                time.monotonic() - r.last_ask, th["why"])
            shot = bool(getattr(r, "shots", None) and r.t_post is not None and not gone)
            tested = None
            if shot and fills_only and r.live:                  # r205c: a live shot's broker read keeps its cadence
                tested = _shot_tested(r)
                due = tested is not None and int(getattr(r, "shot_n", 0) or 0) < ARMED_MAX_POSTS
                if not due and time.time() - float(getattr(r, "read_at", 0.0) or 0.0) < LIVE_SHOT_READ_S:
                    if tested is None:
                        _backstop_note(r)
                    continue
            if r.live:
                r.read_at = time.time()
            got = _tend(eng, r, asked=False, gone=gone, judge=(withdrawn or not fills_only))
            if (got is None or got[0] is None) and _RESTING.get(pid) is r and shot:
                if tested is None:
                    tested = _shot_tested(r)                    # r205c: a NEW quote that shows the shot missed
                if tested is not None and int(getattr(r, "shot_n", 0) or 0) < ARMED_MAX_POSTS:
                    got = _rapid_shot(eng, r, tested)           # the pre-staged follow-up, at once (no clock)
                elif tested is None:
                    _backstop_note(r)                           # untested: it keeps resting
            if got is not None and got[0] is not None and got[2] > 0:
                logger.info("[oneshot] %s resting entry filled - booked through the entry's own post-fill path", r.occ)
                rec = eng._book_fill(r.signal, float(got[0]), str(got[1] or ""), int(got[2]), int(r.contracts))
                if rec:
                    if r.post_fill is not None:                 # main._post_entry_fill: the immediate fill's own path
                        try:
                            r.post_fill(rec)
                            continue
                        except Exception as exc:               # noqa: BLE001
                            logger.critical("[oneshot] post-fill path failed for %s (%s: %s) - handing the record "
                                            "to the manager as a booked entry", r.occ, type(exc).__name__, exc)
                    out.append(rec)
        except Exception as exc:                               # noqa: BLE001
            logger.error("[oneshot] tend of %s failed (%s: %s) - read again next tick", pid, type(exc).__name__, exc,
                         exc_info=True)
    return out


def has_resting() -> bool:
    return bool(_RESTING)


EntryEngine._oneshot_entry = _oneshot_entry
EntryEngine.tend_resting = tend_resting


def freeze_contract(signal, paper_trading: bool = PAPER_TRADING) -> bool:
    """r133 D3 — A WALK IN FLIGHT KEEPS ITS CONTRACT. Runaway and the Hunt re-pick the strike every tick
    (gamma_leverage_pick over the live spot and run), and the walk key is the contract's, so a new strike
    started a fresh walk at the 25% opener and dropped the old one's ratchet. main._execute_entry_signal calls it
    before sizing: when this strategy (same side, same direction) has a walk posted inside PIN_IDLE_S and the signal names a
    different contract, the signal is put back on the walking one, re-quoted from the stream, so sizing, the
    order and the record all name it. True when it swapped. Paper never walks: a no-op there. Never raises."""
    if paper_trading:
        return False
    try:
        pid = _pin_id(signal)
        pin = _PINS.get(pid)
        if pin is None:
            return False
        if time.monotonic() - pin["seen"] > PIN_IDLE_S:
            _PINS.pop(pid, None)
            return False
        pc = pin["contract"]
        occ = str(getattr(pc, "symbol", "") or "")
        cur = str(getattr(getattr(signal, "contract", None), "symbol", "") or "")
        if not occ or cur == occ:
            return False
        q = EntryEngine._fresh_quote(pc)
        if q is None:
            _PINS.pop(pid, None)
            logger.warning("[ladder] D3 the walk on %s is abandoned - no fresh streamed quote for it; the "
                           "re-pick %s starts its own walk", occ, cur)
            return False
        b, a = q
        c = copy.copy(pc)
        c.bid, c.ask = b, a
        mark = (b + a) / 2.0 if b > 0 and a > 0 else (b or a)
        if hasattr(c, "mark"):
            c.mark = mark
        signal.contract = c
        signal.strike = getattr(c, "strike", getattr(signal, "strike", None))
        signal.expiry = getattr(c, "expiry", getattr(signal, "expiry", ""))
        signal.entry_premium = mark                        # r136 OGAP.3: OGAP sizes on this mark too
        logger.warning("[ladder] D3 %s re-picked %s mid-walk - the walk stays on %s (bid %.2f / ask %.2f); the "
                       "contract is frozen until it fills, its window ends or it goes idle %.0f s",
                       pid[0], cur, occ, b, a, PIN_IDLE_S)
        return True
    except Exception as exc:                               # noqa: BLE001
        logger.warning("[ladder] D3 freeze skipped (%s: %s)", type(exc).__name__, exc)
        return False


_entry_engine: Optional[EntryEngine] = None


def get_entry_engine(paper_trading: bool = PAPER_TRADING) -> EntryEngine:
    global _entry_engine
    if _entry_engine is None:
        _entry_engine = EntryEngine(paper_trading)
    return _entry_engine
