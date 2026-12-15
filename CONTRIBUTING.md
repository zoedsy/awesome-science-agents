# Contributing to Awesome-Science-Agents

Thanks for helping curate this list! This guide explains how to add, edit, or report entries.

Browse the collection in the **[interactive Science Agent Atlas](https://zoedsy.github.io/awesome-science-agents/?lang=en)**, with Chinese/English paper guides, figures, tables, and institutions.

## Quick start

1. Fork the repo and create a branch off `main`.
2. Edit `README.md` to add or update an entry.
3. Keep the atlas in sync: update the bilingual notes, run `npm run build`, and commit the generated data, reading pages and sitemap following the [dashboard maintenance guide](docs/DASHBOARD.md#maintain-the-collection). If you only have a paper suggestion, use the issue template below.
4. Run `npm test`, then open a Pull Request. Site checks and Markdown lint run automatically; `awesome-lint` is advisory.

If you only want to suggest a paper without filing a PR, open an issue using the **Paper Submission** template.

## Entry format

Every entry follows this single-line template:

```markdown
[YYYY-MM] ![tag1] ![tag2] "Title." Authors. Venue YYYY. [paper](url) | [code](url) | [project](url)
```

Rules:

- **Date**: ISO-style `[YYYY-MM]` based on the first public release (preprint date is fine). Wrap in square brackets. Use the original paper/preprint date for paper entries and the first public code release for code-only entries; later revisions do not reset the date. If an earlier white paper predates arXiv, link the dated primary source.
- **Tags**: 1–3 shields.io badges from the taxonomy below. Order them most-specific first.
- **Title**: in double quotes, ending with a period inside the quotes.
- **Authors**: `First Last et al.` if more than three authors. Drop entirely only if truly unavailable.
- **Venue**: journal/conference name + year (e.g. `NeurIPS 2025`, `Nature 2024`). For preprints use `arXiv YYYY` or `bioRxiv YYYY`.
- **Links**: `[paper]` is required when a paper exists. Add `[code]`, `[project]`, `[platform]`, `[blog]` as available, separated by ` | `.

Example:

```markdown
[2025-12] ![Multi-Agent](https://img.shields.io/badge/Multi--Agent-1f6feb) ![Materials](https://img.shields.io/badge/Materials-2da44e) "CASCADE: Cumulative Agentic Skill Creation through Autonomous Development and Evolution." Xu Huang et al. arXiv 2025. [paper](https://arxiv.org/abs/2512.23880)
```

## Tag taxonomy

Type tags (blue, `1f6feb`):

- `Multi-Agent` — system orchestrates multiple LLM agents
- `LLM-Tool` — single agent + tool use
- `Benchmark` — evaluation suite or dataset
- `Survey` — review/survey paper
- `Framework` — reusable codebase or library
- `Platform` — hosted product / web platform

Domain tags (green, `2da44e`) — pick when relevant:

- `Materials`, `Chemistry`, `Drug-Discovery`, `Genomics`, `Clinical`, `Bioimaging`, `Simulation`

Badge URL format: `https://img.shields.io/badge/<TAG>-<COLOR>` (use `--` to escape literal hyphens, e.g. `Multi--Agent`).

## Sorting

Within each section, entries are sorted **reverse-chronologically by `YYYY-MM`**. Same-month entries: sort by arXiv id descending (or alphabetically if no arXiv id).

## Section choice

| Section | What goes here |
| --- | --- |
| 🌐 Science General | Cross-domain agentic systems, AI scientists, research copilots |
| 🔄 Self-Evolving Agents and Continual Learning | Cross-domain scientific agents that accumulate experience, learn skills, adapt parameters, or improve their own research machinery; selected RSI foundations with an explicit scientific-research connection |
| 📊 Benchmarks & Evaluation | Datasets, leaderboards, eval frameworks |
| ⚛️ Physical Sciences | Physics, Chemistry, Earth Sciences, Astronomy, Materials |
| 🧬 Life Science | Biology, Medicine, Neuroscience, Bioinformatics |
| 👥 Social Science & Simulation | Economics, sociology, political science, generative agent simulation |

If unsure, suggest a section in your PR description and a maintainer will help.

## Self-evolution and continual-learning entries

Describe what actually changes: external memory, reusable skills/tools, candidate scientific programs, model parameters, or the improvement procedure itself. Distinguish adaptation on one problem from transfer across tasks and retention of earlier capabilities. Use the [reading guide](docs/self-evolving-science.md) for examples.

Keep domain-specific applications in their scientific section and benchmarks in **Benchmarks & Evaluation**; use the guide to connect them without duplicating entries. Clearly identify general RSI papers as methodological foundations and state the setting in which they were evaluated. A title containing "self-evolving" or "RSI" alone does not establish broad recursive improvement.

Verify paper metadata and code links using the paper or official project. Link runnable implementations as `[code]`, descriptive landing pages as `[project]`, and omit unavailable links. Keep preprints labeled as preprints unless a venue is confirmed by a primary source.

## PR checklist

- [ ] Entry follows the format template above
- [ ] Date is correct (`YYYY-MM`, first public release)
- [ ] Tags chosen from the taxonomy
- [ ] Placed in the correct section, in correct chronological order
- [ ] All links resolve (try them in an incognito window)
- [ ] No duplicate of an existing entry
- [ ] `npm test` passes and generated pages/data are committed
- [ ] Markdown lint passes (`npx markdownlint-cli2 "README.md" "CONTRIBUTING.md"`); review advisory `awesome-lint` output

## Reporting broken links

Open an issue using the **Broken Link** template. PRs that fix dead links are welcome.

## Licensing contributions

For new contributions submitted under the [licensing policy](LICENSE), you agree to license your original software contributions (website-template code, build scripts, tests, and software configuration) under [MIT](LICENSES/MIT.txt), and your original collection content (paper-list entries, reading guides, documentation, and catalog data) under [CC0 1.0 Universal](LICENSES/CC0-1.0.txt), unless explicitly agreed otherwise before merging.

Only contribute material you have the right to submit under the applicable terms. Identify third-party material and preserve its notices and source links. Existing CC0 permissions remain effective; this policy does not relicense earlier contributions or require public acknowledgement for them.

## Code of conduct

Be respectful. We follow the [Contributor Covenant](https://www.contributor-covenant.org/). Submitting irrelevant content, spam, or self-promotion without scientific merit will be closed without discussion.
