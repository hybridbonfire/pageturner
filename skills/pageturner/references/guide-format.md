# Guide format

A guide is one UTF-8 JSON object. `scripts/build.py` and the reader both reject a guide that breaks these rules, and they name the field that failed.

## Whole guide

| Field | Required | Meaning |
|---|---|---|
| `title` | yes | Guide title, shown in the header and the browser tab |
| `subtitle` | no | One line under the title: what the reader will be able to do |
| `intro` | no | Two or three sentences shown under the start buttons |
| `source` | no | What the guide is based on, such as `Based on: Team handbook, v3 (2025)` |
| `sections` | yes | The sections, in reading order |
| `paths` | no | Goal-based routes through the sections |
| `glossary` | no | Terms with plain definitions, shown as pop-ups and on a glossary page |

## Section

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Stable, unique, lowercase with hyphens: `pick-a-metric` |
| `title` | yes | 3 to 8 words that state the idea |
| `takeaway` | yes | One sentence the reader should remember |
| `part` | no | Group label in the contents, such as `Part 2 · Measure`. Consecutive sections share it |
| `case` | no | A decision the reader makes before the explanation (below) |
| `blocks` | yes | The explanation. Can be empty |
| `action` | no | One thing to do in the reader's own work |
| `worksheet` | no | `{"prompt": "...", "template": "..."}`: a text box the reader fills in. The answer is saved and can be copied |
| `source` | no | Where this comes from: `Chapter 3, Audit logs` or `PDF p. 12` |
| `minutes` | no | Reading time. Filled in at 200 words a minute when left out |

With a `case`, the page shows the question first. The takeaway and a collapsed "Show the reasoning" panel appear after a right answer or "Show me the answer". Without a case, the takeaway and the blocks show straight away.

## Case

```json
"case": {
  "question": "The judge passes 57% of answers. Do you report 57% as the success rate?",
  "choices": [
    {"text": "Yes, it is what we measured.", "feedback": "The judge also makes mistakes, so its raw rate is biased."},
    {"text": "No, correct it for the judge's error rates first.", "feedback": "Right. With known TPR and TNR you can estimate the true rate."}
  ],
  "answer": 1
}
```

Two to four choices. Each needs feedback that says why, not only "correct" or "wrong". `answer` is the 0-based index of the right choice. Put all context the reader needs into the question.

## Blocks

| `type` | Fields | Use for |
|---|---|---|
| `p` | `text` | A paragraph |
| `heading` | `text` | A subheading inside the section |
| `list` | `items`, optional `ordered: true` | Lists |
| `steps` | `items: [{"title", "text"}]` | A procedure or framework to follow in order |
| `table` | `headers`, `rows` | Comparisons. Every row has as many cells as there are headers |
| `note` | `text`, optional `label` | An aside, caveat or example, shown tinted |

## Paths

```json
"paths": [
  {"id": "first-interview", "title": "Run my first interview this week",
   "description": "The five sections you need before Friday.", "sections": ["why-interviews-lie", "write-questions"]}
]
```

A path lists existing section ids in the order to read them. Name it after the reader's goal. While a path is active, Next and Previous follow it and the progress bar counts only its sections.

## Text markup

Any text field accepts `**bold**`, `*italic*` and glossary links. `[[Term]]` links to the glossary entry `Term`. `[[shown words|Term]]` shows different words. Every link must match a glossary `term` (case does not matter). The renderer escapes everything else, so HTML in text shows as text.

## Glossary

```json
"glossary": [{"term": "Leading question", "definition": "A question that suggests the answer you hope to hear."}]
```
