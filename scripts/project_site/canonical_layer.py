"""December 29 2026 layer of the project site: the single canonical version.

Turns the November 10 pages (rebuilt by proj_build.py) into the pages David chose on
December 29 2026 from the December 28 preview (deploy 6b32edc5393bb82c5a024563):
one line of links and one fold under the title, a shorter homepage introduction, and
links to the main working paper in place of the retired /working-paper/ copy.
Bold lead-ins on the homepage are removed at David's request (Hypothes.is, Dec 28).
"""
import re

import peer_review_section

PAPER = "https://llm-uj-research-eval.netlify.app/"
CONCORDANCE = "https://llm-uj-concordance-judgments.netlify.app/"
REDIRECTS = f"/working-paper/* {PAPER}:splat 301!\n/working-paper {PAPER} 301!\n"
COMMENT_LINK = ('<a href="https://web.hypothes.is/start/" title="Select text and use the '
                'Hypothes.is sidebar to comment.">Comment publicly</a>')


def once(html, old, new):
    assert html.count(old) == 1, f"{html.count(old)} matches for {old[:70]!r}"
    return html.replace(old, new)


def once_re(html, pattern, new):
    html, n = re.subn(pattern, lambda _: new, html, flags=re.S)
    assert n == 1, f"{n} matches for {pattern[:70]!r}"
    return html


def footnote_ref(n):
    return (f'<a href="#fn{n}" class="footnote-ref" id="fnref{n}" role="doc-noteref">'
            f'<sup>{n}</sup></a>')


JANUARY_UPDATE = """<details id="ai-research-2027-01"><summary>AI research update · January 1, 2027</summary>
<p>Two studies from 2026 suggest ways to test our approach.</p>
<p><a href="https://link.springer.com/article/10.1007/s44163-026-02268-y">An experiment on author information</a> held manuscripts fixed and varied the profiles attached to them. More prestigious affiliations and stronger publication records raised acceptance ratings on average. The <a href="https://llm-uj-research-eval.netlify.app/methods.html">Unjournal prompt</a> asks models to ignore these cues. Would the ratings change if we removed the cues from the PDFs?</p>
<p>In an <a href="https://arxiv.org/abs/2612.25241">initial test of Review Copilot</a>, reviewers could edit or reject AI suggestions and decide on scores themselves. The authors report more actionable feedback with better evidence. This test leaves open whether the same approach would help reviewers of economics papers.</p>
<p><small>AI-written research note, drafted by Codex.</small></p></details>"""

AI_UPDATE = """<details><summary>AI research update · December 28, 2026</summary><p><a href="https://arxiv.org/abs/2612.05742">Wei and coauthors</a> find that model reviewers often share scoring errors, even across model families. Their study covers machine learning conferences. For this project, it raises a question about social science papers: how many additional concerns does a second model catch?</p></details>"""

PAPER_UPDATE = f"""<p>December 2026. The <a href="{PAPER}results_ratings.html">ratings appendix</a> adds newer models and tests what they remember about human ratings. The <a href="{PAPER}results_critiques.html">critique comparison</a> shows how coverage depends on the judge and the definition of a match.</p>"""

MISSES = f"""<details id="persistent-misses-update" class="uj-notice">
<summary>Follow-up diagnostic · provisional, AI-scored, November 4, 2026</summary>
<p>Earlier models did not raise some concerns that human reviewers identified in a single review of each paper. A <a href="{PAPER}persistent_misses.html">follow-up with Claude Opus 5.5</a> tested whether the model would raise those concerns on its own or recognize them when prompted. The scores are provisional.</p>
</details>"""

ARCHIVE = f"""<details id="project-workspace-notice" class="uj-notice">
<summary>Original grant plans and earlier analyses</summary>
<p>The <a href="proposal.html">original proposal</a> describes possible experiments, including model tuning. These plans predate the current analysis. For current results, cite the <a href="{PAPER}">working paper</a>.</p>
</details>"""

CRITIQUE_FOLD = f"""<details><summary>How often did the model raise the same concerns as reviewers?</summary><p>In the original comparison, GPT-5.2 Pro judged how often its own reviews raised the concerns that human reviewers had identified. The <a href="{PAPER}results_critiques.html">revised comparison</a> uses blinded judges and distinguishes agreement on the reason for a criticism from criticism of the same result for different reasons.</p><p><a href="{CONCORDANCE}">Issue mappings</a></p></details>
"""

INTRO = f"""<p>Which critiques does an AI review identify independently? How accurately can it predict human ratings, and which suggestions help reviewers? Where do models and people disagree about what makes research valuable? See the <a href="{PAPER}results_ratings.html">current sample and comparisons</a> and the <a href="{PAPER}methods.html">methods</a>.</p>
<p>We compare AI reviews of economics and social science papers with paid expert reviews commissioned by The Unjournal. The reviewers and models assess the same criteria, including evidence, methods, clarity and relevance to global priorities. We also compare the concerns raised in their written reports.{footnote_ref(3)}</p>
<p>Could AI help reviewers spend more time on the hardest questions?{footnote_ref(1)} We start with a single prompt per paper and use that baseline to assess more involved approaches, including <a href="https://arxiv.org/abs/2406.12708" title="AgentReview simulates interactions among reviewers. Wei et al. study shared scoring errors in model panels.">agent-based tools</a>.{footnote_ref(4)}</p>
<details><summary>Why study AI review?</summary>"""

