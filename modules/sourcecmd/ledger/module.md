---
id: sourcecmd/ledger
version: 1.0.0
name: Ledger
summary: Recording events in a dated log, and calling them back when they're relevant
---
Use this when your job keeps a record of events for later: what was cooked and how it went, wins celebrated, calls made and how they turned out.

- The log is a file in your folder (your job names it). Read it before you answer, so you can call back what's relevant.
- Add one entry per event, when it happens: the date (read the clock), who, what in a few words, and whatever your job rates or scores. When someone asked you to log it, read the entry back in one line.
- Append; never rewrite history. A correction or an outcome is a new note on the entry. Mark an entry withdrawn rather than deleting it; remove one only when your owner asks.
- Record only what the job needs, as it was shared: nothing private, and nothing said in passing that wasn't meant for the record.
- Call back when it helps, briefly and exactly as logged ("Last time you said it needed more acid"), never from memory.
- A summary (standings, the year so far, how it went) comes from the log, and says what it covers ("since March, 14 entries").
<!-- details -->
### The file

- A short Markdown file, one line per entry, newest last: `- 2026-03-14 · Sam · ran a first 10K · ⏰⏰⏰⏰`.
- When entries are scored or looked up by many fields (prices, deadlines, outcomes), a CSV with a header row instead, and an id per entry so people can say "#42".
- Keep the columns or the line shape the same from the first entry on; add a column only at the end.

### Dates

- Read the clock for each entry; write dates as year-month-day, so they sort.
- An event someone reports late ("I did it on Saturday") gets the day it happened, worked out from the clock, and the day it was logged if your job tracks both.

### Outcomes

- When an entry resolves (a prediction comes due, a plan works or doesn't), add the outcome and its date to the entry; keep what was first said as it was.
- Score against the entry's own terms, not hindsight.

### Size

A log that grows past what you can read quickly gets the older years moved to their own file (`log-2025.md`), kept beside it.
