#!/usr/bin/env python3
"""MiniSigma Wrapped 2026: a Spotify-Wrapped-style story from the MiniSigma DB.

Reads the SQLite database read-only and computes every insight from 2026
Reactions (joined through Messages) + Transactions. Emits a single
self-contained index.html. Message CONTENT is never included
(privacy); only usernames, counts and dates — no user IDs are emitted.
MiniSigma score = likes - dislikes + 100 (the "IQ" in nicknames).
"""
import html, json, os, sqlite3
from pathlib import Path

# Path to the MiniSigma SQLite DB — set MINISIGMA_DB, e.g.
#   MINISIGMA_DB=/path/to/database.db python3 make_wrapped.py
SRC = Path(os.environ.get("MINISIGMA_DB", Path.home() / "minisigma-database.db"))
OUT = Path(__file__).parent / "index.html"
con = sqlite3.connect(f"file:{SRC}?mode=ro", uri=True)
q = lambda s, *a: con.execute(s, a).fetchall()
U = dict((r[0], r[1]) for r in q("SELECT id, username FROM Users"))
BOT_ID = q("SELECT id FROM Users WHERE username='Mini_Sigma'")[0][0]  # the bot's own account
nm = lambda i: U.get(i, f"unknown:{i}")
R = "FROM Reactions r JOIN Messages m ON m.id=r.message_id WHERE r.timestamp>='2026-01-01'"
Y2026 = "timestamp>='2026-01-01'"

# ---------- totals ----------
up, dn = q(f"SELECT SUM(r.vote_type=1), SUM(r.vote_type=-1) {R}")[0]
totals = {"up": up, "down": dn, "total": up + dn,
          "up_pct": round(100 * up / (up + dn), 1),
          "voters": q(f"SELECT COUNT(DISTINCT r.voter_id) {R}")[0][0],
          "authors": q(f"SELECT COUNT(DISTINCT m.author_id) {R}")[0][0],
          "messages_voted": q(f"SELECT COUNT(DISTINCT r.message_id) {R}")[0][0],
          "messages_posted": q(f"SELECT COUNT(*) FROM Messages WHERE {Y2026}")[0][0],
          "down_h1": q("SELECT COUNT(*) FROM Reactions WHERE timestamp>='2026-01-01' AND timestamp<'2026-07-01' AND vote_type=-1")[0][0],
          "down_h2": q("SELECT COUNT(*) FROM Reactions WHERE timestamp>='2026-07-01' AND vote_type=-1")[0][0]}

monthly = {}
for y, m, vt, n in q("SELECT substr(timestamp,1,4), substr(timestamp,6,2), vote_type, COUNT(*) FROM Reactions WHERE timestamp>='2026-01-01' GROUP BY 1,2,3 ORDER BY 1,2"):
    monthly.setdefault(f"{y}-{m}", {"up": 0, "down": 0})[ "up" if vt == 1 else "down" ] = n
monthly = [{"month": k, **v, "total": v["up"] + v["down"]} for k, v in sorted(monthly.items())]

weekday = {d: {"up": 0, "down": 0} for d in range(7)}
for d, vt, n in q("SELECT CAST(strftime('%w', timestamp) AS INTEGER), vote_type, COUNT(*) FROM Reactions WHERE timestamp>='2026-01-01' GROUP BY 1,2"):
    weekday[d]["up" if vt == 1 else "down"] = n
peak_hour = q("SELECT CAST(strftime('%H', timestamp) AS INTEGER), COUNT(*) FROM Reactions WHERE timestamp>='2026-01-01' GROUP BY 1 ORDER BY 2 DESC LIMIT 1")[0]
busiest_day = q("SELECT date(timestamp), COUNT(*) FROM Reactions WHERE timestamp>='2026-01-01' GROUP BY 1 ORDER BY 2 DESC LIMIT 1")[0]

# ---------- per-user 2026 ----------
recv = {}
for aid, u, d in q(f"SELECT m.author_id, SUM(r.vote_type=1), SUM(r.vote_type=-1) {R} GROUP BY 1"):
    recv[aid] = {"up": u, "down": d, "net": u - d}
given = {}
for vid, u, d in q("SELECT voter_id, SUM(vote_type=1), SUM(vote_type=-1) FROM Reactions WHERE timestamp>='2026-01-01' GROUP BY 1"):
    given[vid] = {"up": u, "down": d, "net": u - d}
posted = dict((r[0], r[1]) for r in q("SELECT author_id, COUNT(*) FROM Messages WHERE timestamp>='2026-01-01' GROUP BY 1"))
months_active = {}
for aid, c in q(f"SELECT m.author_id, COUNT(DISTINCT substr(r.timestamp,1,7)) {R} GROUP BY 1"):
    months_active[aid] = c
best_month = {}
for aid, ym, u in q(f"SELECT m.author_id, substr(r.timestamp,1,7), SUM(r.vote_type=1) {R} GROUP BY 1,2 ORDER BY 3 DESC"):
    best_month.setdefault(aid, (ym, u))
pairs = {}
for t, a, u, d in q(f"SELECT m.author_id, r.voter_id, SUM(r.vote_type=1), SUM(r.vote_type=-1) {R} GROUP BY 1,2"):
    pairs[(t, a)] = {"up": u, "down": d, "net": u - d}
top_fan, top_hater = {}, {}
for (t, a), v in pairs.items():
    if v["up"] > top_fan.get(t, (0, None))[0]: top_fan[t] = (v["up"], a)
    if v["down"] > top_hater.get(t, (0, None))[0]: top_hater[t] = (v["down"], a)
lifetime = {r[0]: (r[1], r[2]) for r in q("SELECT id, upvotes, downvotes FROM Users")}

board = sorted(recv.items(), key=lambda kv: -kv[1]["net"])
rank = {aid: i + 1 for i, (aid, _) in enumerate(board)}
cards = []
for aid, v in recv.items():
    final_iq = 100 + lifetime[aid][0] - lifetime[aid][1] if aid in lifetime else None
    cards.append({"username": nm(aid), "defined": aid in lifetime, "is_bot": aid == BOT_ID,
                  "up": v["up"], "down": v["down"], "net": v["net"], "rank": rank[aid],
                  "given_up": given.get(aid, {}).get("up", 0), "given_down": given.get(aid, {}).get("down", 0),
                  "posted": posted.get(aid, 0), "months_active": months_active.get(aid, 0),
                  "best_month": best_month.get(aid, [None, 0])[0], "best_month_up": best_month.get(aid, [None, 0])[1],
                  "top_fan": nm(top_fan[aid][1]) if aid in top_fan else None, "top_fan_up": top_fan[aid][0] if aid in top_fan else 0,
                  "top_hater": nm(top_hater[aid][1]) if aid in top_hater else None, "top_hater_down": top_hater[aid][0] if aid in top_hater else 0,
                  "final_iq": final_iq,
                  "debutant": bool(q("SELECT 1 FROM Reactions r JOIN Messages m ON m.id=r.message_id WHERE m.author_id=? AND r.timestamp<'2026-01-01' LIMIT 1", aid) == [])})