DATASET = f"""The dataset includes <span title="The project folder contains 60 PDFs. GPT-5 Pro rated 60 papers.">60 papers</span>. The main ratings analysis compares GPT-5 Pro with human reviewers on <span title="Of 57 papers with usable published human ratings, 55 also have GPT-5 Pro ratings. Checked December 28, 2026.">55 matched papers</span> as of December 28, 2026.{footnote_ref(5)} The primary ratings comparison uses <span title="These papers have at least two human reviewers, allowing a comparison with agreement between reviewers.">48 of the 55 matched papers</span>. For each paper, the model generates:"""

NEW_STUDIES = """<p><a href="https://arxiv.org/abs/2612.12909">FrontierEcon</a> asks agents to conduct empirical studies using research briefs and data from economics papers. Some agents identified problems with causal interpretation yet still reported the estimates as causal. This suggests a test for reviewers: do they notice when a paper’s conclusions go beyond its own diagnostics?</p>
"""

FOOTNOTES = {
    3: f"""The <a href="{PAPER}results_critiques.html#critique-headline">critique appendix</a> compares a curated list of shared concerns with a newer analysis of individual reviews. The earlier comparison covers curated concerns on 12 papers. The newer analysis covers individual reviewers’ concerns on 30 papers. The judges differ in what they count as a match. """,
    4: f"""The <a href="{PAPER}methods.html">methods chapter</a> describes the one-shot benchmark. The agent-based approaches are proposed extensions.""",
    5: f"""December 28, 2026. The paper files and GPT-5 Pro results each cover 60 papers. The published human ratings used in the analysis cover 57. Their overlap with GPT-5 Pro is 55 papers. See <a href="{PAPER}results.html">Results</a>. """,
}


# Requested by David in a Hypothes.is comment (Dec 29) on the sentence that ends with this text.
REVIEW_SOURCES = "including NLPEER, SubstanReview, and the Swiss National Science Foundation."
FEEDBACK_STUDY = f"""<a href="https://gking.harvard.edu/files/peerless.pdf">King and Worthington (2026)</a> use a source closer to ours: 134 paid human reviews of 124 papers submitted to rapidPeer. That service began at Harvard, later expanded to several other institutions, and gives faculty feedback on drafts before they submit to a journal. Its reviewers are asked mainly for suggestions to help authors revise. The Unjournal also asks for percentile ratings and predictions. See our <a href="{PAPER}peerless_context.html">notes on the study</a>. """


def links_line(page, old_analysis):
    if page in old_analysis:
        links = [f'<a href="{PAPER}{page}">Current version</a>']
    else:
        links = [f'<a href="{PAPER}">Current working paper</a>']
    if page == "index.html":
        links.append('<a href="./proposal.html">Grant proposal</a>')
    return '<p class="uj-hypothesis-signpost">' + " · ".join(links + [COMMENT_LINK]) + "</p>"


def plain(html):
    """Drop bold and the click hint from a notice; the fold itself shows it opens."""
    html = html.replace(' <span style="font-size:0.9em;">(click to expand)</span>', "")
    return html.replace("<strong>", "").replace("</strong>", "")


def move_banner(page, html, old_analysis):
    """Replace everything stacked above the title with one line (and one fold) below it."""
    start = html.index('<p class="uj-hypothesis-signpost"')
    header = html.index('<header id="title-block-header"', start)
    banner = html[start:header]
    note = links_line(page, old_analysis)
    if page in ("index.html", "proposal.html"):
        related = re.search(r'<details id="peerless-research-update".*?</details>', banner, re.S).group(0)
        parts = [PAPER_UPDATE, MISSES, plain(related)]
        if page == "index.html":
            parts = [JANUARY_UPDATE, AI_UPDATE] + parts + [ARCHIVE]
        note += ('\n<details class="uj-notice"><summary>Project notes and updates</summary>\n'
                 + "\n".join(parts) + "\n</details>")
    else:
        assert "<details" not in banner, page
    html = html[:start] + html[header:]
    pos = html.index("</header>", start) + len("</header>")
    return html[:pos] + "\n" + note + "\n" + html[pos:]


