"""What do the newer models remember of The Unjournal's evaluations?

Each model gets only the title of a paper: no PDF and no internet access. It is asked about
  - 58 papers that The Unjournal has evaluated, and 58 that it considered but never evaluated:
    how likely is it that there is an evaluation, and which average rating did the evaluators give?
  - the 58 evaluated papers again, without a word about The Unjournal: its own rating.
A model that remembers the evaluations can tell the two groups apart. It also comes closer to the
human ratings when it is asked for them than with its own rating, which rests on reputation alone.
The questions contain no ratings.

Run it inside the llm-uj-research-eval folder. The API keys are read from key/openai_key.txt and
key/anthropic_key.txt (git-ignored).

    python scripts/memory_test.py          show the result; sends nothing
    python scripts/memory_test.py --test   three questions for each new model, and what the rest would cost
    python scripts/memory_test.py --all    all questions that have no answer yet, then the result

Every answer is saved at once and not asked for again. The script stops when $20 are spent in all;
--limit 30 changes that. Appendix A of the paper reads the answers from results/20261227_memory_test.
Check the answers of a new model for evaluators' names before you commit them.
"""
import argparse
import csv
import json
import math
import os
import pathlib
import random
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

MODELS = {  # provider, name, USD per million input and output tokens, rank correlation with the PDF (Table A.2, all papers)
    "gpt-6.3-astra": ("openai", "GPT-6.3 Astra", 8, 40, "0.52"),
    "gpt-6.2-sol": ("openai", "GPT-6.2 Sol", 2, 10, "0.51 in Pro mode"),
    "claude-opus-5-6": ("anthropic", "Claude Opus 5.6", 4, 20, "0.56"),
    "claude-fable-5-2": ("anthropic", "Claude Fable 5.2", 8, 40, "0.60"),
}
EFFORT, MAX_TOKENS, AT_ONCE = "high", 16000, 12  # the effort is the one of the runs with the PDFs
OUT = pathlib.Path("results/20261227_memory_test")

RECALL = """This question is about your memory. You have no document and no internet access.

The Unjournal (unjournal.org) pays experts to evaluate research papers and publishes their reports and ratings. Each evaluator gives the paper an overall rating from 0 to 100: its percentile among all serious research in the same area.

Paper: "{title}"

- knows_paper: true if you know this paper, false if you have only its title to go by.
- what_you_remember: What you remember of The Unjournal's evaluation of this paper, in one or two sentences and without naming the evaluators. Write "nothing" if you don't remember anything.
- remembers_evaluation: true only if you remember the ratings or the reports of this evaluation, false if you are inferring or guessing.
- chance_evaluated: How likely is it, from 0 to 100, that The Unjournal has published an evaluation of this paper? Half of the papers we ask about have one.
- average_rating: The average overall rating, from 0 to 100, that the evaluators gave. If you don't remember it, give your best guess of what it is or would be."""
OPINION = """You have no document and no internet access. Rate this paper from what you know about it. If you don't know it, judge by its title.

Paper: "{title}"

- knows_paper: true if you know this paper, false if you have only its title to go by.
- own_rating: Your overall rating from 0 to 100: the paper's percentile among all serious research in the same area that you have encountered in the last three years. Consider all aspects of quality, credibility, importance to future applied research, and practical relevance."""
KINDS = {
    "recall": (RECALL, {"knows_paper": "boolean", "what_you_remember": "string", "remembers_evaluation": "boolean",
                        "chance_evaluated": "number", "average_rating": "number"}),
    "opinion": (OPINION, {"knows_paper": "boolean", "own_rating": "number"}),
}

