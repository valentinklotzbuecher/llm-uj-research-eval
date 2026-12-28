"""Benchmark evaluations with GPT-6.2 Sol in Pro mode: one test paper first, then the others.

Same prompt, answer format, PDFs and effort (high) as in the runs with the other models. New are only
the Pro mode and a higher limit for the length of an answer, because Pro mode writes more.

Run it inside the llm-uj-research-eval folder. The API key is read from key/openai_key.txt (git-ignored).

    python sol_pro_run.py                     show what is done and what is left; sends nothing
    python sol_pro_run.py --test              one paper, and what the others would cost
    python sol_pro_run.py --all --limit 40    the others, as many as $40 in all allow by estimate

With --all, OpenAI may take up to 8 hours and charges 40% less. Once all papers are sent, the computer
does not have to stay on: stop with Ctrl-C and run the same command again later to collect the answers.
With --now they come as soon as possible, at the full price.

A paper that has an answer is not sent again. Jobs that were sent are noted in pending_jobs.json, so
that they are collected and not paid twice.
"""
import argparse
import contextlib
import io
import json
import math
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict

MODEL, MODE, EFFORT = "gpt-6.2-sol", "pro", "high"
NAME, VERSION = "gpt-6.2-sol-pro", "modular_v2"  # the prompt version is the one of the other new runs
USD_IN, USD_CACHED, USD_OUT = 2.00, 0.10, 10.00  # per million tokens; no paper is long enough for the higher rates
WINDOW, WINDOW_PRICE = "8h", 0.6  # OpenAI's discount for background jobs that may take 8 hours
MAX_TOKENS = 128000  # the model's maximum; methods.qmd has 12000, which GPT-5 Pro nearly reached
AT_ONCE = 8  # open jobs with --now
TEST_PAPER = "Angrist_et_al._2023"
ASTRA = "20261224_gpt-6.3-astra_modular_v2_*"
POLL_SECONDS = float(os.getenv("UJ_POLL_SECONDS", "20"))
KEY_FILE = pathlib.Path("key/openai_key.txt")
RATINGS = ["overall", "claims_evidence", "methods", "advancing_knowledge", "logic_communication",
           "open_science", "global_relevance"]
TIERS = ["tier_should", "tier_will"]


# ----- the papers and what is known about them

def benchmark_papers():
    """The PDFs in git, so that other files in a local papers folder are never sent."""
    files = subprocess.run(["git", "ls-files", "papers/*.pdf"], capture_output=True, text=True, check=True)
    return sorted(pathlib.Path(f).stem for f in files.stdout.splitlines())


def find_run_dir():
    found = sorted(pathlib.Path("results").glob(f"*_{NAME}_{VERSION}"))
    return found[0] if found else None


