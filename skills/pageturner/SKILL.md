---
name: pageturner
description: Turns a document someone will not read (PDF, EPUB, Word, Markdown, HTML, notes) into an offline HTML guide they will finish. Each section starts with a decision to make, then gives a plain-language takeaway, pop-up definitions, practice, and saved progress. Use when someone finds a document long or dull, or wants a study guide, course, or companion for a book, handbook, policy, or report.
---

# Pageturner

The reader skims and quits when a page asks for patience before it gives anything back. Your guide makes them act in the first minute: every key section opens with a **decision** they make, then pays it off with a one-line **takeaway** and the reasoning behind it.

Do the steps in order.

## 1. Pin the reader and the goal

Finish the sentence: "After this guide, the reader can ___." Make it something they could do at work tomorrow. If the user did not say who reads it, assume a busy, smart newcomer to the topic.

If the document serves different jobs, name 2 to 4 **paths**, each titled with a goal in the reader's words, such as "Run my first interview this week".

Done when: the sentence is written and each path has a goal title.

## 2. Extract the source

Run `python scripts/extract.py <source> -o source.txt`. It handles PDF, EPUB, DOCX, HTML, Markdown and plain text, and marks every section with its location. Read all of it.

- A warning about pages with no text means scanned pages. Tell the user OCR is needed, and do not guess their content.
- Tables from PDFs often come out scrambled. Check any table you rely on against the original page.
- Without Python, read the document directly and record locations by hand.

Done when: every part of the source is mapped to a guide section or listed as skipped with a reason.

## 3. Plan the sections

One section per idea the reader must act on, about 300 to 700 words, 2 to 5 minutes. Group sections with `part` when the source has parts or chapters. Write the outline as `id`, title, takeaway.

Done when: the takeaways in order tell the whole story of the source.

## 4. Write each section

Read [Guide format](references/guide-format.md) before writing the JSON. It is the contract the builder enforces.

- Give about half the sections a `case`: a realistic choice the reader can make before reading. Build it from the source's trade-offs, thresholds, common mistakes and worked examples, and explain why in the feedback on every choice.
- Write the `takeaway` as the one sentence the reader should remember, and start the first paragraph with something new.
- Write `blocks` in plain words, with sentences under about 20 words and one concrete example from the source. Use tables for comparisons and `steps` for procedures. Formulas and caveats belong here, under "Show the reasoning".
- Define each technical term once in the `glossary`, and link it with `[[Term]]` at its first use in each section.
- End with an `action`. Use a `worksheet` with a `template` instead when the reader should produce something they keep, such as a checklist, rubric or plan.
- Cite the location from step 2 in each section's `source`.
- Rewrite the source in your own words, quote at most a short phrase, and label any example you invent as "Illustrative".

## 5. Build and check

Run `python scripts/build.py guide.json guide.html`. Fix every error it lists and run it again. It writes one HTML file with the reader and the guide inside. The file needs no server and makes no network requests.

Without Python, give the user the guide JSON and tell them to open the reader at https://hybridbonfire.github.io/pageturner/reader.html (or `assets/reader.html`), paste the JSON, and click "Save as HTML".

Then open the HTML at phone width and confirm:

- [ ] The first screen shows a button that starts a case or the first section.
- [ ] A wrong answer explains why, and a right answer reveals the takeaway.
- [ ] Glossary links open a definition.
- [ ] Every number, name and claim matches the source.

Deliver the HTML path, the guide JSON for later edits, and any extraction gaps.

## Sharing

The HTML contains the guide's text. Build guides from copyrighted material for personal use only, unless the user holds the rights to share it. Ask before you publish a guide or upload a source document to any service.