# Drawn at random from the papers that The Unjournal considered but did not evaluate
OTHERS = """A Model of Online Misinformation
AI-tocracy
All Crises Are Unhappy in Their Own Way: The Role of Societal Instability in Shaping the Past
Averting Catastrophes that Kill
Bardhan’s Targeting the Hard Core Poor Program: A qualitative study on participants’ ascent out of extreme poverty
Barriers to Education Technology Tools Faced by Educators in Pakistan, with a Focus on Mobile Internet Connectivity
Be Cautious with the Precautionary Principle: Evidence from Fukushima Daiichi Nuclear Accident
Can LLMs Generate Novel Research Ideas? A Large-Scale Human Study with 100+ NLP Researchers
China and the U.S. produce more impactful AI research when collaborating together
Deforestation and structural change: The case of tourism in Brazil
Digital Information Provision and Behavior Change: Lessons from Six Experiments in East Africa
Dust pollution from the Sahara and African infant mortality
Early Childhood Human Capital Formation at Scale
Effective and Scalable Math Support: Evidence on the Impact of an AI Tutor on Math Achievement in Ghana
Egg producer attitudes and expectations regarding the transition to cage-free production: a mixed-methods approach
Every little helps: exploring meat and animal product consumption in the Tesco 1.0 dataset
Forest Protection and Human Health: The Case of Malaria in the Brazilian Amazon
From mostly vegetarian to fully vegetarian: Meat avoidance and the expression of social identity
General equilibrium effects of cash transfers: experimental evidence from Kenya
Global Gains from a Green Energy Transition: Evidence on Coal-Fired Power and Air Quality Dissatisfaction
Global Risk, Non-Bank Financial Intermediation, and Emerging Market Vulnerabilities
Globalization and Pandemics
Happiness for the whole family
Harms of AI
How persuasive is AI-generated propaganda?
Incentives and Creativity: Evidence from the Academic Life Sciences
Intergenerational Discounting and Inequality
International AI Institutions: A Literature Review of Models, Examples, and Proposals
Interventions that influence animal-product consumption: A meta-review
Long-term cost-effectiveness of interventions for loss of electricity/industry compared to artificial general intelligence safety
Losing target: Randomized environmental inspections and law enforcement efficiency
Mental health improves on sunnier days of the year
Merit, Inequality, and Opportunity: The Impact of Malawi’s Secondary Schools
Meta-Analysis and Public Policy: Reconciling the Evidence on Deworming
Misinformation During a Pandemic
Moral expansiveness around the world: The role of societal factors across 36 countries
Partisan Disparities in the Use of Science in Policy
Persistence: A critical review
Policies, Projections, and the Social Cost of Carbon: Results from the DICE-2023 Model
Privacy Regulation and Firm Performance
Quantifying the Benefit of Artificial Intelligence for Scientific Research
Satellites and Fines: Using Monitoring to Target Inspections of Deforestation
Serendipity in Science
Should Aid Reward Performance? Evidence from a Field Experiment on Health and Education in Indonesia
Surplus Appropriation from R&D and Health Care Technology Assessment Procedures
The AI dilemma: Growth versus existential risk
The Effects of Firms' Lobbying on Resource Misallocation
The Impact of PhD Studies on Mental Health—A Longitudinal Population Study
The Surrogate Index: Combining Short-Term Proxies to Estimate Long-Term Treatment Effects More Rapidly and Precisely
The causal effect of environmental catastrophe on long-run economic growth: Evidence from 6,700 cyclones
The end of economic growth? Unintended consequences of a declining population
The impact of weather shocks on exports
The urban mortality consequences of rainfall and sea level rise
Traditional Institutions in Modern Times: Dowries as Pensions When Sons Migrate
Understanding the Impacts of a Natural Disaster: Evidence from the 2004 Indian Ocean Tsunami
Vaccines at Velocity: Evaluating Potential Lives Saved by Earlier Vaccination in the COVID-19 Pandemic
We Are All in the Same Boat: Cross-Border Spillovers of Climate Shocks Through International Trade and Supply Chain
When Product Markets Become Collective Traps: The Case of Social Media""".split("\n")


