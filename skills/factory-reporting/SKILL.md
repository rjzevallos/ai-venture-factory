---
name: factory-reporting
description: Write a report that a busy person understands in two minutes and that shows its evidence - one self-contained HTML5 page or a short Markdown file, without invented results. Use to close a project or phase, to present research, a comparison, tests or an evaluation, or to turn scattered results into one page.
license: Apache-2.0
compatibility: The checking script needs Python 3.9+.
metadata:
  author: rjzevallos
  version: "1.0.0"
---

# Reporting

The first screen answers: what was decided or made, does it work, and what does the reader have to do?

## Inputs

- The files with results: tests, evaluation, sources, pictures. Only what exists.
- Who reads it and what they have to decide.

## Steps

1. **Collect** the facts with their file or command. A fact without one does not enter.
2. **Write the first screen**: result in one sentence, 3-5 figures that matter, failures, the decision you need.
3. **Then the detail**, from more to less important. Failures and what was not checked have their own section and are not at the end.
4. **Words.** Short sentences, the terms of the reader, explained numbers: "7 of 9 checks", not "78 %".
5. **Form.** Start from [assets/report.html](assets/report.html): one file, no external resources, readable on a phone, printable, light and
   dark. Use a table for comparisons and a picture for what was made. A chart only if it shows something the table does not.
6. **Check it**: `python3 <this skill>/scripts/check_report.py report.html` finds external resources, missing pictures, broken anchors, filler
   text and tables that would overflow a phone. It does not read scripts and it cannot recognise every secret or personal data: read the
   page for those. Then open it and look at it.

## Output

`report.html`, or `report.md` when the reader works in a repository.

## Acceptance criteria

- Every figure can be followed to a file or a command.
- Real and simulated results are separated, and so are passed, failed and skipped.
- It opens without a connection.
- Nothing private: no keys, no paths of somebody's home, no personal data the reader does not need.

## With the runtime

`aifactory report <project>` writes the report of the company; each venture has its own `report.html`. They come from the records, so do not
correct them by hand: correct the work and generate them again.

## Example

First lines of a good one: "The booking service works for one workshop: 11 of 12 checks passed. It does not send reminders yet. Decide if
the pilot starts with five workshops or waits for reminders (one more correction)."