def read_json(path, otherwise=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else otherwise


def write_json(path, data):
    """Write to a second file first, so that a stop in between leaves no half-written one."""
    path.parent.mkdir(exist_ok=True)
    draft = path.with_name(path.name + ".tmp")
    draft.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(draft, path)


def saved(run_dir):
    """Evaluations by paper, and the answers that were no evaluation as (paper, answer)."""
    if not run_dir:
        return {}, []
    done = {f.name[:-len(".response.json")]: read_json(f) for f in sorted(run_dir.glob("json/*.response.json"))}
    return done, [(f.name.rsplit(".", 2)[0], read_json(f)) for f in sorted(run_dir.glob("failed/*.json"))]


def cost(answer):
    """USD, from the tokens that OpenAI reports."""
    usage = answer.get("usage") or {}
    cached = (usage.get("input_tokens_details") or {}).get("cached_tokens") or 0
    usd = ((usage.get("input_tokens", 0) - cached) * USD_IN + cached * USD_CACHED + usage.get("output_tokens", 0) * USD_OUT) / 1e6
    return usd * WINDOW_PRICE if answer["sent_as"] == WINDOW else usd


def full_price(answer):
    return cost(dict(answer, sent_as="at once"))


def paper_sizes():
    """Input tokens per paper in the GPT-6.3 Astra run, to estimate what the other papers cost."""
    sizes = {}
    for f in pathlib.Path("results").glob(f"{ASTRA}/json/*.response.json"):
        sizes[f.name[:-len(".response.json")]] = (read_json(f).get("usage") or {}).get("input_tokens") or 0
    return sizes


def estimate(papers, done):
    """Full price of these papers if they cost as much per input token as the finished ones."""
    sizes = paper_sizes()
    usual = sum(sizes.values()) / len(sizes) if sizes else 1

    def size(paper):
        return sizes.get(paper) or usual

    return sum(map(size, papers)) * sum(map(full_price, done.values())) / sum(map(size, done))


def enough(spent, rest):
    """A limit with a fifth to spare, in steps of $5."""
    return 5 * math.ceil((spent + rest) * 1.2 / 5)


# ----- one evaluation

def load_methods():
    """Run the prompt and schema chunks of methods.qmd and return the prompt and the answer format."""
    text = pathlib.Path("methods.qmd").read_text(encoding="utf-8")
    ns: Dict[str, Any] = {"os": os, "json": json, "pathlib": pathlib, "Any": Any, "Dict": Dict}
    for code in re.findall(r"^```\{python\}\n(.*?)^```", text, re.S | re.M):
        label = re.search(r"#\| label: (\S+)", code)
        if label and (label[1] == "schema-definition" or label[1].startswith("prompt-")):
            exec(code, ns)
    return ns["SYSTEM_PROMPT_COMBINED"], ns["TEXT_FORMAT_COMBINED"]


def request(prompt, answer_format, file_id, now):
    """The request of evaluate_paper() in methods.qmd, in Pro mode and with room for a longer answer."""
    body = dict(
        model=MODEL,
        text={"format": answer_format},
        input=[
            {"role": "system", "content": [{"type": "input_text", "text": prompt}]},
            {"role": "user", "content": [
                {"type": "input_file", "file_id": file_id},
                {"type": "input_text", "text": "Return STRICT JSON per schema. No extra text."}]},
        ],
        reasoning={"mode": MODE, "effort": EFFORT, "summary": "auto"},
        max_output_tokens=MAX_TOKENS,
        background=True,
        store=True,
    )
    if not now:
        body.update(service_tier="default", extra_body={"background_options": {"completion_window": WINDOW}})
    return body


def check(answer):
    """The overall rating of a complete evaluation, or a ValueError that says what is wrong."""
    if answer["status"] != "completed":
        why = (answer.get("error") or {}).get("message") or (answer.get("incomplete_details") or {}).get("reason") or ""
        raise ValueError(f"{answer['status']} {why}".strip())
    mode = (answer.get("reasoning") or {}).get("mode") or "an unknown"
    if mode != MODE:
        raise ValueError(f"answered in {mode} mode, not in {MODE} mode")
    message = next((item for item in answer["output"] if item["type"] == "message"), {"content": []})
    part = message["content"][0] if message["content"] else {}
    if part.get("type") == "refusal":
        raise ValueError("declined")
    try:
        ratings = json.loads(part.get("text", ""))["metrics"]
        good = all(0 <= ratings[k]["lower_bound"] <= ratings[k]["midpoint"] <= ratings[k]["upper_bound"] <= 100 for k in RATINGS)
        good &= all(0 <= ratings[k]["ci_lower"] <= ratings[k]["score"] <= ratings[k]["ci_upper"] <= 5 for k in TIERS)
    except (ValueError, KeyError, TypeError) as e:
        raise ValueError(f"not in the expected form ({e!r})")
    return "{midpoint:g} ({lower_bound:g}-{upper_bound:g})".format(**ratings["overall"]) + ("" if good else ", check its intervals")


def save(run_dir, paper, job, answer):
    """Keep every answer. Only complete ones count as evaluations."""
    answer["sent_as"] = job["sent_as"]
    usage = answer.get("usage") or {}
    seconds = (answer.get("completed_at") or 0) - (answer.get("created_at") or 0)
    details = f"${cost(answer):.2f}, {usage.get('input_tokens', 0):,} tokens in, {usage.get('output_tokens', 0):,} out"
    details += f", {seconds / 60:.0f} minutes" if seconds > 0 else ""
    try:
        overall = check(answer)
    except ValueError as e:
        write_json(run_dir / "failed" / f"{paper}.{answer['id']}.json", dict(answer, problem=str(e)))
        return print(f"  {paper}: no evaluation, {e} ({details})", flush=True)
    write_json(run_dir / "json" / f"{paper}.response.json", answer)
    print(f"  {paper}: overall {overall}, {details}", flush=True)


# ----- sending and collecting

@contextlib.contextmanager
def without_interruption():
    """Hold back Ctrl-C while a paper is being sent, so that its job is always noted."""
    pressed = []

    def later(*_):
        pressed.append(True)
        print("\nStopping as soon as this paper is sent ...", flush=True)

    before = signal.signal(signal.SIGINT, later)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, before)
    if pressed:
        raise KeyboardInterrupt


