"""Benchmark evaluations with the current Claude model: one test paper first, then the rest as batches.

Uses the prompt, the schema and anthropic_request() from methods.qmd unchanged. The API key is read
from key/anthropic_key.txt (git-ignored).

    python scripts/run_claude_benchmark.py          show what is done and what is left; sends nothing
    python scripts/run_claude_benchmark.py --test   one paper as a direct call, about $0.70
    python scripts/run_claude_benchmark.py --all    all other papers in batches, about $0.35 each

This is Claude Opus 5.6 at high effort. Add --model claude-fable-5-2 for the most capable model, at
twice the price, or --effort max for more reasoning, at a price that the test paper shows. Each
combination is a run of its own, so give the same options with --test and --all.

A paper with a saved answer is never sent again. Batches run at half price and can take up to 24
hours. They are noted in batches.json: after a stop, --all collects them instead of paying twice.
There is no fallback model: a paper that Claude declines stays without an evaluation and is not sent
again, because a repeat is usually declined, and billed, again.
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict

ROOT = pathlib.Path(__file__).resolve().parents[1]
os.chdir(ROOT)  # methods.qmd and the run tracker use paths relative to the repository
sys.path.insert(0, str(ROOT))
import track_llm_run  # noqa: E402

MODELS = {  # name, and USD per million input and output tokens for direct calls; batches cost half
    "claude-opus-5-6": ("Claude Opus 5.6", 4.00, 20.00),
    "claude-fable-5-2": ("Claude Fable 5.2", 8.00, 40.00),
}
VERSION = "modular_v2"  # prompt version, as in the GPT-6.3 Astra runs
TEST_PAPER = "Angrist_et_al._2023"
BATCH_MB = 25  # PDFs per batch in MB, so that the upload gets through on a slow connection
POLL_SECONDS = float(os.getenv("UJ_POLL_SECONDS", "30"))
KEY_FILE = pathlib.Path("key/anthropic_key.txt")
RATINGS = ["overall", "claims_evidence", "methods", "advancing_knowledge", "logic_communication",
           "open_science", "global_relevance"]


def load_methods() -> Dict[str, Any]:
    """Run the prompt, schema and Claude chunks of methods.qmd and return what they define."""
    text = pathlib.Path("methods.qmd").read_text(encoding="utf-8")
    ns: Dict[str, Any] = {"os": os, "json": json, "time": time, "pathlib": pathlib, "Any": Any, "Dict": Dict}
    for code in re.findall(r"^```\{python\}\n(.*?)^```", text, re.S | re.M):
        label = re.search(r"#\| label: (\S+)", code)
        if label and (label[1] in ("schema-definition", "anthropic-eval") or label[1].startswith("prompt-")):
            exec(code, ns)
    return ns


def benchmark_papers() -> list:
    """The PDFs in git, so that other files in a local papers folder are never sent."""
    files = subprocess.run(["git", "ls-files", "papers/*.pdf"], capture_output=True, text=True, check=True)
    return sorted(pathlib.Path(f).stem for f in files.stdout.splitlines())


def version(effort: str) -> str:
    return VERSION if effort == "high" else f"{VERSION}_{effort}"


def find_run_dir(model: str, effort: str):
    found = sorted(pathlib.Path("results").glob(f"*_{model}_{version(effort)}"))
    return found[0] if found else None


def start_run(ns: Dict[str, Any], model: str, effort: str) -> pathlib.Path:
    """Create the run folder and its line in results/llm_runs_metadata.csv."""
    with contextlib.redirect_stdout(io.StringIO()):
        run_id = track_llm_run.start_run(
            model, version(effort), f"{MODELS[model][0]} with the unchanged methods.qmd prompt and schema",
            notes=f"Effort {effort}, adaptive thinking, native PDF; one paper as a direct call, the others in batches",
            prompt_source="methods.qmd:SYSTEM_PROMPT_COMBINED")
    run_dir = pathlib.Path("results") / run_id
    (run_dir / "system_prompt.txt").write_text(ns["SYSTEM_PROMPT_COMBINED"], encoding="utf-8")
    return run_dir


def write_json(path: pathlib.Path, data: Any) -> None:
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def saved(run_dir) -> Dict[str, Any]:
    """Saved answers by paper."""
    files = sorted(run_dir.glob("json/*.response.json")) if run_dir else []
    return {f.name[:-len(".response.json")]: json.loads(f.read_text(encoding="utf-8")) for f in files}


def cost(answer: Dict[str, Any]) -> float:
    usage = answer["usage"]
    price_in, price_out = next(m[1:] for name, m in MODELS.items() if answer["model"].startswith(name))
    price = (usage["input_tokens"] * price_in + usage["output_tokens"] * price_out) / 1e6
    return price if answer["sent_as"] == "direct call" else price / 2


def save(run_dir: pathlib.Path, paper: str, message: Any, sent_as: str) -> bool:
    """Keep every answer that was paid for. Only complete ones count as evaluations."""
    answer = message.to_dict()
    for block in answer["content"]:
        block.pop("signature", None)  # only needed to continue a conversation
    answer["sent_as"] = sent_as
    answer["output_text"] = "".join(b["text"] for b in answer["content"] if b["type"] == "text")
    problem = None if message.stop_reason == "end_turn" else f"stopped with {message.stop_reason}"
    if not problem:
        try:
            answer["parsed"] = json.loads(answer["output_text"])
            ratings = answer["parsed"]["metrics"]
            overall = ratings["overall"]
            odd = [k for k in RATINGS if not 0 <= ratings[k]["lower_bound"] <= ratings[k]["midpoint"] <= ratings[k]["upper_bound"] <= 100]
            odd += [k for k in ("tier_should", "tier_will") if not 0 <= ratings[k]["ci_lower"] <= ratings[k]["score"] <= ratings[k]["ci_upper"] <= 5]
        except (ValueError, KeyError, TypeError) as e:
            problem = f"not in the expected form ({e!r})"
    if problem:
        write_json(run_dir / "failed" / f"{paper}.{message.id}.json", answer)
        print(f"  {paper}: no evaluation, {problem} (${cost(answer):.2f})", flush=True)
        return False
    write_json(run_dir / "json" / f"{paper}.response.json", answer)
    print(f"  {paper}: overall {overall['midpoint']:g} ({overall['lower_bound']:g}-{overall['upper_bound']:g}), "
          f"${cost(answer):.2f}" + (f"; check the interval of {', '.join(odd)}" if odd else ""), flush=True)
    return True


def declined(run_dir) -> set:
    """Papers whose request was stopped by Claude's safety filter."""
    files = run_dir.glob("failed/*.json") if run_dir else []
    return {f.name.rsplit(".", 2)[0] for f in files
            if json.loads(f.read_text(encoding="utf-8"))["stop_reason"] == "refusal"}


