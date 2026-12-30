"""Evaluations with GPT-6.2 Sol in Pro mode, all sent at normal speed and full price.

The run of 27 December 2026 asked for Pro mode too, but OpenAI read 59 of its papers only once, as in ordinary mode.
They had been sent as cheaper 8-hour jobs. The one paper sent at normal speed was read about three times, and here all
papers are sent like that one. The script starts with three short papers and shows how often each paper was read. It
sends no more if one of these three was read only once, or later three papers in a row.

Prompt, answer format, PDFs and effort (high) are those of the runs with the other models. The API key is read from
key/openai_key.txt (git-ignored), or from OPENAI_API_KEY if that file is missing.

    python scripts/run_sol_pro.py                     show what is done, what is left and its price; sends nothing
    python scripts/run_sol_pro.py --all --limit 45    send the papers; the whole run may cost up to $45

A paper that has an answer is not sent again. Jobs that were sent are noted in pending_jobs.json, so that they are
collected and not paid twice. You can stop with Ctrl-C and run the same command again.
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

ROOT = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "methods.qmd").exists())
os.chdir(ROOT)  # methods.qmd and the run tracker use paths relative to the repository
sys.path.insert(0, str(ROOT))
import track_llm_run  # noqa: E402

MODEL, MODE, EFFORT = "gpt-6.2-sol", "pro", "high"
NAME, VERSION = "gpt-6.2-sol-pro-direct", "modular_v2"  # the prompt version is the one of the other new runs
USD_IN, USD_CACHED, USD_OUT = 2.00, 0.10, 10.00  # per million tokens
LONG = 272000  # a request with more input tokens costs twice as much for input and 1.5 times as much for output
MAX_TOKENS = 128000  # the model's maximum; methods.qmd has 12000, which GPT-5 Pro nearly reached
TEST_PAPER = "Angrist_et_al._2023"  # sent at normal speed, and paid, in the first run
FIRST_RUN = "20261227_gpt-6.2-sol*"
ASTRA = "20261224_gpt-6.3-astra_modular_v2_*"  # its token counts give the length of each paper
FIRST = 3  # papers tried before the others; later, as many in a row without a sign of Pro mode end the run
ONCE = 1.5  # with fewer readings of a paper than this there is no sign of Pro mode
AT_ONCE = 700000  # tokens at OpenAI at one time, for three readings; its lowest limit is 1 million per minute
POLL_SECONDS = float(os.getenv("UJ_POLL_SECONDS", "10"))
KEY_FILE = pathlib.Path("key/openai_key.txt")
RATINGS = ["overall", "claims_evidence", "methods", "advancing_knowledge", "logic_communication",
           "open_science", "global_relevance"]
TIERS = ["tier_should", "tier_will"]


# ----- the papers and what is known about them

def benchmark_papers(lengths):
    """The PDFs in git that the other models rated, short ones first. Other files in papers/ are never sent."""
    files = subprocess.run(["git", "ls-files", "papers/*.pdf"], capture_output=True, text=True, check=True)
    return sorted((p for p in (pathlib.Path(f).stem for f in files.stdout.splitlines()) if p in lengths), key=lengths.get)


def paper_lengths():
    """Input tokens of each paper when it is read once, from the GPT-6.3 Astra run."""
    files = pathlib.Path("results").glob(f"{ASTRA}/json/*.response.json")
    return {f.name[:-len(".response.json")]: read_json(f)["usage"]["input_tokens"] for f in files}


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


def test_answer():
    """The file with the answer for the test paper from the first run."""
    for file in pathlib.Path("results").glob(f"{FIRST_RUN}/json/{TEST_PAPER}.response.json"):
        if read_json(file).get("sent_as") == "at once":
            return file
    sys.exit(f"The answer for {TEST_PAPER} from the first run is missing. Please run git pull first.")


def saved(run_dir):
    """Evaluations by paper, and the answers that were no evaluation as (paper, answer)."""
    if not run_dir:
        return {TEST_PAPER: read_json(test_answer())}, []
    done = {f.name[:-len(".response.json")]: read_json(f) for f in sorted(run_dir.glob("json/*.response.json"))}
    return done, [(f.name.rsplit(".", 2)[0], read_json(f)) for f in sorted(run_dir.glob("failed/*.json"))]


def readings(answer, length):
    """How often OpenAI read the paper, going by the tokens it counted."""
    return (answer.get("usage") or {}).get("input_tokens", 0) / length


# ----- what it costs

def price(tokens_in, cached, tokens_out, most):
    """USD. With `most`, OpenAI's higher price for long texts applies to all readings of a paper together.

    No paper is long enough for that price in one reading, and OpenAI does not say how Pro mode is counted.
    """
    long = most and tokens_in > LONG
    usd_in = ((tokens_in - cached) * USD_IN + cached * USD_CACHED) * (2 if long else 1)
    return (usd_in + tokens_out * USD_OUT * (1.5 if long else 1)) / 1e6


def cost(answer, most=False):
    """USD for one answer, from the tokens that OpenAI reports."""
    usage = answer.get("usage") or {}
    cached = (usage.get("input_tokens_details") or {}).get("cached_tokens") or 0
    return price(usage.get("input_tokens", 0), cached, usage.get("output_tokens", 0), most)


def estimate(papers, done, lengths, most=False):
    """USD for these papers if they are read as often, and answered at as much length, as the finished ones."""
    often = sum(a["usage"]["input_tokens"] for a in done.values()) / sum(lengths[p] for p in done)
    out = sum(a["usage"]["output_tokens"] for a in done.values()) / len(done)
    return sum(price(often * lengths[p], 0, out, most) for p in papers)


def dollars(usd, most, word=""):
    """The amount, and what it is at the higher price for long texts if that makes a difference."""
    return f"${usd:.2f}{word}" + (f" (${most:.2f} if the price for long texts counts all readings together)" if most > usd + 0.01 else "")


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


def request(prompt, answer_format, file_id):
    """The request of evaluate_paper() in methods.qmd, in Pro mode and with room for a longer answer."""
    return dict(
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
        background=True,  # without a completion window, which would be cheaper but does not get Pro mode
        store=True,
    )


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
    def __init__(self, client, run_dir, lengths, total):
        self.client, self.dir, self.lengths, self.total = client, run_dir, lengths, total
        self.prompt, self.answer_format = load_methods()
        self.jobs = read_json(run_dir / "pending_jobs.json", {})
        self.files, self.unknown = {}, set()
        self.busy, self.next_try, self.again, self.turned_away = 0, 0.0, [], {}
        done, failed = saved(run_dir)
        paid = [(paper, answer) for paper, answer in list(done.items()) + failed if paper != TEST_PAPER and answer.get("usage")]
        paid.sort(key=lambda item: item[1].get("completed_at") or 0)
        self.readings = [readings(answer, lengths[paper]) for paper, answer in paid]  # of the papers sent in this run

    def waiting(self):
        """Papers whose answers are still to come."""
        return [paper for paper in self.jobs if paper not in self.unknown]

    def note_jobs(self):
        write_json(self.dir / "pending_jobs.json", self.jobs)

    def read_only_once(self):
        """No sign of Pro mode in one of the first three papers, or in the last three."""
        return len(self.readings) >= FIRST and (min(self.readings[:FIRST]) < ONCE or max(self.readings[-FIRST:]) < ONCE)

    def room_for(self, paper):
        """Three papers first. Then as many at one time as OpenAI's limit of tokens per minute allows."""
        waiting = self.waiting()
        if len(self.readings) < FIRST:
            return len(self.readings) + len(waiting) < FIRST
        return not waiting or sum(3 * self.lengths[p] for p in waiting + [paper]) <= AT_ONCE

    def fits(self, paper, limit):
        """Would the whole run stay within the limit with this paper too, even at the higher price for long texts?"""
        done, failed = saved(self.dir)
        spent = sum(cost(answer, most=True) for answer in list(done.values()) + [answer for _, answer in failed])
        return spent + estimate(self.waiting() + [paper], done, self.lengths, most=True) <= limit

    def send(self, paper):
        """Start one job. False if OpenAI is too busy to take it now."""
        import openai

        if paper not in self.files:
            with open(f"papers/{paper}.pdf", "rb") as f:
                uploaded = self.client.files.with_raw_response.create(file=f, purpose="assistants").http_response.json()
            self.files[paper] = uploaded["id"]
        try:
            with without_interruption():
                # No automatic retry: a repeated request could start, and bill, the job twice
                job = self.client.with_options(max_retries=0).responses.with_raw_response.create(
                    **request(self.prompt, self.answer_format, self.files[paper])).http_response.json()
                self.jobs[paper] = {"id": job["id"], "sent_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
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
                self.next_try = time.time() + 6 * POLL_SECONDS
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
            if answer["status"] in ("queued", "in_progress"):
                continue
            over_limit = "rate_limit" in str((answer.get("error") or {}).get("code")) and not answer.get("usage")
            if over_limit and self.turned_away.get(paper, 0) < 5:  # accepted, but then too many tokens in that minute; costs nothing
                self.turned_away[paper] = self.turned_away.get(paper, 0) + 1
                self.again.append(paper)
                self.next_try = time.time() + 6 * POLL_SECONDS
                print(f"  {paper}: too many tokens for OpenAI in this minute, it is sent again", flush=True)
            else:
                self.save(paper, answer)
            del self.jobs[paper]
            self.note_jobs()

    def save(self, paper, answer):
        """Keep every answer. Only complete ones count as evaluations."""
        answer["sent_as"] = "at once"
        often = readings(answer, self.lengths[paper])
        seconds = (answer.get("completed_at") or 0) - (answer.get("created_at") or 0)
        details = f"read {often:.1f} times, ${cost(answer):.2f}" + (f", {seconds / 60:.0f} min" if seconds >= 30 else "")
        if answer.get("usage"):
            self.readings.append(often)
        try:
            overall = check(answer)
        except ValueError as e:
            write_json(self.dir / "failed" / f"{paper}.{answer['id']}.json", dict(answer, problem=str(e)))
            return print(f"  {paper}: no evaluation, {e} ({details})", flush=True)
        write_json(self.dir / "json" / f"{paper}.response.json", answer)
        number = len(list(self.dir.glob("json/*.response.json")))
        print(f"  {number:2} of {self.total}: {paper}, overall {overall}, {details}", flush=True)

    def finish(self, papers, limit):
        """Send the papers, as far as the limit allows, and wait for all answers."""
        papers, last_note, trying = list(papers), time.time(), len(self.readings) < FIRST
        if trying:
            print("Three short papers first, this takes a minute or two ...", flush=True)
        while True:
            while (papers and time.time() >= self.next_try and not self.read_only_once() and self.room_for(papers[0])
                   and self.fits(papers[0], limit) and self.send(papers[0])):
                papers.pop(0)
            self.collect()
            papers, self.again = self.again + papers, []
            if trying and len(self.readings) >= FIRST and papers and not self.read_only_once():
                trying = False
                print("Each of these was read more than once: Pro mode is at work. Now the others, a few at a time ...", flush=True)
            if not self.waiting() and (not papers or self.read_only_once() or not self.fits(papers[0], limit)):
                return
            if time.time() - last_note > 300:
                last_note = time.time()
                print(f"{datetime.now():%H:%M} {len(self.waiting())} papers at OpenAI, {len(papers)} to send", flush=True)
            time.sleep(POLL_SECONDS)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--all", action="store_true", help="evaluate all papers that have no answer yet")
    parser.add_argument("--limit", type=float, help="USD that the whole run may cost, by estimate")
    args = parser.parse_args()
    lengths, run_dir = paper_lengths(), find_run_dir()
    papers = benchmark_papers(lengths)
    command = f"python {os.path.relpath(__file__, ROOT)} --all"

    def state():
        """Evaluations, papers at OpenAI, papers to send, papers that are given up, and USD spent (usual, at most)."""
        done, failed = saved(run_dir)
        jobs = read_json(run_dir / "pending_jobs.json", {}) if run_dir else {}
        paid = [p for p, a in failed if a.get("usage")]
        given_up = {p for p, a in failed if p not in done and (a["problem"] == "declined" or paid.count(p) > 1)}
        todo = [p for p in papers if p not in done and p not in jobs and p not in given_up]
        answers = list(done.values()) + [a for _, a in failed]
        return done, jobs, todo, given_up, [sum(cost(a, most) for a in answers) for most in (False, True)]

    def next_step():
        """What the other papers cost, and the command that sends them."""
        rest = [estimate(todo, done, lengths, most) for most in (False, True)]
        limit = 5 * math.ceil((spent[1] + estimate(list(jobs) + todo, done, lengths, most=True)) * 1.05 / 5)
        return f"{len(todo)} papers to send, about {dollars(*rest)}.\nTo send them: {command} --limit {limit}"

    done, jobs, todo, given_up, spent = state()
    print(f"{NAME}, {EFFORT} effort: {len(done)} of {len(papers)} papers done, {len(jobs)} at OpenAI, {len(todo)} to send, "
          f"{dollars(*spent, ' spent')}", flush=True)
    if not todo and not jobs:
        return print("Nothing left to do.")
    if not args.all:
        return print(next_step() if todo else f"To collect the answers: {command} --limit {math.ceil(spent[1]) + 5}")
    if args.limit is None:
        sys.exit("Please add a limit.\n" + next_step())

    key = KEY_FILE.read_text(encoding="utf-8").strip() if KEY_FILE.exists() else os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        sys.exit(f"Save the API key in {KEY_FILE} or set OPENAI_API_KEY first.")
    try:
        import openai
        client = openai.OpenAI(api_key=key, max_retries=5)
        client.responses.with_raw_response
    except (ImportError, AttributeError):
        sys.exit("Please run first: pip install -U openai")
    print(f"Using the key in {KEY_FILE} that ends in {key[-4:]}" if KEY_FILE.exists() else "Using OPENAI_API_KEY", flush=True)

    prompt, _ = load_methods()
    for file in pathlib.Path("results").glob(f"{ASTRA}/system_prompt.txt"):
        if file.read_text(encoding="utf-8") != prompt:
            sys.exit("The prompt in methods.qmd is no longer the one of the other runs.")
    if run_dir is None:
        paid = test_answer()
        with contextlib.redirect_stdout(io.StringIO()):
            run_id = track_llm_run.start_run(
                NAME, VERSION, "GPT-6.2 Sol in Pro mode at normal speed, with the unchanged methods.qmd prompt and schema",
                notes=f"Model {MODEL}, reasoning mode {MODE}, effort {EFFORT}, up to {MAX_TOKENS} output tokens, background jobs "
                      f"without a completion window; the answer for {TEST_PAPER} is the test paper of the first run",
                prompt_source="methods.qmd:SYSTEM_PROMPT_COMBINED")
        run_dir = pathlib.Path("results") / run_id
        (run_dir / "system_prompt.txt").write_text(prompt, encoding="utf-8")
        shutil.copy(__file__, run_dir / "run_evaluation.py")
        shutil.copy(paid, run_dir / "json" / paid.name)

    run = Run(client, run_dir, lengths, len(papers))
    try:
        run.finish(todo, args.limit)
    except openai.APIStatusError as e:
        print(f"OpenAI refused the request ({e.status_code}): {e.message}", flush=True)
    except openai.APIConnectionError as e:
        print(f"No connection to OpenAI ({e}). Run the same command again.", flush=True)
    except KeyboardInterrupt:
        print("\nStopped. Papers that were sent go on at OpenAI; the same command collects them.", flush=True)

    done, jobs, todo, given_up, spent = state()
    often = [readings(a, lengths[p]) for p, a in done.items()]
    print(f"\n{len(done)} of {len(papers)} papers done, {len(jobs)} at OpenAI, {dollars(*spent, ' spent')}. Saved in {run_dir}")
    print(f"The papers were read {sum(often) / len(often):.1f} times on average ({min(often):.1f} to {max(often):.1f}).")
    if given_up:
        print(f"Given up after a refusal or two paid tries: {', '.join(sorted(given_up))}")
    if run.unknown:
        print(f"OpenAI does not know the jobs of: {', '.join(sorted(run.unknown))}.\nWere they sent with another key? Then "
              f"put that key back and run the same command again. If not, delete {run_dir / 'pending_jobs.json'}; the next "
              "--all sends these papers once more.")
    if not todo and not jobs:
        with contextlib.redirect_stdout(io.StringIO()):
            track_llm_run.complete_run(run_dir.name, sorted(done), f"Cost about {dollars(*spent)}. Papers read {min(often):.1f} "
                                       f"to {max(often):.1f} times, {sum(often) / len(often):.1f} on average")
    elif run.read_only_once():
        sys.exit("Papers were read only once. That is not Pro mode, so no more are sent.")
    elif todo:
        print(next_step())


if __name__ == "__main__":
    main()
