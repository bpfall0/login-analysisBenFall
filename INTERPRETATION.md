# Findings and Interpretation

**Course/NetID:** [fill in, e.g. "ACC 625, jsmith22"]

This file is entirely yours — `bot.py` never reads or writes it. `FACTS.md`, the CSVs, and the charts are the computed half of this lab; this file is the judgment half. Replace every bracketed placeholder below with your actual answer. A few sentences per item is normally enough.

## Part 2 — Logins by day of week

[Does the day-of-week pattern make sense? Does the chart make anything easier to see than the numbers alone?]

The day of the week pattern seems to be consistent with what I would expect. Failures occur consistently on weekdays and usage drops on the weekends.
## Part 3 — The failure-rate list

[What did you notice at the very top of the username failure-rate ranking, and why is it suspicious?]

Admin had a 100% failure rate in logins, which points to this not being a legitimate login account.

**Post-termination logins:** [A sentence or two describing what you found.]
Found one account with 8,445 logins all in one date pointing to a post termination account error or something like that.

**Inactive accounts (30+ days, not terminated):** [A sentence or two describing what you found.]

I found that a majority (1003/1474 employees) had not recorded a single login attempt with is odd and likely points to inactive accounts.

**Non-employee logins:** [A sentence or two describing what you found.]
Admin was the outlier here with a 100% failure rate.

## Part 4 — Who deleted the records

Your candidate and one-sentence reasoning:

Alena Bouvaird as she is the only one with many successful consecutive logins.

The agent's take:
- Agent's answer: [paste it]
I don't think the Bovaird reasoning holds up, and a skeptical manager would catch why within minutes. I checked it against the log (her username is ABovaird72):

She isn't unusual for consecutive successes. Her longest run of successful logins is 52. At least ten other users have longer runs, up to 138 (HHusby56). Her failure rate of 15.67% is ordinary too.

She logged in normally on all 13 days when records went missing, 741 attempts in total. That shows she was working those days. It doesn't connect her to the 439 deleted entries
- Do you agree? [yes/no, and why or why not]
Yes, I would say Claude was a bit more articulate than I was.

## Part 5 — Holidays

Your baseline/expectation and what the bot found:

[What did you expect, and what did the bot compute?]

The agent's take:
- Agent's answer: [paste it]
- Do you agree? [yes/no, and why or why not]

## Part 6 — Travel distance

Your threshold and what the bot flagged:

[What threshold or rule did you use, and how many pairs did it flag?]

The agent's take:
- Agent's answer: [paste it]
- Do you agree? [yes/no, and why or why not]

## Part 7 — What we found on our own

[What did you look for? What (if anything) did you find? Do you think it's worth escalating? What's one additional check that would help you decide?]