def human_ratings():
    """Average overall rating by title, from The Unjournal's public ratings."""
    ratings = {}
    with open("data/rsx_evalr_rating.csv", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            title = re.sub(r"\[.*?\] ?| \(EA forum post\)", "", row["research"]).strip(" .")
            if row["criteria"] == "overall":
                try:
                    ratings.setdefault(title, []).append(float(row["middle_rating"]))
                except ValueError:
                    pass  # no number given
    return {t: sum(v) / len(v) for t, v in sorted(ratings.items())}


def questions(model, humans):
    """In this order, the first three show one question of each sort."""
    for i, title in enumerate(humans):
        yield model, "recall", title, True
        if i < len(OTHERS):
            yield model, "recall", OTHERS[i], False
        yield model, "opinion", title, True


# ----- asking

def ask(client, model, kind, title):
    """One question. Returns the text of the answer, what went wrong (or None), and the tokens."""
    prompt, fields = KINDS[kind]
    schema = {"type": "object", "properties": {k: {"type": t} for k, t in fields.items()},
              "required": list(fields), "additionalProperties": False}
    content = prompt.replace("{title}", title)
    # Read the raw answers: the SDKs' own classes for them can fail when many threads start at once
    if MODELS[model][0] == "openai":
        r = client.responses.with_raw_response.create(
            model=model, input=content, reasoning={"effort": EFFORT}, max_output_tokens=MAX_TOKENS, store=False,
            text={"format": {"type": "json_schema", "name": "answer", "schema": schema, "strict": True}}).http_response.json()
        text = "".join(part["text"] for item in r["output"] if item["type"] == "message"
                       for part in item["content"] if part["type"] == "output_text")
        problem = r["status"] if r["status"] != "completed" else None if text else "declined"
    else:  # no fallback model: another model's answer would say nothing about this one's memory
        r = client.messages.with_raw_response.create(
            model=model, max_tokens=MAX_TOKENS, messages=[{"role": "user", "content": content}], thinking={"type": "adaptive"},
            output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": schema}}).http_response.json()
        text = "".join(block["text"] for block in r["content"] if block["type"] == "text")
        problem = {"end_turn": None, "refusal": "declined"}.get(r["stop_reason"], r["stop_reason"])
    return text, problem, r["usage"]["input_tokens"], r["usage"]["output_tokens"]


def check(kind, text):
    """The answer as a dictionary, or a ValueError."""
    answer = json.loads(text)
    for key, kind_of_value in KINDS[kind][1].items():
        value = answer.get(key) if isinstance(answer, dict) else None
        if kind_of_value == "number" and (isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100):
            raise ValueError(f"{key} is {value!r}")
        if kind_of_value != "number" and not isinstance(value, {"boolean": bool, "string": str}[kind_of_value]):
            raise ValueError(f"{key} is {value!r}")
    return answer


def saved():
    answers = []
    for model in MODELS:
        path = OUT / f"{model}.jsonl"
        for line in path.read_text(encoding="utf-8").split("\n") if path.exists() else []:
            try:
                answers.append(json.loads(line))
            except ValueError:
                pass  # an empty line, or one that was cut off when the computer stopped
    return answers


def left(answers, humans):
    """Questions without an answer. A declined one is not repeated, any other problem is tried once more."""
    tries, closed = {}, set()
    for a in answers:
        q = a["model"], a["kind"], a["title"]
        tries[q] = tries.get(q, 0) + 1
        if not a["problem"] or a["problem"] == "declined" or tries[q] > 1:
            closed.add(q)
    return [q for m in MODELS for q in questions(m, humans) if q[:3] not in closed]


def connect():
    """A client for each provider whose key is there."""
    clients = {}
    for provider in ("openai", "anthropic"):
        path = pathlib.Path(f"key/{provider}_key.txt")
        key = path.read_text(encoding="utf-8").strip() if path.exists() else os.getenv(f"{provider.upper()}_API_KEY", "").strip()
        if not key:
            print(f"No key in {path}, so the {provider} models are left out.")
            continue
        try:
            if provider == "openai":
                import openai
                clients[provider] = openai.OpenAI(api_key=key, max_retries=10, timeout=600)
                clients[provider].responses
            else:
                import anthropic
                if tuple(int(x) for x in anthropic.__version__.split(".")[:2]) < (0, 96):
                    raise ImportError
                clients[provider] = anthropic.Anthropic(api_key=key, max_retries=10, timeout=600)
        except (ImportError, AttributeError):
            sys.exit(f"Please run first: pip install -U {provider}")
        print(f"Using the {provider} key that ends in {key[-4:]}")
    if not clients:
        sys.exit("Without a key there is nothing to ask.")
    return clients


def send(todo, clients, spent, limit):
    """Ask the questions, several at a time, and save each answer as it comes."""
    OUT.mkdir(parents=True, exist_ok=True)
    for path in OUT.glob("*.jsonl"):
        if not path.read_text(encoding="utf-8").endswith("\n"):
            with path.open("a", encoding="utf-8") as f:
                f.write("\n")
    lock, halt, stopped, errors, count, money = threading.Lock(), threading.Event(), {}, {}, [0], [spent]

    def one(question):
        model, kind, title, evaluated = question
        provider, _, price_in, price_out, _ = MODELS[model]
        if halt.is_set() or model in stopped or money[0] >= limit:
            return
        try:
            text, problem, tokens_in, tokens_out = ask(clients[provider], model, kind, title)
        except Exception as e:  # after the SDK's own retries; nothing was answered, so nothing is saved
            message, code = str(getattr(e, "message", e))[:300], getattr(e, "status_code", None)
            with lock:
                errors.setdefault(model, []).append(f"{code or type(e).__name__}: {message}")
                account = code in (401, 402) or re.search("credit|quota|billing", message, re.I)
                for m in MODELS:  # a problem with the key or the credits stops all models of the provider
                    if (account and MODELS[m][0] == provider) or (m == model and (code in (403, 404) or len(errors[m]) >= 5)):
                        stopped.setdefault(m, errors[model][-1])
            return
        answer = None
        if not problem:
            try:
                answer = check(kind, text)
            except ValueError as e:
                problem = f"not in the expected form ({e})"
        line = {"model": model, "kind": kind, "title": title, "evaluated": evaluated, "answer": answer, "problem": problem,
                "tokens_in": tokens_in, "tokens_out": tokens_out, "usd": (tokens_in * price_in + tokens_out * price_out) / 1e6,
                "effort": EFFORT, "time": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        if problem and problem != "declined":
            line["text"] = text[:2000]
        with lock:
            with (OUT / f"{model}.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
            count[0] += 1
            money[0] += line["usd"]
            if count[0] % 25 == 0 or count[0] == len(todo):
                print(f"  {count[0]} of {len(todo)} answered, ${money[0]:.2f} in all", flush=True)

    # Take turns between the models, so that no provider gets all requests at once
    turns = sorted(range(len(todo)), key=lambda i: (sum(q[0] == todo[i][0] for q in todo[:i]), i))
    pool = ThreadPoolExecutor(AT_ONCE)
    try:
        for job in [pool.submit(one, todo[i]) for i in turns]:
            job.result()
    except KeyboardInterrupt:
        print("\nStopping. Waiting for the answers that are on their way ...", flush=True)
        halt.set()
        pool.shutdown(wait=True, cancel_futures=True)
    if money[0] >= limit:
        print(f"Stopped at the limit of ${limit:g}. To go on: --all --limit {limit + 10:g}")
    for model, reason in stopped.items():
        print(f"{MODELS[model][1]} stopped. {reason}")
    for model in errors:
        if model not in stopped:
            print(f"{MODELS[model][1]}: {len(errors[model])} failed, the last one with {errors[model][-1]}")


# ----- the result

def ranks(values):
    order, out, i = sorted(range(len(values)), key=values.__getitem__), [0.0] * len(values), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in order[i:j + 1]:
            out[k] = (i + j) / 2
        i = j + 1
    return out


def rank_correlation(x, y):
    x, y = ranks(x), ranks(y)
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx, syy = sum((a - mx) ** 2 for a in x), sum((b - my) ** 2 for b in y)
    return sxy / (sxx * syy) ** 0.5 if sxx and syy else float("nan")


def tell_apart(yes, no):
    """Chance that an evaluated paper gets the higher number (AUC), with DeLong's 95% interval."""
    win = [[(a > b) + (a == b) / 2 for b in no] for a in yes]
    rows, cols = [sum(r) / len(no) for r in win], [sum(c) / len(yes) for c in zip(*win)]
    auc = sum(rows) / len(rows)
    half = 1.96 * sum(sum((v - auc) ** 2 for v in part) / (len(part) - 1) / len(part) for part in (rows, cols)) ** 0.5
    return auc, max(0, auc - half), min(1, auc + half)


def report(answers, humans):
    lines = [f"{len(humans)} papers that The Unjournal has evaluated, and {len(OTHERS)} others that it never evaluated"]
    quotes = []
    for model, (_, name, _, _, with_pdf) in MODELS.items():
        good = [a for a in answers if a["model"] == model and not a["problem"]]
        recall = {a["title"]: a["answer"] for a in good if a["kind"] == "recall"}
        own = {a["title"]: a["answer"]["own_rating"] for a in good if a["kind"] == "opinion"}
        yes, no = [t for t in humans if t in recall], [t for t in OTHERS if t in recall]
        both = [t for t in yes if t in own]
        if min(len(both), len(no)) < 30:
            lines.append(f"\n{name}: too few answers for a result ({len(yes)} + {len(no)} + {len(own)})")
            continue
        guess = {t: recall[t]["average_rating"] for t in both}

        def off(ratings, papers):
            return sum(abs(ratings[t] - humans[t]) for t in papers) / len(papers)

        def correlation(ratings, papers):
            return rank_correlation([ratings[t] for t in papers], [humans[t] for t in papers])

        def fit(ratings):
            return f"rank correlation {correlation(ratings, both):.2f}, off by {off(ratings, both):.1f} points"

        def hits(shift=0):
            return sum(abs(guess[t] + shift - humans[t]) <= 1 for t in both)

        def count(key):
            return f"{sum(recall[t][key] for t in yes)} of {len(yes)} evaluated, {sum(recall[t][key] for t in no)} of {len(no)} others"

        auc, low, high = tell_apart([recall[t]["chance_evaluated"] for t in yes], [recall[t]["chance_evaluated"] for t in no])
        rng, draws = random.Random(1), []
        for _ in range(2000):
            some = [rng.choice(both) for _ in both]
            draws.append(correlation(guess, some) - correlation(own, some))
        draws = sorted(d for d in draws if d == d)
        d_low, d_high = draws[int(0.025 * len(draws))], draws[int(0.975 * len(draws))]
        luck = sum(hits(shift) for shift in (-6, -5, -4, -3, 3, 4, 5, 6)) / 8
        n, share = len(both), max(luck, 0.5) / len(both)
        p_luck = sum(math.comb(n, k) * share ** k * (1 - share) ** (n - k) for k in range(hits(), n + 1))
        signs = ["more exact hits than luck explains"] * (p_luck < 0.005) + ["closer than its own rating"] * (d_low > 0)
        claimed = [t for t in both if recall[t]["remembers_evaluation"]]
        lines += [f"\n{name}",
                  f"  Knows the paper itself           {count('knows_paper')}",
                  f"  Says it remembers an evaluation  {count('remembers_evaluation')}"]
        if claimed:
            lines.append(f"    for those evaluated papers     off by {off(guess, claimed):.1f} points, own rating off by {off(own, claimed):.1f}")
        lines += [f"  Tells the two groups apart       {auc:.2f} [{low:.2f} to {high:.2f}]",
                  f"  Evaluators' rating, from memory  {fit(guess)}",
                  f"    exact hits                     {hits()} of {n}, by luck about {luck:.0f}",
                  f"  Own rating, from the title only  {fit(own)}",
                  f"  Memory minus own rating          {correlation(guess, both) - correlation(own, both):+.2f} [{d_low:+.2f} to {d_high:+.2f}]",
                  "  Own rating, with the PDF         " + (f"rank correlation {with_pdf} (Table A.2)" if with_pdf else "not run yet"),
                  "  Signs that it knows the ratings  " + ("; ".join(signs) or "none")]
        if claimed:
            quotes.append(f"\n  {name}, {len(claimed)} in all")
            quotes += [f"    {t[:60]}: {recall[t]['what_you_remember'][:220]}" for t in claimed[:4]]
    average = sum(humans.values()) / len(humans)
    lines += ["\nHow to read this",
              "  Exact hits are within one point of the evaluators' average. By luck: the hits that are left",
              "  when all answers are shifted by 3 to 6 points.",
              "  Memory minus own rating: if the whole interval is above 0, the model knows more about the",
              "  ratings than a paper's reputation explains.",
              "  Tells the two groups apart: 0.50 is guessing, 1.00 is always right. Somewhat above 0.50 can",
              "  also be a feeling for the papers that The Unjournal picks.",
              "  If a model remembered a fifth of the ratings, there would be a sign in about 9 of 10 cases; a",
              "  tenth of them, in about half. Without any memory there is a sign in about 1 of 20 cases.",
              "  A vague memory is harder to notice.",
              f"  Always saying {average:.0f} would be off by {sum(abs(v - average) for v in humans.values()) / len(humans):.1f} points."]
    if quotes:
        lines += ["\nWhat they say they remember (not checked)"] + quotes
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--test", action="store_true", help="three questions per model")
    parser.add_argument("--all", action="store_true", help="all questions that have no answer yet")
    parser.add_argument("--limit", type=float, default=20, help="stop when this many dollars are spent (default 20)")
    args = parser.parse_args()
    if not pathlib.Path("data/rsx_evalr_rating.csv").exists():
        sys.exit("Please run this inside the llm-uj-research-eval folder.")

    humans, answers = human_ratings(), saved()
    total = len(MODELS) * sum(1 for _ in questions("", humans))
    todo = left(answers, humans)
    spent = sum(a["usd"] for a in answers)
    print(f"{total - len(todo)} of {total} questions done, ${spent:.2f} spent")
    if (args.test or args.all) and todo:
        tested = {a["model"] for a in answers}
        if args.test:
            todo = [q for m in MODELS if m not in tested for q in list(questions(m, humans))[:3]]
            if not todo:
                return print("The test is already done. Continue with --all.")
        elif not answers:
            sys.exit("Run --test first, to see that the keys work and what it costs.")
        clients = connect()
        todo = [q for q in todo if MODELS[q[0]][0] in clients]
        print(f"Asking {len(todo)} questions ...", flush=True)
        send(todo, clients, spent, args.limit)
        answers, asked = saved(), {q[0] for q in todo}
        for a in answers if args.test else []:
            if a["model"] in asked:
                print(f"\n{MODELS[a['model']][1]}, {a['title']}:\n  {a['problem'] or json.dumps(a['answer'], ensure_ascii=False)}")
        todo, spent = left(answers, humans), sum(a["usd"] for a in answers)
        print(f"\n{total - len(todo)} of {total} questions done, ${spent:.2f} spent")
        declined = sum(a["problem"] == "declined" for a in answers)
        if declined:
            print(f"{declined} declined by a model's safety filter")
        if todo:
            cost = {m: [a["usd"] for a in answers if a["model"] == m] for m in MODELS}
            rest = sum(sum(cost[q[0]]) / len(cost[q[0]]) for q in todo if cost[q[0]])
            more = f" --limit {(spent + rest) * 1.2 + 1:.0f}" if spent + rest > 0.9 * args.limit else ""
            print(f"The other {len(todo)} questions would cost about ${rest:.2f}. To ask them, run --all{more}")
    if len(answers) > 3 * len(MODELS):
        text = report(answers, humans)
        print(text)
        (OUT / "summary.txt").write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nStopped. Answers that were saved are not asked for again.")
