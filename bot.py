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
        missing_log_entries(logins),
        holiday_logins(logins),
    ]
    FACTS.write_text("\n".join(sections), encoding="utf-8")
    print(f"Wrote {FACTS}")


if __name__ == "__main__":
    main()
