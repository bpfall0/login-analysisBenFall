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
                         top_n: int = 20) -> str:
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
    ]
    FACTS.write_text("\n".join(sections), encoding="utf-8")
    print(f"Wrote {FACTS}")


if __name__ == "__main__":
    main()