def submit(client: Any, request: Callable, run_dir: pathlib.Path, batches: list, papers: list) -> None:
    """Send papers in batches of about BATCH_MB and note each batch as soon as it exists."""
    import anthropic

    while papers:
        group, size = [], 0
        while papers and (not group or size + os.path.getsize(f"papers/{papers[0]}.pdf") <= BATCH_MB * 1e6):
            size += os.path.getsize(f"papers/{papers[0]}.pdf")
            group.append(papers.pop(0))
        ids = {re.sub(r"[^A-Za-z0-9_-]", "-", p)[:64]: p for p in group}
        assert len(ids) == len(group)
        print(f"Sending {len(group)} papers ({size / 1e6:.0f} MB) ...", flush=True)
        requests = [{"custom_id": i, "params": request(p)} for i, p in ids.items()]
        try:
            # No automatic retry: a repeated request could create, and bill, the batch twice.
            batch = client.with_options(max_retries=0).messages.batches.create(requests=requests)
        except anthropic.APIConnectionError as e:
            sys.exit(f"The connection broke while sending ({e}). Look at platform.claude.com under Batches before you "
                     "run --all again. If this batch arrived there, cancel it first, or it is paid twice.")
        batches.append({"id": batch.id, "sent_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "papers": ids, "collected": False})
        write_json(run_dir / "batches.json", batches)


def collect(client: Any, run_dir: pathlib.Path, batches: list) -> None:
    """Wait for the open batches and save their answers."""
    import anthropic

    last_note = 0.0
    while waiting := [b for b in batches if not b["collected"]]:
        for b in waiting:
            try:
                if client.messages.batches.retrieve(b["id"]).processing_status != "ended":
                    continue
                items = list(client.messages.batches.results(b["id"]))
            except anthropic.APIConnectionError:
                continue  # offline, for example because the computer slept; try again in the next round
            for item in items:
                paper = b["papers"][item.custom_id]
                if item.result.type == "succeeded":
                    save(run_dir, paper, item.result.message, b["id"])
                else:
                    error = getattr(item.result, "error", None)
                    print(f"  {paper}: {item.result.type}, not billed {error.error.message if error else ''}", flush=True)
            b["collected"] = True
            write_json(run_dir / "batches.json", batches)
        if any(not b["collected"] for b in batches):
            if time.time() - last_note > 120:
                last_note = time.time()
                print(f"{datetime.now():%H:%M} waiting for {sum(not b['collected'] for b in batches)} batches. "
                      "Usually done within an hour. You can stop here with Ctrl-C and run the same command again later.", flush=True)
            time.sleep(POLL_SECONDS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--test", action="store_true", help=f"evaluate {TEST_PAPER} only")
    parser.add_argument("--all", action="store_true", help="evaluate all papers that have no answer yet")
    parser.add_argument("--model", choices=list(MODELS), default="claude-opus-5-6")
    parser.add_argument("--effort", choices=["high", "max"], default="high")
    args = parser.parse_args()

    papers, run_dir = benchmark_papers(), find_run_dir(args.model, args.effort)
    done = saved(run_dir)
    batches = json.loads((run_dir / "batches.json").read_text()) if run_dir and (run_dir / "batches.json").exists() else []
    waiting = {p for b in batches if not b["collected"] for p in b["papers"].values()}
    todo = [p for p in papers if p not in done and p not in waiting and p not in declined(run_dir)]
    print(f"{args.model}, {args.effort} effort: {len(done)} of {len(papers)} papers done, {len(waiting)} in a batch, {len(todo)} to send", flush=True)
    if not (args.test or args.all):
        return
    if not todo and not waiting:
        return print("Nothing left to do.")
    if args.test and TEST_PAPER in done:
        return print("The test paper is already done. Continue with --all.")
    if args.all and not done:
        sys.exit("Run --test first, to see that the key and the credits work.")

    if not KEY_FILE.exists():
        sys.exit(f"Save the API key in {KEY_FILE} first.")
    try:
        import anthropic
        if tuple(int(x) for x in anthropic.__version__.split(".")[:2]) < (0, 96):
            raise ImportError
    except ImportError:
        sys.exit("Please run first: pip install -U anthropic")
    ns = load_methods()
    client = ns["anthropic_client"]
    print(f"Using the key in {KEY_FILE} that ends in {client.api_key[-4:]}", flush=True)
    if run_dir is None:
        run_dir = start_run(ns, args.model, args.effort)
    elif ns["SYSTEM_PROMPT_COMBINED"] != (run_dir / "system_prompt.txt").read_text(encoding="utf-8"):
        sys.exit("The prompt in methods.qmd is no longer the one this run started with.")

    def request(paper: str) -> Dict[str, Any]:
        return ns["anthropic_request"](f"papers/{paper}.pdf", args.model, args.effort)

    try:
        if args.test:
            print(f"Evaluating {TEST_PAPER}, about a minute ...", flush=True)
            with client.messages.stream(**request(TEST_PAPER)) as stream:
                save(run_dir, TEST_PAPER, stream.get_final_message(), "direct call")
        else:
            submit(client, request, run_dir, batches, todo)
            collect(client, run_dir, batches)
    except anthropic.APIStatusError as e:
        sys.exit(f"The API refused the request ({e.status_code}): {e.message}")
    except anthropic.APIConnectionError as e:
        sys.exit(f"No connection to the API ({e}). Run the same command again.")
    except KeyboardInterrupt:
        sys.exit("\nStopped. Batches that were sent go on; the same command collects them.")

    done = saved(run_dir)
    failed = [json.loads(f.read_text(encoding="utf-8")) for f in run_dir.glob("failed/*.json")]
    total = sum(map(cost, list(done.values()) + failed))
    refused = sorted(declined(run_dir) - set(done))
    left = [p for p in papers if p not in done and p not in refused]
    print(f"\n{len(done)} of {len(papers)} papers done, ${total:.2f} in all. Saved in {run_dir}")
    if refused:
        print(f"Declined by Claude's safety filter: {', '.join(refused)}. Not sent again: a repeat is usually "
              "declined, and billed, again.")
    if not left:
        with contextlib.redirect_stdout(io.StringIO()):
            track_llm_run.complete_run(run_dir.name, sorted(done), f"Cost about {total:.2f} USD")
    elif args.all:
        print(f"Without an evaluation: {', '.join(left)}. The same command sends them once more.")


if __name__ == "__main__":
    main()
