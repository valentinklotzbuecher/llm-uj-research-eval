"""Resumable runner: evaluates every papers/*.pdf that has no saved GPT-6.3 Astra response yet.

Uses the prompt, schema and evaluate_paper() from methods.qmd unchanged. Run from the repo root:
    $QUARTO_PYTHON results/20261224_gpt-6.3-astra_modular_v2_remaining49/run_evaluation.py [--dry-run]
Submitted job IDs are kept in pending_jobs.json so a restart collects them instead of paying twice.
Stops submitting when OpenAI credits run out or the budget (USD) is reached.
"""
import json, os, pathlib, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
BUDGET = float(os.getenv("UJ_BUDGET_USD", "25"))
os.environ["OPENAI_MODEL"] = "gpt-6.3-astra"
os.environ["UJ_RUN_ID"] = HERE.name
done = {f.name[:-len(".response.json")] for f in pathlib.Path("results").glob("20261224_gpt-6.3-astra_modular_v2_*/json/*.response.json")}
todo = sorted(p.stem for p in pathlib.Path("papers").glob("*.pdf") if p.stem not in done)
print(len(done), "done;", len(todo), "to do:", todo, flush=True)
if "--dry-run" in sys.argv or not todo:
    sys.exit()

chunks = {m[1]: c for c in re.findall(r"^```\{python\}\n(.*?)^```", open("methods.qmd").read(), re.S | re.M)
          if (m := re.search(r"#\| label: (\S+)", c))}
for name in ["llm-setup-all", "schema-definition", "prompt-role", "prompt-diagnostic", "prompt-percentile", "prompt-metrics",
             "prompt-uncertainty", "prompt-tiers", "prompt-validation", "prompt-assembly", "evaluate-paper-fn"]:
    exec(chunks[name], globals())

PENDING = HERE / "pending_jobs.json"
jobs = json.loads(PENDING.read_text()) if PENDING.exists() else {}
lock, stop, spent = threading.Lock(), threading.Event(), [0.0]

def one(p):
    if p not in jobs:
        if stop.is_set() or spent[0] >= BUDGET:
            return print("not submitted:", p, flush=True)
        with lock:
            get_file_id(f"papers/{p}.pdf", client)  # upload and cache one at a time
        rid = evaluate_paper(f"papers/{p}.pdf")["response_id"]
        with lock:
            jobs[p] = rid
            PENDING.write_text(json.dumps(jobs, indent=1))
    while (r := call_with_retries(lambda: client.responses.retrieve(jobs[p]))).status in ("queued", "in_progress"):
        time.sleep(5)
    with lock:
        if r.usage:
            spent[0] += (r.usage.input_tokens * 10 + r.usage.output_tokens * 40) / 1e6  # upper estimate
        if r.status == "completed":
            (HERE / "json" / f"{p}.response.json").write_text(json.dumps(_resp_as_dict(r), ensure_ascii=False))
        elif r.error and r.error.code == "credit_balance_exhausted":
            stop.set()
        jobs.pop(p)
        PENDING.write_text(json.dumps(jobs, indent=1))
        print(r.status, p, r.error or r.incomplete_details or "", f"~${spent[0]:.2f}", flush=True)

def safe(p):
    try:
        one(p)
    except Exception as e:
        print("error:", p, repr(e)[:300], flush=True)

with ThreadPoolExecutor(6) as ex:
    list(ex.map(safe, todo))
