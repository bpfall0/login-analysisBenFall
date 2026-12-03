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
