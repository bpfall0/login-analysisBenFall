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

Independence Day (7/4) doesn't match. Memorial Day, Labor Day and Thanksgiving were each about 2% of the baseline, as you'd expect for a closed office. July 4 shows 8,533 attempts, 102% of a normal Monday. The breakdown shows why: 8,445 attempts came from one username, EJeanneau51. 8,444 of them failed, came from North Korea, used about 100 rotating IPs, and arrived about one per second from 04:11 to 06:31. That pattern is an automated password-guessing attack timed for a holiday, when no one is watching. Without it, July 4 had 88 attempts, the quietest holiday. To investigate:

Confirm the successful login at 08:24 from the account's usual Illinois IP was really Evyn Jeanneau, and check what the session accessed.
Check whether any of the North Korean IPs reached other usernames.
Ask why no lockout or alert stopped 8,444 failures.
Find out why EJeanneau51 stopped logging in after 10/17.

- Do you agree? [yes/no, and why or why not]

  I would agree. July 4th i would think would be a day where there is heavy traffic though there isn't.

## Part 6 — Travel distance

Your threshold and what the bot flagged:

[What threshold or rule did you use, and how many pairs did it flag?]

The agent's take:
- Agent's answer: [paste it]

A flagged pair is worth investigating when:

the jump is physically implausible and repeats with no travel pattern behind it;
the second login comes from a new or unusual IP;
the login after the jump failed;
logins appear from both places within the same day.

It's explainable when one end is a known default or imprecise location, the user has a consistent second home base, or the IP is a known VPN or corporate exit point. Three calls:

MPiddlesden66, 6/16 23:46 Illinois → 6/17 07:53 California (1,782 mi in 8.1 h, 219 mph). Investigate. A red-eye flight is just about possible once, but this account switches between California and Illinois 49 times across the year. Every day starts around 7:50 in either state, from 17 different IPs, and this login failed. Repeated overnight swaps like that suggest either a VPN or two people sharing one account. Ask the employee and IT which it is.
MPiddlesden66, 6/13 23:10 California → 6/14 07:49 Illinois (1,766 mi, 8.6 h, 204 mph). Same call: investigate as part of the same pattern, not as a separate incident. On its own, a successful overnight move could be travel. It's the repetition that makes it suspicious.
DGrose49, 11/15 23:50 → 11/16 07:57, "Kansas" to "Kansas" (492 mi, 8.1 h, 60.6 mph). Explainable: a location-data issue. One end is (38.0, -97.0), the generic "somewhere in the U.S." point geolocation databases use when they can't place an address. The other end is actually in Champaign, Illinois. No travel happened. The fix is to enrich this IP range with better location data, not to investigate the user.

- Do you agree? [yes/no, and why or why not]

Yes, I'd agree that there is a data quality issue rather than a travel issue with the Kansas pairs. I'd check with IT whether the IPs that belong to a certain company's VPN. 

## Part 7 — What we found on our own

[What did you look for? What (if anything) did you find? Do you think it's worth escalating? What's one additional check that would help you decide?]

I checked to see if accounts lock after repeated logins. If the system locked an account after a few failures, no username really should be popping up more than the set threshold. 
I've found there isn't really a chance for there to be an existing login lock feature. I would see if IT knows the structure of the system and see if there is a lockout feature.
