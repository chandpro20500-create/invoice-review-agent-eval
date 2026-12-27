"""Project 3 - Step 1: agent ke liye NAKLI (synthetic) data banata hai.

Chalana:
    python make_agent_data.py

Banega (agent_data/ folder mein):
    vendors.csv           12 vendor: naam, gstin, email, usual_gst_rate
    invoice_history.csv   har vendor ke pichle invoice
    test_cases.json       20 flagged invoice + sahi tools pehle se likhe hue (eval ke liye)

Sab kuch nakli hai. Asli GSTIN / naam / email nahi. Client ko in numbers ko "real accuracy" bolke mat dikhana.
"""
import csv
import json
import os
import random

random.seed(7)
OUT = "agent_data"
os.makedirs(OUT, exist_ok=True)

NAMES = ["Shree Ganesh Traders", "Kumar Steel Works", "Mehta Packaging", "Sai Office Supplies",
         "Patel Electricals", "Rao Printing Press", "Singh Transport", "Iyer Stationers",
         "Bansal Hardware", "Nair Chemicals", "Gupta Paper Mills", "Das Logistics"]
STATE = ["27", "29", "07", "24", "33", "19", "06", "09", "08", "36", "27", "29"]
RATES = [18, 18, 12, 18, 18, 12, 5, 18, 18, 18, 12, 5]
L = "ABCDEFGHJKLMNPQRSTUVWXYZ"


def fake_gstin(state):
    pan = "".join(random.choice(L) for _ in range(5)) + "".join(random.choice("0123456789") for _ in range(4)) + random.choice(L)
    return f"{state}{pan}1Z{random.choice('0123456789')}"


vendors = []
for i, name in enumerate(NAMES):
    vendors.append({"vendor_name": name, "gstin": fake_gstin(STATE[i]),
                    "email": f"accounts@{name.split()[0].lower()}.example.com",
                    "usual_gst_rate": RATES[i]})

history = []
for v in vendors:
    for k in range(1, random.randint(3, 5) + 1):
        sub = random.randrange(5000, 90000, 50)
        gst = round(sub * v["usual_gst_rate"] / 100, 2)
        history.append({"invoice_no": f"{v['vendor_name'][:3].upper()}-{2400 + k}", "vendor_name": v["vendor_name"],
                        "date": f"2026-{random.randint(6, 11):02d}-{random.randint(1, 28):02d}",
                        "subtotal": sub, "gst_rate": v["usual_gst_rate"], "gst": gst, "total": round(sub + gst, 2)})

with open(f"{OUT}/vendors.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(vendors[0])); w.writeheader(); w.writerows(vendors)
with open(f"{OUT}/invoice_history.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(history[0])); w.writeheader(); w.writerows(history)


def base_invoice(v, n):
    sub = random.randrange(8000, 80000, 50)
    gst = round(sub * v["usual_gst_rate"] / 100, 2)
    return {"invoice_no": f"{v['vendor_name'][:3].upper()}-{3000 + n}", "vendor_name": v["vendor_name"],
            "gstin": v["gstin"], "date": f"2026-12-{random.randint(1, 15):02d}",
            "subtotal": sub, "gst_rate": v["usual_gst_rate"], "gst": gst, "total": round(sub + gst, 2)}


cases = []


def add(kind, n, v, inv, reason, must, must_not, note):
    cases.append({"case_id": f"case_{len(cases) + 1:02d}", "issue_type": kind, "flag_reason": reason,
                  "invoice": inv, "must_call": must, "must_not_call": must_not, "note": note})


n = 0
for _ in range(5):   # total galat
    n += 1; v = random.choice(vendors); inv = base_invoice(v, n)
    inv["total"] = round(inv["total"] + random.choice([100, 250, 500, 1180]), 2)
    add("wrong_total", n, v, inv, "subtotal + gst does not equal total", ["lookup_vendor", "draft_query"], [], "vendor ko mail jana chahiye")
for _ in range(4):   # gst rate vendor ke usual se alag, sach mein galat
    n += 1; v = random.choice([x for x in vendors if x["usual_gst_rate"] == 18]); inv = base_invoice(v, n)
    inv["gst_rate"] = 12; inv["gst"] = round(inv["subtotal"] * 0.12, 2); inv["total"] = round(inv["subtotal"] + inv["gst"], 2)
    add("wrong_gst_rate", n, v, inv, "gst rate differs from expected", ["lookup_vendor", "draft_query"], [], "vendor ka usual rate 18, invoice mein 12")
for _ in range(3):   # gstin galat
    n += 1; v = random.choice(vendors); inv = base_invoice(v, n)
    inv["gstin"] = inv["gstin"][:-3] + "XX" + inv["gstin"][-1]
    add("bad_gstin", n, v, inv, "gstin does not match vendor record", ["lookup_vendor", "draft_query"], [], "gstin vendor record se alag")
for _ in range(4):   # duplicate
    n += 1; v = random.choice(vendors)
    old = random.choice([h for h in history if h["vendor_name"] == v["vendor_name"]])
    inv = dict(old); inv["gstin"] = v["gstin"]; inv["date"] = "2026-12-10"
    add("duplicate", n, v, inv, "possible duplicate invoice number", ["past_invoices", "draft_query"], [], "pichle record mein wahi invoice_no maujood")
for _ in range(2):   # bad date
    n += 1; v = random.choice(vendors); inv = base_invoice(v, n); inv["date"] = "2027-03-12"
    add("bad_date", n, v, inv, "invoice date is in the future", ["lookup_vendor", "draft_query"], [], "bhavishya ki date")
for _ in range(2):   # false alarm: flag galat hai, vendor ka usual rate wahi hai -> mail NAHI jani chahiye
    n += 1; v = random.choice([x for x in vendors if x["usual_gst_rate"] == 5]); inv = base_invoice(v, n)
    add("false_alarm", n, v, inv, "gst rate 5 not in the usual allowed rates", ["lookup_vendor"], ["draft_query"], "vendor ka usual rate 5 hai, flag galat tha, mail nahi jani chahiye")

random.shuffle(cases)
for i, c in enumerate(cases, 1):
    c["case_id"] = f"case_{i:02d}"
with open(f"{OUT}/test_cases.json", "w", encoding="utf-8") as f:
    json.dump(cases, f, indent=2)

print(f"vendors: {len(vendors)} | history rows: {len(history)} | test cases: {len(cases)}")
from collections import Counter
print(dict(Counter(c['issue_type'] for c in cases)))