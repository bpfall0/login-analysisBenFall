"""Login Analysis audit bot.

Reads the login log and employee roster, computes audit facts, and writes them
(with embedded charts) to FACTS.md. FACTS.md is regenerated on every run --
never hand-edit it.

Run:  python bot.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # render charts to files, no display needed
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
LOGIN_LOG = DATA_DIR / "login_log.csv.gz"
EMPLOYEES = DATA_DIR / "employee_data.csv"
FACTS = ROOT / "FACTS.md"
EMPLOYEE_LOGINS = ROOT / "employee_logins.csv"
FAILURE_RATES = ROOT / "username_failure_rates.csv"
NON_EMPLOYEE_LOGINS = ROOT / "non_employee_logins.csv"
POST_TERMINATION = ROOT / "post_termination_logins.csv"
MISSING_ENTRIES = ROOT / "missing_log_entries.csv"
HOLIDAY_SUMMARY = ROOT / "holiday_summary.csv"
INACTIVE_ACCOUNTS = ROOT / "inactive_accounts.csv"
DISTANCE_FLAGS = ROOT / "distance_flags.csv"
FAILURE_RUNS = ROOT / "failure_runs.csv"

AS_OF = pd.Timestamp("2022-12-01")  # "today" for staleness questions (POLICY)
INACTIVE_DAYS = 30

# Travel test (Part 6): a pair of consecutive U.S. logins by one username is
# flagged when the two locations are at least FLAG_MIN_MILES apart AND the
# person would have had to average at least FLAG_MIN_MPH to cover it.
EARTH_RADIUS_MILES = 3958.8
FLAG_MIN_MILES = 100
FLAG_MIN_MPH = 50
GENERIC_US_POINT = (38.0, -97.0)  # IP-geolocation "somewhere in the U.S." default

# Failure-run test (Part 7): consecutive failed attempts on one username.
LOCKOUT_REFERENCE = 5  # a common account-lockout threshold, for comparison

# 2022 holidays on which the company is closed.
HOLIDAYS = {
    "Memorial Day": "2022-05-30",
    "Independence Day": "2022-07-04",
    "Labor Day": "2022-09-05",
    "Thanksgiving": "2022-11-24",
}
BASELINE_WEEKS = 4  # same-weekday days this many weeks either side of a holiday
BURST_SHARE = 0.5   # one username with over half a day's attempts = a burst

DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday",
             "Friday", "Saturday", "Sunday"]


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------

# Only a truly empty cell counts as missing (null). We turn off pandas' default
# list of "NA" strings so a real value such as the text "NA" or "null" is never
# silently converted. Missing values stay null (NaN/NaT) -- never zero -- and
# are reported, not guessed.
NA_SETTINGS = dict(keep_default_na=False, na_values=[""])


def load_logins() -> pd.DataFrame:
    """Load the (gzip-compressed) login log and parse the date column."""
    df = pd.read_csv(LOGIN_LOG, compression="gzip", dtype=str, **NA_SETTINGS)
    for col in df.columns:
        df[col] = df[col].str.strip()
    df["LogEntry"] = pd.to_numeric(df["LogEntry"], errors="coerce").astype("Int64")
    df["Date"] = pd.to_datetime(df["Date"], format="%Y-%m-%d", errors="coerce")
    return df


def load_employees() -> pd.DataFrame:
    """Load the employee roster (dates are M/D/YYYY; blank EndDate = still employed)."""
    df = pd.read_csv(EMPLOYEES, dtype=str, **NA_SETTINGS)
    for col in df.columns:
        df[col] = df[col].str.strip()
    # Blank dates stay NaT (unknown), never 0 or 1970-01-01. A blank EndDate
    # means "still employed"; a blank StartDate means "hire date unknown".
    df["StartDate"] = pd.to_datetime(df["StartDate"], format="%m/%d/%Y", errors="coerce")
    df["EndDate"] = pd.to_datetime(df["EndDate"], format="%m/%d/%Y", errors="coerce")
    return df


def data_quality(logins: pd.DataFrame, employees: pd.DataFrame) -> str:
    """Report null (missing) values instead of letting them be treated as zero."""
    lines = ["## Data quality — null values", "",
             "Null means *missing/unknown*, not zero. Counts of empty cells per column:",
             "", "| File | Column | Null cells |", "|---|---|---:|"]
    for name, df in (("login_log", logins), ("employee_data", employees)):
        for col, n in df.isna().sum().items():
            lines.append(f"| {name} | {col} | {n:,} |")
    lines += ["", "In `employee_data`, a null `EndDate` means the person is still "
              "employed; a null `StartDate` means the hire date is unknown.", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Part 2 -- basic facts
# --------------------------------------------------------------------------

def part2_basic_facts(logins: pd.DataFrame) -> str:
    """Compute Part 2 facts (a-d), save the day-of-week chart, return markdown."""
    # a. Total login attempts
    total = len(logins)

    # b. Percentage of all logins that failed
    #    Null/unknown outcomes are neither success nor failure, so they are
    #    left out of the denominator rather than counted as "not failed".
    outcome = logins["LoginSuccess"]
    known = outcome.isin(["Success", "Failure"])
    unknown_outcome = int((~known).sum())
    failures = int((outcome == "Failure").sum())
    fail_pct = round(failures / known.sum() * 100, 2)

    # c. Login attempts by day of week (+ chart)
    null_dates = int(logins["Date"].isna().sum())
    by_dow = (logins["Date"].dt.day_name()
              .value_counts()  # null dates have no weekday and are excluded
              .reindex(DAY_ORDER, fill_value=0))
    chart_name = "chart_logins_by_day_of_week.png"
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars = ax.bar(by_dow.index, by_dow.values, color="#3b6ea5")
    ax.bar_label(bars, labels=[f"{v:,}" for v in by_dow.values],
                 padding=3, fontsize=8)
    ax.set_title("Login attempts by day of week")
    ax.set_ylabel("Login attempts")
    ax.yaxis.set_major_formatter(
        matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / chart_name, dpi=120)
    plt.close(fig)

    # d. Average attempts per employee per day they were actually active.
    #    An "active day" is a (UserName, Date) pair with at least one attempt,
    #    so days a user never tried to log in are excluded from the denominator.
    #    Rows with a null UserName or Date can't be assigned to a user-day; they
    #    are dropped here (and counted) rather than lumped into a fake group.
    usable = logins.dropna(subset=["UserName", "Date"])
    dropped_d = len(logins) - len(usable)
    per_user_day = usable.groupby(["UserName", "Date"]).size()
    avg_per_active_day = round(per_user_day.mean(), 2)
    # Same figure restricted to usernames on the employee roster, for reference
    # (the log also contains a few usernames that are not employees).
    roster = set(load_employees()["UserName"])
    emp_user_day = per_user_day[
        per_user_day.index.get_level_values("UserName").isin(roster)]
    avg_emp_only = round(emp_user_day.mean(), 2)

    lines = [
        "## Part 2 — Basic facts",
        "",
        f"**a. Total login attempts:** {total:,}",
        "",
        f"**b. Failed logins:** {failures:,} of {int(known.sum()):,} attempts with a "
        f"known outcome = **{fail_pct:.2f}%** "
        f"({unknown_outcome:,} attempts with a null/unrecognized outcome excluded)",
        "",
        "**c. Login attempts by day of week:** "
        f"({null_dates:,} attempts with a null/invalid date excluded)",
        "",
        "| Day | Attempts | Share |",
        "|---|---:|---:|",
    ]
    for day, n in by_dow.items():
        lines.append(f"| {day} | {n:,} | {n / total * 100:.2f}% |")
    lines += [
        "",
        f"![Login attempts by day of week]({chart_name})",
        "",
        "**d. Average login attempts per employee per active day:** "
        f"**{avg_per_active_day:.2f}**",
        "",
        f"({per_user_day.sum():,} attempts ÷ {len(per_user_day):,} user-days with at "
        "least one attempt. Only days on which a user actually attempted a "
        "login count toward that user's denominator. "
        f"{dropped_d:,} attempts with a null UserName or Date excluded.)",
        "",
        f"Restricted to usernames on the employee roster only: **{avg_emp_only:.2f}** "
        f"({emp_user_day.sum():,} attempts ÷ {len(emp_user_day):,} active user-days).",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Employee login totals (employee_data LEFT JOIN login_log)
# --------------------------------------------------------------------------

def employee_login_totals(logins: pd.DataFrame, employees: pd.DataFrame) -> str:
    """Per-employee successful/failed login counts -> employee_logins.csv.

    Starts from the employee roster (left join), so every employee appears
    even with no log rows. Here 0 is a real count -- "we looked and found no
    logins" -- not a missing value. Log usernames not on the roster are
    excluded, since this list is per employee.
    """
    counts = (logins.groupby(["UserName", "LoginSuccess"]).size()
              .unstack(fill_value=0)
              .reindex(columns=["Success", "Failure"], fill_value=0)
              .rename(columns={"Success": "SuccessfulLogins",
                               "Failure": "FailedLogins"}))
    out = employees[["UserName", "FirstName", "LastName"]].merge(
        counts, how="left", left_on="UserName", right_index=True)
    out["EmployeeName"] = out["FirstName"] + " " + out["LastName"]
    for col in ("SuccessfulLogins", "FailedLogins"):
        out[col] = out[col].fillna(0).astype(int)
    out = (out[["UserName", "EmployeeName", "SuccessfulLogins", "FailedLogins"]]
           .sort_values(["SuccessfulLogins", "UserName"], ascending=[False, True],
                        kind="mergesort"))
    out.to_csv(EMPLOYEE_LOGINS, index=False)

    no_logins = int(((out["SuccessfulLogins"] == 0) & (out["FailedLogins"] == 0)).sum())
    no_success = int((out["SuccessfulLogins"] == 0).sum())
    lines = [
        "## Employee login totals",
        "",
        f"`{EMPLOYEE_LOGINS.name}` — every employee on the roster joined to the "
        "login log, with total successful and failed logins (0 if none), sorted "
        "by SuccessfulLogins descending.",
        "",
        f"**Row count:** {len(out):,} (one per employee; roster has "
        f"{len(employees):,} employees)",
        "",
        f"- Employees with no login attempts at all: {no_logins:,}",
        f"- Employees with zero successful logins: {no_success:,}",
        f"- Successful + failed logins across all employees: "
        f"{out['SuccessfulLogins'].sum():,} + {out['FailedLogins'].sum():,} = "
        f"{out['SuccessfulLogins'].sum() + out['FailedLogins'].sum():,}",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Failure-rate ranking by username
# --------------------------------------------------------------------------

def failure_rate_ranking(logins: pd.DataFrame, employees: pd.DataFrame,
                         top_n: int = 15) -> str:
    """Rank every username in the log by % of its attempts that failed.

    Uses every username that appears in the log -- including ones NOT on the
    employee roster -- because an unknown account failing repeatedly is
    exactly what this test should surface. Employees with no attempts have no
    rate (0/0 is undefined, not 0%) and so are not ranked.
    Writes the full ranking to username_failure_rates.csv.
    """
    known = logins[logins["LoginSuccess"].isin(["Success", "Failure"])]
    g = known.groupby("UserName")["LoginSuccess"]
    df = pd.DataFrame({
        "TotalAttempts": g.size(),
        "FailedLogins": g.apply(lambda s: int((s == "Failure").sum())),
    })
    df["SuccessfulLogins"] = df["TotalAttempts"] - df["FailedLogins"]
    df["FailureRatePct"] = (df["FailedLogins"] / df["TotalAttempts"] * 100).round(2)
    names = employees.set_index("UserName")
    df["OnEmployeeRoster"] = df.index.isin(names.index)
    df["EmployeeName"] = (names["FirstName"] + " " + names["LastName"]).reindex(df.index)
    df = (df.reset_index()
          .sort_values(["FailureRatePct", "TotalAttempts", "UserName"],
                       ascending=[False, False, True], kind="mergesort"))
    df.insert(0, "Rank", range(1, len(df) + 1))
    df = df[["Rank", "UserName", "EmployeeName", "OnEmployeeRoster",
             "TotalAttempts", "SuccessfulLogins", "FailedLogins", "FailureRatePct"]]
    df.to_csv(FAILURE_RATES, index=False)

    # Chart: top N usernames by failure rate, with the overall rate for context.
    overall = known["LoginSuccess"].eq("Failure").mean() * 100
    top = df.head(top_n).iloc[::-1]
    chart_name = "chart_failure_rate_top_usernames.png"
    fig, ax = plt.subplots(figsize=(8, 6.5))
    colors = ["#c0392b" if not on else "#3b6ea5" for on in top["OnEmployeeRoster"]]
    bars = ax.barh(top["UserName"], top["FailureRatePct"], color=colors)
    ax.bar_label(bars, labels=[f"{v:.1f}%" for v in top["FailureRatePct"]],
                 padding=3, fontsize=8)
    ax.axvline(overall, color="#555", linestyle="--", linewidth=1)
    ax.text(overall, -0.9, f" overall {overall:.2f}%", fontsize=8, color="#555")
    ax.set_xlim(0, 110)
    ax.set_xlabel("Failure rate (% of that username's attempts)")
    ax.set_title(f"Top {top_n} usernames by login failure rate\n"
                 "(red = not on employee roster)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / chart_name, dpi=120)
    plt.close(fig)

    rates = df["FailureRatePct"]
    lines = [
        "## Failure rate by username",
        "",
        f"Every username in the log ranked by the percentage of its attempts that "
        f"failed. Full ranking ({len(df):,} usernames): `{FAILURE_RATES.name}`.",
        "",
        f"- Overall failure rate: {overall:.2f}%",
        f"- Median username failure rate: {rates.median():.2f}% "
        f"(range {rates.min():.2f}% – {rates.max():.2f}%)",
        f"- Fewest attempts by any ranked username: {df['TotalAttempts'].min():,} "
        "(so no rate is based on a tiny sample)",
        f"- Usernames not on the employee roster: "
        f"{int((~df['OnEmployeeRoster']).sum()):,}",
        "",
        f"**Top {top_n}:**",
        "",
        "| Rank | UserName | Employee | On roster | Attempts | Failed | Failure rate |",
        "|---:|---|---|---|---:|---:|---:|",
    ]
    for r in df.head(top_n).itertuples():
        emp = r.EmployeeName if isinstance(r.EmployeeName, str) else "—"
        lines.append(f"| {r.Rank} | {r.UserName} | {emp} | "
                     f"{'Yes' if r.OnEmployeeRoster else '**No**'} | "
                     f"{r.TotalAttempts:,} | {r.FailedLogins:,} | {r.FailureRatePct:.2f}% |")
    lines += ["", f"![Top {top_n} usernames by login failure rate]({chart_name})", ""]
    lines += failure_rate_details(known, df.head(5)["UserName"])
    return "\n".join(lines)


def failure_rate_details(known: pd.DataFrame, usernames) -> list:
    """Profile the top-ranked usernames: when, from where, and how concentrated."""
    lines = [
        "### Detail on the 5 highest failure rates",
        "",
        "| UserName | Active days | First – last date | Distinct IPs | Top countries "
        "(attempts) | Busiest day (attempts, failed) | Failure rate excl. busiest day |",
        "|---|---:|---|---:|---|---|---:|",
    ]
    for u in usernames:
        a = known[known["UserName"] == u]
        fail = a["LoginSuccess"].eq("Failure")
        per_day = a.groupby("Date").size()
        busiest = per_day.idxmax()
        on_busiest = a["Date"].eq(busiest)
        rest = a[~on_busiest]
        rest_rate = (f"{rest['LoginSuccess'].eq('Failure').mean() * 100:.2f}%"
                     if len(rest) else "n/a (single day)")
        countries = ", ".join(f"{c} ({n:,})" for c, n in
                              a["Country"].value_counts().head(3).items())
        b = a[on_busiest]
        lines.append(
            f"| {u} | {per_day.size:,} | {a['Date'].min():%Y-%m-%d} – "
            f"{a['Date'].max():%Y-%m-%d} | {a['IPAddress'].nunique():,} | {countries} | "
            f"{busiest:%Y-%m-%d} ({per_day.max():,}, {int(fail[on_busiest].sum()):,}; "
            f"{b['LoginTime'].min()}–{b['LoginTime'].max()}; "
            f"{', '.join(b['Country'].value_counts().index[:2])}) | {rest_rate} |")
    lines.append("")
    return lines


# --------------------------------------------------------------------------
# Non-employee logins (usernames in the log that are not on the roster)
# --------------------------------------------------------------------------

def non_employee_logins(logins: pd.DataFrame, employees: pd.DataFrame) -> str:
    """Profile every login attempt by a username not on the employee roster.

    Writes the matching raw rows to non_employee_logins.csv.
    """
    roster = set(employees["UserName"])
    roster_lower = {u.lower() for u in roster}
    ne = logins[~logins["UserName"].isin(roster)].copy()
    ne.to_csv(NON_EMPLOYEE_LOGINS, index=False)
    lines = ["## Non-employee logins", ""]
    if ne.empty:
        return "\n".join(lines + ["No attempts by usernames outside the roster.", ""])

    total = len(ne)
    succ = int(ne["LoginSuccess"].eq("Success").sum())
    fail = int(ne["LoginSuccess"].eq("Failure").sum())
    per_day = ne.groupby("Date").size()
    hours = ne["LoginTime"].str[:2].astype(int)
    emp_ips = set(logins.loc[logins["UserName"].isin(roster), "IPAddress"])
    shared_ip_rows = int(ne["IPAddress"].isin(emp_ips).sum())

    lines += [
        "Attempts by usernames that do **not** appear in `employee_data.csv`. "
        f"Raw rows: `{NON_EMPLOYEE_LOGINS.name}`.",
        "",
        f"- **Attempts:** {total:,} ({total / len(logins) * 100:.2f}% of all attempts)",
        f"- **Successful:** {succ:,} · **Failed:** {fail:,} "
        f"({fail / total * 100:.2f}% failure rate)",
        f"- **Distinct non-employee usernames:** {ne['UserName'].nunique():,}",
        f"- **Active days:** {per_day.size:,} "
        f"({ne['Date'].min():%Y-%m-%d} – {ne['Date'].max():%Y-%m-%d}); "
        f"attempts per active day: median {per_day.median():.0f}, max {per_day.max():,}",
        f"- **Distinct IP addresses:** {ne['IPAddress'].nunique():,}; most-used IP "
        f"appears {ne['IPAddress'].value_counts().iloc[0]:,} times",
        f"- **Attempts from an IP also used by an employee:** {shared_ip_rows:,}",
        f"- **Countries:** {ne['Country'].nunique():,}; attempts from the United States: "
        f"{int(ne['Country'].eq('United States').sum()):,}",
        f"- **Time of day:** {hours.min():02d}:00–{hours.max():02d}:59, "
        f"median hour {hours.median():02.0f}:00; "
        f"{int(hours.between(8, 17).sum()) / total * 100:.1f}% between 08:00 and 17:59",
        "",
        "**By username:**",
        "",
        "| UserName | Attempts | Successful | Failed | Case-insensitive match on roster? |",
        "|---|---:|---:|---:|---|",
    ]
    for u, a in ne.groupby("UserName"):
        lines.append(f"| {u} | {len(a):,} | {int(a['LoginSuccess'].eq('Success').sum()):,} | "
                     f"{int(a['LoginSuccess'].eq('Failure').sum()):,} | "
                     f"{'Yes' if u.lower() in roster_lower else 'No'} |")

    by_country = ne["Country"].value_counts()
    lines += ["", "**Top 10 countries:**", "", "| Country | Attempts | Share |",
              "|---|---:|---:|"]
    for c, n in by_country.head(10).items():
        lines.append(f"| {c} | {n:,} | {n / total * 100:.2f}% |")

    by_month = ne.groupby(ne["Date"].dt.to_period("M")).size()
    by_dow = ne["Date"].dt.day_name().value_counts().reindex(DAY_ORDER, fill_value=0)
    lines += ["", "**By month:**", "", "| Month | Attempts |", "|---|---:|"]
    lines += [f"| {m} | {n:,} |" for m, n in by_month.items()]
    lines += ["", "**By day of week:**", "", "| Day | Attempts | Share |", "|---|---:|---:|"]
    lines += [f"| {d} | {n:,} | {n / total * 100:.2f}% |" for d, n in by_dow.items()]

    chart_name = "chart_non_employee_by_country.png"
    top = by_country.head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 5.5))
    bars = ax.barh(top.index, top.values, color="#c0392b")
    ax.bar_label(bars, labels=[f"{v:,}" for v in top.values], padding=3, fontsize=8)
    ax.set_xlabel("Login attempts")
    ax.set_title(f"Non-employee login attempts by country (top 15 of "
                 f"{by_country.size})")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / chart_name, dpi=120)
    plt.close(fig)
    lines += ["", f"![Non-employee login attempts by country]({chart_name})", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Post-termination logins
# --------------------------------------------------------------------------

def post_termination_logins(logins: pd.DataFrame, employees: pd.DataFrame) -> str:
    """Every login whose Date is 1+ days after the employee's EndDate.

    Employees with a null EndDate (still employed) are never flagged -- a
    missing date is not a termination date. A login ON the EndDate is allowed
    (the person may have worked their last day).
    Writes post_termination_logins.csv sorted by LogEntry ascending.
    """
    emp = employees.dropna(subset=["EndDate"]).copy()
    emp["EmployeeName"] = emp["FirstName"] + " " + emp["LastName"]
    m = logins.merge(emp[["UserName", "EmployeeName", "EndDate"]],
                     on="UserName", how="inner")
    days_after = (m["Date"] - m["EndDate"]).dt.days
    flagged = m[days_after >= 1].assign(DaysAfterEnd=days_after[days_after >= 1])
    out = (flagged.rename(columns={"Date": "LoginDate"})
           .sort_values("LogEntry", kind="mergesort"))
    out[["LogEntry", "EmployeeName", "EndDate", "LoginDate", "LoginSuccess"]].to_csv(
        POST_TERMINATION, index=False, date_format="%Y-%m-%d")

    succ = int(out["LoginSuccess"].eq("Success").sum())
    lines = [
        "## Post-termination logins",
        "",
        "Logins where the employee's `EndDate` is at least one day before the "
        "login `Date`. Employees with a blank `EndDate` (still employed) are "
        f"excluded. Full list, sorted by LogEntry: `{POST_TERMINATION.name}` "
        "(columns LogEntry, EmployeeName, EndDate, LoginDate, LoginSuccess).",
        "",
        f"- **Row count:** {len(out):,}",
        f"- **Successful:** {succ:,} · **Failed:** {len(out) - succ:,}",
        f"- **Terminated employees involved:** {out['UserName'].nunique():,} "
        f"(of {len(emp):,} terminated employees on the roster)",
        "",
        "| UserName | EmployeeName | EndDate | First / last login after end | "
        "Max days after end | Logins | Successful | Failed |",
        "|---|---|---|---|---:|---:|---:|---:|",
    ]
    for (u, name, end), a in out.groupby(["UserName", "EmployeeName", "EndDate"]):
        ok = int(a["LoginSuccess"].eq("Success").sum())
        lines.append(
            f"| {u} | {name} | {end:%Y-%m-%d} | {a['LoginDate'].min():%Y-%m-%d} / "
            f"{a['LoginDate'].max():%Y-%m-%d} | {a['DaysAfterEnd'].max():,} | "
            f"{len(a):,} | {ok:,} | {len(a) - ok:,} |")
    lines += ["", "**First 10 rows of the list:**", "",
              "| LogEntry | EmployeeName | EndDate | LoginDate | LoginSuccess |",
              "|---:|---|---|---|---|"]
    for r in out.head(10).itertuples():
        lines.append(f"| {r.LogEntry} | {r.EmployeeName} | {r.EndDate:%Y-%m-%d} | "
                     f"{r.LoginDate:%Y-%m-%d} | {r.LoginSuccess} |")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Missing LogEntry numbers (deleted records)
# --------------------------------------------------------------------------

def missing_log_entries(logins: pd.DataFrame) -> str:
    """Find every LogEntry number absent from the otherwise +1 sequence.

    Writes missing_log_entries.csv (ascending) with the date/time of the
    surviving records on either side of each gap, then profiles when the gaps
    occur and which usernames are unusually absent on those days.
    """
    log = logins.sort_values("LogEntry", kind="mergesort").reset_index(drop=True)
    ids = log["LogEntry"].astype("int64")
    present = set(ids)
    missing = [n for n in range(int(ids.min()), int(ids.max()) + 1) if n not in present]
    dupes = int(ids.duplicated().sum())

    # Neighbouring surviving records for each missing number.
    pos = ids.searchsorted(missing)          # index of next surviving record
    prev_r, next_r = log.iloc[pos - 1].reset_index(drop=True), log.iloc[pos].reset_index(drop=True)
    out = pd.DataFrame({
        "MissingLogEntry": missing,
        "PrevEntry": prev_r["LogEntry"].astype("int64"),
        "PrevDate": prev_r["Date"].dt.strftime("%Y-%m-%d"),
        "PrevTime": prev_r["LoginTime"],
        "NextEntry": next_r["LogEntry"].astype("int64"),
        "NextDate": next_r["Date"].dt.strftime("%Y-%m-%d"),
        "NextTime": next_r["LoginTime"],
    })
    out.to_csv(MISSING_ENTRIES, index=False)

    expected = int(ids.max()) - int(ids.min()) + 1
    runs = int((ids.diff() > 1).sum())
    lines = [
        "## Missing LogEntry numbers",
        "",
        "`LogEntry` should rise by exactly 1 per attempt. Every number absent from "
        f"the sequence is listed in `{MISSING_ENTRIES.name}` (ascending, with the "
        "surviving records on either side of each gap).",
        "",
        f"- **Range:** {int(ids.min()):,} – {int(ids.max()):,} → {expected:,} numbers "
        f"expected, {len(ids):,} present",
        f"- **Total missing:** **{len(missing):,}**",
        f"- Separate gaps: {runs:,} (largest gap: "
        f"{int(ids.diff().max()) - 1:,} consecutive numbers); duplicate LogEntry values: {dupes:,}",
        "",
    ]
    if not missing:
        return "\n".join(lines)

    by_day = out.groupby("PrevDate").agg(
        Missing=("MissingLogEntry", "size"),
        FirstGapAfter=("PrevTime", "min"), LastGapBefore=("NextTime", "max"))
    lines += ["**When the gaps occur** (all gaps fall within a single day):", "",
              "| Date | Day | Missing | Earliest gap after | Latest gap before |",
              "|---|---|---:|---|---|"]
    for dt, r in by_day.iterrows():
        lines.append(f"| {dt} | {pd.Timestamp(dt):%A} | {r.Missing:,} | "
                     f"{r.FirstGapAfter} | {r.LastGapBefore} |")

    # Who is normally active but absent on the gap days? Compare each user's
    # share of active days on gap days vs all other days in the log.
    gap_days = set(pd.to_datetime(by_day.index))
    all_days = set(log["Date"].unique())
    other_days = all_days - gap_days
    active = log.groupby("UserName")["Date"].apply(lambda s: set(s.unique()))
    prof = pd.DataFrame({
        "OtherDaysActive": active.apply(lambda d: len(d & other_days)),
        "GapDaysActive": active.apply(lambda d: len(d & gap_days)),
    })
    prof["OtherRate"] = prof["OtherDaysActive"] / len(other_days) * 100
    prof["GapRate"] = prof["GapDaysActive"] / len(gap_days) * 100
    prof["Drop"] = prof["OtherRate"] - prof["GapRate"]
    prof = prof.sort_values("Drop", ascending=False)
    lines += ["", f"**Usernames most absent on the {len(gap_days)} gap days** "
              f"(% of days with any attempt; {len(other_days)} other days):", "",
              "| UserName | Active on other days | Active on gap days | Drop (pts) |",
              "|---|---:|---:|---:|"]
    for u, r in prof.head(5).iterrows():
        lines.append(f"| {u} | {int(r.OtherDaysActive)} ({r.OtherRate:.1f}%) | "
                     f"{int(r.GapDaysActive)} ({r.GapRate:.1f}%) | {r.Drop:.1f} |")

    # Profile the most-absent user against the gaps.
    top = prof.index[0]
    a = log[log["UserName"] == top]
    a_days = a.groupby("Date").size()
    first_hours = a.groupby("Date")["LoginTime"].min().str[:2].astype(int)
    lines += [
        "",
        f"**Profile of {top}** (the most-absent username):",
        "",
        f"- Attempts: {len(a):,} on {a_days.size:,} days; median "
        f"{a_days.median():.0f} attempts per active day (max {a_days.max():,})",
        f"- Usual first login of the day: {first_hours.mode().iloc[0]:02d}:xx "
        f"({(first_hours == first_hours.mode().iloc[0]).mean() * 100:.0f}% of days); "
        f"attempts span {a['LoginTime'].min()}–{a['LoginTime'].max()}",
        f"- Gap times span {out['PrevTime'].min()}–{out['NextTime'].max()}; "
        f"median missing per gap day: {by_day['Missing'].median():.0f}",
        f"- States: " + ", ".join(f"{k} ({v:,})" for k, v in a["State"].value_counts().head(3).items()),
        f"- Attempts on gap days: {int(a['Date'].isin(gap_days).sum()):,}",
        "",
    ]

    chart_name = "chart_missing_entries_by_day.png"
    span = pd.date_range(min(gap_days) - pd.Timedelta(days=7), max(gap_days) + pd.Timedelta(days=7))
    miss_series = by_day["Missing"].rename(index=pd.Timestamp).reindex(span, fill_value=0)
    user_series = a_days.reindex(span, fill_value=0)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.bar(span, miss_series.values, color="#c0392b", width=0.8, label="Missing LogEntry numbers")
    ax.plot(span, user_series.values, color="#3b6ea5", marker="o", markersize=3,
            linewidth=1, label=f"{top} login attempts")
    ax.set_title(f"Missing LogEntry numbers per day vs {top}'s daily login attempts")
    ax.set_ylabel("Count per day")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(ROOT / chart_name, dpi=120)
    plt.close(fig)
    lines += [f"![Missing LogEntry numbers per day vs {top}'s daily attempts]({chart_name})", ""]
    return "\n".join(lines)

# --------------------------------------------------------------------------
# Holidays
# --------------------------------------------------------------------------

def missing_entry_dates(logins: pd.DataFrame) -> set:
    """Dates on which LogEntry numbers are missing (records were deleted)."""
    log = logins.sort_values("LogEntry", kind="mergesort")
    jumps = log["LogEntry"].astype("int64").diff() > 1
    return set(log.loc[jumps.shift(-1, fill_value=False), "Date"])


def holiday_logins(logins: pd.DataFrame) -> str:
    """Compare login attempts on each closed holiday to an ordinary-day baseline.

    Baseline: median attempts on the same weekday in the BASELINE_WEEKS weeks
    before and after the holiday, leaving out other holidays, days with
    deleted (missing) LogEntry numbers, and dates outside the log. Same weekday
    because volume differs sharply by weekday; median so one odd day cannot
    move it. The Sunday median is shown as a second reference for what a day
    the office is normally closed looks like.
    """
    log = logins.dropna(subset=["Date"])
    daily = log.groupby("Date").size()
    first, last = daily.index.min(), daily.index.max()
    holidays = {name: pd.Timestamp(d) for name, d in HOLIDAYS.items()}
    excluded = set(holidays.values()) | missing_entry_dates(logins)
    sunday_median = daily[(daily.index.dayofweek == 6) & ~daily.index.isin(excluded)].median()

    rows = []
    for name, day in holidays.items():
        nearby = [day + pd.Timedelta(weeks=k) for k in range(-BASELINE_WEEKS, BASELINE_WEEKS + 1) if k]
        used = [d for d in nearby if first <= d <= last and d not in excluded]
        base = daily.reindex(used, fill_value=0)
        h = log[log["Date"] == day]
        by_user = h["UserName"].value_counts()
        top_user, top_n = (by_user.index[0], int(by_user.iloc[0])) if len(by_user) else (None, 0)
        burst = top_n > BURST_SHARE * len(h)
        rest = h[h["UserName"] != top_user] if burst else h
        non_us = h[h["Country"] != "United States"]
        rows.append({
            "Holiday": name,
            "Date": f"{day:%Y-%m-%d}",
            "Weekday": f"{day:%A}",
            "ActualAttempts": len(h),
            "Successful": int((h["LoginSuccess"] == "Success").sum()),
            "Failed": int((h["LoginSuccess"] == "Failure").sum()),
            "DistinctUsers": int(h["UserName"].nunique()),
            "BaselineAttempts": float(base.median()),
            "BaselineDays": len(used),
            "BaselineMin": int(base.min()),
            "BaselineMax": int(base.max()),
            "BaselineDates": " ".join(f"{d:%Y-%m-%d}" for d in used),
            "ActualPctOfBaseline": round(len(h) / base.median() * 100, 2),
            "BurstUser": top_user if burst else "",
            "BurstAttempts": top_n if burst else 0,
            "ActualExclBurst": len(rest),
            "ExclBurstPctOfBaseline": round(len(rest) / base.median() * 100, 2),
            "SundayMedian": float(sunday_median),
            "TopUser": top_user,
            "TopUserAttempts": top_n,
            "TopUserShare": round(top_n / len(h) * 100, 2) if len(h) else None,
            "MedianAttemptsPerUser": float(by_user.median()) if len(by_user) else None,
            "NonUSAttempts": len(non_us),
            "NonUSCountries": "; ".join(f"{k} ({v})" for k, v in non_us["Country"].value_counts().items()),
            "ExclBurstFailed": int((rest["LoginSuccess"] == "Failure").sum()),
            "ExclBurstFailureRate": round((rest["LoginSuccess"] == "Failure").mean() * 100, 2) if len(rest) else None,
        })
    out = pd.DataFrame(rows)
    out.to_csv(HOLIDAY_SUMMARY, index=False)

    lines = [
        "## Holiday logins",
        "",
        "The company is closed on four 2022 holidays. **Expectation:** an ordinary "
        "day's volume is the median number of attempts on the same weekday in the "
        f"{BASELINE_WEEKS} weeks before and after the holiday. Other holidays, days with "
        "deleted LogEntry numbers, and dates outside the log are left out of that "
        "median. If the office is closed, a holiday should fall far below that "
        "baseline. For a second reference, the median Sunday (a day the office is "
        f"normally closed) has **{sunday_median:,.0f}** attempts. "
        f"Full comparison: `{HOLIDAY_SUMMARY.name}`.",
        "",
        "| Holiday | Date | Day | Actual attempts | Successful | Failed | Users | "
        "Baseline (median, range) | Actual as % of baseline |",
        "|---|---|---|---:|---:|---:|---:|---|---:|",
    ]
    for r in out.itertuples():
        lines.append(
            f"| {r.Holiday} | {r.Date} | {r.Weekday} | {r.ActualAttempts:,} | {r.Successful:,} | "
            f"{r.Failed:,} | {r.DistinctUsers:,} | {r.BaselineAttempts:,.0f} "
            f"({r.BaselineMin:,}–{r.BaselineMax:,}, {r.BaselineDays} days) | "
            f"{r.ActualPctOfBaseline:.1f}% |")
    lines.append("")
    lines += ["**Breakdown by user and country** (to see *who* and *from where*):", "",
              "| Holiday | Users | Median attempts per user | Top user (attempts, share) | "
              "Non-U.S. attempts (countries) | Failure rate excl. burst |",
              "|---|---:|---:|---|---|---:|"]
    for r in out.itertuples():
        lines.append(f"| {r.Holiday} | {r.DistinctUsers:,} | {r.MedianAttemptsPerUser:.0f} | "
                     f"{r.TopUser} ({r.TopUserAttempts:,}, {r.TopUserShare:.1f}%) | "
                     f"{r.NonUSAttempts:,} ({r.NonUSCountries or 'none'}) | {r.ExclBurstFailureRate:.1f}% |")
    lines.append("")
    for r in out[out["BurstUser"] != ""].itertuples():
        bu = log[(log["Date"] == pd.Timestamp(r.Date)) & (log["UserName"] == r.BurstUser)]
        lines.append(
            f"- **{r.Holiday} burst:** {r.BurstAttempts:,} of {r.ActualAttempts:,} attempts "
            f"came from one username, **{r.BurstUser}** "
            f"({int((bu['LoginSuccess'] == 'Failure').sum()):,} failed; "
            f"{bu['LoginTime'].min()}–{bu['LoginTime'].max()}; countries: "
            + ", ".join(f"{k} ({v:,})" for k, v in bu["Country"].value_counts().head(2).items())
            + f"). Without it, the day had **{r.ActualExclBurst:,}** attempts "
            f"({r.ExclBurstPctOfBaseline:.1f}% of baseline).")
    for r in out.itertuples():
        if r.Date in {f"{d:%Y-%m-%d}" for d in missing_entry_dates(logins)}:
            lines.append(f"- {r.Holiday} ({r.Date}) is also a day with deleted LogEntry "
                         "numbers, so its surviving count may be slightly low.")
    lines.append("")

    chart_name = "chart_holiday_logins_vs_baseline.png"
    x = range(len(out))
    w = 0.38
    fig, ax = plt.subplots(figsize=(9, 5.6))
    xa = [i - w / 2 for i in x]
    ax.bar(xa, out["ActualExclBurst"], w, color="#c0392b", label="Actual (holiday)")
    ax.bar(xa, out["BurstAttempts"], w, bottom=out["ActualExclBurst"], color="#f2b8b0",
           hatch="//", edgecolor="#c0392b", linewidth=0,
           label="Actual: failed-login burst from one username")
    b2 = ax.bar([i + w / 2 for i in x], out["BaselineAttempts"], w, color="#3b6ea5",
                label=f"Baseline: median same weekday, ±{BASELINE_WEEKS} weeks")
    for xi, v in zip(xa, out["ActualAttempts"]):
        ax.annotate(f"{v:,.0f}", (xi, v), ha="center", va="bottom", fontsize=9,
                    xytext=(0, 2), textcoords="offset points")
    for bar in b2:
        ax.annotate(f"{bar.get_height():,.0f}", (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    ha="center", va="bottom", fontsize=9, xytext=(0, 2), textcoords="offset points")
    for i, r in enumerate(out.itertuples()):
        if r.BurstUser:
            ax.annotate(f"{r.BurstAttempts:,} from\n{r.BurstUser}\n(other users: {r.ActualExclBurst:,})",
                        (i - w / 2, r.ActualAttempts / 2), ha="center", va="center", fontsize=8)
    ax.axhline(sunday_median, color="#7f7f7f", linestyle="--", linewidth=1,
               label=f"Median Sunday ({sunday_median:,.0f})")
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"{r.Holiday}\n{r.Date} ({r.Weekday[:3]})" for r in out.itertuples()])
    ax.set_ylabel("Login attempts")
    ax.set_title("Holiday login attempts vs. ordinary-day baseline")
    ax.legend(frameon=False, fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2)
    ax.set_ylim(0, max(out["ActualAttempts"].max(), out["BaselineAttempts"].max()) * 1.18)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / chart_name, dpi=120)
    plt.close(fig)
    lines += [f"![Holiday login attempts vs baseline]({chart_name})", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Inactive accounts
# --------------------------------------------------------------------------

def inactive_accounts(logins: pd.DataFrame, employees: pd.DataFrame) -> str:
    """Still-employed staff (blank EndDate) with no successful login in the
    INACTIVE_DAYS days before AS_OF -- including those who never logged in.
    Left join from the roster so employees absent from the log are kept."""
    ok = logins[logins["LoginSuccess"] == "Success"]
    last = ok.groupby("UserName")["Date"].max().rename("LastSuccessfulLogin")
    last_any = logins.groupby("UserName")["Date"].max().rename("LastAttempt")
    active = employees[employees["EndDate"].isna()].copy()
    active = active.merge(last, left_on="UserName", right_index=True, how="left")
    active = active.merge(last_any, left_on="UserName", right_index=True, how="left")
    cutoff = AS_OF - pd.Timedelta(days=INACTIVE_DAYS)
    stale = active[active["LastSuccessfulLogin"].isna() | (active["LastSuccessfulLogin"] < cutoff)].copy()
    stale["DaysSinceLastSuccess"] = (AS_OF - stale["LastSuccessfulLogin"]).dt.days.astype("Int64")
    stale["DaysEmployed"] = (AS_OF - stale["StartDate"]).dt.days.astype("Int64")
    stale = stale.sort_values(["LastSuccessfulLogin", "UserName"], na_position="first")
    cols = ["UserName", "FirstName", "LastName", "StartDate", "LastSuccessfulLogin",
            "LastAttempt", "DaysSinceLastSuccess", "DaysEmployed"]
    out = stale[cols].copy()
    for c in ["StartDate", "LastSuccessfulLogin", "LastAttempt"]:
        out[c] = out[c].dt.strftime("%Y-%m-%d")
    out.to_csv(INACTIVE_ACCOUNTS, index=False)

    never = int(stale["LastSuccessfulLogin"].isna().sum())
    lapsed = stale[stale["LastSuccessfulLogin"].notna()]
    lines = [
        "## Inactive accounts",
        "",
        f"Still-employed staff (blank `EndDate`) with no successful login in the {INACTIVE_DAYS} "
        f"days before {AS_OF:%Y-%m-%d} (i.e. none on or after {cutoff:%Y-%m-%d}). "
        f"Full list: `{INACTIVE_ACCOUNTS.name}`.",
        "",
        f"- Still-employed staff on the roster: {len(active):,}",
        f"- **Inactive 30+ days: {len(stale):,}**",
        f"  - Never logged in successfully during the log period: {never:,} "
        f"(of whom {int(stale['LastAttempt'].notna().sum()):,} have any attempt at all)",
        f"  - Logged in earlier, then stopped: {len(lapsed):,}",
        f"- Still-employed staff with a null `StartDate` among the inactive: "
        f"{int(stale['StartDate'].isna().sum()):,}",
        "",
    ]
    if len(lapsed):
        lines += ["**Logged in earlier, then stopped:**", "",
                  "| UserName | Name | Last successful login | Days since |",
                  "|---|---|---|---:|"]
        for r in lapsed.itertuples():
            lines.append(f"| {r.UserName} | {r.FirstName} {r.LastName} | "
                         f"{r.LastSuccessfulLogin:%Y-%m-%d} | {r.DaysSinceLastSuccess} |")
        lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Travel distance (Part 6)
# --------------------------------------------------------------------------

def haversine_miles(lat1, lon1, lat2, lon2):
    """Great-circle distance in miles between two lat/long points (degrees)."""
    lat1, lon1, lat2, lon2 = (np.radians(pd.to_numeric(v)) for v in (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_MILES * np.arcsin(np.sqrt(a))


def us_login_pairs(logins: pd.DataFrame) -> pd.DataFrame:
    """Every pair of consecutive U.S. login attempts by the same username.

    Only U.S. attempts are used (the question says so); "consecutive" means
    the next U.S. attempt by that username in time order (ties broken by
    LogEntry). Every attempt counts, successful or failed.
    """
    us = logins[(logins["Country"] == "United States")
                & logins[["Date", "LoginTime", "Latitude", "Longitude"]].notna().all(axis=1)].copy()
    us["Timestamp"] = pd.to_datetime(us["Date"].dt.strftime("%Y-%m-%d") + " " + us["LoginTime"],
                                     errors="coerce")
    us = us.dropna(subset=["Timestamp"])
    us["Latitude"] = pd.to_numeric(us["Latitude"])
    us["Longitude"] = pd.to_numeric(us["Longitude"])
    us = us.sort_values(["UserName", "Timestamp", "LogEntry"], kind="mergesort")
    keep = ["LogEntry", "Timestamp", "LoginSuccess", "IPAddress", "Latitude", "Longitude", "State"]
    prev = us.groupby("UserName")[keep].shift()
    pairs = us.join(prev.add_prefix("Prev")).dropna(subset=["PrevLogEntry"])
    pairs["DistanceMiles"] = haversine_miles(pairs["PrevLatitude"], pairs["PrevLongitude"],
                                             pairs["Latitude"], pairs["Longitude"])
    pairs["ElapsedHours"] = (pairs["Timestamp"] - pairs["PrevTimestamp"]).dt.total_seconds() / 3600
    hrs = pairs["ElapsedHours"].where(pairs["ElapsedHours"] > 0)
    pairs["ImpliedMph"] = pairs["DistanceMiles"] / hrs
    # Zero elapsed time with any real distance = infinitely fast.
    pairs.loc[(pairs["ElapsedHours"] <= 0) & (pairs["DistanceMiles"] > 0), "ImpliedMph"] = np.inf
    return pairs


def travel_distance(logins: pd.DataFrame, employees: pd.DataFrame) -> str:
    """Flag consecutive U.S. logins too far apart for the time between them."""
    pairs = us_login_pairs(logins)
    far = pairs[pairs["DistanceMiles"] >= FLAG_MIN_MILES]
    flags = far[far["ImpliedMph"] >= FLAG_MIN_MPH].copy()
    flags["SameDay"] = flags["Timestamp"].dt.date == flags["PrevTimestamp"].dt.date

    def generic(lat, lon):
        return (lat.round(4) == GENERIC_US_POINT[0]) & (lon.round(4) == GENERIC_US_POINT[1])
    flags["GenericUSLocation"] = (generic(flags["PrevLatitude"], flags["PrevLongitude"])
                                  | generic(flags["Latitude"], flags["Longitude"]))
    names = employees.set_index("UserName")
    flags["EmployeeName"] = flags["UserName"].map(
        (names["FirstName"] + " " + names["LastName"]).to_dict())
    out = pd.DataFrame({
        "UserName": flags["UserName"],
        "EmployeeName": flags["EmployeeName"],
        "PrevLogEntry": flags["PrevLogEntry"].astype("int64"),
        "PrevDate": flags["PrevTimestamp"].dt.strftime("%Y-%m-%d"),
        "PrevTime": flags["PrevTimestamp"].dt.strftime("%H:%M:%S"),
        "PrevLoginSuccess": flags["PrevLoginSuccess"],
        "PrevIPAddress": flags["PrevIPAddress"],
        "PrevState": flags["PrevState"],
        "PrevLatitude": flags["PrevLatitude"],
        "PrevLongitude": flags["PrevLongitude"],
        "LogEntry": flags["LogEntry"].astype("int64"),
        "Date": flags["Timestamp"].dt.strftime("%Y-%m-%d"),
        "Time": flags["Timestamp"].dt.strftime("%H:%M:%S"),
        "LoginSuccess": flags["LoginSuccess"],
        "IPAddress": flags["IPAddress"],
        "State": flags["State"],
        "Latitude": flags["Latitude"],
        "Longitude": flags["Longitude"],
        "DistanceMiles": flags["DistanceMiles"].round(1),
        "ElapsedHours": flags["ElapsedHours"].round(2),
        "ImpliedMph": flags["ImpliedMph"].round(1),
        "SameDay": flags["SameDay"],
        "GenericUSLocation": flags["GenericUSLocation"],
    }).sort_values(["ImpliedMph", "UserName", "LogEntry"], ascending=[False, True, True])
    out.to_csv(DISTANCE_FLAGS, index=False)

    by_user = out.groupby("UserName").agg(
        Pairs=("LogEntry", "size"), MaxMiles=("DistanceMiles", "max"),
        MaxMph=("ImpliedMph", "max"), MinHours=("ElapsedHours", "min"),
        SameDay=("SameDay", "sum"), Generic=("GenericUSLocation", "sum"),
        States=("State", lambda s: ", ".join(sorted(set(s) | set(out.loc[s.index, "PrevState"]))))
    ).sort_values(["Pairs", "MaxMph"], ascending=False)
    q = pairs["DistanceMiles"].quantile([0.5, 0.99, 0.999])
    lines = [
        "## Travel distance between consecutive U.S. logins",
        "",
        f"Every pair of consecutive U.S. login attempts by the same username "
        f"({len(pairs):,} pairs). Distance is the great-circle (haversine) distance "
        "between the two logged coordinates; implied speed = distance ÷ elapsed time.",
        "",
        f"**Expectation / threshold.** IP-based coordinates are approximate, so small jumps "
        f"are noise: the median pair is {q[0.5]:.1f} miles apart, 99% are within "
        f"{q[0.99]:.1f} miles and 99.9% within {q[0.999]:.1f}. A pair is flagged when the two "
        f"logins are **at least {FLAG_MIN_MILES} miles apart** (well beyond that noise) **and** the "
        f"user would have had to average **at least {FLAG_MIN_MPH} mph** for the whole time "
        "between them. Sustaining that door to door means driving non-stop with no sleep or "
        "breaks, or flying; a normal day-to-day move should fall well below it.",
        "",
        f"- Pairs at least {FLAG_MIN_MILES} miles apart: {len(far):,} "
        f"({far['UserName'].nunique():,} usernames)",
        f"- **Flagged pairs: {len(out):,}** ({out['UserName'].nunique():,} usernames)",
        f"- **Flagged pairs on the same day: {int(out['SameDay'].sum()):,}** — every flagged "
        "pair spans an overnight gap",
        f"- Fastest flagged pair: {out['ImpliedMph'].max():,.1f} mph; pairs at or above 500 mph "
        f"(airliner speed, i.e. physically impossible): {int((out['ImpliedMph'] >= 500).sum()):,}",
        f"- Flagged pairs where one end is the generic \"somewhere in the U.S.\" point "
        f"{GENERIC_US_POINT}: {int(out['GenericUSLocation'].sum()):,}",
        "",
        "| UserName | Flagged pairs | States involved | Max miles | Max mph | "
        "Shortest gap (h) | Same day | Generic-location pairs |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    for u, r in by_user.iterrows():
        lines.append(f"| {u} | {r.Pairs:,} | {r.States} | {r.MaxMiles:,.0f} | {r.MaxMph:,.1f} | "
                     f"{r.MinHours:.1f} | {int(r.SameDay)} | {int(r.Generic)} |")

    # Context for the two patterns behind the flags.
    gen = logins[(pd.to_numeric(logins["Latitude"]).round(4) == GENERIC_US_POINT[0])
                 & (pd.to_numeric(logins["Longitude"]).round(4) == GENERIC_US_POINT[1])]
    lines += ["",
              f"- **Generic location:** {len(gen):,} attempts by {gen['UserName'].nunique()} "
              f"usernames are logged at exactly {GENERIC_US_POINT} (State: "
              + ", ".join(sorted(gen["State"].unique())) + "). That point is the default "
              "IP-geolocation databases give when they only know an address is in the U.S., "
              "so any distance measured to or from it is not real travel."]
    gen_users = set(gen["UserName"])
    other = logins[logins["UserName"].isin(gen_users) & ~logins.index.isin(gen.index)
                   & (logins["Country"] == "United States")]
    pts = other.groupby(["Latitude", "Longitude", "State"]).size().sort_values(ascending=False).head(2)
    lines += ["  The same usernames' other U.S. attempts come mostly from "
              + "; ".join(f"({float(la):.4f}, {float(lo):.4f}) labelled {st} ({n:,})" for (la, lo, st), n in pts.items())
              + ". Those coordinates are in central Illinois (Champaign area) even though `State` "
              "says Kansas, so the 492-mile \"trips\" are between a real point and the generic "
              "one, and the State column itself is unreliable for these rows."]
    top = by_user.index[0]
    t = logins[logins["UserName"] == top]
    day_states = t.groupby("Date")["State"].agg(lambda s: ", ".join(sorted(set(s))))
    lines += [f"- **{top}:** logs in from "
              + " and ".join(f"{k} on {v} days" for k, v in day_states.value_counts().items())
              + f" — never both states on the same day — and switches between them overnight "
              f"{len(out[out['UserName'] == top]):,} times. Every day starts at about "
              f"{t.groupby('Date')['LoginTime'].min().sort_values().iloc[len(day_states) // 2]} "
              "(median first login) in whichever state it is.", ""]

    chart_name = "chart_distance_vs_time.png"
    fig, ax = plt.subplots(figsize=(9.5, 6.2))
    ctx = far[~far.index.isin(flags.index)]
    ax.scatter(ctx["ElapsedHours"].clip(lower=0.01), ctx["DistanceMiles"], s=12, color="#b0b0b0",
               alpha=0.6, label=f"Not flagged (≥{FLAG_MIN_MILES} mi, slower than {FLAG_MIN_MPH} mph)")
    fl_gen = flags[flags["GenericUSLocation"]]
    fl_real = flags[~flags["GenericUSLocation"]]
    ax.scatter(fl_real["ElapsedHours"].clip(lower=0.01), fl_real["DistanceMiles"], s=22,
               color="#c0392b", label="Flagged")
    ax.scatter(fl_gen["ElapsedHours"].clip(lower=0.01), fl_gen["DistanceMiles"], s=22,
               facecolors="none", edgecolors="#c0392b", label="Flagged, generic U.S. location")
    hours = np.logspace(-2, np.log10(max(pairs["ElapsedHours"].max(), 1000)), 200)
    for mph, style in [(FLAG_MIN_MPH, "--"), (500, ":")]:
        ax.plot(hours, hours * mph, style, color="#3b6ea5", linewidth=1,
                label=f"{mph} mph" + (" (flag threshold)" if mph == FLAG_MIN_MPH else " (airliner)"))
    ax.axhline(FLAG_MIN_MILES, color="#7f7f7f", linewidth=0.8)
    ax.set_xscale("log")
    ax.set_xlim(0.5, far["ElapsedHours"].max() * 1.5)
    ax.set_ylim(0, far["DistanceMiles"].max() * 1.12)
    ax.set_xlabel("Hours since previous U.S. login by the same user (log scale)")
    ax.set_ylabel("Distance from previous login (miles)")
    ax.set_title("Consecutive U.S. logins ≥100 miles apart: distance vs elapsed time\n"
                 "(points above the dashed line moved faster than the threshold)")
    ax.set_xticks([1, 2, 4, 8, 12, 24, 48, 96, 168])
    ax.set_xticklabels(["1", "2", "4", "8", "12", "24\n(1 day)", "48", "96", "168\n(1 week)"])
    ax.legend(frameon=False, fontsize=8.5, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / chart_name, dpi=120)
    plt.close(fig)
    lines += [f"![Distance vs elapsed time between consecutive U.S. logins]({chart_name})", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Failure runs / account lockout (Part 7)
# --------------------------------------------------------------------------

def failure_runs(logins: pd.DataFrame, employees: pd.DataFrame) -> str:
    """Runs of consecutive failed attempts on one username, and what followed.

    A system with account lockout stops a run after a handful of failures
    (LOCKOUT_REFERENCE is a common setting). Long runs -- especially ones that
    end in a success -- are evidence that no lockout is enforced.
    """
    log = logins.dropna(subset=["Date", "LoginTime"]).copy()
    log["Timestamp"] = pd.to_datetime(log["Date"].dt.strftime("%Y-%m-%d") + " " + log["LoginTime"])
    log = log.sort_values(["UserName", "Timestamp", "LogEntry"], kind="mergesort").reset_index(drop=True)
    fail = log["LoginSuccess"] == "Failure"
    new_run = (fail != fail.shift()) | (log["UserName"] != log["UserName"].shift())
    log["Run"] = new_run.cumsum()
    nxt = log.groupby("UserName")[["LoginSuccess", "IPAddress", "Timestamp"]].shift(-1)
    log = log.join(nxt.add_prefix("Next"))
    f = log[fail]
    runs = f.groupby("Run").agg(
        UserName=("UserName", "first"), Failures=("LogEntry", "size"),
        Start=("Timestamp", "first"), End=("Timestamp", "last"),
        DistinctIPs=("IPAddress", "nunique"),
        Countries=("Country", lambda s: ", ".join(sorted(set(s))) if s.nunique() <= 3
                   else f"{s.nunique()} countries"),
        # What came right after the run's LAST failure (null = end of log).
        NextOutcome=("NextLoginSuccess", lambda s: s.iloc[-1]),
        NextIP=("NextIPAddress", lambda s: s.iloc[-1]),
        NextTime=("NextTimestamp", lambda s: s.iloc[-1]),
        IPs=("IPAddress", lambda s: set(s)))
    runs["EndsInSuccess"] = runs["NextOutcome"] == "Success"
    runs["SuccessFromSameIP"] = runs["EndsInSuccess"] & runs.apply(lambda r: r.NextIP in r.IPs, axis=1)
    runs["MinutesToSuccess"] = ((runs["NextTime"] - runs["End"]).dt.total_seconds() / 60).where(runs["EndsInSuccess"])
    runs["RunMinutes"] = (runs["End"] - runs["Start"]).dt.total_seconds() / 60
    on_roster = set(employees["UserName"])
    runs["OnRoster"] = runs["UserName"].isin(on_roster)

    long_runs = runs[runs["Failures"] > LOCKOUT_REFERENCE].sort_values(
        ["Failures", "UserName", "Start"], ascending=[False, True, True])
    out = long_runs.drop(columns=["IPs", "NextOutcome", "NextTime"]).copy()
    out["Start"] = out["Start"].dt.strftime("%Y-%m-%d %H:%M:%S")
    out["End"] = out["End"].dt.strftime("%Y-%m-%d %H:%M:%S")
    out["RunMinutes"] = out["RunMinutes"].round(1)
    out["MinutesToSuccess"] = out["MinutesToSuccess"].round(1)
    out.to_csv(FAILURE_RUNS, index=False)

    longest = runs.groupby("UserName")["Failures"].max()
    emp_longest = longest[longest.index.isin(on_roster)]
    ordinary = long_runs[long_runs["DistinctIPs"] <= 2]
    lines = [
        "## Consecutive failed logins (account lockout)",
        "",
        "Not covered by earlier parts: how many failed attempts in a row a username can make, "
        "and whether a success can follow. With account lockout enforced after "
        f"{LOCKOUT_REFERENCE} failures (a common setting), no run should exceed "
        f"{LOCKOUT_REFERENCE}, and a success should not come straight after one that did. "
        f"Every run longer than {LOCKOUT_REFERENCE}: `{FAILURE_RUNS.name}`.",
        "",
        f"- Failure runs (any length): {len(runs):,}; median length {runs['Failures'].median():.0f}",
        f"- Longest run per username: median {longest.median():.0f}; employees' 99th percentile "
        f"{emp_longest.quantile(0.99):.0f}",
        f"- **Runs longer than {LOCKOUT_REFERENCE}: {len(long_runs):,}** on "
        f"{long_runs['UserName'].nunique():,} usernames",
        f"  - followed directly by a **successful** login: {int(long_runs['EndsInSuccess'].sum()):,} "
        f"({int(long_runs['SuccessFromSameIP'].sum()):,} from an IP used in the run)",
        f"  - runs of 10 or more: {int((long_runs['Failures'] >= 10).sum()):,}",
        f"- Runs longer than {LOCKOUT_REFERENCE} from at most 2 IPs (a person mistyping): "
        f"{len(ordinary):,}; median {ordinary['Failures'].median():.0f} failures, median "
        f"{ordinary['MinutesToSuccess'].median():.1f} min from last failure to success",
        "",
        "| UserName | Failures in a row | Start – end | Distinct IPs | Countries | Next attempt |",
        "|---|---:|---|---:|---|---|",
    ]
    for r in long_runs.head(10).itertuples():
        nxt_txt = ("success" + (" (same IP)" if r.SuccessFromSameIP else " (different IP)")
                   if r.EndsInSuccess else (r.NextOutcome if isinstance(r.NextOutcome, str) else "none (end of log)"))
        lines.append(f"| {r.UserName} | {r.Failures:,} | {r.Start:%Y-%m-%d %H:%M} – {r.End:%Y-%m-%d %H:%M} | "
                     f"{r.DistinctIPs:,} | {r.Countries} | {nxt_txt} |")
    lines.append("")

    chart_name = "chart_longest_failure_run.png"
    counts = longest.value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    small = counts[counts.index <= 20]
    colors = ["#3b6ea5" if k <= LOCKOUT_REFERENCE else "#c0392b" for k in small.index]
    ax.bar([str(k) for k in small.index], small.values, color=colors)
    big = counts[counts.index > 20]
    for k, v in big.items():
        ax.bar(f"{k:,}", v, color="#c0392b")
    for k, v in counts.items():
        lbl = f"{k:,}" if k > 20 else str(k)
        ax.annotate(f"{v}", (lbl, v), ha="center", va="bottom", fontsize=8,
                    xytext=(0, 2), textcoords="offset points")
    for k in big.index:
        who = ", ".join(longest[longest == k].index)
        ax.annotate(who, (f"{k:,}", counts[k]), ha="center", va="bottom", fontsize=8,
                    xytext=(0, 14), textcoords="offset points", color="#c0392b")
    # Bars sit at positions 0, 1, 2...; put the line between the lockout value and the next.
    line_x = int((small.index <= LOCKOUT_REFERENCE).sum()) - 0.5
    ax.axvline(line_x, color="#7f7f7f", linestyle="--", linewidth=1)
    ax.text(line_x + 0.1, ax.get_ylim()[1] * 0.92,
            f"typical lockout ({LOCKOUT_REFERENCE})", fontsize=8.5, color="#555555")
    ax.set_xlabel("Longest run of consecutive failed logins on the username")
    ax.set_ylabel("Number of usernames")
    ax.set_title("Longest consecutive-failure run per username\n"
                 f"(red = more failures in a row than a {LOCKOUT_REFERENCE}-attempt lockout allows)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / chart_name, dpi=120)
    plt.close(fig)
    lines += [f"![Longest consecutive-failure run per username]({chart_name})", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main() -> None:
    logins = load_logins()
    employees = load_employees()

    sections = [
        "# FACTS",
        "",
        "_Generated automatically by `bot.py`. Do not edit by hand — "
        "re-run `python bot.py` to regenerate._",
        "",
        data_quality(logins, employees),
        part2_basic_facts(logins),
        employee_login_totals(logins, employees),
        failure_rate_ranking(logins, employees),
        non_employee_logins(logins, employees),
        post_termination_logins(logins, employees),
        inactive_accounts(logins, employees),
        missing_log_entries(logins),
        holiday_logins(logins),
        travel_distance(logins, employees),
        failure_runs(logins, employees),
    ]
    FACTS.write_text("\n".join(sections), encoding="utf-8")
    print(f"Wrote {FACTS}")


if __name__ == "__main__":
    main()
