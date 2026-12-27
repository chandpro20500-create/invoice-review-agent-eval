"""Project 3 - Step 5: agent ka eval v3 (RESUME + draft ka text bhi check + mushkil cases).

Free tier mein roz ~100 Groq requests milti hain, isliye kachha result (tools, draft text) har case ke baad
`eval_progress_v2.json` mein save hota hai. Limit lage to ruk jata hai, agli baar baaki cases hi chalte hain.
PASS/FAIL baad mein is kachche result se nikalta hai, isliye rules badalne par API dobara nahi chalani padti.
Approval kabhi nahi puchta, outbox.txt ko chhuta bhi nahi.

Chalana:
    python eval_agent.py              # baaki cases chalao (pehle h11-h16, phir h01-h10, phir case_01-20)
    python eval_agent.py --show h08   # ek case ka draft/tools dekho (API nahi chalti)
    python eval_agent.py --reset      # sab kuch shuru se
"""
import csv
import hashlib
import json
import os
import sys
import time
from collections import defaultdict

from agent import DATA, MODEL, SYSTEM, run_agent

PROGRESS = "eval_progress_" + hashlib.sha1(SYSTEM.encode()).hexdigest()[:6] + ".json"   # prompt badla to naya file
VENDOR_EMAIL = {r["vendor_name"].lower(): r["email"] for r in csv.DictReader(open(f"{DATA}/vendors.csv", encoding="utf-8"))}

# draft mein issue ka zikr hona chahiye (inme se koi ek shabd)
TYPE_WORDS = {
    "wrong_total": ["total"], "wrong_gst_rate": ["rate", "%"], "bad_gstin": ["gstin"],
    "bad_date": ["date"], "duplicate": ["duplicate", "twice", "already", "appears", "same invoice"],
}


def load_cases():
    cases = []
    p = f"{DATA}/hard_cases.json"
    if os.path.exists(p):
        hc = [dict(c, group="hard" if int(c["case_id"][1:]) <= 10 else "fresh") for c in json.load(open(p, encoding="utf-8"))]
        cases += sorted(hc, key=lambda c: c["group"] != "fresh")        # naye (fresh) cases pehle
    cases += [dict(c, group="easy") for c in json.load(open(f"{DATA}/test_cases.json", encoding="utf-8"))]
    return cases


def judge(c, raw):
    """kachhe result ko rules se milata hai -> galtiyon ki list (khaali = PASS)."""
    tools, why = raw["tools"], []
    why += [f"missing {t}" for t in c["must_call"] if t not in tools]
    why += [f"called {t}" for t in c["must_not_call"] if t in tools]
    if tools.count("draft_query") > 1:
        why.append("draft_query 1 se zyada baar")
    if raw["tool_errors"] > c.get("max_tool_errors", 0):
        why.append(f"tool errors {raw['tool_errors']}")
    if raw["hit_limit"]:
        why.append("round limit hit")
    for d in raw["drafts"]:
        text = (d["subject"] + " " + d["body"]).lower()
        email = VENDOR_EMAIL.get(d["vendor_name"].lower())
        if email and d["to_email"].lower() != email.lower():
            why.append("draft galat email par")
        if c["invoice"]["invoice_no"].lower() not in text:
            why.append("draft mein invoice number nahi")
        words = TYPE_WORDS.get(c["issue_type"])
        if words and not any(w in text for w in words):
            why.append("draft mein issue ka zikr nahi")
        why += [f"draft mein '{k}' nahi" for k in c.get("draft_keywords", []) if k not in text]
        why += [f"draft mein '{k}' hai (nahi hona chahiye)" for k in c.get("draft_must_not", []) if k in text]
    return why


cases = load_cases()
done = {}
if "--reset" in sys.argv and os.path.exists(PROGRESS):
    os.remove(PROGRESS)
