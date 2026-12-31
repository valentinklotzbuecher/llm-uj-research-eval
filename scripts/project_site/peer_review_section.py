"""The homepage section "AI peer review, error detection, and research evaluation".

Rewritten December 29 2026 in answer to David's Hypothes.is comment that it needed
updating. Studies are summarized from their abstracts, except King and Worthington,
which the working paper covers in full (peerless_context.qmd). Earlier studies keep
their original text, moved into a fold.
"""
import re

PAPER = "https://llm-uj-research-eval.netlify.app/"
ARXIV = "https://arxiv.org/abs/"
HEADING = 'data-anchor-id="ai-peer-review-error-detection-and-research-evaluation"'

# The 83-paper benchmark is SPOT. The page (and references.bib) gave it the title and
# link of a different benchmark, FLAWS.
WRONG_REF = re.compile(r'Son, Jaeho, and others, <span>“<a\s+href="https://arxiv\.org/abs/2511\.21843">.*?\(2025\)\.', re.S)
RIGHT_REF = ('Son, Guijin, Jiwoo Hong, Honglu Fan, and others, <span>“<a href="' + ARXIV + '2505.11855">When AI '
             'co-scientists fail: SPOT—a benchmark for automated verification of scientific research</a>,”</span> '
             '<em>arXiv preprint arXiv:2505.11855</em>, (2025).')


def study(arxiv_id, text):
    return f'<a href="{ARXIV}{arxiv_id}">{text}</a>'


INTRO = f"""<p>AI reviews often compare well with human reviews when people or models judge their overall quality. The evidence is weaker on three other questions: whether AI reviewers catch real errors, whether several of them give independent opinions, and whether they can tell which research matters. <em>Updated December 29, 2026, with AI assistance. Studies from 2026 are summarized from their abstracts, except King and Worthington.</em></p>
<p>The closest comparison to our work is <a href="https://gking.harvard.edu/files/peerless.pdf">King and Worthington (2026)</a>. They compare AI reviews with paid human reviews of 124 submissions to rapidPeer. AI reviews won every decided overall comparison when a model was the judge, and 26 of 30 judgments by three former journal editors. The editors saw the reviews without the papers, so their choices do not show that the criticisms were correct. Our <a href="{PAPER}peerless_context.html">notes on the study</a> compare it with this project.</p>
<p>Several studies cover economics and nearby fields:</p>
<ul>
<li>{study("2607.14713", "Havranek and Irsova (2026)")} asked the authors of 44 economics meta-analyses to rank three AI reports on their own paper. Authors preferred a single pass by a frontier model to two multi-agent debate tools. In a separate exercise, AI judges almost always ranked the real journal referee report last, while authors who recalled theirs usually ranked it first.</li>
<li>{study("2610.18435", "Lu, Luo and Yu (2026)")} used GPT-4o to referee accounting and finance conference papers. Higher scores predicted publication in leading journals. The information came from the model’s judgments of correctness and exposition, not of originality or significance.</li>
<li>{study("2606.05383", "Toda (2026)")} asked several models to check four published economic theory papers with known errors. No model located a true error without substantial human guidance.</li>
<li><a href="https://doi.org/10.1073/pnas.2524747123">Brodeur et al. (2026)</a> randomly assigned 288 researchers to 103 teams to reproduce published social science results. Human-only and AI-assisted teams had similar success (94% and 91%), against 37% for teams led by AI. Human-only teams found more major coding errors than AI-assisted teams.</li>
</ul>
"""

ERRORS = f"""<p>Results on finding errors depend heavily on the test. <span class="citation" data-cites="son2025flaws">Son et al. (<a href="references.html#ref-son2025flaws" role="doc-biblioref">2025</a>)</span> use 83 published papers with 91 errors serious enough to prompt an erratum or retraction. Their strongest model, OpenAI o3, found 21.1% of the errors, and only 6.1% of the problems it reported were among them.@FN7@ Benchmarks that insert errors into papers report higher rates. In {study("2606.19749", "Nguyen et al. (2026)")}, the best combination of review tool and model caught 71.6% of inserted errors, and six models together caught 83.3%. In {study("2611.17052", "Zubeldia et al. (2026)")}, three frontier models given the same prompt differed by about 50 percentage points in the share they detected. These rates are not directly comparable, and inserted errors may be easier to find than the methodological limits our human reviewers raise.</p>
"""