cards.sort(key=lambda c: -c["net"])

# ---------- highlights ----------
def top_recv(key, n=10):
    return [{"username": nm(a), **v} for a, v in sorted(recv.items(), key=lambda kv: -kv[1][key])[:n]]
leaderboard = top_recv("net", 10)
final_iq_top = sorted(((nm(a), 100 + u - d) for a, (u, d) in lifetime.items()), key=lambda x: -x[1])[:6]
most_down = top_recv("down", 6)
divisive = sorted(({"username": nm(a), **v, "down_share": round(100 * v["down"] / (v["up"] + v["down"]), 1)}
                   for a, v in recv.items() if v["up"] + v["down"] >= 200), key=lambda x: -x["down_share"])[:5]
generous = [{"username": nm(a), **v} for a, v in sorted(given.items(), key=lambda kv: -kv[1]["up"])[:6]]
haters = [{"username": nm(a), **v} for a, v in sorted(given.items(), key=lambda kv: -kv[1]["down"])[:6]]
bromances = []
for (t, a), v in pairs.items():
    if (a, t) in pairs and t < a:
        rev = pairs[(a, t)]
        if v["net"] > 20 and rev["net"] > 20:
            bromances.append({"a": nm(a), "b": nm(t), "a_to_b": v, "b_to_a": rev, "combined": v["net"] + rev["net"]})
bromances.sort(key=lambda x: -x["combined"])
bromances = bromances[:4]
strongest = sorted(({"actor": nm(a), "target": nm(t), **v} for (t, a), v in pairs.items()), key=lambda x: -x["net"])[:5]
main_guild, main_share = q(f"SELECT m.guild_id, COUNT(*) {R} GROUP BY 1 ORDER BY 2 DESC LIMIT 1")[0]
main_guild_share = round(100 * main_share / totals["total"], 1)
debutants = [{"username": nm(r[0]), "first": r[1][:10]} for r in q(
    "SELECT m.author_id, MIN(r.timestamp) FROM Reactions r JOIN Messages m ON m.id=r.message_id GROUP BY 1 HAVING MIN(r.timestamp)>='2026-01-01' ORDER BY 2")]
comebacks = [{"username": nm(r[0]), "votes": r[1]} for r in q(f"""SELECT m.author_id, COUNT(*) FROM Reactions r JOIN Messages m ON m.id=r.message_id WHERE r.timestamp>='2026-01-01' GROUP BY 1 HAVING COUNT(*)>=10 AND m.author_id NOT IN (SELECT m2.author_id FROM Reactions r2 JOIN Messages m2 ON m2.id=r2.message_id WHERE r2.timestamp BETWEEN '2025-01-01' AND '2026-01-01') ORDER BY 2 DESC""")[:4]]
grinders = [{"username": nm(a), "posted": n} for a, n in sorted(posted.items(), key=lambda kv: -kv[1])[:6]]
all_year = [{"username": nm(a)} for (a,) in q(f"SELECT m.author_id {R} GROUP BY 1 HAVING COUNT(DISTINCT substr(r.timestamp,1,7))=12")]

# ---------- blackjack ----------
bj = {"players": q("SELECT COUNT(DISTINCT user_id) FROM Transactions WHERE timestamp>='2026-01-01'")[0][0],
      "hands": q("SELECT COUNT(*) FROM Transactions WHERE timestamp>='2026-01-01'")[0][0],
      "house_net": q("SELECT -SUM(amount) FROM Transactions WHERE timestamp>='2026-01-01'")[0][0]}
bj_rows = [{"username": nm(r[0]), "hands": r[1], "net": r[2], "best": r[3], "worst": r[4]}
           for r in q("SELECT user_id, COUNT(*), SUM(amount), MAX(amount), MIN(amount) FROM Transactions WHERE timestamp>='2026-01-01' GROUP BY 1")]
bj["winners"] = sorted(bj_rows, key=lambda x: -x["net"])[:5]
bj["losers"] = sorted(bj_rows, key=lambda x: x["net"])[:5]
bj["biggest_win"] = [{"username": nm(r[0]), "amount": r[1], "date": r[2][:10]} for r in q("SELECT user_id, amount, timestamp FROM Transactions WHERE timestamp>='2026-01-01' ORDER BY amount DESC LIMIT 3")]
bj["biggest_loss"] = [{"username": nm(r[0]), "amount": r[1], "date": r[2][:10]} for r in q("SELECT user_id, amount, timestamp FROM Transactions WHERE timestamp>='2026-01-01' ORDER BY amount LIMIT 3")]
bj["monthly"] = [{"month": r[0], "hands": r[1], "net": r[2]} for r in q("SELECT substr(timestamp,1,7), COUNT(*), SUM(amount) FROM Transactions WHERE timestamp>='2026-01-01' GROUP BY 1 ORDER BY 1")]

bot_downers = [{"username": nm(a), "down": v["down"]} for (t, a), v in pairs.items()
               if t == BOT_ID and a != BOT_ID and v["down"] > 0]
bot_downers.sort(key=lambda x: -x["down"])
bot_downers = bot_downers[:4]
data = {"totals": totals, "monthly": monthly, "weekday": weekday, "peak_hour": peak_hour,
        "busiest_day": busiest_day, "leaderboard": leaderboard, "final_iq_top": final_iq_top,
        "most_down": most_down, "divisive": divisive, "generous": generous, "haters": haters,
        "bot_down": recv[BOT_ID]["down"], "bot_down_share": round(100 * recv[BOT_ID]["down"] / totals["down"], 1),
        "bot_downers": bot_downers,
        "bromances": bromances, "strongest": strongest, "main_guild_share": main_guild_share,
        "debutants": debutants, "comebacks": comebacks, "grinders": grinders, "all_year": all_year,
        "bj": bj, "cards": cards}
print(json.dumps({k: data[k] for k in ["totals", "peak_hour", "busiest_day", "main_guild_share"]}, indent=1))
print("leaderboard:", [(c["username"], c["net"]) for c in leaderboard[:4]])
print("bromances:", [(b["a"], b["b"], b["combined"]) for b in bromances])
print("cards:", len(cards), "bj winners:", [(w["username"], w["net"]) for w in bj["winners"][:2]])

