# FACTS

_Generated automatically by `bot.py`. Do not edit by hand — re-run `python bot.py` to regenerate._

## Data quality — null values

Null means *missing/unknown*, not zero. Counts of empty cells per column:

| File | Column | Null cells |
|---|---|---:|
| login_log | LogEntry | 0 |
| login_log | UserName | 0 |
| login_log | Date | 0 |
| login_log | LoginTime | 0 |
| login_log | LoginSuccess | 0 |
| login_log | IPAddress | 0 |
| login_log | Latitude | 0 |
| login_log | Longitude | 0 |
| login_log | State | 0 |
| login_log | Country | 0 |
| employee_data | UserName | 0 |
| employee_data | FirstName | 0 |
| employee_data | LastName | 0 |
| employee_data | StartDate | 3 |
| employee_data | EndDate | 469 |

In `employee_data`, a null `EndDate` means the person is still employed; a null `StartDate` means the hire date is unknown.

## Part 2 — Basic facts

**a. Total login attempts:** 1,292,180

**b. Failed logins:** 256,435 of 1,292,180 attempts with a known outcome = **19.85%** (0 attempts with a null/unrecognized outcome excluded)

**c. Login attempts by day of week:** (0 attempts with a null/invalid date excluded)

| Day | Attempts | Share |
|---|---:|---:|
| Monday | 235,521 | 18.23% |
| Tuesday | 252,117 | 19.51% |
| Wednesday | 249,695 | 19.32% |
| Thursday | 232,287 | 17.98% |
| Friday | 240,374 | 18.60% |
| Saturday | 59,952 | 4.64% |
| Sunday | 22,234 | 1.72% |

![Login attempts by day of week](chart_logins_by_day_of_week.png)

**d. Average login attempts per employee per active day:** **19.64**