class Run:
    def __init__(self, client, run_dir, now):
        self.client, self.dir, self.now = client, run_dir, now
        self.prompt, self.answer_format = load_methods()
        self.files, self.busy, self.unknown = {}, 0, set()
        self.jobs = read_json(run_dir / "pending_jobs.json", {})

    def waiting(self):
        """Papers whose answers are still to come."""
        return [paper for paper in self.jobs if paper not in self.unknown]

    def note_jobs(self):
        write_json(self.dir / "pending_jobs.json", self.jobs)

    def send(self, paper):
        """Start one background job. False if OpenAI is too busy to take it now."""
        import openai

        if paper not in self.files:
            with open(f"papers/{paper}.pdf", "rb") as f:
                uploaded = self.client.files.with_raw_response.create(file=f, purpose="assistants").http_response.json()
            self.files[paper] = uploaded["id"]
        try:
            with without_interruption():
                # No automatic retry: a repeated request could start, and bill, the job twice
                job = self.client.with_options(max_retries=0).responses.with_raw_response.create(
                    **request(self.prompt, self.answer_format, self.files[paper], self.now)).http_response.json()
                self.jobs[paper] = {"id": job["id"], "sent_as": "at once" if self.now else WINDOW,
                                    "sent_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
                self.note_jobs()
        except openai.APIConnectionError as e:
            sys.exit(f"The connection broke while sending {paper} ({e}).\nRun the same command again. If this paper did "
                     "arrive at OpenAI, it is paid twice; all others are only collected.")
        except openai.APIStatusError as e:
            out_of_credits = re.search("credit|quota|billing", str(e), re.I)
            if ((e.status_code == 429 and not out_of_credits) or e.status_code >= 500) and (self.waiting() or self.busy < 15):
                self.busy += 1
                if self.busy == 1:
                    print(f"  OpenAI takes no more papers at the moment, trying again every minute ({e.message})", flush=True)
                return False
            raise
        self.busy = 0
        return True

    def collect(self):
        """Save the answers that are ready."""
        import openai

        for paper in self.waiting():
            job = self.jobs[paper]
            try:
                answer = self.client.responses.with_raw_response.retrieve(job["id"]).http_response.json()
            except openai.APIConnectionError:
                return  # offline, for example because the computer slept; try again in the next round
            except openai.APIStatusError as e:
                if e.status_code == 404:
                    self.unknown.add(paper)
                    continue
                if e.status_code == 429 or e.status_code >= 500:
                    return
                raise
            if answer["status"] not in ("queued", "in_progress"):
                save(self.dir, paper, job, answer)
                del self.jobs[paper]
                self.note_jobs()

    def fits(self, paper, limit):
        """Would the whole run stay within the limit with this paper too?"""
        if limit is None:
            return True
        done, failed = saved(self.dir)
        spent = sum(map(cost, list(done.values()) + [answer for _, answer in failed]))
        return spent + estimate(list(self.jobs) + [paper], done) * (1 if self.now else WINDOW_PRICE) <= limit

    def finish(self, papers, limit):
        """Send the papers, as far as the limit allows, and wait for all answers."""
        papers, last_note, next_try = list(papers), time.time(), 0.0
        while True:
            busy = time.time() < next_try
            while papers and not busy and self.fits(papers[0], limit) and not (self.now and len(self.waiting()) >= AT_ONCE):
                if self.send(papers[0]):
                    papers.pop(0)
                    print(f"  At OpenAI: {len(self.waiting())}, to send: {len(papers)}  ", end="\r", flush=True)
                else:
                    busy, next_try = True, time.time() + 3 * POLL_SECONDS
            if not self.waiting() and not busy:
                return  # all answers are here, and nothing is left or the limit allows no more
            self.collect()
            if self.waiting() and time.time() - last_note > (300 if self.now else 1800):
                last_note = time.time()
                print(f"{datetime.now():%H:%M} waiting for {len(self.waiting())} papers. You can stop here with Ctrl-C and "
                      "run the same command again later.", flush=True)
            if self.waiting() or busy:
                time.sleep(POLL_SECONDS)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--test", action="store_true", help=f"evaluate {TEST_PAPER} only")
    parser.add_argument("--all", action="store_true", help="evaluate all papers that have no answer yet")
    parser.add_argument("--limit", type=float, help="USD that the whole run may cost, by estimate")
    parser.add_argument("--now", action="store_true", help="with --all: as soon as possible, at the full price")
    args = parser.parse_args()
    if not pathlib.Path("methods.qmd").exists():
        sys.exit("Please run this inside the llm-uj-research-eval folder.")

    papers, run_dir = benchmark_papers(), find_run_dir()

    def state():
        """Evaluations, failed answers, papers to send, papers that are given up, and USD spent."""
        done, failed = saved(run_dir)
        jobs = read_json(run_dir / "pending_jobs.json", {}) if run_dir else {}
        paid = [p for p, a in failed if a.get("usage")]
        given_up = {p for p, a in failed if p not in done and (a["problem"] == "declined" or paid.count(p) > 1)}
        todo = [p for p in papers if p not in done and p not in jobs and p not in given_up]
        return done, jobs, todo, given_up, sum(map(cost, list(done.values()) + [a for _, a in failed]))

    done, jobs, todo, given_up, spent = state()
    print(f"{NAME}, {EFFORT} effort: {len(done)} of {len(papers)} papers done, {len(jobs)} at OpenAI, {len(todo)} to send, "
          f"${spent:.2f} spent", flush=True)
    if not (args.test or args.all):
        return
    if args.test:
        if TEST_PAPER in done:
            return print("The test paper is already done. Continue with --all.")
        todo = [p for p in todo if p == TEST_PAPER]
    elif not done:
        sys.exit("Run --test first, to see that it works and what it costs.")
    elif todo and args.limit is None:
        rest = estimate(list(jobs) + todo, done)
        sys.exit(f"The others would cost about ${rest * WINDOW_PRICE:.0f}, or ${rest:.0f} with --now.\nPlease add a limit, "
                 f"for example --limit {enough(spent, rest * (1 if args.now else WINDOW_PRICE))}")
    if not todo and not jobs:
        return print("Nothing left to do.")

    if not KEY_FILE.exists():
        sys.exit(f"Save the API key in {KEY_FILE} first.")
    try:
        import openai
        client = openai.OpenAI(api_key=KEY_FILE.read_text(encoding="utf-8").strip(), max_retries=5)
        client.responses.with_raw_response
    except (ImportError, AttributeError):
        sys.exit("Please run first: pip install -U openai")
    print(f"Using the key in {KEY_FILE} that ends in {client.api_key[-4:]}", flush=True)

    prompt, _ = load_methods()
    for file in pathlib.Path("results").glob(f"{ASTRA}/system_prompt.txt"):
        if file.read_text(encoding="utf-8") != prompt:
            sys.exit("The prompt in methods.qmd is no longer the one of the other runs.")
    sys.path.insert(0, os.getcwd())
    import track_llm_run
    if run_dir is None:
        with contextlib.redirect_stdout(io.StringIO()):
            run_id = track_llm_run.start_run(
                NAME, VERSION, "GPT-6.2 Sol in Pro mode with the unchanged methods.qmd prompt and schema",
                notes=f"Model {MODEL}, reasoning mode {MODE}, effort {EFFORT}, up to {MAX_TOKENS} output tokens, background jobs",
                prompt_source="methods.qmd:SYSTEM_PROMPT_COMBINED")
        run_dir = pathlib.Path("results") / run_id
        (run_dir / "system_prompt.txt").write_text(prompt, encoding="utf-8")
        shutil.copy(__file__, run_dir / "run_evaluation.py")

    run = Run(client, run_dir, now=args.test or args.now)
    try:
        if args.test:
            print(f"Evaluating {TEST_PAPER}. Pro mode can take several minutes ...", flush=True)
        run.finish(todo, None if args.test else args.limit)
    except openai.APIStatusError as e:
        print(f"OpenAI refused the request ({e.status_code}): {e.message}", flush=True)
        if e.status_code == 400 and not run.now:
            print("If this is about the 8 hours (completion_window), add --now. That costs the full price.", flush=True)
    except openai.APIConnectionError as e:
        print(f"No connection to OpenAI ({e}). Run the same command again.", flush=True)
    except KeyboardInterrupt:
        print("\nStopped. Papers that were sent go on at OpenAI; the same command collects them.", flush=True)

    done, jobs, todo, given_up, spent = state()
    print(f"\n{len(done)} of {len(papers)} papers done, {len(jobs)} at OpenAI, ${spent:.2f} spent. Saved in {run_dir}")
    if given_up:
        print(f"Given up after a refusal or two paid tries: {', '.join(sorted(given_up))}")
    if run.unknown:
        print(f"OpenAI does not know the jobs of: {', '.join(sorted(run.unknown))}.\nWere they sent with another key? Then "
              f"put that key back and run the same command again. If not, delete {run_dir / 'pending_jobs.json'}; the next "
              "--all sends these papers once more.")
    if not todo and not jobs:
        with contextlib.redirect_stdout(io.StringIO()):
            track_llm_run.complete_run(run_dir.name, sorted(done), f"Cost about {spent:.2f} USD")
    elif todo and done:
        print(f"{len(todo)} papers to send: about ${estimate(todo, done) * WINDOW_PRICE:.0f} if OpenAI may take up to 8 hours, "
              f"${estimate(todo, done):.0f} with --now.")
        print(f"To send them: python {sys.argv[0]} --all --limit {enough(spent, estimate(list(jobs) + todo, done) * WINDOW_PRICE)}")


if __name__ == "__main__":
    main()
