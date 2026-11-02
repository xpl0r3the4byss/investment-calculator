"""
Shared renderer for individual child account pages.
Each page in pages/ calls render_child_page() with its child config.
"""

import os
import re
from datetime import date, datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from calculator import (
    calculate_acorns_dca,
    calculate_acorns_from_schedule,
    should_have_invested,
)
from children_config import ACORNS_EARLY_PORTFOLIO, MONTHLY_TARGET
from mobile import is_mobile

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

_NEGATIVE_TYPES = {"withdrawal", "cash owed collection", "early match removal"}

_ALL_TYPES = [
    "Deposit",
    "Withdrawal",
    "Dividend",
    "Early Match",
    "Early Match Removal",
    "Cash Owed Collection",
]


def _parse_date_str(s: str) -> date | None:
    if not s or not str(s).strip():
        return None
    s = str(s).strip()
    if re.fullmatch(r"\d{6}", s):
        try:
            return date(2000 + int(s[4:6]), int(s[0:2]), int(s[2:4]))
        except ValueError:
            return None
    if re.fullmatch(r"\d{8}", s):
        try:
            return date(int(s[4:8]), int(s[0:2]), int(s[2:4]))
        except ValueError:
            return None
    for fmt in ("%m/%d/%y", "%m/%d/%Y", "%m-%d-%y", "%m-%d-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _load_schedule(data_file: str) -> pd.DataFrame:
    if os.path.exists(data_file) and os.path.getsize(data_file) > 0:
        df = pd.read_csv(data_file, dtype=str).fillna("")
        df["date"] = df["date"].apply(
            lambda s: _parse_date_str(s).strftime("%Y-%m-%d") if _parse_date_str(s) else s
        )
        if "type" not in df.columns:
            df["type"] = "Deposit"
        if "notes" not in df.columns:
            df["notes"] = ""
        df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
        return df[["date", "type", "amount", "notes"]]
    return pd.DataFrame(columns=["date", "type", "amount", "notes"])


def _to_schedule(df: pd.DataFrame) -> tuple[list[tuple[date, float]], list[str]]:
    pairs = []
    errors = []
    for _, row in df.iterrows():
        d = _parse_date_str(str(row["date"]))
        if d is None:
            errors.append(f"Cannot parse date: '{row['date']}'")
            continue
        try:
            amount = float(row["amount"])
        except (ValueError, TypeError):
            errors.append(f"Cannot parse amount: '{row['amount']}'")
            continue
        t = str(row.get("type", "Deposit")).strip().lower()
        if t in _NEGATIVE_TYPES:
            amount = -amount
        pairs.append((d, amount))
    return sorted(pairs, key=lambda x: x[0]), errors


def _compute_breakdown(df: pd.DataFrame) -> dict:
    def _col_sum(mask: pd.Series) -> float:
        return round(
            pd.to_numeric(df.loc[mask, "amount"], errors="coerce").fillna(0.0).sum(), 2
        )

    t = df["type"].str.strip().str.lower()
    principal_deposits    = _col_sum(t == "deposit")
    principal_withdrawals = _col_sum(t == "withdrawal")
    dividends             = _col_sum(t == "dividend")
    early_match           = _col_sum(t == "early match")
    early_match_removal   = _col_sum(t == "early match removal")
    fees                  = _col_sum(t == "cash owed collection")

    return {
        "principal_deposits":    principal_deposits,
        "principal_withdrawals": principal_withdrawals,
        "principal_net":         round(principal_deposits - principal_withdrawals, 2),
        "dividends":             dividends,
        "early_match_net":       round(early_match - early_match_removal, 2),
        "fees":                  fees,
    }


def _load_values(path: str) -> pd.DataFrame:
    """Manually entered Acorns balances: date, acorns_value, calculated_value."""
    cols = ["date", "acorns_value", "calculated_value"]
    if os.path.exists(path) and os.path.getsize(path) > 0:
        df = pd.read_csv(path)
        for c in cols:
            if c not in df.columns:
                df[c] = float("nan")
        return df[cols].sort_values("date").reset_index(drop=True)
    return pd.DataFrame(columns=cols)


def _save_value(path: str, d: date, acorns_value: float, calculated_value: float) -> None:
    df = _load_values(path)
    df = df[df["date"] != d.isoformat()]  # one entry per day; latest wins
    df.loc[len(df)] = [d.isoformat(), round(acorns_value, 2), round(calculated_value, 2)]
    df.sort_values("date").to_csv(path, index=False)


def _save_df(df: pd.DataFrame, data_file: str) -> None:
    clean = df.dropna(subset=["date", "amount"]).copy()
    clean["date"] = clean["date"].apply(
        lambda s: _parse_date_str(str(s)).strftime("%Y-%m-%d") if _parse_date_str(str(s)) else s
    )
    clean["_sort_date"] = clean["date"].apply(_parse_date_str)
    clean = clean.sort_values("_sort_date").drop(columns=["_sort_date"])
    clean.to_csv(data_file, index=False)


def render_child_page(child: dict) -> None:
    mobile     = is_mobile()
    name       = child["name"]
    birth_date = child["birth_date"]
    data_file  = os.path.join(DATA_DIR, f"{name.lower()}.csv")
    values_file = os.path.join(DATA_DIR, f"{name.lower()}_acorns_values.csv")
    today      = date.today()

    age = today.year - birth_date.year - (
        (today.month, today.day) < (birth_date.month, birth_date.day)
    )
    bday_21      = date(birth_date.year + 21, birth_date.month, birth_date.day)
    yrs_to_21    = max(0, 21 - age)
    months_to_21 = max(0, (bday_21.year - today.year) * 12 + (bday_21.month - today.month))

    # ---- Header ----------------------------------------------------------------
    if mobile:
        st.title(name)
        c1, c2 = st.columns(2)
        c1.metric("Age", f"{age} yrs")
        c2.metric("Years to 21", str(yrs_to_21))
    else:
        st.title(f"{name}'s Acorns Early Account")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Born",          birth_date.strftime("%b %d, %Y"))
        c2.metric("Age",           f"{age} yrs")
        c3.metric("Years to 21",   str(yrs_to_21))
        c4.metric("21st Birthday", bday_21.strftime("%b %d, %Y"))

    st.divider()

    # ---- Load data -------------------------------------------------------------
    os.makedirs(DATA_DIR, exist_ok=True)
    saved_df = _load_schedule(data_file)

    # ---- Add Transaction (collapsible) -----------------------------------------
    with st.expander("➕ Add Transaction", expanded=False):
        with st.form("quick_add", clear_on_submit=True):
            d_col, t_col = st.columns([1, 1])
            tx_date   = d_col.text_input("Date", value=today.strftime("%m/%d/%y"),
                                         help="MMDDYY, MM/DD/YY, or YYYY-MM-DD")
            tx_type   = t_col.selectbox("Type", _ALL_TYPES)
            tx_amount = st.number_input("Amount ($)", min_value=0.01, step=1.0, format="%.2f")
            tx_notes  = st.text_input("Notes (optional)")
            submitted = st.form_submit_button("Add Transaction",
                                              use_container_width=True,
                                              type="primary")

    if submitted:
        parsed = _parse_date_str(tx_date)
        if parsed is None:
            st.error(f"Cannot parse date: '{tx_date}'")
        else:
            new_row = pd.DataFrame([{
                "date":   parsed.strftime("%Y-%m-%d"),
                "type":   tx_type,
                "amount": tx_amount,
                "notes":  tx_notes,
            }])
            updated = pd.concat([saved_df, new_row], ignore_index=True)
            _save_df(updated, data_file)
            st.toast("Transaction added!")
            st.rerun()

    # ---- Summary (auto-calculated) ---------------------------------------------
    if saved_df.empty:
        st.info("No transactions yet — open Add Transaction above to get started.")
    else:
        clean_df = saved_df.dropna(subset=["date", "amount"]).copy()
        if "type" not in clean_df.columns:
            clean_df["type"] = "Deposit"

        # Scheduled/future-dated transactions haven't happened yet, so they are
        # left out of every summary figure (they stay in the transaction list).
        parsed_dates = clean_df["date"].apply(lambda v: _parse_date_str(str(v)))
        is_future = parsed_dates.apply(lambda d: d is not None and d > today)
        future_count = int(is_future.sum())
        clean_df = clean_df[~is_future]

        # Transactions whose notes say "Pending" haven't settled in Acorns yet.
        # They still count in the summary, but the Acorns reconciliation compares
        # against a value that leaves them out.
        pending_mask = clean_df["notes"].fillna("").astype(str).str.contains(
            "pending", case=False
        ) if "notes" in clean_df.columns else pd.Series(False, index=clean_df.index)
        pending_df = clean_df[pending_mask]

        schedule, parse_errors = _to_schedule(clean_df)
        for err in parse_errors:
            st.warning(err)
        if future_count:
            st.caption(
                f"{future_count} scheduled future transaction(s) are excluded from the "
                "summary below until their date arrives."
            )

        if not schedule:
            st.warning("No valid transactions to display.")
        else:
            bd = _compute_breakdown(clean_df)

            as_of          = today
            is_projection  = False

            progress = st.progress(0, text="Calculating actual portfolio…")
            actual = calculate_acorns_from_schedule(ACORNS_EARLY_PORTFOLIO, schedule, as_of)
            progress.progress(60, text="Calculating target portfolio…")
            target = calculate_acorns_dca(
                ACORNS_EARLY_PORTFOLIO, MONTHLY_TARGET, birth_date, as_of, birthday_mode=True
            )
            progress.empty()

            if is_projection:
                st.info(
                    f"Projection as of **{as_of.strftime('%B %d, %Y')}** — "
                    "future transactions are valued at the latest available market prices."
                )

            if actual is None:
                st.error("Could not fetch price data for the investment dates — check your dates.")
            else:
                if actual.get("errors"):
                    st.warning(f"Could not fetch data for: {', '.join(actual['errors'])}")

                target_invested = target["total_invested"] if target else should_have_invested(birth_date, MONTHLY_TARGET, today)
                target_value    = target["final_value"]    if target else 0.0
                target_gain     = target["gain"]           if target else 0.0
                target_gain_pct = target["gain_pct"]       if target else 0.0

                principal_diff = round(target_invested - bd["principal_net"] + bd["fees"], 2)
                principal_gap = max(0.0, principal_diff)
                principal_ahead = max(0.0, -principal_diff)
                value_gap     = round(max(0.0, target_value    - actual["final_value"]), 2)

                # ---- Build chart ----
                sched_df = pd.DataFrame(schedule, columns=["date", "signed_amount"]).sort_values("date")
                sched_df["cum_invested"] = sched_df["signed_amount"].cumsum()

                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=actual["purchases"]["date"],
                    y=actual["purchases"]["portfolio_value"],
                    mode="lines", name="Actual Value",
                    line=dict(color="#2196F3", width=2),
                    hovertemplate="Actual value: $%{y:,.2f}<extra></extra>",
                ))
                fig.add_trace(go.Scatter(
                    x=sched_df["date"],
                    y=sched_df["cum_invested"],
                    mode="lines", name="Net Cash In",
                    line=dict(color="#2196F3", width=1, dash="dot"),
                    hovertemplate="Net cash in: $%{y:,.2f}<extra></extra>",
                ))
                if target:
                    tgt_purch = target["purchases"]
                    fig.add_trace(go.Scatter(
                        x=tgt_purch["date"],
                        y=tgt_purch["portfolio_value"],
                        mode="lines", name="Target Value",
                        line=dict(color="#4CAF50", width=2),
                        hovertemplate="Target value: $%{y:,.2f}<extra></extra>",
                    ))
                    fig.add_trace(go.Scatter(
                        x=tgt_purch["date"],
                        y=[(i + 1) * MONTHLY_TARGET for i in range(len(tgt_purch))],
                        mode="lines", name="Target Invested",
                        line=dict(color="#4CAF50", width=1, dash="dot"),
                        hovertemplate="Target invested: $%{y:,.2f}<extra></extra>",
                    ))

                # ---- Monthly Acorns check-in prompt ----
                vals_df = _load_values(values_file)
                last_check = (
                    _parse_date_str(str(vals_df["date"].iloc[-1])) if not vals_df.empty else None
                )
                check_due = last_check is None or last_check < today.replace(day=1)
                dismiss_key = f"_recon_dismiss_{name}_{today:%Y-%m}"
                if check_due and not st.session_state.get(dismiss_key):
                    bcol, xcol = st.columns([5, 1])
                    bcol.info(
                        f"📲 Monthly check-in: compare with Acorns and enter {name}'s current "
                        "balance in **Acorns Reconciliation** below."
                    )
                    if xcol.button("Dismiss", key=f"{dismiss_key}_btn"):
                        st.session_state[dismiss_key] = True
                        st.rerun()

                # ---- Account Summary (collapsible, open by default) ----
                with st.expander("📊 Account Summary", expanded=True):
                    if mobile:
                        m1, m2 = st.columns(2)
                        m1.metric("Current Value", f"${actual['final_value']:,.2f}")
                        m2.metric("Gain / Loss",   f"${actual['gain']:,.2f}",
                                  delta=f"{actual['gain_pct']:.1f}%")
                        m3, m4 = st.columns(2)
                        m3.metric("Net Invested", f"${bd['principal_net']:,.2f}")
                        if principal_gap > 0:
                            m4.metric("Principal Behind", f"${principal_gap:,.2f}",
                                      delta=f"-${principal_gap:,.2f}", delta_color="inverse")
                        elif principal_ahead > 0:
                            m4.metric("Principal Ahead", f"${principal_ahead:,.2f}",
                                      delta=f"+${principal_ahead:,.2f}")
                            m4.caption("Overpayment is applied to the Value Gap, so no need to change monthly payments.")
                        else:
                            m4.metric("Principal Behind", "On track ✓", delta="Caught up")
                        m5, m6 = st.columns(2)
                        if value_gap > 0:
                            m5.metric("Value Gap", f"${value_gap:,.2f}",
                                      delta=f"-${value_gap:,.2f}", delta_color="inverse")
                        else:
                            m5.metric("Value Gap", "On track ✓", delta="Caught up")
                        if bd["dividends"] > 0 or bd["early_match_net"] != 0:
                            m5, m6 = st.columns(2)
                            if bd["dividends"] > 0:
                                m5.metric("Dividends", f"${bd['dividends']:,.2f}")
                            if bd["early_match_net"] != 0:
                                m6.metric("Early Match", f"${bd['early_match_net']:,.2f}")
                    else:
                        col_a, col_t, col_g = st.columns(3)
                        with col_a:
                            st.markdown("**Actual**")
                            st.metric("Your Deposits",       f"${bd['principal_deposits']:,.2f}")
                            if bd["principal_withdrawals"] > 0:
                                st.metric("Your Withdrawals", f"${bd['principal_withdrawals']:,.2f}")
                            st.metric("Net Principal",        f"${bd['principal_net']:,.2f}")
                            if bd["dividends"] > 0:
                                st.metric("Dividends",        f"${bd['dividends']:,.2f}")
                            if bd["early_match_net"] != 0:
                                st.metric("Early Match (net)", f"${bd['early_match_net']:,.2f}")
                            if bd["fees"] > 0:
                                st.metric("Fees Paid",        f"${bd['fees']:,.2f}")
                            st.metric("Current Value",        f"${actual['final_value']:,.2f}")
                            st.metric("Gain / Loss",          f"${actual['gain']:,.2f}",
                                      delta=f"{actual['gain_pct']:.1f}%")
                        with col_t:
                            st.markdown(f"**Target (${MONTHLY_TARGET:.0f}/mo from birth)**")
                            st.metric("Invested",      f"${target_invested:,.2f}")
                            st.metric("Current Value", f"${target_value:,.2f}")
                            st.metric("Gain / Loss",   f"${target_gain:,.2f}",
                                      delta=f"{target_gain_pct:.1f}%")
                        with col_g:
                            st.markdown("**Gap**")
                            if principal_ahead > 0:
                                st.metric("Principal Ahead", f"${principal_ahead:,.2f}",
                                          delta=f"+${principal_ahead:,.2f}")
                                st.caption("Overpayment is applied to the Value Gap, so no need to change monthly payments.")
                            else:
                                st.metric("Principal Behind", f"${principal_gap:,.2f}",
                                          delta=f"-${principal_gap:,.2f}" if principal_gap > 0 else "Caught up",
                                          delta_color="inverse")
                            st.metric("Value Behind",     f"${value_gap:,.2f}",
                                      delta=f"-${value_gap:,.2f}" if value_gap > 0 else "Caught up",
                                      delta_color="inverse")
                            st.metric("Months to 21",     str(months_to_21))

                # ---- Acorns Reconciliation (manual check against the real balance) ----
                with st.expander("🔍 Acorns Reconciliation", expanded=check_due):
                    st.caption(
                        "Enter the balance Acorns shows right now. It's saved with today's "
                        "calculated value so you can see how far off the estimate is. "
                        "Pending Acorns deposits that aren't settled yet will show as a gap."
                    )
                    calc_now = actual["final_value"]
                    if not pending_df.empty:
                        settled_sched, _ = _to_schedule(clean_df[~pending_mask])
                        settled = (
                            calculate_acorns_from_schedule(
                                ACORNS_EARLY_PORTFOLIO, settled_sched, as_of
                            ) if settled_sched else None
                        )
                        calc_now = settled["final_value"] if settled else 0.0
                        pending_total = sum(amt for _, amt in _to_schedule(pending_df)[0])
                        st.info(
                            f"{len(pending_df)} pending transaction(s) totaling "
                            f"${pending_total:,.2f} are left out of the comparison "
                            f"(settled value: ${calc_now:,.2f}). Remove \"Pending\" from "
                            "the notes once they settle in Acorns."
                        )
                    with st.form(f"recon_form_{name}", clear_on_submit=True):
                        entered_val = st.number_input(
                            "Acorns balance ($)", min_value=0.0, step=0.01, format="%.2f"
                        )
                        save_val = st.form_submit_button("Save Acorns balance", type="primary")
                    if save_val:
                        if entered_val <= 0:
                            st.error("Enter the balance shown in Acorns.")
                        else:
                            _save_value(values_file, today, entered_val, calc_now)
                            st.toast("Acorns balance saved!")
                            st.rerun()

                    if not vals_df.empty:
                        latest = vals_df.iloc[-1]
                        diff = latest["acorns_value"] - latest["calculated_value"]
                        r1, r2, r3 = st.columns(3)
                        r1.metric(f"Acorns ({latest['date']})", f"${latest['acorns_value']:,.2f}")
                        r2.metric("Calculated (then)", f"${latest['calculated_value']:,.2f}")
                        r3.metric("Difference", f"${diff:,.2f}",
                                  delta=f"{diff / latest['acorns_value'] * 100:.1f}%"
                                  if latest["acorns_value"] else None,
                                  delta_color="off")
                        hist = vals_df.copy()
                        hist["difference"] = (hist["acorns_value"] - hist["calculated_value"]).round(2)
                        st.dataframe(
                            hist.sort_values("date", ascending=False),
                            width="stretch", hide_index=True,
                            column_config={
                                "date": "Date",
                                "acorns_value": st.column_config.NumberColumn("Acorns", format="$%.2f"),
                                "calculated_value": st.column_config.NumberColumn("Calculated", format="$%.2f"),
                                "difference": st.column_config.NumberColumn("Difference", format="$%.2f"),
                            },
                        )

                # ---- Chart (collapsible) ----
                chart_height = 280 if mobile else 420
                with st.expander("📈 Chart", expanded=False):
                    fig.update_layout(
                        xaxis_title=None if mobile else "Date",
                        yaxis_title="Value (USD)",
                        hovermode="x unified",
                        legend=dict(orientation="h", yanchor="bottom", y=1.02,
                                    xanchor="right", x=1),
                        height=chart_height,
                        margin=dict(l=0, r=0, t=20, b=0),
                    )
                    st.plotly_chart(fig, use_container_width=True)


    # ---- Transaction History (collapsible, unified, editable) ------------------
    with st.expander("📋 Transaction History", expanded=False):
        st.caption(
            "Type dates as **MMDDYY** (e.g. `073126`), `MM/DD/YY`, or `YYYY-MM-DD`. "
            "Amount is always positive — use the Type column for direction. "
            "**Dividends** and **Early Match** are not counted toward your principal gap."
        )
        edited_df = st.data_editor(
            saved_df.iloc[::-1].reset_index(drop=True),
            column_config={
                "date":   st.column_config.TextColumn("Date", help="MMDDYY, MM/DD/YY, or YYYY-MM-DD"),
                "type":   st.column_config.SelectboxColumn(
                    "Type", options=_ALL_TYPES, required=True, default="Deposit"),
                "amount": st.column_config.NumberColumn(
                    "Amount ($)", format="$%.2f", min_value=0.01, required=True),
                "notes":  st.column_config.TextColumn("Notes"),
            },
            num_rows="dynamic",
            hide_index=True,
            use_container_width=True,
            key="tx_editor",
        )
        if st.button("Save", type="primary", use_container_width=True):
            bad_dates = edited_df.dropna(subset=["date", "amount"])
            bad_dates = bad_dates[bad_dates["date"].apply(
                lambda s: _parse_date_str(str(s)) is None)]
            if not bad_dates.empty:
                st.error(f"Could not parse {len(bad_dates)} date(s) — check format and try again.")
            else:
                _save_df(edited_df.dropna(subset=["date", "amount"]), data_file)
                st.toast("Saved!")
                st.rerun()
