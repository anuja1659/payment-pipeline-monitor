"""
Payment Pipeline Health Monitor — Fintech operations dashboard.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from io import StringIO

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# ── Design tokens ─────────────────────────────────────────────────────────────
C_PRIMARY = "#0A9396"
C_SUCCESS = "#2D6A4F"
C_FAILURE = "#AE2012"
C_WARNING = "#EE9B00"
C_SIDEBAR = "#0D1B2A"
C_BG = "#F8F9FA"
C_TEXT = "#0D1B2A"
C_MUTED = "#6C757D"
C_BLUE = "#1D3557"

STATUS_COLORS = {
    "success": C_SUCCESS,
    "failed": C_FAILURE,
    "timeout": C_WARNING,
    "pending": "#457B9D",
}

ERROR_BADGE = {
    "INSUFFICIENT_FUNDS": ("#AE2012", "Insufficient Funds"),
    "GATEWAY_TIMEOUT": ("#EE9B00", "Gateway Timeout"),
    "BANK_DECLINED": ("#9B2226", "Bank Declined"),
    "NETWORK_ERROR": ("#6A040F", "Network Error"),
    "CARD_EXPIRED": ("#370617", "Card Expired"),
    "FRAUD_SUSPECTED": ("#FF006E", "Fraud Suspected"),
    "INVALID_ACCOUNT": ("#5A189A", "Invalid Account"),
}

PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif", color=C_TEXT, size=12),
    margin=dict(l=8, r=8, t=32, b=8),
    hoverlabel=dict(bgcolor="white", font_size=12, font_family="system-ui"),
)

st.set_page_config(
    page_title="Payment Pipeline Health Monitor",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_css() -> None:
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        }}

        .block-container {{
            padding-top: 1.5rem !important;
            padding-bottom: 2rem !important;
            max-width: 1400px;
        }}

        header[data-testid="stHeader"] {{
            background: transparent;
        }}

        section[data-testid="stSidebar"] {{
            background-color: {C_SIDEBAR} !important;
        }}
        section[data-testid="stSidebar"] * {{
            color: #E9ECEF !important;
        }}
        section[data-testid="stSidebar"] .stSlider label,
        section[data-testid="stSidebar"] .stMultiSelect label,
        section[data-testid="stSidebar"] .stSelectbox label,
        section[data-testid="stSidebar"] .stToggle label {{
            color: #ADB5BD !important;
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
        }}
        section[data-testid="stSidebar"] hr {{
            border-color: {C_PRIMARY}44 !important;
            margin: 1rem 0 !important;
        }}

        .sidebar-logo {{
            font-size: 1.65rem;
            font-weight: 700;
            color: {C_PRIMARY} !important;
            margin-bottom: 0.15rem;
            letter-spacing: -0.02em;
        }}
        .sidebar-sub {{
            font-size: 0.8rem;
            color: #94A3B8 !important;
            margin-bottom: 0.75rem;
        }}
        .sidebar-filter-hdr {{
            font-size: 0.7rem;
            font-weight: 600;
            letter-spacing: 0.12em;
            color: {C_PRIMARY} !important;
            margin: 0.5rem 0 0.75rem 0;
        }}
        .sidebar-live {{
            font-size: 0.85rem;
            color: #CBD5E1 !important;
            padding: 0.5rem 0;
        }}
        .sidebar-footer {{
            font-size: 0.72rem;
            color: {C_PRIMARY} !important;
            line-height: 1.5;
            margin-top: 2rem;
        }}

        .dash-header h1 {{
            font-size: 1.85rem;
            font-weight: 700;
            color: {C_TEXT};
            margin: 0;
            letter-spacing: -0.03em;
        }}
        .dash-header .subtitle {{
            color: {C_MUTED};
            font-size: 0.95rem;
            margin-top: 0.25rem;
        }}
        .live-ts {{
            display: flex;
            align-items: center;
            justify-content: flex-end;
            gap: 0.5rem;
            font-size: 0.85rem;
            color: {C_MUTED};
        }}
        .pulse-dot {{
            width: 8px;
            height: 8px;
            background: {C_SUCCESS};
            border-radius: 50%;
            animation: pulse 2s infinite;
        }}
        @keyframes pulse {{
            0%, 100% {{ opacity: 1; box-shadow: 0 0 0 0 rgba(45, 106, 79, 0.5); }}
            50% {{ opacity: 0.7; box-shadow: 0 0 0 6px rgba(45, 106, 79, 0); }}
        }}
        .pulse-red {{
            background: {C_FAILURE};
            animation: pulse-red 2s infinite;
        }}
        @keyframes pulse-red {{
            0%, 100% {{ box-shadow: 0 0 0 0 rgba(174, 32, 18, 0.5); }}
            50% {{ box-shadow: 0 0 0 6px rgba(174, 32, 18, 0); }}
        }}

        .kpi-card {{
            background: white;
            border-radius: 8px;
            box-shadow: 0 1px 3px rgba(13, 27, 42, 0.08), 0 4px 12px rgba(13, 27, 42, 0.04);
            padding: 1.1rem 1.25rem;
            border-left: 4px solid #ccc;
            min-height: 110px;
            display: flex;
            gap: 0.85rem;
            align-items: flex-start;
        }}
        .kpi-icon {{ font-size: 1.75rem; line-height: 1; }}
        .kpi-value {{
            font-size: 1.65rem;
            font-weight: 700;
            color: {C_TEXT};
            line-height: 1.1;
        }}
        .kpi-label {{
            font-size: 0.78rem;
            color: {C_MUTED};
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-top: 0.2rem;
        }}
        .kpi-trend {{
            font-size: 0.8rem;
            font-weight: 600;
            margin-top: 0.35rem;
        }}
        .trend-up {{ color: {C_SUCCESS}; }}
        .trend-down {{ color: {C_FAILURE}; }}
        .trend-neutral {{ color: {C_MUTED}; }}

        .section-hdr {{
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.14em;
            color: {C_MUTED};
            margin: 1.5rem 0 0.75rem 0;
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }}

        .hero-stat {{
            background: linear-gradient(135deg, #fff 0%, #f8f9fa 100%);
            border: 1px solid #E9ECEF;
            border-left: 4px solid {C_FAILURE};
            border-radius: 8px;
            padding: 1.25rem 1.5rem;
            margin-bottom: 1rem;
            font-size: 1.1rem;
            font-weight: 600;
            color: {C_FAILURE};
        }}

        .ai-card {{
            background: white;
            border-radius: 8px;
            border-left: 4px solid {C_PRIMARY};
            box-shadow: 0 2px 8px rgba(10, 147, 150, 0.08);
            padding: 1.5rem;
            margin-top: 1rem;
        }}
        .ai-report {{
            white-space: pre-wrap;
            line-height: 1.65;
            font-size: 0.92rem;
            color: {C_TEXT};
        }}
        .ai-answer {{
            background: #E8F6F6;
            border-radius: 8px;
            padding: 1rem 1.25rem;
            border-left: 3px solid {C_PRIMARY};
            margin-top: 0.75rem;
            line-height: 1.6;
        }}

        .dash-footer {{
            font-size: 0.75rem;
            color: {C_MUTED};
            text-align: center;
            padding-top: 0.5rem;
        }}

        div[data-testid="stMetric"] {{
            background: white;
            border-radius: 8px;
            padding: 1rem;
            box-shadow: 0 1px 3px rgba(13,27,42,0.06);
        }}

        .stTabs [data-baseweb="tab-list"] {{
            gap: 8px;
        }}
        .stTabs [data-baseweb="tab"] {{
            border-radius: 8px 8px 0 0;
            font-weight: 600;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(show_spinner=False)
def load_data() -> pd.DataFrame:
    df = pd.read_csv("data/pipeline_data.csv")
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["is_silent_failure"] = df["is_silent_failure"].astype(str).str.lower() == "true"
    df["transaction_amount"] = df["transaction_amount"].astype(float)
    df["processing_time_ms"] = df["processing_time_ms"].astype(int)
    return df


def pct_change(current: float, previous: float) -> tuple[str, str, str]:
    if previous == 0:
        if current == 0:
            return "→ 0.0%", "trend-neutral", "neutral"
        return "↑ 100.0%", "trend-up", "up"
    delta = ((current - previous) / previous) * 100
    if delta > 0.05:
        return f"↑ {delta:.1f}%", "trend-up", "up"
    if delta < -0.05:
        return f"↓ {abs(delta):.1f}%", "trend-down", "down"
    return f"→ {delta:.1f}%", "trend-neutral", "neutral"


def kpi_card(icon: str, value: str, label: str, trend: str, trend_cls: str, border: str) -> str:
    return f"""
    <div class="kpi-card" style="border-left-color: {border};">
        <div class="kpi-icon">{icon}</div>
        <div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-label">{label}</div>
            <div class="kpi-trend {trend_cls}">{trend}</div>
        </div>
    </div>
    """


def apply_plotly_theme(fig: go.Figure) -> go.Figure:
    fig.update_layout(**PLOTLY_LAYOUT)
    fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor="#E9ECEF", zeroline=False)
    fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor="#E9ECEF", zeroline=False)
    return fig


def filter_data(df: pd.DataFrame, days: int, categories, methods, silent_only: bool, amount_range) -> pd.DataFrame:
    max_ts = df["timestamp"].max()
    cutoff = max_ts - timedelta(days=days)
    mask = df["timestamp"] >= cutoff
    if categories:
        mask &= df["merchant_category"].isin(categories)
    if methods:
        mask &= df["payment_method"].isin(methods)
    if silent_only:
        mask &= df["is_silent_failure"]
    lo, hi = amount_range
    mask &= (df["transaction_amount"] >= lo) & (df["transaction_amount"] <= hi)
    return df.loc[mask].copy()


def prior_period_df(df: pd.DataFrame, filtered: pd.DataFrame, days: int) -> pd.DataFrame:
    max_ts = df["timestamp"].max()
    end = filtered["timestamp"].min() if len(filtered) else max_ts
    start = end - timedelta(days=days)
    return df[(df["timestamp"] >= start) & (df["timestamp"] < end)]


def compute_kpis(cur: pd.DataFrame, prev: pd.DataFrame) -> dict:
    n = len(cur)
    success_rate = (cur["status"] == "success").mean() * 100 if n else 0
    prev_sr = (prev["status"] == "success").mean() * 100 if len(prev) else success_rate
    silent = int(cur["is_silent_failure"].sum())
    prev_silent = int(prev["is_silent_failure"].sum()) if len(prev) else silent
    avg_ms = cur["processing_time_ms"].mean() if n else 0
    prev_ms = prev["processing_time_ms"].mean() if len(prev) else avg_ms
    volume = cur["transaction_amount"].sum() if n else 0
    prev_vol = prev["transaction_amount"].sum() if len(prev) else volume

    t_n, cls_n, _ = pct_change(n, len(prev))
    t_sr, cls_sr, _ = pct_change(success_rate, prev_sr)
    t_silent, cls_silent, _ = pct_change(silent, prev_silent)
    t_ms, cls_ms, _ = pct_change(avg_ms, prev_ms)
    t_vol, cls_vol, _ = pct_change(volume, prev_vol)

    sr_border = C_SUCCESS if success_rate >= 90 else C_FAILURE
    ms_border = C_WARNING if avg_ms <= 1000 else C_FAILURE

    return {
        "n": n,
        "success_rate": success_rate,
        "silent": silent,
        "avg_ms": avg_ms,
        "volume": volume,
        "t_n": t_n,
        "t_sr": t_sr,
        "t_silent": t_silent,
        "t_ms": t_ms,
        "t_vol": t_vol,
        "cls_n": cls_n,
        "cls_sr": cls_sr,
        "cls_silent": cls_silent,
        "cls_ms": cls_ms,
        "cls_vol": cls_vol,
        "sr_border": sr_border,
        "ms_border": ms_border,
    }


def timeline_chart(df: pd.DataFrame) -> go.Figure:
    daily = (
        df.assign(date=df["timestamp"].dt.date)
        .groupby(["date", "status"])
        .size()
        .reset_index(name="count")
    )
    fig = go.Figure()
    for status in ["success", "failed", "timeout"]:
        sub = daily[daily["status"] == status]
        if sub.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=sub["date"],
                y=sub["count"],
                name=status.capitalize(),
                mode="lines",
                stackgroup="one",
                line=dict(width=0.5, color=STATUS_COLORS[status]),
                fillcolor=STATUS_COLORS[status],
                hovertemplate="%{x}<br>%{fullData.name}: %{y}<extra></extra>",
            )
        )

    fail_daily = daily[daily["status"].isin(["failed", "timeout"])].groupby("date")["count"].sum()
    if len(fail_daily) > 3:
        mean_f, std_f = fail_daily.mean(), fail_daily.std()
        if std_f > 0:
            threshold = mean_f + 1.5 * std_f
            for date, count in fail_daily.items():
                if count >= threshold:
                    fig.add_annotation(
                        x=date,
                        y=count,
                        text="⚠ Spike",
                        showarrow=True,
                        arrowhead=2,
                        arrowcolor=C_FAILURE,
                        font=dict(size=10, color=C_FAILURE),
                        bgcolor="white",
                    )

    fig.update_layout(
        title="",
        xaxis_title="",
        yaxis_title="Transactions",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=340,
    )
    return apply_plotly_theme(fig)


def pipeline_stage_chart(df: pd.DataFrame) -> go.Figure:
    stage_order = ["initiated", "processing", "gateway_check", "bank_auth", "completed", "failed"]
    stage_ms = df.groupby("pipeline_stage")["processing_time_ms"].mean().reindex(stage_order).dropna()
    colors = [
        f"rgb({int(45 + (174 - 45) * t)}, {int(106 + (32 - 106) * t)}, {int(79 + (18 - 79) * t)})"
        for t in [i / max(len(stage_ms) - 1, 1) for i in range(len(stage_ms))]
    ]
    fig = go.Figure(
        go.Bar(
            y=stage_ms.index,
            x=stage_ms.values,
            orientation="h",
            marker=dict(color=colors),
            text=[f"{int(v)} ms" for v in stage_ms.values],
            textposition="outside",
            hovertemplate="%{y}<br>Avg: %{x:.0f} ms<extra></extra>",
        )
    )
    fig.update_layout(height=340, xaxis_title="Avg processing time (ms)", yaxis_title="")
    return apply_plotly_theme(fig)


def silent_heatmap(df: pd.DataFrame) -> go.Figure:
    silent = df[df["is_silent_failure"]]
    if silent.empty:
        fig = go.Figure()
        fig.add_annotation(text="No silent failures in current filter", showarrow=False, font=dict(size=14))
        return apply_plotly_theme(fig)

    silent = silent.copy()
    silent["hour_block"] = silent["timestamp"].dt.hour // 6 * 6
    pivot = (
        silent.groupby(["merchant_category", "hour_block"])
        .size()
        .unstack(fill_value=0)
        .sort_index()
    )
    fig = go.Figure(
        data=go.Heatmap(
            z=pivot.values,
            x=[f"{int(c):02d}:00" for c in pivot.columns],
            y=pivot.index.tolist(),
            colorscale=[[0, "#F8F9FA"], [0.25, "#94D2BD"], [0.6, "#0A9396"], [1, "#AE2012"]],
            hovertemplate="Category: %{y}<br>Period: %{x}<br>Silent failures: %{z}<extra></extra>",
        )
    )
    fig.update_layout(
        height=280,
        xaxis_title="Time of day (6h blocks)",
        yaxis_title="Category",
        coloraxis_colorbar_title="Count",
    )
    return apply_plotly_theme(fig)


def merchant_risk_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for merchant, g in df.groupby("merchant_name"):
        n = len(g)
        if n == 0:
            continue
        fail_rate = (g["status"] == "failed").mean()
        timeout_rate = (g["status"] == "timeout").mean()
        silent_n = int(g["is_silent_failure"].sum())
        avg_ms = g["processing_time_ms"].mean()
        score = min(
            100,
            fail_rate * 120 + timeout_rate * 80 + (silent_n / max(n, 1)) * 200 + max(0, (avg_ms - 500) / 15),
        )
        if score >= 65:
            badge = "🔴 High"
        elif score >= 35:
            badge = "🟡 Medium"
        else:
            badge = "🟢 Low"
        rows.append(
            {
                "Merchant": merchant,
                "Category": g["merchant_category"].iloc[0],
                "Transactions": n,
                "Failure %": round(fail_rate * 100, 2),
                "Silent Failures": silent_n,
                "Avg ms": int(avg_ms),
                "Timeout %": round(timeout_rate * 100, 2),
                "Risk Score": round(score, 1),
                "Risk": badge,
            }
        )
    return pd.DataFrame(rows).sort_values("Risk Score", ascending=False)


def build_metrics_context(df: pd.DataFrame) -> str:
    silent = int(df["is_silent_failure"].sum())
    success_rate = (df["status"] == "success").mean() * 100 if len(df) else 0
    fail_df = df[df["status"].isin(["failed", "timeout"])]
    top_merchant = (
        fail_df.groupby("merchant_name").size().idxmax()
        if not fail_df.empty
        else "N/A"
    )
    err = df[df["error_code"].notna() & (df["error_code"] != "")]
    top_error = err["error_code"].mode().iloc[0] if not err.empty else "N/A"
    stage_ms = df.groupby("pipeline_stage")["processing_time_ms"].mean()
    slowest = stage_ms.idxmax() if not stage_ms.empty else "N/A"
    slowest_ms = stage_ms.max() if not stage_ms.empty else 0
    return (
        f"Total transactions: {len(df):,}\n"
        f"Success rate: {success_rate:.2f}%\n"
        f"Silent failures: {silent}\n"
        f"Top failing merchant: {top_merchant}\n"
        f"Most common error code: {top_error}\n"
        f"Slowest pipeline stage: {slowest} ({slowest_ms:.0f} ms avg)\n"
        f"Failed count: {(df['status'] == 'failed').sum()}\n"
        f"Timeout count: {(df['status'] == 'timeout').sum()}\n"
        f"Pending count: {(df['status'] == 'pending').sum()}\n"
        f"Total volume: ${df['transaction_amount'].sum():,.2f}"
    )


@st.cache_data(show_spinner=False)
def generate_intelligence_report(metrics_blob: str, _cache_key: str) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "your_key_here":
        return (
            "⚠️ **GROQ_API_KEY not configured.** Add your key to `.env` (see `.env.example`).\n\n"
            "---\n\n"
            "**Pipeline health (offline summary):**\n\n"
            f"{metrics_blob}\n\n"
            "---\n\n"
            "1. **Status:** Configure Groq for full AI analysis.\n"
            "2. **Top issues:** Review silent failures and merchant risk table.\n"
            "3. **Root cause:** Pending API — inspect heatmap by category/hour.\n"
            "4. **Actions:** Enable alerting on silent failures; audit high-risk merchants.\n"
            "5. **Risk level:** MEDIUM (simulated)"
        )

    prompt = f"""You are a senior payments operations analyst. Based on these pipeline metrics:
{metrics_blob}

