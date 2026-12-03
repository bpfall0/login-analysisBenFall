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

DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday",
             "Friday", "Saturday", "Sunday"]


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------

def load_logins() -> pd.DataFrame:
    """Load the (gzip-compressed) login log and parse the date column."""
    df = pd.read_csv(LOGIN_LOG, compression="gzip")
    df["Date"] = pd.to_datetime(df["Date"], format="%Y-%m-%d")
    return df


def load_employees() -> pd.DataFrame:
    """Load the employee roster (dates are M/D/YYYY; blank EndDate = still employed)."""
    df = pd.read_csv(EMPLOYEES)
    df["StartDate"] = pd.to_datetime(df["StartDate"], format="%m/%d/%Y")
    df["EndDate"] = pd.to_datetime(df["EndDate"], format="%m/%d/%Y")
    return df


# --------------------------------------------------------------------------
# Part 2 -- basic facts
# --------------------------------------------------------------------------

def part2_basic_facts(logins: pd.DataFrame) -> str:
    """Compute Part 2 facts (a-d), save the day-of-week chart, return markdown."""
    # a. Total login attempts
    total = len(logins)

    # b. Percentage of all logins that failed
    failures = (logins["LoginSuccess"] == "Failure").sum()
    fail_pct = round(failures / total * 100, 2)

    # c. Login attempts by day of week (+ chart)
    by_dow = (logins["Date"].dt.day_name()
              .value_counts()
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
    per_user_day = logins.groupby(["UserName", "Date"]).size()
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
        f"**b. Failed logins:** {failures:,} of {total:,} = **{fail_pct:.2f}%**",
        "",
        "**c. Login attempts by day of week:**",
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
        f"(Total attempts {total:,} ÷ {len(per_user_day):,} user-days with at "
        "least one attempt. Only days on which a user actually attempted a "
        "login count toward that user's denominator.)",
        "",
        f"Restricted to usernames on the employee roster only: **{avg_emp_only:.2f}** "
        f"({emp_user_day.sum():,} attempts ÷ {len(emp_user_day):,} active user-days).",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main() -> None:
    logins = load_logins()

    sections = [
        "# FACTS",
        "",
        "_Generated automatically by `bot.py`. Do not edit by hand — "
        "re-run `python bot.py` to regenerate._",
        "",
        part2_basic_facts(logins),
    ]
    FACTS.write_text("\n".join(sections), encoding="utf-8")
    print(f"Wrote {FACTS}")


if __name__ == "__main__":
    main()