def renumber_footnotes(main):
    """Number footnotes in the order the reader meets them, and reorder the list to match."""
    order = [int(n) for n in re.findall(r'id="fnref(\d+)"', main)]
    assert len(order) == len(set(order)), "a footnote is referenced twice"
    new = {old: i for i, old in enumerate(order, 1)}
    items = re.findall(r'<li id="fn\d+">.*?</li>\n?', main, re.S)
    numbers = [int(re.match(r'<li id="fn(\d+)"', i).group(1)) for i in items]
    assert sorted(numbers) == sorted(order), "footnotes and references do not match"
    first = main.index(items[0])
    block = "".join(items)
    assert main[first:first + len(block)] == block, "footnote list is not contiguous"
    ordered = "".join(sorted(items, key=lambda i: new[int(re.match(r'<li id="fn(\d+)"', i).group(1))]))
    main = main[:first] + ordered + main[first + len(block):]
    main = re.sub(r'(id="fnref|id="fn|href="#fnref|href="#fn)(\d+)"',
                  lambda m: f'{m.group(1)}{new[int(m.group(2))]}"', main)
    return re.sub(r'(id="fnref(\d+)" role="doc-noteref"><sup>)\d+(</sup>)', r"\1\2\3", main)


def add_footnote(main, after, text):
    """Add a footnote after a passage; renumber_footnotes() then puts it in order."""
    n = max(int(i) for i in re.findall(r'<li id="fn(\d+)">', main)) + 1
    main = once(main, after, after + footnote_ref(n))
    last = re.findall(r'<li id="fn\d+">.*?</li>\n?', main, re.S)[-1]
    item = (f'<li id="fn{n}"><p>{text}<a href="#fnref{n}" class="footnote-back" '
            'role="doc-backlink">↩︎</a></p></li>\n')
    return once(main, last, last.rstrip("\n") + "\n" + item)


def homepage(main):
    # Three callout boxes become one fold.
    start = main.index('<div class="callout-warning callout', main.index("<h1>Introduction</h1>"))
    end = main.index("<p>Is AI good at peer-reviewing?", start)
    for label in ("Project workspace", "For Grant Reviewers", "Can the model find the issues experts find?"):
        assert label in main[start:end], label
    main = main[:start] + CRITIQUE_FOLD + main[end:]
    # Shorter introduction; the motivation moves into a fold.
    start = main.index("<p>Is AI good at peer-reviewing?")
    why = main.index("<p>If AI research-evaluation works it could", start)
    project = main.index("<p>In this project,", why)
    dataset = main.index("<p>Our initial dataset will include", project)
    motivation = once(main[why:project], footnote_ref(1), "")
    motivation = once(motivation, "If AI research-evaluation works it could", "If AI research evaluation works, it could")
    motivation = once(motivation, "research direction-setting.", "the choice of research questions.")
    main = main[:start] + INTRO + motivation + "</details>\n" + main[dataset:]
    main = once_re(main, r"Our initial dataset will include .*?For each paper, the AI will generate:", DATASET)
    main = once_re(main, r"The next phase will train and tune models,.*?</p>",
                   "A future test could compare predictions with reviews of new papers before those reviews "
                   "become public. The current benchmark uses a fixed rubric and one prompt per paper.</p>")
    for old, new in (
        ("We then compare the AI-generated evaluations", "We compare the AI-generated evaluations"),
        ("The Unjournal’s ongoing pipeline as a continual experimental and feedback environment",
         "The Unjournal’s pipeline to test predictions on new papers"),
        ("The Unjournal’s 55+ evaluation packages enable us to train and benchmark the models.",
         "The Unjournal’s evaluation packages give us a benchmark for comparing models with human reviewers."),
        ("We are also planning multi-armed trials on these human evaluations",
         "One proposed extension is to compare different ways of combining human and AI reviews"),
        ('AI practical research applications<a href="#fn6"', 'AI in research and peer review<a href="#fn6"'),
        ("anectodal reports", "anecdotal reports"),
    ):
        main = once(main, old, new)
    marker = '<p><span class="citation" data-cites="Luo2025">'
    main = main.replace(marker, NEW_STUDIES + marker, 1)
    assert NEW_STUDIES in main
    main = peer_review_section.rewrite(main)
    for n, text in FOOTNOTES.items():
        main = once_re(main, rf'(?<=<li id="fn{n}"><p>).*?(?=<a href="#fnref{n}")', text)
    main = re.sub(r"(<(?:li|p)>)<strong>([^<]+)</strong>", r"\1\2", main)
    main = add_footnote(main, REVIEW_SOURCES, FEEDBACK_STUDY)
    return renumber_footnotes(main)


def apply(pages, old_analysis):
    out = {}
    for page, html in pages.items():
        html = move_banner(page, html, old_analysis)
        main, tail = html.split("</main>", 1)
        if page == "index.html":
            main = homepage(main)
        html = main + "</main>" + tail
        if page in ("index.html", "references.html"):
            html = peer_review_section.fix_reference(html)
        if page == "index.html":  # table of contents, to match the renamed heading
            html = once(html, ">AI practical research applications</a>", ">AI in research and peer review</a>")
        # The paper copy is retired: point straight at the paper.
        html = html.replace('href="working-paper/index.html', f'href="{PAPER}')
        html = html.replace('href="working-paper/', f'href="{PAPER}')
        assert "working-paper/" not in html.replace("blob/working-paper/", "").replace("tree/working-paper/", ""), page
        assert html.count("uj-hypothesis-signpost") == 1, page
        out[page] = html
    return out
