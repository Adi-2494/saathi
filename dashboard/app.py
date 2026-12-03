"""Saathi-Rakshak family dashboard (planner Phase 11).

A simple web page for a family member to see how their elderly relative is doing:
scams caught, fake forwards checked, bills due, medicines taken vs missed, and the
timeline of every alert with its reason. Access is gated by the family CODE, so a
member sees only the relative who shared their code.

Run:  streamlit run dashboard/app.py
It reads the same SQLite database the bot fills (no data is changed here).
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard import data  # noqa: E402

st.set_page_config(page_title="Saathi-Rakshak — Family Dashboard", page_icon="🛡️", layout="wide")


def rupees(x) -> str:
    return f"₹{x:,.0f}" if isinstance(x, (int, float)) else "—"


def _gate() -> bool:
    """Optional shared-secret wall for a hosted dashboard (DASHBOARD_TOKEN).
    Returns True when access is allowed (no token set, or the right token given)."""
    from src.core import config
    if not config.DASHBOARD_TOKEN:
        return True
    if st.session_state.get("dash_authed"):
        return True
    st.sidebar.header("🔒 Access")
    entered = st.sidebar.text_input("Access token", type="password")
    if entered and secrets.compare_digest(entered, config.DASHBOARD_TOKEN):
        st.session_state["dash_authed"] = True
        return True
    if entered:
        st.sidebar.error("Wrong token.")
    st.info("This dashboard is protected. Enter the access token in the sidebar.")
    return False


def pick_elder() -> data.Elder | None:
    """Sidebar: unlock a relative with their family code (planner: code-protected)."""
    from src.core import config
    st.sidebar.header("🔐 Family access")
    st.sidebar.caption("Enter the 6-digit family code your relative shared with you.")
    code = st.sidebar.text_input("Family code", max_chars=6, placeholder="e.g. 926914")
    # Demo mode (view any profile WITHOUT a code) is a privacy hole on a hosted
    # dashboard, so it is available only when DASHBOARD_DEMO is explicitly enabled.
    if config.DASHBOARD_DEMO:
        st.sidebar.warning("⚠️ Demo mode is ON — any profile is viewable without a code. "
                           "Never enable this on a hosted dashboard.")
        elders = data.all_elders()
        if not elders:
            st.sidebar.info("No families yet. Use /family in the bot first.")
            return None
        names = {f"{e.name} (id {e.user_id})": e for e in elders}
        return names[st.sidebar.selectbox("Profile", list(names))]
    if not code:
        return None
    try:
        elder = data.elder_by_code(code)
    except data.TooManyTries:
        st.sidebar.error("Too many wrong codes. Please wait a few minutes and try again.")
        return None
    if elder is None:
        st.sidebar.error("No match. Codes change every 24 h — ask your relative for a fresh /family code.")
    return elder


def cards(s: dict) -> None:
    c = st.columns(4)
    c[0].metric(f"🛡️ Scams checked ({s['days']}d)", s["scams_checked"],
                f"{s['scams_alerted']} alerted", delta_color="inverse")
    c[1].metric("📰 Fake forwards checked", s["fakes_checked"])
    adh = "—" if s["adherence"] is None else f"{100 * s['adherence']:.0f}%"
    c[2].metric("💊 Medicine taken on time", adh,
                f"{s['doses_missed']} missed" if s["doses_missed"] else "none missed",
                delta_color="inverse")
    c[3].metric("🧾 Bills unpaid", s["bills_unpaid"])


def overview(elder: data.Elder) -> None:
    fam = ", ".join(f"{m['name']} (as {m['label']})" for m in data.members(elder.user_id)) or "none yet"
    st.subheader(f"👵 {elder.name}")
    st.caption(f"Family members receiving alerts: {fam}")
    cards(data.week_summary(elder.user_id))

    st.markdown("### 🔔 Recent activity")
    timeline = data.alert_timeline(elder.user_id)
    if not timeline:
        st.info("No activity yet. When your relative uses the bot, it appears here.")
    for t in timeline:
        icon = "🚨" if t["alerted"] else "✅"
        tail = f" — 📣 told {t['sent_to']} family member(s)" if t["alerted"] else " — handled, family not disturbed"
        risk = f"  ·  _{t['risk']}_" if t["risk"] else ""
        st.markdown(f"{icon} **{t['when']}** · {t['kind']}{risk}  \n&nbsp;&nbsp;&nbsp;{t['reason']}{tail}")


def medicines_tab(elder: data.Elder) -> None:
    import pandas as pd

    meds = data.medicines(elder.user_id)
    if meds:
        st.table(pd.DataFrame([{"Medicine": m["name"], "Times": m["times"] or "—",
                                "Active": "✅" if m["active"] else "stopped"} for m in meds]))
    else:
        st.info("No medicines added yet (the bot's /addmed).")
    rows = data.adherence_by_day(elder.user_id, days=14)
    if rows:
        df = pd.DataFrame(rows).set_index("date")[["taken", "missed"]]
        st.markdown("#### Doses per day (last 14 days)")
        st.bar_chart(df, color=["#2E7D32", "#C62828"])
    hist = data.dose_history(elder.user_id, days=14)
    if hist:
        with st.expander("Every dose (last 14 days)"):
            st.dataframe(pd.DataFrame(hist), hide_index=True, use_container_width=True)


def bills_tab(elder: data.Elder) -> None:
    import pandas as pd

    bills = data.upcoming_bills(elder.user_id)
    if not bills:
        st.info("No bills read yet.")
        return
    def when(b):
        if b["status"] == "paid":
            return "paid ✅"
        if b["days_left"] is None:
            return "—"
        if b["days_left"] < 0:
            return f"overdue {-b['days_left']}d ⚠️"
        return f"in {b['days_left']}d" if b["days_left"] else "today ⚠️"
    st.table(pd.DataFrame([{"Type": b["type"], "Amount": rupees(b["amount"]),
                            "Due": b["due_date"] or "—", "Status": when(b)} for b in bills]))


def results_tab() -> None:
    st.markdown("### 📊 How well the bot works (evaluation)")
    p = ROOT / "eval" / "results" / "RESULTS.md"
    if p.exists():
        st.markdown(p.read_text(encoding="utf-8"))
    else:
        st.info("No evaluation yet. Run `python eval/run_eval.py` once the golden set is ready.")
    st.markdown("### 🧠 Learning over time")
    counts = data.learning_stats()["lessons"]
    if counts:
        st.write("Saved scam lessons by status:", counts)
        st.caption("A human approves each one with scripts/review_scam_lessons.py before the bot learns it.")
    else:
        st.caption("No scam lessons saved yet. 👎 feedback and missed scams will appear here.")


def main() -> None:
    st.title("🛡️ Saathi-Rakshak — Family Dashboard")
    if not _gate():
        return
    elder = pick_elder()
    if elder is None:
        st.info("👈 Enter a family code in the sidebar to see your relative's dashboard.")
        st.caption("Your relative gets a code by sending **/family** to the bot. Codes last 24 hours.")
        with st.expander("What you will and won't see"):
            st.markdown(
                "- ✅ **What kind** of problem came up (scam, fake news, missed medicine, bill) and when.\n"
                "- ✅ Whether the family was alerted, and why.\n"
                "- ❌ **Never** the actual message text, phone numbers or account numbers.")
        results_tab()
        return
    tabs = st.tabs(["Overview", "💊 Medicines", "🧾 Bills", "📊 Results & learning"])
    with tabs[0]:
        overview(elder)
    with tabs[1]:
        medicines_tab(elder)
    with tabs[2]:
        bills_tab(elder)
    with tabs[3]:
        results_tab()


if __name__ == "__main__":
    main()
else:
    main()