Write a concise executive intelligence report with:
1. Current pipeline health status (one sentence with emoji)
2. Top 3 issues detected
3. Root cause hypothesis for the highest silent failure rate
4. 3 specific recommended actions for the engineering team
5. Risk level: LOW / MEDIUM / HIGH / CRITICAL

Write like a human analyst, not AI. Be specific, use the actual numbers."""

    try:
        from groq import Groq

        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=900,
        )
        return response.choices[0].message.content or "No response generated."
    except Exception as exc:
        return f"Error calling Groq API: {exc}\n\n**Offline metrics:**\n\n{metrics_blob}"


def ask_analyst(question: str, metrics_blob: str) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "your_key_here":
        return "Configure GROQ_API_KEY in `.env` to use the analyst Q&A feature."
    try:
        from groq import Groq

        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": "You are a senior payments operations analyst. Answer concisely using the metrics provided.",
                },
                {
                    "role": "user",
                    "content": f"Metrics:\n{metrics_blob}\n\nQuestion: {question}",
                },
            ],
            temperature=0.3,
            max_tokens=500,
        )
        return response.choices[0].message.content or "No answer."
    except Exception as exc:
        return f"Error: {exc}"


def render_sidebar(df: pd.DataFrame) -> tuple:
    st.sidebar.markdown('<p class="sidebar-logo">⚡ Pipeline Monitor</p>', unsafe_allow_html=True)
    st.sidebar.markdown(
        '<p class="sidebar-sub">Real-time Payment Health Intelligence</p>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown("<hr>", unsafe_allow_html=True)
    st.sidebar.markdown('<p class="sidebar-filter-hdr">FILTERS</p>', unsafe_allow_html=True)

    days = st.sidebar.selectbox("Date range", [7, 14, 30], index=2, format_func=lambda d: f"Last {d} days")
    categories = st.sidebar.multiselect(
        "Merchant category",
        sorted(df["merchant_category"].unique()),
        default=sorted(df["merchant_category"].unique()),
    )
    methods = st.sidebar.multiselect(
        "Payment method",
        sorted(df["payment_method"].unique()),
        default=sorted(df["payment_method"].unique()),
    )
    silent_only = st.sidebar.toggle("Show Silent Failures Only", value=False)
    amount_range = st.sidebar.slider("Amount range ($)", 0.0, 10000.0, (0.0, 10000.0), step=50.0)

    st.sidebar.markdown("<hr>", unsafe_allow_html=True)

    filtered = filter_data(df, days, categories, methods, silent_only, amount_range)
    st.sidebar.markdown(
        f'<p class="sidebar-live">Showing <strong>{len(filtered):,}</strong> of {len(df):,} transactions</p>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        '<p class="sidebar-footer">Built by Anuja Naik<br>Fintech Operations & AI Automation</p>',
        unsafe_allow_html=True,
    )
    return filtered, days, categories, methods, silent_only, amount_range


def main() -> None:
    inject_css()
    df = load_data()
    filtered, days, *_ = render_sidebar(df)
    prev = prior_period_df(df, filtered, days)
    kpis = compute_kpis(filtered, prev)

    # ── Header ────────────────────────────────────────────────────────────────
    h_left, h_right = st.columns([3, 1])
    with h_left:
        st.markdown(
            """
            <div class="dash-header">
                <h1>Payment Pipeline Health Monitor</h1>
                <p class="subtitle">Detecting silent failures before merchants notice</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with h_right:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        st.markdown(
            f'<div class="live-ts"><span class="pulse-dot"></span>Last updated: {now}</div>',
            unsafe_allow_html=True,
        )
    st.markdown("<hr style='margin:1rem 0;border-color:#E9ECEF;'>", unsafe_allow_html=True)

    # ── KPI row ─────────────────────────────────────────────────────────────────
    k1, k2, k3, k4, k5 = st.columns(5)
    cards = [
        (k1, "💳", f"{kpis['n']:,}", "Total Transactions", kpis["t_n"], kpis["cls_n"], C_BLUE),
        (k2, "✅", f"{kpis['success_rate']:.1f}%", "Success Rate", kpis["t_sr"], kpis["cls_sr"], kpis["sr_border"]),
        (k3, "🔇", f"{kpis['silent']}", "Silent Failures", kpis["t_silent"], kpis["cls_silent"], C_FAILURE),
        (k4, "⚡", f"{kpis['avg_ms']:.0f}", "Avg Processing (ms)", kpis["t_ms"], kpis["cls_ms"], kpis["ms_border"]),
        (k5, "💰", f"${kpis['volume']:,.0f}", "Total Volume", kpis["t_vol"], kpis["cls_vol"], C_PRIMARY),
    ]
    for col, icon, val, label, trend, tcls, border in cards:
        with col:
            st.markdown(kpi_card(icon, val, label, trend, tcls, border), unsafe_allow_html=True)

    # ── Timeline + pipeline ─────────────────────────────────────────────────────
    st.markdown('<p class="section-hdr">OPERATIONS OVERVIEW</p>', unsafe_allow_html=True)
    left, right = st.columns([0.6, 0.4])
    with left:
        st.markdown('<p class="section-hdr" style="margin-top:0">TRANSACTION TIMELINE</p>', unsafe_allow_html=True)
        if filtered.empty:
            st.info("No transactions match the current filters.")
        else:
            st.plotly_chart(timeline_chart(filtered), use_container_width=True, config={"displayModeBar": False})
    with right:
        st.markdown('<p class="section-hdr" style="margin-top:0">PIPELINE STAGE HEALTH</p>', unsafe_allow_html=True)
        if filtered.empty:
            st.info("No data for pipeline stages.")
        else:
            st.plotly_chart(pipeline_stage_chart(filtered), use_container_width=True, config={"displayModeBar": False})

    # ── Failure intelligence ────────────────────────────────────────────────────
    st.markdown(
        '<p class="section-hdr"><span class="pulse-dot pulse-red" style="display:inline-block;width:8px;height:8px;"></span> FAILURE INTELLIGENCE</p>',
        unsafe_allow_html=True,
    )
    tab1, tab2, tab3 = st.tabs(["Silent Failures 🔇", "Failure Patterns 📊", "Merchant Risk Table 🏪"])

    with tab1:
        silent_df = filtered[filtered["is_silent_failure"]]
        st.markdown(
            f'<div class="hero-stat">{len(silent_df)} transactions failed silently — merchants were NOT notified</div>',
            unsafe_allow_html=True,
        )
        st.plotly_chart(silent_heatmap(filtered), use_container_width=True, config={"displayModeBar": False})

        display = silent_df[
            [
                "transaction_id",
                "merchant_name",
                "merchant_category",
                "transaction_amount",
                "error_code",
                "timestamp",
                "pipeline_stage",
            ]
        ].copy()
        if not display.empty:
            display["timestamp"] = display["timestamp"].dt.strftime("%Y-%m-%d %H:%M")

            def badge(code: str) -> str:
                if pd.isna(code) or not code:
                    return "—"
                _, label = ERROR_BADGE.get(str(code), (C_MUTED, str(code)))
                icons = {
                    "INSUFFICIENT_FUNDS": "💳",
                    "GATEWAY_TIMEOUT": "⏱",
                    "BANK_DECLINED": "🏦",
                    "NETWORK_ERROR": "📡",
                }
                return f"{icons.get(str(code), '⚠')} {label}"

            display["error_badge"] = display["error_code"].map(badge)
            display = display.drop(columns=["error_code"])
            display.columns = [
                "Transaction ID",
                "Merchant",
                "Category",
                "Amount",
                "Error",
                "Time",
                "Pipeline Stage",
            ]
            display["Amount"] = display["Amount"].map(lambda x: f"${x:,.2f}")
            st.dataframe(
                display,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Error": st.column_config.TextColumn("Error", help="Failure classification"),
                },
            )
            csv_buf = StringIO()
            silent_df.to_csv(csv_buf, index=False)
            st.download_button(
                "Export to CSV",
                csv_buf.getvalue(),
                file_name="silent_failures.csv",
                mime="text/csv",
            )
        else:
            st.caption("No silent failures in the current filter selection.")

    with tab2:
        c_left, c_right = st.columns(2)
        fail = filtered[filtered["status"].isin(["failed", "timeout"])]
        with c_left:
            if fail.empty or fail["error_code"].isna().all():
                st.caption("No failure error codes in selection.")
            else:
                err_counts = fail["error_code"].dropna().value_counts().reset_index()
                err_counts.columns = ["error_code", "count"]
                fig_donut = px.pie(
                    err_counts,
                    names="error_code",
                    values="count",
                    hole=0.55,
                    color_discrete_sequence=px.colors.sequential.Teal_r,
                )
                fig_donut.update_layout(title="Failures by error code", height=320, showlegend=True)
                st.plotly_chart(apply_plotly_theme(fig_donut), use_container_width=True, config={"displayModeBar": False})
        with c_right:
            cat_fail = (
                filtered.assign(is_fail=filtered["status"].isin(["failed", "timeout"]))
                .groupby("merchant_category")
                .agg(fail_rate=("is_fail", "mean"))
                .reset_index()
            )
            fig_bar = px.bar(
                cat_fail,
                x="merchant_category",
                y="fail_rate",
                labels={"fail_rate": "Failure rate", "merchant_category": "Category"},
                color="fail_rate",
                color_continuous_scale=[[0, C_SUCCESS], [0.5, C_WARNING], [1, C_FAILURE]],
            )
            fig_bar.update_layout(title="Failure rate by category", height=320, yaxis_tickformat=".1%")
            st.plotly_chart(apply_plotly_theme(fig_bar), use_container_width=True, config={"displayModeBar": False})

        scatter = filtered.copy()
        scatter["status_label"] = scatter["status"].str.capitalize()
        fig_sc = px.scatter(
            scatter,
            x="transaction_amount",
            y="processing_time_ms",
            color="status_label",
            color_discrete_map={
                "Success": C_SUCCESS,
                "Failed": C_FAILURE,
                "Timeout": C_WARNING,
                "Pending": "#457B9D",
            },
            opacity=0.65,
            labels={"transaction_amount": "Amount ($)", "processing_time_ms": "Processing time (ms)"},
        )
        fig_sc.update_layout(height=360, title="Amount vs processing time")
        st.plotly_chart(apply_plotly_theme(fig_sc), use_container_width=True, config={"displayModeBar": False})

    with tab3:
        risk = merchant_risk_table(filtered)
        search = st.text_input("Search merchant", placeholder="e.g. Golden Wok")
        if search:
            risk = risk[risk["Merchant"].str.contains(search, case=False, na=False)]
        st.dataframe(
            risk,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Risk Score": st.column_config.ProgressColumn(
                    "Risk Score",
                    min_value=0,
                    max_value=100,
                    format="%.1f",
                ),
            },
        )

    # ── AI section ──────────────────────────────────────────────────────────────
    st.markdown('<p class="section-hdr">🤖 AI PIPELINE ANALYST</p>', unsafe_allow_html=True)
    st.markdown(
        '<p style="color:#6C757D;font-size:0.9rem;margin-top:-0.5rem;">Powered by Groq LLaMA</p>',
        unsafe_allow_html=True,
    )
    metrics_blob = build_metrics_context(filtered)
    ts_key = filtered["timestamp"].max() if len(filtered) else "empty"
    cache_key = f"{len(filtered)}-{ts_key}-{hash(metrics_blob)}"

    if st.button("Generate Intelligence Report", type="primary"):
        with st.spinner("Analyzing pipeline metrics…"):
            report = generate_intelligence_report(metrics_blob, cache_key)
        st.session_state["ai_report"] = report

    if "ai_report" in st.session_state:
        with st.container(border=True):
            st.markdown(st.session_state["ai_report"])

    q_col, btn_col = st.columns([4, 1])
    with q_col:
        question = st.text_input(
            "Ask the analyst a question…",
            placeholder="e.g. Which merchant has the highest risk?",
            label_visibility="collapsed",
        )
    with btn_col:
        ask_clicked = st.button("Submit", use_container_width=True)

    if ask_clicked and question.strip():
        with st.spinner("Consulting analyst…"):
            answer = ask_analyst(question.strip(), metrics_blob)
        st.markdown('<div class="ai-answer">', unsafe_allow_html=True)
        st.markdown(answer)
        st.markdown("</div>", unsafe_allow_html=True)

    # ── Footer ──────────────────────────────────────────────────────────────────
    st.markdown("<hr style='margin:2rem 0 1rem;border-color:#E9ECEF;'>", unsafe_allow_html=True)
    f1, f2, f3 = st.columns(3)
    with f1:
        st.markdown('<p class="dash-footer" style="text-align:left;">Payment Pipeline Monitor v1.0</p>', unsafe_allow_html=True)
    with f2:
        st.markdown(
            '<p class="dash-footer">Data: 5,000 simulated transactions | 30-day window</p>',
            unsafe_allow_html=True,
        )
    with f3:
        st.markdown(
            '<p class="dash-footer" style="text-align:right;">Built by Anuja Naik | Fintech Operations & AI Automation</p>',
            unsafe_allow_html=True,
        )


if __name__ == "__main__":
    main()
