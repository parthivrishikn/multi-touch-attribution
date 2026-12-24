"""
Multi-Touch Attribution Framework — Interactive Dashboard
CSE3506 - Essentials of Data Analytics | Winter 2025-2026
Authors: Ritika Subbaraj, Jahnavi M, K N Parthiv Rishi
"""
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import subprocess, os, sys, tempfile
from mta_models import MTAModels

# ── Page Config ─────────────────────────────────────────────
st.set_page_config(
    page_title="MTA Analytics Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ──────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
* { font-family: 'Inter', sans-serif; }
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0f0c29 0%, #302b63 50%, #24243e 100%);
}
[data-testid="stSidebar"] * { color: #e0e0e0 !important; }
.kpi-card {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
    border: 1px solid rgba(0,212,255,0.2);
    border-radius: 16px;
    padding: 24px;
    text-align: center;
    box-shadow: 0 8px 32px rgba(0,0,0,0.3);
}
.kpi-card h2 { color: #00d4ff; font-size: 2rem; margin: 0; }
.kpi-card p  { color: #aaa; font-size: 0.85rem; margin-top: 4px; }
.section-header {
    background: linear-gradient(90deg, #00d4ff22, transparent);
    border-left: 4px solid #00d4ff;
    padding: 8px 16px;
    margin: 24px 0 16px 0;
    border-radius: 0 8px 8px 0;
}
div[data-testid="stMetric"] {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
    border: 1px solid rgba(0,212,255,0.15);
    border-radius: 12px;
    padding: 16px;
}
</style>
""", unsafe_allow_html=True)

# ── Sidebar ─────────────────────────────────────────────────
st.sidebar.markdown("## 🛡️ MTA Framework")
st.sidebar.markdown("**Digital Marketing Channel Evaluation**")
st.sidebar.divider()

page = st.sidebar.radio("Navigation", [
    "📊 Executive Summary",
    "📈 Channel Analytics",
    "🔬 Model Comparison",
    "🔮 Predictions & Budget",
    "🗂️ Data Explorer"
])
st.sidebar.divider()
st.sidebar.caption("CSE3506 · Winter 2025-2026")
st.sidebar.caption("Ritika · Jahnavi · Parthiv")

# ── Data Loading ────────────────────────────────────────────
@st.cache_data(show_spinner="Loading dataset...")
def load_data():
    df = pd.read_csv("bq.csv")
    df['visit_time'] = pd.to_datetime(df['visit_time'])
    df = df.sort_values(['user_id', 'visit_time'])
    return df

@st.cache_data(show_spinner="Building customer journeys...")
def build_journeys(_df):
    journeys = _df.groupby('user_id').agg(
        path=('channel', lambda x: ' > '.join(list(x))),
        has_converted=('conversions', 'max'),
        total_revenue=('revenue', 'sum'),
        num_sessions=('session_id', 'count'),
    ).reset_index()
    return journeys

@st.cache_data(show_spinner="Running attribution models (this may take a minute)...")
def run_models(_journeys):
    mta = MTAModels(_journeys)
    heuristic = mta.run_heuristic()
    logistic = mta.run_logistic_regression()
    graph = mta.run_graph_based()
    gru = mta.run_gru_proxy()
    markov = mta.run_markov_python()

    # Also try R-based Markov if available
    r_result = None
    r_script = os.path.join(os.path.dirname(__file__), "markov_attribution.R")
    rscript_exe = r"C:\Program Files\R\R-4.4.1\bin\Rscript.exe"
    if os.path.exists(rscript_exe) and os.path.exists(r_script):
        try:
            # Prepare journey CSV for R
            r_input = _journeys.groupby('path').agg(
                total_conversions=('has_converted', 'sum'),
                total_count=('has_converted', 'count')
            ).reset_index()
            r_input['total_null'] = r_input['total_count'] - r_input['total_conversions']
            r_csv = os.path.join(os.path.dirname(__file__), "journeys_for_r.csv")
            r_out = os.path.join(os.path.dirname(__file__), "markov_results.csv")
            r_input[['path', 'total_conversions', 'total_null']].to_csv(r_csv, index=False)
            result = subprocess.run(
                [rscript_exe, r_script, r_csv, r_out],
                capture_output=True, text=True, timeout=120
            )
            if os.path.exists(r_out):
                r_result = pd.read_csv(r_out)
        except Exception:
            pass

    return heuristic, logistic, graph, gru, markov, r_result

raw_df = load_data()
journeys = build_journeys(raw_df)
heuristic_df, logistic_s, graph_s, gru_s, markov_s, r_markov = run_models(journeys)

# ── Precompute channel stats ────────────────────────────────
ch_stats = raw_df.groupby('channel').agg(
    sessions=('session_id', 'count'),
    conversions=('conversions', 'sum'),
    revenue=('revenue', 'sum'),
).reset_index()
ch_stats['cr_pct'] = (ch_stats['conversions'] / ch_stats['sessions'] * 100).round(2)

total_sessions = len(raw_df)
total_users = raw_df['user_id'].nunique()
total_conversions = raw_df['conversions'].sum()
total_revenue = raw_df['revenue'].sum()
overall_cr = (total_conversions / total_sessions * 100)

best_ch = ch_stats.loc[ch_stats['revenue'].idxmax()]
worst_ch = ch_stats.loc[ch_stats['revenue'].idxmin()]

# Assist ratio — channels that appear often in non-final position of converting paths
def compute_assists():
    converted = journeys[journeys['has_converted'] == 1]
    assist_counts = {}
    close_counts = {}
    for _, row in converted.iterrows():
        path = row['path'].split(' > ')
        if len(path) >= 2:
            for c in path[:-1]:
                assist_counts[c] = assist_counts.get(c, 0) + 1
        close_counts[path[-1]] = close_counts.get(path[-1], 0) + 1
    assist_df = pd.DataFrame({
        'channel': list(set(list(assist_counts.keys()) + list(close_counts.keys()))),
    })
    assist_df['assists'] = assist_df['channel'].map(assist_counts).fillna(0)
    assist_df['closes'] = assist_df['channel'].map(close_counts).fillna(0)
    assist_df['assist_ratio'] = (assist_df['assists'] / (assist_df['assists'] + assist_df['closes']) * 100).round(1)
    return assist_df

assist_df = compute_assists()
top_assist = assist_df.loc[assist_df['assist_ratio'].idxmax()] if not assist_df.empty else None

# ═══════════════════════════════════════════════════════════
#  PAGE: Executive Summary
# ═══════════════════════════════════════════════════════════
if page == "📊 Executive Summary":
    st.markdown("# 📊 Multi-Touch Attribution Analytics Dashboard")
    st.markdown("*Google Analytics BigQuery Export · Aug 2016 – Jul 2017*")
    st.markdown("---")

    # ── KPI Row ─────────────────────────────────────────────
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("🏆 Best Channel", best_ch['channel'], f"${best_ch['revenue']:,.0f} Rev")
    k2.metric("⚠️ Worst Channel", worst_ch['channel'], f"{worst_ch['cr_pct']}% CR")
    k3.metric("🤝 Top Assist", top_assist['channel'] if top_assist is not None else "N/A",
              f"{top_assist['assist_ratio']:.1f}% Assist" if top_assist is not None else "")
    k4.metric("📍 Overall CR", f"{overall_cr:.2f}%", f"{total_sessions:,} sessions")
    k5.metric("💰 Total Revenue", f"${total_revenue:,.0f}", f"{total_conversions:,} conv.")

    st.markdown("---")

    # ── Charts Row ──────────────────────────────────────────
    c1, c2 = st.columns(2)

    with c1:
        st.markdown('<div class="section-header"><b>Revenue by Channel</b></div>', unsafe_allow_html=True)
        fig = px.pie(
            ch_stats, values='revenue', names='channel', hole=0.45,
            color_discrete_sequence=px.colors.sequential.Tealgrn,
        )
        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(t=20, b=20),
            legend=dict(font=dict(size=11)),
        )
        fig.update_traces(textinfo='percent+label', textfont_size=12)
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.markdown('<div class="section-header"><b>Conversion Share by Channel</b></div>', unsafe_allow_html=True)
        fig = px.bar(
            ch_stats.sort_values('conversions', ascending=True),
            x='conversions', y='channel', orientation='h',
            color='conversions', color_continuous_scale='Viridis',
        )
        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(t=20, b=20),
            showlegend=False,
            yaxis_title="", xaxis_title="Total Conversions",
        )
        st.plotly_chart(fig, use_container_width=True)

    # ── KPI Summary Table ──────────────────────────────────
    st.markdown('<div class="section-header"><b>Executive KPI Summary</b></div>', unsafe_allow_html=True)
    kpi_data = pd.DataFrame([
        {"KPI": "Best Channel", "Value": f"{best_ch['channel']} — ${best_ch['revenue']:,.0f} Revenue, {best_ch['cr_pct']}% CR"},
        {"KPI": "Worst Channel", "Value": f"{worst_ch['channel']} — ${worst_ch['revenue']:,.0f} Revenue, {worst_ch['cr_pct']}% CR"},
        {"KPI": "Top Assist Channel", "Value": f"{top_assist['channel']} — {top_assist['assist_ratio']:.1f}% Assist Ratio" if top_assist is not None else "N/A"},
        {"KPI": "Overall CR", "Value": f"{overall_cr:.2f}% ({total_sessions:,} sessions)"},
        {"KPI": "Budget Opportunity", "Value": "High-CR, low-volume channels (check Channel Analytics)"},
    ])
    st.dataframe(kpi_data, use_container_width=True, hide_index=True)


# ═══════════════════════════════════════════════════════════
#  PAGE: Channel Analytics
# ═══════════════════════════════════════════════════════════
elif page == "📈 Channel Analytics":
    st.markdown("# 📈 Channel Performance Analytics")
    st.markdown("---")

    # ── Detailed Table ──────────────────────────────────────
    st.markdown('<div class="section-header"><b>Channel Performance Summary</b></div>', unsafe_allow_html=True)
    merged = ch_stats.merge(assist_df[['channel', 'assists', 'assist_ratio']], on='channel', how='left').fillna(0)
    merged = merged.sort_values('revenue', ascending=False)
    merged.columns = ['Channel', 'Sessions', 'Conversions', 'Revenue ($)', 'CR%', 'Assists', 'Assist%']
    st.dataframe(merged, use_container_width=True, hide_index=True)

    # ── Radar Chart ─────────────────────────────────────────
    st.markdown('<div class="section-header"><b>Channel Performance Radar</b></div>', unsafe_allow_html=True)
    top5 = ch_stats.sort_values('revenue', ascending=False).head(5)['channel'].tolist()

    fig = go.Figure()
    # Normalize metrics for radar
    for metric, color, name in [
        ('revenue', '#00d4ff', 'Revenue'),
        ('conversions', '#ff6b6b', 'Conversions'),
        ('cr_pct', '#ffd93d', 'CR%'),
    ]:
        vals = [ch_stats[ch_stats['channel'] == c][metric].values[0] for c in top5]
        max_v = max(vals) if max(vals) > 0 else 1
        normed = [v / max_v for v in vals]
        fig.add_trace(go.Scatterpolar(r=normed + [normed[0]], theta=top5 + [top5[0]],
                                       fill='toself', name=name,
                                       line=dict(color=color)))

    # Add assist ratio
    assist_vals = []
    for c in top5:
        a = assist_df[assist_df['channel'] == c]['assist_ratio'].values
        assist_vals.append(a[0] / 100 if len(a) > 0 else 0)
    fig.add_trace(go.Scatterpolar(r=assist_vals + [assist_vals[0]], theta=top5 + [top5[0]],
                                   fill='toself', name='Assist Ratio',
                                   line=dict(color='#6bff6b')))

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(visible=True, range=[0, 1])),
        margin=dict(t=40, b=40),
    )
    st.plotly_chart(fig, use_container_width=True)

    # ── Monthly Trends ──────────────────────────────────────
    st.markdown('<div class="section-header"><b>Monthly Channel Trends</b></div>', unsafe_allow_html=True)
    raw_df_copy = raw_df.copy()
    raw_df_copy['month'] = raw_df_copy['visit_time'].dt.to_period('M').astype(str)
    monthly = raw_df_copy.groupby(['month', 'channel']).agg(
        sessions=('session_id', 'count'),
        revenue=('revenue', 'sum'),
    ).reset_index()
    fig = px.line(monthly, x='month', y='sessions', color='channel',
                  color_discrete_sequence=px.colors.qualitative.Set2)
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", margin=dict(t=20, b=20),
                      xaxis_title="Month", yaxis_title="Sessions")
    st.plotly_chart(fig, use_container_width=True)


# ═══════════════════════════════════════════════════════════
#  PAGE: Model Comparison
# ═══════════════════════════════════════════════════════════
elif page == "🔬 Model Comparison":
    st.markdown("# 🔬 Attribution Model Comparison")
    st.markdown("*Comparing Heuristic, Probabilistic, Statistical, Graph-Based, and Deep Learning approaches*")
    st.markdown("---")

    # Build comparison dataframe
    all_channels = sorted(set(
        list(heuristic_df.index) +
        list(logistic_s.index) +
        list(graph_s.index) +
        list(gru_s.index) +
        list(markov_s.index)
    ))

    scale = heuristic_df['Linear'].sum() if 'Linear' in heuristic_df.columns else 1

    comp_rows = []
    for c in all_channels:
        row = {'Channel': c}
        row['First-Touch'] = heuristic_df['First Touch'].get(c, 0)
        row['Last-Touch'] = heuristic_df['Last Touch'].get(c, 0)
        row['Linear'] = heuristic_df['Linear'].get(c, 0)
        row['Time-Decay'] = heuristic_df['Time Decay'].get(c, 0)
        row['Logistic'] = logistic_s.get(c, 0) * scale
        row['Graph (E-CLOG)'] = graph_s.get(c, 0) * scale
        row['GRU (Deep)'] = gru_s.get(c, 0) * scale
        row['Markov Chain'] = markov_s.get(c, 0) * scale
        if r_markov is not None:
            m_val = r_markov[r_markov['channel_name'] == c]
            row['Markov (R)'] = m_val['total_conversions'].values[0] if len(m_val) > 0 else 0
        comp_rows.append(row)

    comp_df = pd.DataFrame(comp_rows)

    # ── Grouped Bar Chart ───────────────────────────────────
    model_cols = [c for c in comp_df.columns if c != 'Channel']
    fig = px.bar(
        comp_df, x='Channel', y=model_cols, barmode='group',
        color_discrete_sequence=px.colors.qualitative.Vivid,
        title="Conversion Credit Allocated by Each Model",
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=60, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True)

    # ── Radar: Multi-model ──────────────────────────────────
    st.markdown('<div class="section-header"><b>Model Attribution Radar (Top 5 Channels)</b></div>', unsafe_allow_html=True)
    top5 = comp_df.nlargest(5, 'Linear')['Channel'].tolist()

    fig = go.Figure()
    colors = ['#00d4ff', '#ff6b6b', '#ffd93d', '#6bff6b', '#c77dff', '#ff9f43', '#ee5a24', '#7bed9f']
    for i, model in enumerate(model_cols[:6]):
        vals = [comp_df[comp_df['Channel'] == c][model].values[0] for c in top5]
        max_v = max(vals) if max(vals) > 0 else 1
        normed = [v / max_v for v in vals]
        fig.add_trace(go.Scatterpolar(
            r=normed + [normed[0]], theta=top5 + [top5[0]],
            fill='toself', name=model, line=dict(color=colors[i % len(colors)])
        ))

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(visible=True, range=[0, 1])),
        margin=dict(t=40, b=40),
    )
    st.plotly_chart(fig, use_container_width=True)

    # ── Raw Table ───────────────────────────────────────────
    st.markdown('<div class="section-header"><b>Full Attribution Table</b></div>', unsafe_allow_html=True)
    st.dataframe(comp_df.round(2), use_container_width=True, hide_index=True)

    st.info("💡 **Key Insight**: Probabilistic and deep learning models (Markov, GRU) identify upper-funnel assist patterns "
            "that heuristic models miss. Channels with low direct CR but high Markov/GRU scores are critical assists.")


# ═══════════════════════════════════════════════════════════
#  PAGE: Predictions & Budget
# ═══════════════════════════════════════════════════════════
elif page == "🔮 Predictions & Budget":
    st.markdown("# 🔮 Predictions & Budget Allocation")
    st.markdown("---")

    # ── Path Profitability Predictor ────────────────────────
    st.markdown('<div class="section-header"><b>Path Profitability Predictor</b></div>', unsafe_allow_html=True)
    st.markdown("Enter a custom channel sequence to estimate revenue based on historical path data.")

    available_channels = sorted(raw_df['channel'].unique().tolist())
    col1, col2, col3 = st.columns(3)
    with col1:
        ch1 = st.selectbox("First Touch", available_channels, index=0)
    with col2:
        ch2 = st.selectbox("Second Touch", available_channels, index=min(1, len(available_channels) - 1))
    with col3:
        ch3 = st.selectbox("Third Touch (optional)", ["None"] + available_channels, index=0)

    path_input = f"{ch1} > {ch2}" + (f" > {ch3}" if ch3 != "None" else "")

    if st.button("🔍 Predict Path Revenue", type="primary"):
        # Find matching or similar paths
        exact = journeys[journeys['path'] == path_input]
        if len(exact) > 0:
            avg_rev = exact['total_revenue'].mean()
            conv_rate = exact['has_converted'].mean() * 100
            st.success(f"**Exact Match Found** — {len(exact)} journeys")
            mc1, mc2 = st.columns(2)
            mc1.metric("Avg Revenue", f"${avg_rev:,.2f}")
            mc2.metric("Conversion Rate", f"{conv_rate:.1f}%")
        else:
            # Fallback: blended estimate from Markov transition probabilities
            channels_in_path = path_input.split(' > ')
            markov_scores = [markov_s.get(c, 0) for c in channels_in_path]
            avg_score = np.mean(markov_scores) if markov_scores else 0
            estimated_rev = avg_score * total_revenue
            st.warning("No exact historical match — using Markov-chain blended estimate.")
            mc1, mc2 = st.columns(2)
            mc1.metric("Estimated Revenue", f"${estimated_rev:,.2f}")
            mc2.metric("Path Markov Score", f"{avg_score:.4f}")

    st.markdown("---")

    # ── Top Converting Paths ────────────────────────────────
    st.markdown('<div class="section-header"><b>Top Converting Paths</b></div>', unsafe_allow_html=True)
    converted_paths = journeys[journeys['has_converted'] == 1].groupby('path').agg(
        count=('user_id', 'count'),
        avg_revenue=('total_revenue', 'mean'),
    ).reset_index().sort_values('count', ascending=False).head(15)
    converted_paths.columns = ['Path', 'Conversions', 'Avg Revenue ($)']
    converted_paths['Avg Revenue ($)'] = converted_paths['Avg Revenue ($)'].round(2)
    st.dataframe(converted_paths, use_container_width=True, hide_index=True)

    st.markdown("---")

    # ── Budget Allocation Estimator ─────────────────────────
    st.markdown('<div class="section-header"><b>Budget Allocation Estimator</b></div>', unsafe_allow_html=True)
    st.markdown("Adjust budget allocation across channels. Projections use Markov removal-effect weights.")

    budget = st.number_input("Total Marketing Budget ($)", value=100000, step=5000)
    st.markdown("")

    slider_cols = st.columns(len(available_channels))
    allocations = {}
    for i, ch in enumerate(available_channels):
        default = int(markov_s.get(ch, 1 / len(available_channels)) * 100)
        default = max(1, min(default, 50))
        allocations[ch] = slider_cols[i].slider(ch[:10], 0, 100, default, key=f"budget_{ch}")

    total_alloc = sum(allocations.values())
    if total_alloc > 0:
        normalized = {k: v / total_alloc for k, v in allocations.items()}
    else:
        normalized = {k: 1 / len(allocations) for k in allocations}

    # Project conversions and revenue
    proj_rows = []
    for ch in available_channels:
        ch_data = ch_stats[ch_stats['channel'] == ch]
        if len(ch_data) == 0:
            continue
        cr = ch_data['cr_pct'].values[0] / 100
        rev_per_conv = ch_data['revenue'].values[0] / max(ch_data['conversions'].values[0], 1)
        spend = budget * normalized[ch]
        # Assume CPC ~ $2 average (simplified)
        est_sessions = spend / 2.0
        est_conv = est_sessions * cr
        est_rev = est_conv * rev_per_conv
        proj_rows.append({
            'Channel': ch,
            'Budget ($)': f"${spend:,.0f}",
            'Est. Sessions': f"{est_sessions:,.0f}",
            'Est. Conversions': f"{est_conv:,.0f}",
            'Est. Revenue ($)': f"${est_rev:,.0f}",
            'Est. ROI': f"{((est_rev - spend) / max(spend, 1) * 100):.0f}%",
        })

    proj_df = pd.DataFrame(proj_rows)
    st.dataframe(proj_df, use_container_width=True, hide_index=True)

    total_est_rev = sum(float(r['Est. Revenue ($)'].replace('$', '').replace(',', '')) for r in proj_rows)
    roi = (total_est_rev - budget) / budget * 100
    rc1, rc2, rc3 = st.columns(3)
    rc1.metric("Total Est. Revenue", f"${total_est_rev:,.0f}")
    rc2.metric("Total Budget", f"${budget:,.0f}")
    rc3.metric("Projected ROI", f"{roi:.1f}%",
               delta=f"{'↑' if roi > 0 else '↓'} vs breakeven")
    st.caption("*Based on Markov chain removal-effect attribution weights and historical CR/revenue data.*")


# ═══════════════════════════════════════════════════════════
#  PAGE: Data Explorer
# ═══════════════════════════════════════════════════════════
elif page == "🗂️ Data Explorer":
    st.markdown("# 🗂️ Data Explorer")
    st.markdown("---")

    tab1, tab2, tab3 = st.tabs(["Raw Sessions", "Customer Journeys", "Markov Transitions"])

    with tab1:
        st.markdown(f"**{len(raw_df):,}** sessions across **{total_users:,}** users")
        st.dataframe(raw_df.head(500), use_container_width=True, hide_index=True)

    with tab2:
        st.markdown(f"**{len(journeys):,}** unique customer journeys")
        st.dataframe(
            journeys.sort_values('total_revenue', ascending=False).head(200),
            use_container_width=True, hide_index=True
        )

    with tab3:
        st.markdown("**Markov Chain Removal Effects (Python)**")
        markov_display = markov_s.reset_index()
        markov_display.columns = ['Channel', 'Removal Effect (Normalized)']
        markov_display = markov_display.sort_values('Removal Effect (Normalized)', ascending=False)
        st.dataframe(markov_display, use_container_width=True, hide_index=True)

        fig = px.bar(
            markov_display, x='Channel', y='Removal Effect (Normalized)',
            color='Removal Effect (Normalized)', color_continuous_scale='Magma',
            title="Channel Removal Effects (Markov Chain)",
        )
        fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                          plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True)

        if r_markov is not None:
            st.markdown("**Markov Chain Results (R · channelAttribution)**")
            st.dataframe(r_markov, use_container_width=True, hide_index=True)
