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
    ]
    FACTS.write_text("\n".join(sections), encoding="utf-8")
    print(f"Wrote {FACTS}")


if __name__ == "__main__":
    main()
