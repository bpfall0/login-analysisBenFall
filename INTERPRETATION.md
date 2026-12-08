# Findings and Interpretation

**Course/NetID:** [fill in, e.g. "ACC 625, jsmith22"]

This file is entirely yours — `bot.py` never reads or writes it. `FACTS.md`, the CSVs, and the charts are the computed half of this lab; this file is the judgment half. Replace every bracketed placeholder below with your actual answer. A few sentences per item is normally enough.

## Part 2 — Logins by day of week

The day-of-week pattern is what I would expect for an office that works Monday to Friday. Each weekday carries about 18–20% of all attempts, and volume drops sharply on weekends (Saturday 4.6%, Sunday 1.7%). The chart makes that weekday/weekend cliff obvious at a glance, which is harder to see in a column of six-digit numbers.

## Part 3 — The failure-rate list

The top of the ranking is **Admin**, with 1,277 attempts and a 100% failure rate. It is suspicious because Admin is not on the employee roster, never logged in successfully once, and its attempts come from 330 different IPs in 42 countries, none of them the U.S. That looks like outsiders repeatedly guessing a generic administrator username, not a real user. Second is **EJeanneau51** (82% failed), but almost all of those failures are a single day (see Part 5); excluding that day, the account fails only 8.9% of the time.

**Post-termination logins:** 4,595 logins (3,413 successful) came from 5 employees after their termination date. The worst is **KMathwen54 (Kameko Mathwen)**, terminated in September 2013 yet still logging in successfully 2,289 times throughout 2022, which means the account was never disabled. Four other accounts kept working for 8–63 days after termination (BAldington1, DOlech99, HMacMenamin51, RGiannoni72), which points to a slow or missing de-provisioning process.

**Inactive accounts (30+ days, not terminated):** Of the 469 still-employed staff, 5 had no successful login in the 30 days before 12/1/2022 (`inactive_accounts.csv`). Three never logged in successfully during the log period, and 2 stopped: AFilon70 (last success 8/16, 107 days) and **EJeanneau51** (last success 10/17, 45 days). EJeanneau51 going quiet after being targeted in July is worth a follow-up. (Correction to my earlier note: the 1,003 roster entries with no logins are mostly the 1,005 *terminated* employees, so they are not active accounts going unused.)

**Non-employee logins:** Only one username in the log is not on the roster, **Admin**: 1,277 attempts, 0 successful, spread evenly over all 7 months from 42 countries and never from an IP any employee uses. The attempts failed, but the fact that they continued for seven months shows nobody was blocking them.

## Part 4 — Who deleted the records

Your candidate and one-sentence reasoning:

**DSketch54 (David Sketch).** On all 13 days with missing LogEntry numbers, he has no surviving login records, although he logs in on about 61% of other days; no other user's attendance drops anywhere near that much. The gaps also match his habits: each gap day's first gap falls between 11:49 and 11:59 (he normally starts at 11:xx), and the median gap day is missing 32 records, exactly his median daily attempts. That shows the deleted records were most likely his own logins; confirming *who* deleted them needs the database's change log.

(My first guess was Alena Bovaird, but the data doesn't support it: her longest run of successful logins, 52, is ordinary, and she logged in normally on all 13 gap days.)

The agent's take:
- Agent's answer: [paste it]
- Do you agree? [yes/no, and why or why not]

## Part 5 — Holidays

Your baseline/expectation and what the bot found:

**Expectation:** for each holiday, the median number of attempts on the same weekday in the 4 weeks before and after. I left out other holidays and days with deleted records. I compared same weekdays because volume varies by weekday, and used the median so one odd day can't skew it. If the office is closed, a holiday should fall far below that, and probably below a normal Sunday (median 703).

| Holiday | Actual | Expected | % of expected |
|---|---:|---:|---:|
| Memorial Day (5/30) | 164 | 8,246 | 2.0% |
| Independence Day (7/4) | 8,533 | 8,342 | 102.3% |
| Labor Day (9/5) | 169 | 7,890 | 2.1% |
| Thanksgiving (11/24) | 180 | 8,435 | 2.1% |

Three holidays look exactly like a closed office: about 2% of normal volume, about 115–125 users making a median of 1 attempt each, all from the U.S., with normal failure rates. **Independence Day is the exception.** 8,445 of its 8,533 attempts came from one account, EJeanneau51: 8,444 failed attempts from North Korea between 04:11 and 06:31, using 100 different IPs. Without that burst, the day had only 88 attempts (1.1% of expected), the quietest holiday of all. The account's next attempt was a *successful* login at 08:24 from its usual Illinois IP. That is most likely the real employee, but it needs to be confirmed.

The agent's take:
- Agent's answer: [paste the Chat agent's answer to the holiday_summary.csv prompt]
- Do you agree? [yes/no, and why or why not]

## Part 6 — Travel distance

Your threshold and what the bot flagged:

**Rule:** using only U.S. attempts, compare each username's consecutive logins. Flag a pair if the two locations are **at least 100 miles apart and** the user would have had to average **at least 50 mph** over the time between them. The 100-mile floor filters out IP-location noise: 99.9% of consecutive pairs are within 61 miles. Averaging 50 mph door to door means driving all night without stopping, or flying, so a normal move between logins should fall well below it.

**Result:** **73 pairs flagged**, on 6 usernames (`distance_flags.csv`). **0 are on the same day**: every flagged pair spans an overnight gap, and none is faster than 220 mph, so nothing is physically impossible. The flags fall into two groups:
- **MPiddlesden66 (49 pairs):** switches between California and Illinois (about 1,780 miles apart) overnight, again and again, all year. That's Illinois on 75 days and California on 59, never both on the same day, and every day starts around 7:50 a.m. local time. No one commutes 1,780 miles overnight 49 times, so this is likely a VPN, or two people sharing one account.
- **Five Kansas users (24 pairs):** these are a location-data artifact. One end of each pair is (38.0, -97.0), the generic "somewhere in the U.S." default point. The other end is actually in Champaign, Illinois, even though the State column says Kansas.

The agent's take:
- Agent's answer: [paste the Chat agent's answer to the distance_flags.csv prompt]
- Do you agree? [yes/no, and why or why not]

## Part 7 — What we found on our own

**What I looked for:** I looked at how many failed logins a username can have in a row, and whether a successful login can come straight after a long run of failures. If the system locked accounts after a handful of failures (5 is a common setting), no run should go past 5. Along the way I also checked odd hours (00:00–04:00), single-day volume spikes compared with each user's own normal, and IPs shared across users. Those turned up nothing new: the only overnight activity is EJeanneau51's attack, the 10× spikes come from a single home IP with normal failure rates (long workdays), and the widely shared IPs are office connections.

**What I found:** there is no sign that accounts ever lock. There are 338 runs of more than 5 failures on 112 usernames, and 337 of them end in a successful login, usually from the same IP within seconds. ABragger43 had 16 failures in a row and then got in. At the extreme, EJeanneau51 took 8,444 failed attempts in about 2.5 hours and Admin took 1,277 over seven months, and neither was ever blocked. Most of the ordinary runs look innocent (one IP, mistyped passwords). The real problem is the missing control: with no lockout, someone can keep guessing a password indefinitely, as the July 4 attack shows (`failure_runs.csv`, `chart_longest_failure_run.png`).

**Worth escalating?** Yes. This is a control-design gap relevant to SOC 2 security criteria, whether or not any account was actually compromised.

**One additional check:** get the system's password and lockout configuration from IT and compare it with the log. If a lockout is configured, these runs show it isn't working. If none is configured, that is the finding.
