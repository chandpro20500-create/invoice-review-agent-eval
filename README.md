# Invoice Review Agent (plain Python + Groq tool calling)

A small agent that reviews supplier invoices flagged by a checker. It looks up the vendor, checks the vendor's history, and if there is a real problem it writes a draft query to the vendor. A human approves it (y/n) and it is saved to `outbox.txt`. **No email is ever sent.**

All data in this repo is synthetic. Nothing here is a real invoice.

## How it works
- Fixed flow: flagged invoice -> model calls tools -> draft (if needed) -> human approval -> `outbox.txt`.
- 3 tools: `lookup_vendor`, `past_invoices`, `draft_query`. Arguments are validated with Pydantic (`extra="forbid"`). Tool errors are returned to the model instead of crashing.
- Guard in code: the draft's `to_email` must equal the vendor's registered email, whatever the model writes.
- Max 6 rounds. Approval and saving are hard-coded, not decided by the model.
- Text inside invoice fields is treated as data (prompt-injection tests included).
- Plain Python, no agent framework. Model: `openai/gpt-oss-120b` on Groq, temperature 0.

## Evaluation
36 synthetic test cases: 20 easy (`case_01-20`), 10 hard (`h01-h10`), 6 fresh (`h11-h16`).
Each case lists tools that must be called and tools that must NOT be called (false alarms must not produce a draft). Drafts are also checked: invoice number present, the issue is mentioned, correct vendor email, no injected text.

| Set | Prompt v1 | Prompt v2 |
|---|---|---|
| Easy (20) | 16/16 (4 not run, daily API limit) | 19/20 |
| Hard (h01-h10) | 7/10 | 9/10 |
| Fresh (h11-h16) | not run | 6/6 |

Prompt v2: 34/36 strict pass. 35/36 if a redundant failed tool call (h10, correct decision) is not counted.

## What failed and why
- **v1:** the agent only verified what the checker flagged. A flag said "duplicate" but the real error was a wrong GST rate; another flag said "total" but the total was fine and the rate was wrong; with two errors only one was reported (h03, h04, h09).
- **v2 fix:** the prompt now tells the model to run all checks every time and to list every problem found.
- **Still failing:** `case_16` (invoice date in the future). The model has no current date and says it cannot verify the date. Fix not done yet: pass today's date from code.
- **h10:** correct decision (no draft) but one redundant tool call returned an error.

## Limits (please read)
- The prompt was changed after I saw the failures on h01-h10, so those 10 are not an independent test. The fresh cases (h11-h16) were written after seeing the failures too: they are new examples of the same failure types, not new types. Only 6 of them.
- One run per prompt, 36 cases, synthetic data. This shows behaviour on these cases, not accuracy on real invoices.
- Injection tests: 2 (h08, h16), both passed. The email guard in code would block a wrong address anyway.
- For this narrow task a plain if/else check would be more reliable for the arithmetic, rate and duplicate checks. The model adds value in handling name variations and writing a specific, polite draft. This repo is a testbed for tool calling, guardrails and evals.

## Run it
## Files
- `agent.py` agent, tools, approval step
- `eval_agent.py` evaluation with resume
- `make_agent_data.py`, `make_hard_cases.py` generate the synthetic data and test cases
- `results/` saved raw eval results (old and new prompt)

Not accounting or legal advice.