(1,292,180 attempts ÷ 65,795 user-days with at least one attempt. Only days on which a user actually attempted a login count toward that user's denominator. 0 attempts with a null UserName or Date excluded.)

Restricted to usernames on the employee roster only: **19.68** (1,290,903 attempts ÷ 65,604 active user-days).

## Employee login totals

`employee_logins.csv` — every employee on the roster joined to the login log, with total successful and failed logins (0 if none), sorted by SuccessfulLogins descending.

**Row count:** 1,474 (one per employee; roster has 1,474 employees)

- Employees with no login attempts at all: 1,003
- Employees with zero successful logins: 1,003
- Successful + failed logins across all employees: 1,035,745 + 255,158 = 1,290,903

## Failure rate by username

Every username in the log ranked by the percentage of its attempts that failed. Full ranking (472 usernames): `username_failure_rates.csv`.

- Overall failure rate: 19.85%
- Median username failure rate: 18.69% (range 5.28% – 100.00%)
- Fewest attempts by any ranked username: 279 (so no rate is based on a tiny sample)
- Usernames not on the employee roster: 1

**Top 15:**

| Rank | UserName | Employee | On roster | Attempts | Failed | Failure rate |
|---:|---|---|---|---:|---:|---:|
| 1 | Admin | — | **No** | 1,277 | 1,277 | 100.00% |
| 2 | EJeanneau51 | Evyn Jeanneau | Yes | 10,526 | 8,630 | 81.99% |
| 3 | ABragger43 | Adele Bragger | Yes | 2,504 | 1,429 | 57.07% |
| 4 | LEvennett22 | Leyla Evennett | Yes | 1,473 | 786 | 53.36% |
| 5 | MVedeniktov67 | Margery Vedeniktov | Yes | 2,569 | 1,218 | 47.41% |
| 6 | GDunstone64 | Galvin Dunstone | Yes | 2,580 | 1,215 | 47.09% |
| 7 | MCowdray63 | Moses Cowdray | Yes | 1,239 | 570 | 46.00% |
| 8 | EMaclaine19 | Ebba Maclaine | Yes | 2,235 | 1,008 | 45.10% |
| 9 | SSpeariett40 | Stafford Speariett | Yes | 1,320 | 580 | 43.94% |
| 10 | EDoveston85 | Emelina Doveston | Yes | 4,220 | 1,748 | 41.42% |
| 11 | JGuerra86 | Jarrod Guerra | Yes | 2,266 | 928 | 40.95% |
| 12 | WDeller12 | Westbrooke Deller | Yes | 1,643 | 654 | 39.81% |
| 13 | ZGirodias96 | Zollie Girodias | Yes | 2,090 | 816 | 39.04% |
| 14 | LMaylor89 | Lyndell Maylor | Yes | 1,356 | 510 | 37.61% |
| 15 | MForrestor62 | Marcello Forrestor | Yes | 1,161 | 427 | 36.78% |

![Top 15 usernames by login failure rate](chart_failure_rate_top_usernames.png)

### Detail on the 5 highest failure rates

| UserName | Active days | First – last date | Distinct IPs | Top countries (attempts) | Busiest day (attempts, failed) | Failure rate excl. busiest day |
|---|---:|---|---:|---|---|---:|
| Admin | 191 | 2022-05-01 – 2022-11-30 | 330 | China (220), Canada (168), Germany (159) | 2022-05-17 (15, 15; 08:49:44–17:56:39; China, Australia) | 100.00% |
| EJeanneau51 | 116 | 2022-05-01 – 2022-10-17 | 117 | North Korea (8,444), United States (2,082) | 2022-07-04 (8,445, 8,444; 04:11:00–08:24:40; North Korea, United States) | 8.94% |
| ABragger43 | 149 | 2022-05-02 – 2022-11-30 | 17 | United States (2,504) | 2022-06-02 (27, 19; 07:08:38–12:34:57; United States) | 56.92% |
| LEvennett22 | 140 | 2022-05-03 – 2022-11-30 | 17 | United States (1,473) | 2022-06-10 (20, 11; 13:50:55–20:29:14; United States) | 53.34% |
| MVedeniktov67 | 141 | 2022-05-02 – 2022-11-30 | 17 | United States (2,569) | 2022-10-31 (47, 27; 07:04:37–23:50:53; United States) | 47.22% |

## Non-employee logins

Attempts by usernames that do **not** appear in `employee_data.csv`. Raw rows: `non_employee_logins.csv`.

- **Attempts:** 1,277 (0.10% of all attempts)
- **Successful:** 0 · **Failed:** 1,277 (100.00% failure rate)
- **Distinct non-employee usernames:** 1
- **Active days:** 191 (2022-05-01 – 2022-11-30); attempts per active day: median 7, max 15
- **Distinct IP addresses:** 330; most-used IP appears 11 times
- **Attempts from an IP also used by an employee:** 0
- **Countries:** 42; attempts from the United States: 0
- **Time of day:** 05:00–23:59, median hour 12:00; 85.4% between 08:00 and 17:59

**By username:**

| UserName | Attempts | Successful | Failed | Case-insensitive match on roster? |
|---|---:|---:|---:|---|
| Admin | 1,277 | 0 | 1,277 | No |

**Top 10 countries:**

| Country | Attempts | Share |
|---|---:|---:|
| China | 220 | 17.23% |
| Canada | 168 | 13.16% |
| Germany | 159 | 12.45% |
| United Kingdom | 96 | 7.52% |
| Taiwan | 63 | 4.93% |
| Australia | 56 | 4.39% |
| Hong Kong S.A.R. | 55 | 4.31% |
| South Korea | 51 | 3.99% |
| Netherlands | 42 | 3.29% |
| Italy | 40 | 3.13% |

**By month:**

| Month | Attempts |
|---|---:|
| 2022-05 | 185 |
| 2022-06 | 198 |
| 2022-07 | 177 |
| 2022-08 | 179 |
| 2022-09 | 173 |
| 2022-10 | 188 |
| 2022-11 | 177 |

**By day of week:**

| Day | Attempts | Share |
|---|---:|---:|
| Monday | 234 | 18.32% |
| Tuesday | 275 | 21.53% |
| Wednesday | 231 | 18.09% |
| Thursday | 212 | 16.60% |
| Friday | 250 | 19.58% |
| Saturday | 53 | 4.15% |
| Sunday | 22 | 1.72% |

![Non-employee login attempts by country](chart_non_employee_by_country.png)

## Post-termination logins

Logins where the employee's `EndDate` is at least one day before the login `Date`. Employees with a blank `EndDate` (still employed) are excluded. Full list, sorted by LogEntry: `post_termination_logins.csv` (columns LogEntry, EmployeeName, EndDate, LoginDate, LoginSuccess).

- **Row count:** 4,595
- **Successful:** 3,413 · **Failed:** 1,182
- **Terminated employees involved:** 5 (of 1,005 terminated employees on the roster)

| UserName | EmployeeName | EndDate | First / last login after end | Max days after end | Logins | Successful | Failed |
|---|---|---|---|---:|---:|---:|---:|
| BAldington1 | Bancroft Aldington | 2022-10-04 | 2022-10-05 / 2022-11-29 | 56 | 458 | 379 | 79 |
| DOlech99 | Dennie Olech | 2022-09-28 | 2022-09-29 / 2022-11-30 | 63 | 440 | 409 | 31 |
| HMacMenamin51 | Hugues MacMenamin | 2022-11-18 | 2022-11-21 / 2022-11-30 | 12 | 319 | 239 | 80 |
| KMathwen54 | Kameko Mathwen | 2013-09-14 | 2022-05-02 / 2022-11-30 | 3,364 | 3,255 | 2,289 | 966 |
| RGiannoni72 | Richard Giannoni | 2022-11-22 | 2022-11-23 / 2022-11-30 | 8 | 123 | 97 | 26 |

**First 10 rows of the list:**

| LogEntry | EmployeeName | EndDate | LoginDate | LoginSuccess |
|---:|---|---|---|---|
| 5046603 | Kameko Mathwen | 2013-09-14 | 2022-05-02 | Success |
| 5046729 | Kameko Mathwen | 2013-09-14 | 2022-05-02 | Failure |
| 5046733 | Kameko Mathwen | 2013-09-14 | 2022-05-02 | Failure |
| 5046741 | Kameko Mathwen | 2013-09-14 | 2022-05-02 | Success |
| 5047269 | Kameko Mathwen | 2013-09-14 | 2022-05-02 | Failure |
| 5047279 | Kameko Mathwen | 2013-09-14 | 2022-05-02 | Failure |
| 5047291 | Kameko Mathwen | 2013-09-14 | 2022-05-02 | Failure |
| 5047297 | Kameko Mathwen | 2013-09-14 | 2022-05-02 | Success |
| 5047319 | Kameko Mathwen | 2013-09-14 | 2022-05-02 | Success |
| 5047833 | Kameko Mathwen | 2013-09-14 | 2022-05-02 | Failure |

## Inactive accounts

Still-employed staff (blank `EndDate`) with no successful login in the 30 days before 2022-12-01 (i.e. none on or after 2022-11-01). Full list: `inactive_accounts.csv`.

- Still-employed staff on the roster: 469
- **Inactive 30+ days: 5**
  - Never logged in successfully during the log period: 3 (of whom 2 have any attempt at all)
  - Logged in earlier, then stopped: 2
- Still-employed staff with a null `StartDate` among the inactive: 3

**Logged in earlier, then stopped:**

| UserName | Name | Last successful login | Days since |
|---|---|---|---:|
| AFilon70 | Audre Filon | 2022-08-16 | 107 |
| EJeanneau51 | Evyn Jeanneau | 2022-10-17 | 45 |

## Missing LogEntry numbers

`LogEntry` should rise by exactly 1 per attempt. Every number absent from the sequence is listed in `missing_log_entries.csv` (ascending, with the surviving records on either side of each gap).

- **Range:** 5,042,020 – 6,334,638 → 1,292,619 numbers expected, 1,292,180 present
- **Total missing:** **439**
- Separate gaps: 418 (largest gap: 3 consecutive numbers); duplicate LogEntry values: 0

**When the gaps occur** (all gaps fall within a single day):

| Date | Day | Missing | Earliest gap after | Latest gap before |
|---|---|---:|---|---|
| 2022-05-28 | Saturday | 36 | 11:59:03 | 20:33:43 |
| 2022-05-30 | Monday | 1 | 15:06:30 | 15:13:53 |
| 2022-05-31 | Tuesday | 20 | 11:52:16 | 15:16:41 |
| 2022-06-01 | Wednesday | 56 | 11:50:34 | 23:50:56 |
| 2022-06-02 | Thursday | 32 | 11:52:09 | 18:53:08 |
| 2022-06-07 | Tuesday | 32 | 11:54:44 | 19:00:32 |
| 2022-08-02 | Tuesday | 24 | 11:49:19 | 17:14:01 |
| 2022-08-03 | Wednesday | 44 | 11:58:49 | 21:30:37 |
| 2022-08-04 | Thursday | 63 | 11:51:15 | 23:48:33 |
| 2022-08-05 | Friday | 12 | 11:57:09 | 13:44:10 |
| 2022-08-06 | Saturday | 16 | 11:56:52 | 15:04:59 |
| 2022-08-08 | Monday | 59 | 11:57:48 | 23:57:13 |
| 2022-08-09 | Tuesday | 44 | 11:49:52 | 20:59:38 |

**Usernames most absent on the 13 gap days** (% of days with any attempt; 201 other days):

| UserName | Active on other days | Active on gap days | Drop (pts) |
|---|---:|---:|---:|
| DSketch54 | 122 (60.7%) | 0 (0.0%) | 60.7 |
| MSwithenby12 | 141 (70.1%) | 6 (46.2%) | 24.0 |
| DLibreros54 | 130 (64.7%) | 6 (46.2%) | 18.5 |
| BDysert16 | 130 (64.7%) | 6 (46.2%) | 18.5 |
| MCowdray63 | 129 (64.2%) | 6 (46.2%) | 18.0 |

**Profile of DSketch54** (the most-absent username):

- Attempts: 4,213 on 122 days; median 32 attempts per active day (max 66)
- Usual first login of the day: 11:xx (93% of days); attempts span 11:48:47–23:59:42
- Gap times span 11:49:19–23:57:13; median missing per gap day: 32
- States: Pennsylvania (2,406), New Jersey (1,660), Delaware (147)
- Attempts on gap days: 0

![Missing LogEntry numbers per day vs DSketch54's daily attempts](chart_missing_entries_by_day.png)

## Holiday logins

The company is closed on four 2022 holidays. **Expectation:** an ordinary day's volume is the median number of attempts on the same weekday in the 4 weeks before and after the holiday. Other holidays, days with deleted LogEntry numbers, and dates outside the log are left out of that median. If the office is closed, a holiday should fall far below that baseline. For a second reference, the median Sunday (a day the office is normally closed) has **703** attempts. Full comparison: `holiday_summary.csv`.

| Holiday | Date | Day | Actual attempts | Successful | Failed | Users | Baseline (median, range) | Actual as % of baseline |
|---|---|---|---:|---:|---:|---:|---|---:|
| Memorial Day | 2022-05-30 | Monday | 164 | 134 | 30 | 114 | 8,246 (7,903–8,450, 8 days) | 2.0% |
| Independence Day | 2022-07-04 | Monday | 8,533 | 75 | 8,458 | 73 | 8,342 (7,606–8,816, 8 days) | 102.3% |
| Labor Day | 2022-09-05 | Monday | 169 | 139 | 30 | 119 | 7,890 (7,448–8,366, 7 days) | 2.1% |
| Thanksgiving | 2022-11-24 | Thursday | 180 | 139 | 41 | 124 | 8,435 (8,120–8,822, 4 days) | 2.1% |

**Breakdown by user and country** (to see *who* and *from where*):

| Holiday | Users | Median attempts per user | Top user (attempts, share) | Non-U.S. attempts (countries) | Failure rate excl. burst |
|---|---:|---:|---|---|---:|
| Memorial Day | 114 | 1 | JMace47 (6, 3.7%) | 0 (none) | 18.3% |
| Independence Day | 73 | 1 | EJeanneau51 (8,445, 99.0%) | 8,444 (North Korea (8444)) | 15.9% |
| Labor Day | 119 | 1 | SBenito53 (5, 3.0%) | 0 (none) | 17.8% |
| Thanksgiving | 124 | 1 | GWhitelock12 (5, 2.8%) | 0 (none) | 22.8% |

- **Independence Day burst:** 8,445 of 8,533 attempts came from one username, **EJeanneau51** (8,444 failed; 04:11:00–08:24:40; countries: North Korea (8,444), United States (1)). Without it, the day had **88** attempts (1.1% of baseline).
- Memorial Day (2022-05-30) is also a day with deleted LogEntry numbers, so its surviving count may be slightly low.

![Holiday login attempts vs baseline](chart_holiday_logins_vs_baseline.png)

## Travel distance between consecutive U.S. logins

Every pair of consecutive U.S. login attempts by the same username (1,281,988 pairs). Distance is the great-circle (haversine) distance between the two logged coordinates; implied speed = distance ÷ elapsed time.

**Expectation / threshold.** IP-based coordinates are approximate, so small jumps are noise: the median pair is 0.0 miles apart, 99% are within 7.3 miles and 99.9% within 60.6. A pair is flagged when the two logins are **at least 100 miles apart** (well beyond that noise) **and** the user would have had to average **at least 50 mph** for the whole time between them. Sustaining that door to door means driving non-stop with no sleep or breaks, or flying; a normal day-to-day move should fall well below it.

- Pairs at least 100 miles apart: 952 (22 usernames)
- **Flagged pairs: 73** (6 usernames)
- **Flagged pairs on the same day: 0** — every flagged pair spans an overnight gap
- Fastest flagged pair: 219.4 mph; pairs at or above 500 mph (airliner speed, i.e. physically impossible): 0
- Flagged pairs where one end is the generic "somewhere in the U.S." point (38.0, -97.0): 24

| UserName | Flagged pairs | States involved | Max miles | Max mph | Shortest gap (h) | Same day | Generic-location pairs |
|---|---:|---|---:|---:|---:|---:|---:|
| MPiddlesden66 | 49 | California, Illinois | 1,788 | 219.4 | 8.1 | 0 | 0 |
| HGrimestone38 | 9 | Kansas | 492 | 54.0 | 9.1 | 0 | 9 |
| FTrask86 | 7 | Kansas | 492 | 51.5 | 9.6 | 0 | 7 |
| DGrose49 | 4 | Kansas | 492 | 60.6 | 8.1 | 0 | 4 |
| RCorbridge23 | 2 | Kansas | 492 | 54.1 | 9.1 | 0 | 2 |
| GSparsholt49 | 2 | Kansas | 492 | 53.9 | 9.1 | 0 | 2 |

- **Generic location:** 20,814 attempts by 12 usernames are logged at exactly (38.0, -97.0) (State: Kansas). That point is the default IP-geolocation databases give when they only know an address is in the U.S., so any distance measured to or from it is not real travel.
  The same usernames' other U.S. attempts come mostly from (40.1110, -88.2407) labelled Kansas (4,240); (40.1120, -88.2365) labelled Kansas (2,840). Those coordinates are in central Illinois (Champaign area) even though `State` says Kansas, so the 492-mile "trips" are between a real point and the generic one, and the State column itself is unreliable for these rows.
- **MPiddlesden66:** logs in from Illinois on 75 days and California on 59 days — never both states on the same day — and switches between them overnight 49 times. Every day starts at about 07:54:29 (median first login) in whichever state it is.

![Distance vs elapsed time between consecutive U.S. logins](chart_distance_vs_time.png)

## Consecutive failed logins (account lockout)

Not covered by earlier parts: how many failed attempts in a row a username can make, and whether a success can follow. With account lockout enforced after 5 failures (a common setting), no run should exceed 5, and a success should not come straight after one that did. Every run longer than 5: `failure_runs.csv`.

- Failure runs (any length): 188,075; median length 1
- Longest run per username: median 4; employees' 99th percentile 10
- **Runs longer than 5: 338** on 112 usernames
  - followed directly by a **successful** login: 337 (315 from an IP used in the run)
  - runs of 10 or more: 11
- Runs longer than 5 from at most 2 IPs (a person mistyping): 329; median 6 failures, median 0.3 min from last failure to success

| UserName | Failures in a row | Start – end | Distinct IPs | Countries | Next attempt |
|---|---:|---|---:|---|---|
| EJeanneau51 | 8,444 | 2022-07-04 04:11 – 2022-07-04 06:31 | 100 | North Korea | success (different IP) |
| Admin | 1,277 | 2022-05-01 10:13 – 2022-11-30 19:14 | 330 | 42 countries | none (end of log) |
| ABragger43 | 16 | 2022-08-23 07:47 – 2022-08-24 06:55 | 2 | United States | success (same IP) |
| ABragger43 | 15 | 2022-09-19 08:38 – 2022-09-20 07:03 | 2 | United States | success (same IP) |
| ABragger43 | 11 | 2022-06-23 06:58 – 2022-06-23 07:01 | 1 | United States | success (same IP) |
| LMaylor89 | 11 | 2022-09-08 11:14 – 2022-09-12 07:51 | 1 | United States | success (same IP) |
| MVedeniktov67 | 11 | 2022-09-29 14:15 – 2022-09-29 14:20 | 1 | United States | success (same IP) |
| GDunstone64 | 10 | 2022-11-10 16:13 – 2022-11-11 11:59 | 2 | United States | success (same IP) |
| JGuerra86 | 10 | 2022-05-17 14:04 – 2022-05-17 14:07 | 1 | United States | success (different IP) |
| SSpeariett40 | 10 | 2022-07-13 12:24 – 2022-07-14 08:06 | 2 | United States | success (same IP) |

![Longest consecutive-failure run per username](chart_longest_failure_run.png)