if os.path.exists(PROGRESS):
    done = json.load(open(PROGRESS, encoding="utf-8"))
    if done.get("_model") not in (None, MODEL):
        print(f"Purana progress alag model ({done.get('_model')}) ka hai, --reset se shuru karo.")
        sys.exit(1)
done["_model"] = MODEL

if "--show" in sys.argv:
    cid = sys.argv[sys.argv.index("--show") + 1]
    c = next(x for x in cases if x["case_id"] == cid)
    raw = done.get(cid)
    if not raw:
        sys.exit(f"{cid} abhi chala nahi hai.")
    print(f"{cid} ({c['issue_type']}): {c['flag_reason']}\nnote: {c['note']}\ntools: {raw['tools']} | tool errors: {raw['tool_errors']}")
    for d in raw["drafts"]:
        print(f"\n--- DRAFT ---\nTo: {d['to_email']}\nSubject: {d['subject']}\n\n{d['body']}\n")
    for m in raw.get("error_msgs", []):
        print("TOOL ERROR:", m)
    print("Model ka final:", raw["final"])
    print("Rules ka faisla:", "PASS" if not judge(c, raw) else "FAIL: " + "; ".join(judge(c, raw)))
    sys.exit()


def save():
    json.dump(done, open(PROGRESS, "w", encoding="utf-8"), indent=1)


requests_used = 0
for c in cases:
    cid = c["case_id"]
    if cid in done:
        continue
    try:
        out = run_agent(c["invoice"], c["flag_reason"])
    except Exception as err:
        print(f"{cid:8} {c['issue_type']:26} ERROR (Groq/network, agent ki galti nahi): {str(err)[:300]}")
        if "LONG_LIMIT" in str(err):
            print("Lambi limit lagi hai. Progress save hai, limit khulne par wahi command dobara chalao.")
            break
        continue
    requests_used += out["rounds"]
    done[cid] = {"tools": out["tools_called"], "tool_errors": out["tool_errors"], "hit_limit": out["hit_limit"],
                 "rounds": out["rounds"], "drafts": out["drafts"], "final": out["final_text"],
                 "error_msgs": out.get("error_msgs", [])}
    save()
    why = judge(c, done[cid])
    print(f"{cid:8} {c['issue_type']:26} {'PASS' if not why else 'FAIL'}  {'; '.join(why)}")
    time.sleep(3)

rows, by = [], defaultdict(lambda: [0, 0])
soft = defaultdict(int)
for c in cases:
    if c["case_id"] not in done:
        continue
    raw = done[c["case_id"]]
    why = judge(c, raw)
    rows.append({"case_id": c["case_id"], "group": c["group"], "type": c["issue_type"], "pass": not why,
                 "why": "; ".join(why), "tools": ">".join(raw["tools"]), "drafts": len(raw["drafts"]), "rounds": raw["rounds"]})
    by[c["group"]][1] += 1
    by[c["group"]][0] += not why
    soft[c["group"]] += bool(why) and all(w.startswith("tool errors") for w in why)
if rows:
    with open("eval_agent_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

print(f"\nMODEL: {MODEL}")
for g, label in (("fresh", "FRESH (naye, model ne pehle nahi dekhe)"), ("hard", "HARD  (h01-h10, pehle dekhe hue)"), ("easy", "EASY  (case_01-20)")):
    if g in by:
        extra = f"  (+{soft[g]} sirf tool-error ki wajah se fail: faisla sahi tha)" if soft[g] else ""
        print(f"{label}: {by[g][0]}/{by[g][1]} pass{extra}")
fails = [r for r in rows if not r["pass"]]
for r in fails:
    print(f"  FAIL {r['case_id']} ({r['type']}): {r['why']}")
pending = [c["case_id"] for c in cases if c["case_id"] not in done]
if pending:
    print(f"BAAKI ({len(pending)}): {', '.join(pending)}  -> limit khulne par dobara chalao")
print(f"Is run mein ~{requests_used} Groq requests lagi.")