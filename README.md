# pageturner

pageturner is an agent skill that turns a document people will not read into an offline HTML guide they will finish. It works with Claude, Codex, Gemini, Cursor, Copilot, ChatGPT and any model that takes a system prompt.

Give your agent a PDF, EPUB, Word file, Markdown or notes. It writes short sections that open with a decision the reader makes, then pay it off with a one-line takeaway, plain-language reasoning and a practice task. A bundled builder packs everything into one HTML file that works offline, even on a phone.

**Demo:** [hybridbonfire.github.io/pageturner](https://hybridbonfire.github.io/pageturner/) is a 15-minute guide built from the handbook in [examples/user-interviews](examples/user-interviews).

## What the reader gets

| Feature | What happens |
|---|---|
| Decision first | A section opens with "Make a call". The right answer reveals the takeaway |
| Goal paths | Routes such as "Run my first interview this week" set Next and progress |
| Pop-up definitions | Dotted terms open a plain definition. A glossary page lists them all |
| Review | Questions missed on the first try wait in a review list until answered right |
| Your turn | Worksheets save answers on the device. "My notes" exports them as Markdown |
| Resume | "Continue" reopens the last section at the same scroll position |
| Private | One file, system fonts, no network requests. Progress stays in the browser |

The look is blue, white and black, with light and dark modes.

## Install it for your tool

The skill folder is [skills/pageturner](skills/pageturner). Tools that read skills use it directly. Other tools use the matching single-file adapter in [adapters](adapters).

| Tool | Do this |
|---|---|
| Claude Code | Copy `skills/pageturner` to `~/.claude/skills/`, then ask for a guide or run `/pageturner` |
| Claude apps | Zip the `skills/pageturner` folder and upload it as a custom skill |
| Codex CLI | Copy `skills/pageturner` to `~/.codex/skills/` or `~/.agents/skills/` |
| Gemini CLI | Copy `skills/pageturner` to `~/.agents/skills/`, or copy `adapters/GEMINI.md` into your project |
| Cursor | Copy `adapters/cursor/pageturner.mdc` to `.cursor/rules/` |
| GitHub Copilot | Copy `adapters/copilot-instructions.md` to `.github/copilot-instructions.md` |
| Other coding agents | Add `adapters/AGENTS.md` to your project's `AGENTS.md` |
| ChatGPT, Gemini, any chat model | Paste `adapters/system-prompt.md` into custom instructions, a custom GPT or Gem, or the system prompt |

```sh
git clone https://github.com/hybridbonfire/pageturner
cp -r pageturner/skills/pageturner ~/.claude/skills/
```

With an adapter, copy `skills/pageturner` into your project as `pageturner/` so the agent can run the scripts. Without the scripts, the agent reads the document itself and hands you the guide as JSON.

## Use it

Ask in plain words, and say who will read the guide:

> Turn handbook.pdf into a pageturner guide for new support agents.

The agent runs five steps: pin the reader's goal, extract the source, plan sections, write `guide.json`, then build and check the HTML. You get `guide.html` to share and `guide.json` to edit later.

The two scripts also work on their own:

```sh
python skills/pageturner/scripts/extract.py handbook.pdf -o source.txt
python skills/pageturner/scripts/build.py guide.json guide.html
```

`extract.py` splits a PDF, EPUB, DOCX, HTML, Markdown or text file into sections. It tags each section with its page or chapter. `build.py` checks the guide against the format and names every field that fails.

**No Python, or a chat-only model?** Open the [blank reader](https://hybridbonfire.github.io/pageturner/reader.html), paste the JSON the model wrote, and click "Save as HTML". The guide never leaves your browser.

## Guide format

A guide is one JSON object with sections, optional goal paths and a glossary. Each section has a takeaway, blocks of explanation, and optionally a case, an action or a worksheet. The full contract is in [guide-format.md](skills/pageturner/references/guide-format.md), and [examples/user-interviews/guide.json](examples/user-interviews/guide.json) uses every feature.

## Requirements

- Python 3.8 or later, standard library only.
- For PDFs, the `pdftotext` command from poppler, or `pip install pypdf`. Scanned PDFs need OCR first. The extractor lists the pages that have no text.
- Readers need any current browser and nothing else.

## Sharing guides

A built guide contains its text, so treat it like a copy of the source. Share guides made from your own material or material you may redistribute. Guides made from books you own are fine for personal study. The skill asks before it publishes anything.

## Contributing

Edit `skills/pageturner` or the example `guide.json`, then rebuild the generated files and run the tests:

```sh
python tools/build_repo.py
python -m unittest discover tests
node tests/browser_test.mjs   # Node 22+, Chrome or Chromium
```

CI runs the same checks on every push. It fails when the adapters, demo or Pages site are out of date. The browser test opens the demo at phone width and currently reports:

```text
ok - first screen offers a case, fits 390px, shows two goals
ok - decision comes first; wrong answer explains and is recorded; right answer reveals the takeaway
ok - glossary link opens a definition
ok - missed question appears in review and clears on a right answer
ok - worksheet answer survives a reload
ok - a goal path drives next/previous and progress
ok - returning reader sees Continue
ok - blank reader rejects bad JSON, opens good JSON, and saves a standalone file
ok - dark mode toggle works
ok - no exceptions and no network requests
```

## License

MIT. See [LICENSE](LICENSE). The example handbook is original text under the same license.
