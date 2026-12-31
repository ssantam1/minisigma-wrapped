# MiniSigma Wrapped 2026

A Spotify-Wrapped-style story built from the main MiniSigma instance's database,
scoped to **2026 only**. Nine full-screen segments, snap-scrolling, two interactive ones.

## Run

```bash
MINISIGMA_DB=/path/to/database.db python3 make_wrapped.py   # reads the DB read-only, writes index.html
```

Then open `index.html` in any browser. No server, no CDN, no build tools.

## Segments

1. **Cover** — animated counters: 7,215 upvotes vs 152 downvotes (97.9% up).
2. **The year in numbers** — interactive month chart (click a month for detail); the
   downvote surge: 22 in H1 → 130 in H2.
3. **The scoreboard** — 2026 IQ gains (score = likes − dislikes + 100) + lifetime leaders.
4. **Fans & haters** — killme.exe gave 1,577 upvotes; Mini_Sigma (the user) took 42 of
   the year's 152 downvotes; top bromances by mutual net.
5. **The grind** — lythywn posted 497 times; users active all 12 months; one guild
   supplied 93.4% of votes.
6. **Blackjack** — moonrise71 +3,310; ianwally21 −5,103 over 1,645 hands; phoenix_kojin
   lost 1,639 in just 5 hands; only March was profitable (+3,441).
7. **New & returning** — 12 debutants, wazudickson comeback (106 votes after a year away).
8. **Your card** — interactive: type a username → rank, IQ change, biggest fan/hater,
   best month, official title, downloadable PNG card.
9. **That's a wrap** — methodology.

## Notes

- Message **content is never read or shown** (privacy). Only usernames,
  counts and dates are published — no user, channel or guild IDs.
- No `<select>` elements (a lone `<select>` hangs the headless harness browser).
- Reveal is scroll-position-driven, not IntersectionObserver (IO doesn't fire headless).
- December covers 2026-01-01 → 2026-12-29 (snapshot date).