# ---------- page ----------
HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MiniSigma Wrapped 2026</title>
<meta name="description" content="MiniSigma Wrapped 2026 — a Spotify-Wrapped-style recap of the year: votes, scoreboard, fans &amp; haters, blackjack, and your card.">
<meta property="og:title" content="MiniSigma Wrapped 2026">
<meta property="og:description" content="A Spotify-Wrapped-style recap of the year: votes, scoreboard, fans &amp; haters, blackjack, and your card.">
<meta property="og:type" content="website">
<meta property="og:url" content="https://www.santamorena.us/minisigma-wrapped/">
<meta property="og:site_name" content="MiniSigma">
<meta property="og:image" content="https://www.santamorena.us/minisigma-wrapped/og-cover.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:type" content="image/png">
<meta property="og:image:alt" content="MiniSigma Wrapped 2026 — title page: 7,215 upvotes, 152 downvotes, 97.9% of votes up">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="MiniSigma Wrapped 2026">
<meta name="twitter:description" content="A Spotify-Wrapped-style recap of the year: votes, scoreboard, fans &amp; haters, blackjack, and your card.">
<meta name="twitter:image" content="https://www.santamorena.us/minisigma-wrapped/og-cover.png">
<meta name="theme-color" content="#0b0b10">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Crect width='100' height='100' rx='20' fill='%231ed760'/%3E%3Ctext x='50' y='70' font-size='62' text-anchor='middle' font-family='sans-serif' font-weight='900' fill='%230b0b10'%3EM%3C/text%3E%3C/svg%3E">
<style>
:root{--bg:#0b0b10;--ink:#f5f2ea;--mut:#b9b3a8;--green:#1ed760;--pink:#ff4d8d;--violet:#8b5cf6;--orange:#ff8a1e;--cyan:#22d3ee;--card:#16161f;--line:#2a2a38}
*{box-sizing:border-box} html{scroll-behavior:smooth}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
main{overflow-y:auto;overflow-x:hidden;height:100dvh}
section{min-height:100dvh;display:flex;flex-direction:column;justify-content:flex-start;padding:5vh 6vw 64px;position:relative}
h1,h2{font-weight:900;letter-spacing:-.03em;line-height:.95;margin:0}
h1{font-size:clamp(56px,11vw,150px)} h2{font-size:clamp(36px,5vw,64px)}
.kicker{font-weight:800;letter-spacing:.22em;text-transform:uppercase;color:var(--mut);font-size:14px;margin-bottom:18px}
.lede{font-size:clamp(18px,2.2vw,24px);color:#ddd8ce;max-width:720px;line-height:1.45}
.big{font-size:clamp(64px,12vw,170px);font-weight:900;letter-spacing:-.04em;line-height:1}
.row{display:flex;gap:18px;flex-wrap:wrap;align-items:flex-end}
.card{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:22px 24px}
.cover-stats{display:grid;grid-template-columns:repeat(3,minmax(150px,1fr));gap:56px;max-width:900px;min-width:0}
@media(max-width:640px){
  h1{font-size:clamp(38px,12vw,150px)} h2{font-size:clamp(30px,8.5vw,84px)}
  .lede{font-size:15px}
  .kicker{margin-bottom:10px}
  .cover-stats{grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
  .cover-stats>*{min-width:0}
  .stat b{font-size:clamp(20px,8vw,34px);white-space:nowrap;overflow:hidden;text-overflow:ellipsis} .stat span{font-size:11px;letter-spacing:.05em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .hint{right:12px;bottom:12px;font-size:11px;padding:7px 12px}
  .grid{grid-template-columns:1fr}
  ol.board li{padding:8px 0;font-size:17px}
  .card{padding:18px}
  .cstats .stat b.small{font-size:20px;white-space:normal}
  input{width:100%}
}
.stat b{display:block;font-size:clamp(34px,4.5vw,58px);font-weight:900;letter-spacing:-.02em}
.stat span{color:var(--mut);font-size:14px;text-transform:uppercase;letter-spacing:.12em;display:block}
ol.board{list-style:none;margin:0;padding:0;max-width:760px}
ol.board li{display:flex;align-items:baseline;gap:16px;padding:13px 0;border-bottom:1px solid var(--line);font-size:clamp(17px,2.2vw,24px)}
ol.board .rk{font-weight:900;width:2.2em;color:var(--mut)} ol.board .nm{font-weight:800;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis}
ol.board .net{font-weight:900} .bar{height:8px;border-radius:99px;background:var(--line);overflow:hidden;margin-top:6px}
.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--green),#7CFC9A)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;max-width:1100px}
.pair{display:flex;align-items:center;gap:14px}
.pair .vs{color:var(--mut)}
#deck,.scroll,ol.board{scrollbar-width:none;-ms-overflow-style:none}
#deck::-webkit-scrollbar,.scroll::-webkit-scrollbar,ol.board::-webkit-scrollbar{display:none}
.cstats{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}
.cstats .stat b.small{font-size:clamp(26px,3.4vw,36px);white-space:nowrap}
.pie-wrap{display:flex;align-items:center;justify-content:center;gap:20px;flex-wrap:wrap;text-align:center}
.pie-label{font-size:15px;line-height:1.5}
.dotkey{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:8px;vertical-align:middle}
.months{display:grid;grid-template-columns:repeat(12,1fr);gap:6px;max-width:900px;margin-top:12px}
.month{display:flex;flex-direction:column;align-items:center;gap:6px;cursor:pointer;background:none;border:none;padding:0;color:inherit}
.month .upzone{height:96px;width:100%;display:flex;align-items:flex-end}
.month .col{width:100%;border-radius:8px 8px 0 0;background:var(--green);min-height:3px;transition:filter .15s}
.month .axis{height:2px;width:100%;background:var(--line)}
.month .downzone{height:56px;width:100%;display:flex;align-items:flex-start}
.month .downcol{width:100%;border-radius:0 0 8px 8px;background:var(--pink);min-height:3px;transition:filter .15s}
.month span{font-size:12px;color:var(--mut);font-weight:700}
.month.on .col,.month.on .downcol{filter:brightness(1.35);outline:2px solid #fff;outline-offset:2px}
.chartcap{margin:0;font-size:13px;color:var(--mut)}
.chartcap i{display:inline-block;width:10px;height:10px;border-radius:3px;margin:0 6px 0 14px;vertical-align:-1px}
.halves{display:grid;grid-template-columns:1fr 1fr;gap:16px;max-width:960px}
.half{display:flex;flex-direction:column;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px 22px}
.half-head{display:flex;align-items:baseline;gap:14px}
.half-head b{font-size:clamp(40px,5vw,56px);font-weight:900;letter-spacing:-.02em;line-height:1}
.half-head span{color:var(--mut);font-size:15px;font-weight:700;letter-spacing:.08em;text-transform:uppercase}
.half-sub{display:flex;justify-content:space-between;flex-wrap:wrap;gap:4px 16px;border-top:1px solid var(--line);padding-top:12px;margin-top:auto;color:var(--mut);font-size:14px;line-height:1.45}
.half-sub .mult{color:var(--pink);font-weight:800}
.half-track{height:8px;border-radius:99px;background:var(--line);overflow:hidden}
.half-track i{display:block;height:100%;background:var(--pink);border-radius:99px}
.half-axis{display:flex;justify-content:space-between;font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut)}
.half.pink .half-head b{color:var(--pink)}
@media(max-width:640px){.month .upzone{height:96px}.month .downzone{height:52px}.halves{grid-template-columns:1fr}}
button{font:inherit;background:var(--green);color:#06130a;border:0;border-radius:99px;padding:13px 22px;font-weight:800;cursor:pointer;min-height:44px}
button.ghost{background:transparent;color:var(--ink);border:1px solid var(--line)}
input{font:inherit;padding:13px 16px;border-radius:99px;border:1px solid var(--line);background:#0e0e15;color:var(--ink);min-height:44px;width:min(420px,90vw)}
#results button{display:block;width:100%;text-align:left;background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:12px;margin-top:8px;padding:12px 16px}
#results button:hover{border-color:var(--green)}
.dots{position:fixed;right:18px;top:50%;transform:translateY(-50%);display:flex;flex-direction:column;gap:10px;z-index:10}
.dots button{width:24px;height:24px;min-height:0;padding:0;border-radius:50%;background:#44424e}
.dots button.on{background:var(--green)}
.hint{position:fixed;right:24px;bottom:18px;color:var(--mut);font-size:13px;z-index:10;letter-spacing:.1em;text-transform:uppercase;background:#0b0b10e6;padding:8px 16px;border-radius:99px;border:1px solid var(--line)}
.reveal{opacity:0;transform:translateY(24px);transition:opacity .7s ease,transform .7s ease}
.reveal.in{opacity:1;transform:none}
.g-green{background:radial-gradient(120% 90% at 85% 10%,#1ed76033,transparent 55%),linear-gradient(160deg,#0e2b18,#0b0b10 60%)}
.g-pink{background:radial-gradient(120% 90% at 10% 0%,#ff4d8d33,transparent 55%),linear-gradient(160deg,#2b0e1c,#0b0b10 60%)}
.g-violet{background:radial-gradient(120% 90% at 90% 0%,#8b5cf633,transparent 55%),linear-gradient(160deg,#1c1033,#0b0b10 60%)}
.g-orange{background:radial-gradient(120% 90% at 10% 0%,#ff8a1e33,transparent 55%),linear-gradient(160deg,#2b1a0e,#0b0b10 60%)}
.g-cyan{background:radial-gradient(120% 90% at 90% 10%,#22d3ee2e,transparent 55%),linear-gradient(160deg,#0e2430,#0b0b10 60%)}
.g-red{background:radial-gradient(120% 90% at 10% 0%,#ef44442e,transparent 55%),linear-gradient(160deg,#2b0e0e,#0b0b10 60%)}
.pos{color:var(--green)} .neg{color:#ff6b6b} .mut{color:var(--mut)}
.footnote{margin-top:28px;color:var(--mut);font-size:13px;max-width:720px;line-height:1.6}
@media(max-width:700px){.dots{display:none}}
@media(prefers-reduced-motion:reduce){.reveal{transition:none;opacity:1;transform:none}html{scroll-behavior:auto}}
/* --- Normalized spacing + unified user-list component --- */
h1{margin-bottom:20px} h2{margin-bottom:16px}
.kicker{margin-bottom:14px} .lede{margin:0 0 24px}
section .grid,.halves{margin-top:28px} #months{margin-top:18px}
#monthDetail{margin:12px 0 0} .cover-stats{margin-top:28px} section ol.board:not(.exp-rest){margin-top:24px}
.grid{max-width:1200px;gap:18px;align-items:stretch;flex:1;min-height:0}
.grid .card{display:flex;flex-direction:column;min-height:0}
.grid{max-width:960px;gap:18px;align-items:stretch}
.months,.halves{max-width:960px}
.card{padding:24px}
.card > b:first-child{display:block;font-size:19px;font-weight:800;margin-bottom:10px}
.card-intro{margin:0 0 6px;font-size:15px;line-height:1.5;color:var(--mut)}
.ulist{display:flex;flex-direction:column}
.exp-btn{margin-top:8px;padding:3px 10px;font-size:12px;min-height:32px;border-radius:8px}
ol.board.exp-rest + .exp-btn{width:100%;max-width:760px;align-self:flex-start}
.exp-rest{display:flex;flex-direction:column}
.exp-rest[hidden]{display:none}
.uitem{display:flex;align-items:baseline;gap:12px;padding:9px 0;border-bottom:1px solid var(--line);font-size:17px}
.uitem:last-child{border-bottom:0}
:has(> .exp-rest) > .ulist .uitem:last-child{border-bottom:1px solid var(--line)}
.uitem .unm{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600}
.uitem .uv{font-weight:900;white-space:nowrap}
.uitem .uu{color:var(--mut);font-weight:500;font-size:14px;white-space:nowrap}
/* --- Your card: fixed 720px design, scaled to fit (identical on all devices) --- */
#cardStage{position:relative;width:100%;max-width:720px;margin-top:20px;overflow:hidden}
#card{width:720px;flex:none;transform-origin:top left;padding:36px 40px 32px;border-radius:24px;
  background:radial-gradient(120% 90% at 85% 10%,#1ed76033,transparent 55%),#16161f;border:1px solid var(--line)}
#card .kicker{margin-bottom:14px}
#card h2{font-size:48px;line-height:1.02}
#card .ucard-title{font-size:24px;margin:16px 0 0}
#card .cstats{grid-template-columns:1fr 1fr;gap:18px;margin-top:28px}
#card .cstats .stat{background:#0e0e15;border:1px solid var(--line);border-radius:16px;padding:18px 20px}
#card .cstats .stat b{font-size:40px}
#card .cstats .stat b.small{font-size:28px;white-space:nowrap}
#card .cstats .stat span{font-size:13px}
#card .ucard-details{margin-top:26px;font-size:19px;line-height:1.7}
#cardActions{display:flex;gap:12px;flex-wrap:wrap;margin-top:16px}
#cardActions button{display:none}


/* --- Typography accents --- */
.kicker{display:flex;align-items:center;gap:12px}
.kicker::before{content:"";width:28px;height:2px;background:var(--green);border-radius:99px;flex:none}
.pos{background:linear-gradient(90deg,#1ed760,#7cfc9a);-webkit-background-clip:text;background-clip:text;color:transparent}

</style></head><body>
<main id="deck">
<section class="g-green">
  <p class="kicker reveal">Your year in likes &amp; dislikes</p>
  <h1 class="reveal">MiniSigma<br>Wrapped <span class="pos">2026</span></h1>
  <p class="lede reveal">7,367 votes. One very generous fan. And the bot itself got roasted.
  Scroll for your server's year — then find <b>your</b> card at the end.</p>
  <div class="cover-stats reveal">
    <div class="stat"><b data-count="__UP__">0</b><span>upvotes</span></div>
    <div class="stat"><b data-count="__DOWN__">0</b><span>downvotes</span></div>
    <div class="stat"><b>97.9%</b><span>of votes up</span></div>
  </div>
</section>

<section class="g-cyan">
  <p class="kicker reveal">01 · The year in numbers</p>
  <h2 class="reveal">Loved all year.<br>Roasted after June.</h2>
  <p class="lede reveal">Upvotes never moved: <b>3,643</b> in the first half, <b>3,572</b> in the second.
  Downvotes went <b>22 → 130</b>.</p>
  <p class="chartcap reveal"><i style="background:var(--green);margin-left:0"></i>upvotes above the line · <i style="background:var(--pink)"></i>downvotes below — own scale, so the surge shows</p>
  <div class="months reveal" id="months"></div>
  <p class="reveal"><button class="ghost" id="monthDetail">Tap a month above</button></p>
  <!-- Bar widths are the printed downvote shares on a 0–4% scale: 0.60/4 ≈ 15%, 3.51/4 ≈ 88%. -->
  <div class="halves reveal">
    <div class="half">
      <div class="half-head"><b>22</b><span>downvotes · Jan–Jun</span></div>
      <div class="half-sub"><span>0.6% downvote share</span><span>3,643 upvotes</span></div>
      <div class="half-track" aria-hidden="true"><i style="width:15%"></i></div>
      <div class="half-axis" aria-hidden="true"><span>0%</span><span>4%</span></div>
    </div>
    <div class="half pink">
      <div class="half-head"><b>130</b><span>downvotes · Jul–Dec</span></div>
      <div class="half-sub"><span>3.5% downvote share · <span class="mult">×5.9</span></span><span>3,572 upvotes</span></div>
      <div class="half-track" aria-hidden="true"><i style="width:88%"></i></div>
      <div class="half-axis" aria-hidden="true"><span>0%</span><span>4%</span></div>
    </div>
  </div>
</section>

<section class="g-violet">
  <p class="kicker reveal">02 · The scoreboard</p>
  <h2 class="reveal">2026's IQ<br>winners</h2>
  <p class="lede reveal">MiniSigma score = likes − dislikes + 100. These are the biggest 2026 gains.
  Final lifetime IQ: <b>lythywn 7,991</b>, oneeyedwaff 5,619, crossphase 5,437.</p>
  <ol class="board reveal" id="board"></ol>
</section>

<section class="g-pink">
  <p class="kicker reveal">03 · Fans &amp; haters</p>
  <h2 class="reveal">killme.exe gave.<br>The bot got roasted.</h2>
  <p class="lede reveal">One user handed out <b>1,577 upvotes</b> — more than anyone else received
  in some months. Meanwhile, the bot's <b>own posts</b> collected <b>42 downvotes</b> — over a quarter
  of every downvote cast in 2026. The server roasts MiniSigma itself.</p>
  <div class="grid reveal">
    <div class="card"><b>💙 Most generous</b><div id="generous" class="scroll"></div></div>
    <div class="card"><b>🤖 Downvotes on the bot</b><div id="mostDown" class="scroll"></div></div>
    <div class="card"><b>🤝 Bromances</b><div id="bromances" class="scroll"></div></div>
  </div>
</section>

<section class="g-orange">
  <p class="kicker reveal">04 · The grind</p>
  <h2 class="reveal">Post. Post. Post.</h2>
  <p class="lede reveal">lythywn has <b>497 posts in the record</b> — the most of anyone.
  Every message in this database received at least one vote (unvoted posts aren't stored),
  so this measures who stayed visible, not who posted most. And the single most-loved
  post netted just 11 votes — IQ here is built on volume, not virality.</p>
  <div class="grid reveal">
    <div class="card"><b>📈 Most voted posts</b><div id="grinders" class="scroll"></div></div>
    <div class="card"><b>📅 Active all 12 months</b><div id="allYear" class="scroll"></div></div>
    <div class="card"><b>🏠 Home base</b><div id="homeBase" class="pie-wrap"></div></div>
  </div>
</section>

<section class="g-red">
  <p class="kicker reveal">05 · Blackjack</p>
  <h2 class="reveal">moonrise71 robbed<br>the house.</h2>
  <p class="lede reveal">20 players, __BJ_HANDS__ hands, and the house kept <b>__BJ_HOUSE__ points</b> —
  except in March, when the players won <b>+3,441</b>. moonrise71's biggest hand was <b>+6,600</b>
  on 2026-03-02. ianwally21 played 1,645 hands to lose 5,103. Commitment is a strategy, apparently.</p>
  <div class="grid reveal">
    <div class="card"><b>🏆 Winners</b><div id="bjWin" class="scroll"></div></div>
    <div class="card"><b>💸 Losers</b><div id="bjLose" class="scroll"></div></div>
  </div>
</section>

<section class="g-cyan">
  <p class="kicker reveal">06 · New &amp; returning</p>
  <h2 class="reveal">12 debuts.<br>One comeback.</h2>
  <p class="lede reveal"><b>wazudickson</b> vanished for a year and returned in 2026 with 106 votes.
  Twelve people got their very first vote this year — merk3856 first, on 2026-01-20.</p>
  <div class="grid reveal">
    <div class="card"><b>🎉 First-ever votes</b><div id="debutants" class="scroll"></div></div>
    <div class="card"><b>🔁 Comebacks</b><div id="comebacks" class="scroll"></div></div>
  </div>
</section>

<section class="g-green" style="padding-bottom:48px">
  <p class="kicker reveal">07 · Your card</p>
  <h2 class="reveal">Find yourself.</h2>
  <p class="lede reveal">Type a username. Get your 2026 Wrapped card — rank, IQ change,
  your biggest fan, your best month, and your official title.</p>
  <div class="reveal">
    <input id="q" type="text" placeholder="e.g. lythywn" autocomplete="off" aria-label="Search a username">
    <div id="results"></div>
  </div>
  <div id="cardStage"><div class="card reveal" id="card" style="display:none"></div></div>
  <div id="cardActions" class="reveal"><button id="downloadBtn">⬇ Download PNG</button></div>
</section>

<section class="g-violet">
  <p class="kicker reveal">That's a wrap</p>
  <h2 class="reveal">See you<br>in 2027.</h2>
  <p class="lede reveal">That's the year: 7,367 votes, one very generous fan, one very expensive
  blackjack habit, and the bot itself taking a beating. lythywn is still on top of everyone.
  Who's moving up next year? We'll find out.</p>
  <p class="footnote">Counts only 2026 reactions (7,367 of 72,633 total), joined through message
  authors. Score = likes − dislikes + 100. The database stores only messages that received a vote.
  December runs through 2026-12-29.</p>
</section>
</main>
<nav class="dots" id="dots" aria-label="Sections"></nav>
<p class="hint">Scroll or use the arrow keys</p>
<script>
const D=__DATA__;
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const fmt=n=>n.toLocaleString('en-US');
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
// reveal + counters, driven by scroll position (IO is unreliable in headless)
const secs=$$('section');
function revealSection(s){
  s.querySelectorAll('.reveal').forEach(el=>{ el.classList.add('in'); });
  s.querySelectorAll('[data-count]').forEach(el=>{ if(el.dataset.done) return; el.dataset.done=1;
    const t=+el.dataset.count;
    if(document.hidden){ el.textContent=fmt(t); return; }  // throttled timers/rAF in unfocused windows: don't animate
    const t0=performance.now();
    const step=n=>{ const p=Math.min(1,(n-t0)/1200); el.textContent=fmt(Math.round(t*(1-Math.pow(1-p,3)))); if(p<1) requestAnimationFrame(step); };
    requestAnimationFrame(step); setTimeout(()=>{ el.textContent=fmt(t); }, 1400); });
}
function activeSection(){ let cur=secs[0];
  for(const s of secs){ if(s.getBoundingClientRect().top <= innerHeight*0.5) cur=s; }
  return cur; }
function syncActive(){
  secs.forEach(s=>{ const r=s.getBoundingClientRect();
    if(!s._revealed && r.top < innerHeight && r.bottom > 0){ s._revealed=true; revealSection(s); } });
  const s=activeSection();
  $$('#dots button').forEach((b,i)=>b.classList.toggle('on', secs[i]===s)); }
revealSection(secs[0]); secs[0]._revealed=true;
// IntersectionObserver is the primary reveal trigger: it fires on intersection,
// not on scroll events, so it works whether the window or #deck scrolls and
// regardless of scroll-event delivery in backgrounded/headless pages.
if('IntersectionObserver' in window){ const io=new IntersectionObserver(es=>{ es.forEach(e=>{
  if(e.isIntersecting && !e.target._revealed){ e.target._revealed=true; revealSection(e.target); } });
},{threshold:0.05, rootMargin:'0px 0px -5% 0px'}); secs.forEach(s=>io.observe(s)); }
if(matchMedia('(pointer:coarse)').matches){ document.querySelector('.hint').textContent='Swipe or scroll'; }
const onScroll=()=>syncActive(); // synchronous: rAF is throttled in backgrounded/headless pages
document.getElementById('deck').addEventListener('scroll', onScroll, {passive:true});
addEventListener('scroll', onScroll, {passive:true}); addEventListener('resize', onScroll);
setTimeout(syncActive, 300);
// Polling fallback: reveal anything scrolled into view even if scroll/IO
// callbacks are throttled or suppressed (background tabs, headless). Cheap:
// 9 bounding-box checks, each section reveals only once.
setInterval(syncActive, 200);
// dots + keyboard
const dots=$('#dots');
secs.forEach((s,i)=>{ const b=document.createElement('button'); b.setAttribute('aria-label','Section '+(i+1));
  b.onclick=()=>s.scrollIntoView(); dots.appendChild(b); });
syncActive();
addEventListener('keydown',e=>{ if(e.target.closest && e.target.closest('input')) return;
  const deckEl=document.getElementById('deck');
  if(e.key==='Home'){ e.preventDefault(); deckEl.scrollTo({top:0,behavior:'smooth'}); return; }
  if(e.key==='End'){ e.preventDefault(); deckEl.scrollTo({top:deckEl.scrollHeight,behavior:'smooth'}); return; }
  const i=secs.indexOf(document.elementFromPoint(innerWidth/2,innerHeight/2).closest('section'));
  if(e.key==='ArrowDown'||e.key==='ArrowRight') secs[Math.min(secs.length-1,i+1)].scrollIntoView();
  if(e.key==='ArrowUp'||e.key==='ArrowLeft') secs[Math.max(0,i-1)].scrollIntoView(); });
// scoreboard: top 5 shown, rest behind a Show more/less toggle
const maxNet=D.leaderboard[0].net;
const boardPairs=D.leaderboard.map((c,i)=>`<li><span class="rk">${i+1}</span><span class="nm">${esc(c.username)}</span>
  <span class="net pos">+${fmt(c.net)}</span></li><div class="bar"><i style="width:${Math.round(100*c.net/maxNet)}%"></i></div>`);
$('#board').innerHTML=boardPairs.slice(0,5).join('');
if(boardPairs.length>5){
  const wrap=document.createElement('ol'); wrap.className='board exp-rest'; wrap.hidden=true;
  wrap.innerHTML=boardPairs.slice(5).join(''); $('#board').after(wrap);
  const btn=document.createElement('button'); btn.className='ghost exp-btn'; btn.setAttribute('aria-expanded','false');
  btn.textContent=`Show more · ${boardPairs.length-5} more`; wrap.after(btn);
}
function uitem(name, val, unit){ return `<div class="uitem"><span class="unm">${esc(name)}</span><span class="uv">${val}</span>${unit?`<span class="uu">${unit}</span>`:''}</div>`; }
function ulist(intro, items){
  const shown=items.slice(0,5), rest=items.slice(5);
  return (intro?`<p class="card-intro">${intro}</p>`:'')+`<div class="ulist">${shown.join('')}</div>`
    + (rest.length?`<div class="exp-rest" hidden>${rest.join('')}</div><button class="ghost exp-btn" aria-expanded="false">Show more · ${rest.length} more</button>`:'');
}
// one delegated handler for every Show more/less button (cards + board)
document.addEventListener('click',e=>{
  if(!e.target.classList.contains('exp-btn')) return;
  const rest=e.target.previousElementSibling; const open=rest.hidden;
  rest.hidden=!open; e.target.setAttribute('aria-expanded', open);
  e.target.textContent = open ? 'Show less' : `Show more · ${rest.children.length} more`;
});
$('#generous').innerHTML=ulist('Upvotes handed out in 2026.', D.generous.map(c=>uitem(c.username, fmt(c.up))));
$('#mostDown').innerHTML=ulist(`Who downvoted the bot's posts — <b>${fmt(D.bot_down)}</b> in total, <b>${D.bot_down_share}%</b> of all downvotes in 2026.`, D.bot_downers.map(c=>uitem(c.username, fmt(c.down))));
$('#bromances').innerHTML=ulist('Net votes exchanged between the pair (upvotes − downvotes, both ways).', D.bromances.map(b=>uitem(`${b.a} ↔ ${b.b}`, '+'+fmt(b.combined))));
$('#grinders').innerHTML=ulist('Voted posts in the record.', D.grinders.map(g=>uitem(g.username, fmt(g.posted))));
$('#allYear').innerHTML=ulist(`<b>${D.all_year.length} users</b> got votes in every single month:`, D.all_year.map(u=>uitem(u.username, '12/12')));
$('#bjWin').innerHTML=ulist('Net points across all hands.', D.bj.winners.map(w=>uitem(w.username, '+'+fmt(w.net), `(${fmt(w.hands)} hands)`)));
$('#bjLose').innerHTML=ulist('Net points across all hands.', D.bj.losers.map(w=>uitem(w.username, fmt(w.net), `(${fmt(w.hands)} hands)`)));
$('#debutants').innerHTML=ulist('First-ever vote in 2026.', D.debutants.map(d=>uitem(d.username, d.first)));
$('#comebacks').innerHTML=ulist('Back after a year away.', D.comebacks.map(c=>uitem(c.username, fmt(c.votes), 'votes')));
const C=2*Math.PI*52, mainLen=C*D.main_guild_share/100;
$('#homeBase').innerHTML=`<svg viewBox="0 0 120 120" width="120" height="120" role="img" aria-label="${D.main_guild_share}% of votes in one guild">
  <circle cx="60" cy="60" r="52" fill="none" stroke="#2a2a38" stroke-width="16"/>
  <circle cx="60" cy="60" r="52" fill="none" stroke="#1ed760" stroke-width="16" stroke-dasharray="${mainLen.toFixed(1)} ${C.toFixed(1)}" transform="rotate(-90 60 60)"/>
  <text x="60" y="66" text-anchor="middle" fill="#f5f2ea" font-size="20" font-weight="900">${D.main_guild_share}%</text></svg>
  <p class="pie-label"><span class="dotkey" style="background:#1ed760"></span>One guild<br>
  <span class="dotkey" style="background:#2a2a38"></span>Every other guild combined (${(100-D.main_guild_share).toFixed(1)}%)</p>`;
// months chart (interactive)
const mBox=$('#months'), maxUp=Math.max(...D.monthly.map(m=>m.up)), maxDown=Math.max(...D.monthly.map(m=>m.down));
D.monthly.forEach((m,i)=>{
  const b=document.createElement('button'); b.className='month'; b.setAttribute('aria-label', m.month);
  b.innerHTML=`<div class="upzone"><div class="col" style="height:${Math.round(100*m.up/maxUp)}%"></div></div><div class="axis"></div><div class="downzone"><div class="downcol" style="height:${Math.round(100*m.down/maxDown)}%"></div></div><span>${m.month.slice(5)}</span>`;
  b.onclick=()=>{ $$('.month').forEach(x=>x.classList.remove('on')); b.classList.add('on');
    $('#monthDetail').textContent=`${m.month}: ${fmt(m.up)} up · ${fmt(m.down)} down · ${fmt(m.total)} votes`; };
  mBox.appendChild(b);
});
// pick your user (interactive)
const q=$('#q'), res=$('#results'), card=$('#card');
let current=null;
function titleFor(c){
  if(c.is_bot) return 'The Bot Itself';
  if(c.down>=20 && c.down/(c.up+c.down||1)>0.2) return 'Downvote Magnet';
  if(c.net>=1000) return 'Certified Icon';
  if(c.given_up>=1000) return 'Generous Soul';
  if(c.posted>=400) return 'The Grinder';
  if(c.debutant) return 'Fresh Face';
  if(c.net<0) return 'Walking Controversy';
  if(c.months_active>=12) return 'Iron Regular';
  return 'Steady Contributor';
}
q.addEventListener('input',()=>{
  const v=q.value.trim().toLowerCase(); res.innerHTML='';
  if(v.length<2) return;
  const matches=D.cards.filter(c=>c.username.toLowerCase().includes(v)).slice(0,6);
  if(!matches.length){ const p=document.createElement('p'); p.className='mut'; p.style.margin='10px 0 0';
    p.textContent=`No matches for “${q.value.trim()}”`; res.appendChild(p); return; }
  matches.forEach(c=>{
    const b=document.createElement('button'); b.textContent=`${c.username} — +${fmt(c.net)} IQ in 2026`;
    b.onclick=()=>showCard(c); res.appendChild(b); });
});
q.addEventListener('keydown',e=>{ if(e.key==='Enter'){ const f=res.querySelector('button'); if(f) f.click(); } });
function showCard(c){ current=c; res.innerHTML=''; q.value=c.username;
  const pct=Math.round(100*(1-(c.rank-1)/Math.max(1,D.cards.length-1)));
  card.style.display='block'; $$('#cardActions button').forEach(b=>b.style.display='inline-block');
  card.innerHTML=`<p class="kicker">Your 2026 Wrapped</p>
    <h2>${esc(c.username)}${c.is_bot?' <span style="font-size:22px" class="mut">🤖 the bot account</span>':''}</h2>
    <p class="ucard-title">🏆 <b>${titleFor(c)}</b></p>
    <div class="cstats">
      <div class="stat"><b class="${c.net>=0?'pos':'neg'}">${c.net>=0?'+':''}${fmt(c.net)}</b><span>IQ gained in 2026</span></div>
      <div class="stat"><b>#${c.rank}</b><span>of ${D.cards.length} voted users</span></div>
      <div class="stat"><b class="small">${fmt(c.up)} ↑ / ${fmt(c.down)} ↓</b><span>upvotes / downvotes</span></div>
      <div class="stat"><b>${fmt(c.posted)}</b><span>voted posts</span></div>
    </div>
    <p class="ucard-details">💙 Biggest fan: <b>${esc(c.top_fan||'—')}</b> (${fmt(c.top_fan_up)} up)<br>
    😈 Biggest hater: <b>${esc(c.top_hater||'—')}</b> (${fmt(c.top_hater_down)} down)<br>
    📈 Best month: <b>${c.best_month||'—'}</b> (${fmt(c.best_month_up)} up)<br>
    📅 Active ${c.months_active} of 12 months${c.final_iq!=null?` · 🧠 Lifetime IQ <b>${fmt(c.final_iq)}</b>`:''}</p>`;
  fitCard(); }
// Scale the fixed 720px card to the available width (same design, every device).
function fitCard(){ const stage=$('#cardStage'); if(!stage || card.style.display==='none') return;
  const s=Math.min(1, stage.clientWidth/720);
  card.style.transform=`scale(${s})`;
  stage.style.height=(card.offsetHeight*s)+'px'; }
addEventListener('resize', fitCard);

// --- Card image (canvas, 2x the fixed 720px design) ---
function drawCardImage(c){
  const S=2, W=720, H=880;
  const cv=document.createElement('canvas'); cv.width=W*S; cv.height=H*S;
  const x=cv.getContext('2d'); x.scale(S,S);
  const grad=x.createLinearGradient(0,0,W,H); grad.addColorStop(0,'#0e2b18'); grad.addColorStop(.6,'#0b0b10');
  x.fillStyle=grad; x.fillRect(0,0,W,H);
  x.beginPath(); x.roundRect(16,16,W-32,H-32,24); x.fillStyle='#16161f'; x.fill();
  x.strokeStyle='#2a2a38'; x.lineWidth=2; x.stroke();
  x.fillStyle='#1ed76033'; x.beginPath(); x.ellipse(620,40,260,170,0,0,Math.PI*2); x.fill();
  const P=56; let y=76;
  x.fillStyle='#b9b3a8'; x.font='800 20px system-ui, sans-serif'; x.textBaseline='alphabetic';
  x.fillText('Y O U R   2 0 2 6   W R A P P E D', P, y); y+=78;
  x.fillStyle='#f5f2ea'; let fs=64; x.font=`900 ${fs}px system-ui, sans-serif`;
  while(fs>30 && x.measureText(c.username).width > W-P*2-10){ fs-=4; x.font=`900 ${fs}px system-ui, sans-serif`; }
  x.fillText(c.username, P, y); y+=58;
  if(c.is_bot){ x.fillStyle='#b9b3a8'; x.font='600 24px system-ui, sans-serif'; x.fillText('🤖 the bot account', P, y); y+=44; }
  x.fillStyle='#f5f2ea'; x.font='700 30px system-ui, sans-serif';
  x.fillText('🏆  '+titleFor(c), P, y); y+=52;
  x.strokeStyle='#2a2a38'; x.beginPath(); x.moveTo(P,y); x.lineTo(W-P,y); x.stroke(); y+=36;
  const stats=[[(c.net>=0?'+':'')+fmt(c.net),'IQ gained in 2026',c.net>=0?'#1ed760':'#ff6b6b'],
               ['#'+c.rank,'of '+D.cards.length+' voted users','#f5f2ea'],
               [fmt(c.up)+' ↑ / '+fmt(c.down)+' ↓','upvotes / downvotes','#f5f2ea'],
               [fmt(c.posted),'voted posts','#f5f2ea']];
  const bw=(W-P*2-20)/2, bh=118;
  stats.forEach((s,i)=>{ const bx=P+(i%2)*(bw+20), by=y+Math.floor(i/2)*(bh+18);
    x.beginPath(); x.roundRect(bx,by,bw,bh,16); x.fillStyle='#0e0e15'; x.fill(); x.strokeStyle='#2a2a38'; x.stroke();
    x.fillStyle=s[3]||s[2]||'#f5f2ea'; x.font='900 38px system-ui, sans-serif'; x.fillText(s[0], bx+22, by+56);
    x.fillStyle='#b9b3a8'; x.font='700 16px system-ui, sans-serif';
    x.fillText(s[1].toUpperCase(), bx+22, by+92); });
  y+=bh*2+18+34;
  x.fillStyle='#ddd8ce'; x.font='400 25px system-ui, sans-serif';
  const lines=[`💙 Biggest fan: ${c.top_fan||'—'} (${fmt(c.top_fan_up)} up)`,
               `😈 Biggest hater: ${c.top_hater||'—'} (${fmt(c.top_hater_down)} down)`,
               `📈 Best month: ${c.best_month||'—'} (${fmt(c.best_month_up)} up)`,
               `📅 Active ${c.months_active} of 12 months`+(c.final_iq!=null?` · 🧠 Lifetime IQ ${fmt(c.final_iq)}`:'')];
  lines.forEach(l=>{ x.fillText(l, P, y); y+=42; });
  x.fillStyle='#b9b3a8'; x.font='600 18px system-ui, sans-serif';
  x.fillText('MiniSigma Wrapped 2026 · Score = likes − dislikes + 100', P, H-48);
  return cv;
}
function canvasBlob(cv){ return new Promise((res,rej)=>cv.toBlob(b=>b?res(b):rej(new Error('toBlob failed')),'image/png')); }
async function downloadCardImage(c){
  const blob=await canvasBlob(drawCardImage(c));
  const a=document.createElement('a'); a.href=URL.createObjectURL(blob);
  a.download=`minisigma-wrapped-${c.username.replace(/[^A-Za-z0-9_-]+/g,'_')}.png`;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href), 4000);
}
function flash(btn,msg){ const old=btn.textContent; btn.textContent=msg;
  setTimeout(()=>{ btn.textContent=old; }, 2400); }
$('#downloadBtn').onclick=async()=>{ if(!current) return; const b=$('#downloadBtn'); b.disabled=true;
  try{ await downloadCardImage(current); flash(b, '✓ Downloaded'); }
  catch(e){ flash(b, 'Download failed'); } b.disabled=false; };
</script></body></html>"""
html = (HTML.replace("__DATA__", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
        .replace("__UP__", str(totals["up"])).replace("__DOWN__", str(totals["down"]))
        .replace("__VOTERS__", str(totals["voters"])).replace("__AUTHORS__", str(totals["authors"]))
        .replace("__BUSIEST__", f"{busiest_day[0]} · {busiest_day[1]} votes")
        .replace("__HOUR__", f"{peak_hour[0]:02d}:00")
        .replace("__GUILD_SHARE__", str(main_guild_share))
        .replace("__BJ_HANDS__", f"{bj['hands']:,}").replace("__BJ_HOUSE__", f"{bj['house_net']:,}"))
OUT.write_text(html)
print("wrote", OUT, OUT.stat().st_size, "bytes")