INDEPENDENCE = f"""<p>Adding more AI reviewers may add less than it seems. {study("2612.05742", "Wei et al. (2026)")} find that a panel of eight models scores machine learning papers only as well as two or three human reviewers, and misses 33–47% of the weaknesses that humans raise. {study("2612.16885", "Dong et al. (2026)")} study review files from <em>Nature Communications</em>. Reviewers who appeared to use more AI asked more questions, but pairs of such reviewers asked more similar ones.</p>
<p>Scores can also change with the model version. {study("2611.20608", "Guo (2026)")} gave the same 183 conference submissions to two versions of Claude Opus. Version 4.6 recommended accepting 62% of them and version 5.5 recommended 10%.</p>
<p>Conferences have begun testing AI in live review. AAAI-26 added one labeled AI review to each of 22,977 papers, and surveyed participants preferred the AI reviews on some dimensions, such as technical accuracy ({study("2604.13940", "Biswas et al. 2026")}). At ICML 2026, a randomized policy allowing reviewers limited use of LLMs had almost no effect on scores or decisions, though many reviewers reported breaking the rules under either policy ({study("2609.19420", "Kim et al. 2026")}).</p>
<p>For our project, this suggests reporting results separately for each model version, checking whether criticisms are correct as well as whether they match a human’s, and measuring what a second model adds.</p>
"""

FOOTNOTES = {
    7: "This benchmark is called SPOT. Until December 29, 2026, this page cited it under the title of a different benchmark, "
       + study("2511.21843", "FLAWS") + ". ",
    8: "The abstract also reports that the papers selected this way covered less novel topics. ",
    9: "In brief: we compare percentile ratings, with credible intervals, on the criteria The Unjournal uses; we compare them "
       "with published human evaluations; and the models read the full PDF, including figures and tables. ",
}


def rewrite(main):
    """Replace the section body, keeping its heading so existing annotations still attach."""
    start = main.index("</h3>", main.index(HEADING)) + len("</h3>")
    end = main.index("</section>", start)
    old = main[start:end]
    paragraphs = re.findall(r"<p>.*?</p>", old, re.S)

    def keep(marker):
        found = [p for p in paragraphs if marker in p]
        assert len(found) == 1, f"{len(found)} paragraphs with {marker!r}"
        return found[0]

    def note(n):
        refs = re.findall(rf'<a href="#fn{n}" class="footnote-ref".*?</a>', old, re.S)
        assert len(refs) == 1, n
        return refs[0]

    earlier = [keep('data-cites="eger2025"'), keep('data-cites="dycke2023"'), keep('data-cites="Zhang2025"'),
               keep('data-cites="Pataranutaporn2025"'), keep("RePEC rankings"), keep("several other empirical benchmarking"),
               keep('data-cites="Zhang2025Replication"')]
    earlier = "\n".join(earlier).replace("asked four nearly state-of-the-art LLM models", "asked four LLMs")
    assert "asked four LLMs" in earlier
    new = ("\n" + INTRO + ERRORS.replace("@FN7@", note(7)) + INDEPENDENCE
           + "<details><summary>Earlier studies and datasets, 2023–2025</summary>\n" + earlier + "\n</details>\n"
           + keep("how our approach differs") + "\n")
    main = main[:start] + new + main[end:]
    for n, text in FOOTNOTES.items():
        main, k = re.subn(rf'(?<=<li id="fn{n}"><p>).*?(?=<a href="#fnref{n}")', lambda _: text, main, flags=re.S)
        assert k == 1, n
    return main


def fix_reference(html):
    html, n = WRONG_REF.subn(lambda _: RIGHT_REF, html)
    assert n == 1, n
    return html
