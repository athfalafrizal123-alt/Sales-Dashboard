import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from pathlib import Path

# ─── Page Config ────────────────────────────────────────────
st.set_page_config(
    page_title="Sales Analytics Dashboard",

    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ─────────────────────────────────────────────
st.markdown("""
<style>
    .main > div { padding-top: 1rem; }
    .stMetric { 
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1rem 1.2rem;
        border-radius: 12px;
        color: white;
        box-shadow: 0 4px 15px rgba(102,126,234,0.3);
    }
    .stMetric label { color: rgba(255,255,255,0.85) !important; font-size: 0.85rem !important; }
    .stMetric [data-testid="stMetricValue"] { color: white !important; font-weight: 700 !important; }
    .stMetric [data-testid="stMetricDelta"] { color: rgba(255,255,255,0.9) !important; }
    div[data-testid="stSidebar"] { background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%); }
    div[data-testid="stSidebar"] .stMarkdown { color: #e0e0e0; }
    .block-container { padding: 1rem 2rem; }
    h1, h2, h3 { font-family: 'Segoe UI', sans-serif; }
</style>
""", unsafe_allow_html=True)


# ─── Data Loading ───────────────────────────────────────────
@st.cache_data(show_spinner="Loading data...")
def load_data():
    """Load and enrich the sales dataset from Excel."""
    data_path = Path(__file__).parent / "Sale+Dataset.xlsx"
    if not data_path.exists():
        # Try alternative names
        for alt in ["Sale Dataset.xlsx", "SaleDataset.xlsx", "sale_dataset.xlsx"]:
            alt_path = Path(__file__).parent / alt
            if alt_path.exists():
                data_path = alt_path
                break

    if not data_path.exists():
        st.error(f"❌ Dataset tidak ditemukan! Letakkan file `Sale+Dataset.xlsx` di folder: {Path(__file__).parent}")
        st.stop()

    xf = pd.ExcelFile(data_path, engine="openpyxl")

    df_product = xf.parse("Product")
    df_campaign = xf.parse("Campaign")
    df_date = xf.parse("Date")
    df_geo = xf.parse("Geo")
    df_customer = xf.parse("Customer", usecols=["CustomerID", "ZipCode"])
    df_fact = xf.parse("Sales_2015-2019")

    # Enrich
    df_fact["Date"] = pd.to_datetime(df_fact["Date"], errors="coerce")
    sales = df_fact.merge(df_product, on="ProductID", how="left")
    sales = sales.merge(df_campaign, on="CampaignID", how="left")
    sales = sales.merge(df_customer, on="CustomerID", how="left")
    sales = sales.merge(df_geo, left_on="ZipCode", right_on="Zip", how="left")
    sales = sales.merge(df_date, on="Date", how="left", suffixes=("", "_dim"))

    # Financial metrics
    sales["Revenue"] = sales["Units"] * sales["Unit Price"]
    sales["Cost"] = sales["Units"] * sales["Unit Cost"]
    sales["Profit"] = sales["Revenue"] - sales["Cost"]
    sales["ProfitMargin"] = np.where(sales["Revenue"] != 0, sales["Profit"] / sales["Revenue"], np.nan)

    # Time features
    sales["Year"] = sales["Date"].dt.year.astype("Int64")
    sales["Month"] = sales["Date"].dt.month
    sales["YearMonth"] = sales["Date"].dt.to_period("M").astype(str)
    sales["Quarter"] = sales["Date"].dt.quarter

    # Cleaning
    sales = sales.drop_duplicates()
    sales = sales[sales["Units"] > 0]
    sales = sales.dropna(subset=["Unit Price", "Unit Cost"])
    if "Region" in sales.columns:
        sales["Region"] = sales["Region"].fillna("Unknown")

    return sales


sales = load_data()

# ─── Sidebar Filters ───────────────────────────────────────
st.sidebar.markdown("## 🎛️ Filters")

# Year filter
years = sorted(sales["Year"].dropna().unique())
selected_years = st.sidebar.multiselect("📅 Year", years, default=years)

# Region filter
regions = sorted(sales["Region"].dropna().unique())
selected_regions = st.sidebar.multiselect("🌍 Region", regions, default=regions)

# Category filter
categories = sorted(sales["Category"].dropna().unique())
selected_categories = st.sidebar.multiselect("📦 Category", categories, default=categories)

# Channel filter
channels = sorted(sales["TrafficChannel"].dropna().unique())
selected_channels = st.sidebar.multiselect("📡 Channel", channels, default=channels)

# Apply filters
df = sales[
    (sales["Year"].isin(selected_years)) &
    (sales["Region"].isin(selected_regions)) &
    (sales["Category"].isin(selected_categories)) &
    (sales["TrafficChannel"].isin(selected_channels))
].copy()

st.sidebar.markdown("---")
st.sidebar.metric("Filtered Rows", f"{len(df):,}")
st.sidebar.markdown(f"*{len(df)/len(sales)*100:.1f}% of total data*")

# ─── Header ────────────────────────────────────────────────
st.markdown("# 📊 Sales Performance Dashboard")
st.markdown("*Interactive analytics for Revenue, Profit & Strategic Insights*")
st.markdown("---")

# ─── KPI Cards ─────────────────────────────────────────────
total_revenue = df["Revenue"].sum()
total_profit = df["Profit"].sum()
total_units = df["Units"].sum()
total_txn = len(df)
avg_margin = total_profit / total_revenue if total_revenue != 0 else np.nan
unique_customers = df["CustomerID"].nunique()

col1, col2, col3, col4, col5, col6 = st.columns(6)
col1.metric("💰 Revenue", f"${total_revenue:,.0f}")
col2.metric("📈 Profit", f"${total_profit:,.0f}")
col3.metric("📊 Margin", f"{avg_margin:.1%}")
col4.metric("📦 Units Sold", f"{total_units:,.0f}")
col5.metric("🧾 Transactions", f"{total_txn:,.0f}")
col6.metric("👥 Customers", f"{unique_customers:,.0f}")

st.markdown("---")

# ─── Tabs ──────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📈 Trend Analysis",
    "🌍 Regional Performance",
    "📦 Product Analytics",
    "📡 Channel & Device",
    "👥 Customer Segments",
    "🎯 Margin Action Plan",
])

# ════════════════════════════════════════════════════════════
# TAB 1: TREND ANALYSIS
# ════════════════════════════════════════════════════════════
with tab1:
    st.subheader("Monthly Revenue & Profit Trend")

    monthly = (df.groupby("YearMonth", dropna=False)
               .agg(Revenue=("Revenue", "sum"),
                    Profit=("Profit", "sum"),
                    Units=("Units", "sum"),
                    Transactions=("Revenue", "size"))
               .reset_index())
    monthly["ProfitMargin"] = np.where(monthly["Revenue"] != 0, monthly["Profit"] / monthly["Revenue"], np.nan)
    monthly["YearMonth_dt"] = pd.to_datetime(monthly["YearMonth"] + "-01")
    monthly = monthly.sort_values("YearMonth_dt")

    # Dual axis chart
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=monthly["YearMonth_dt"], y=monthly["Revenue"],
               name="Revenue", marker_color="#667eea", opacity=0.7),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(x=monthly["YearMonth_dt"], y=monthly["ProfitMargin"],
                   name="Profit Margin", line=dict(color="#f093fb", width=3),
                   mode="lines+markers"),
        secondary_y=True,
    )
    fig.update_layout(
        height=420,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=1.1),
        margin=dict(l=20, r=20, t=40, b=20),
    )
    fig.update_yaxes(title_text="Revenue ($)", secondary_y=False)
    fig.update_yaxes(title_text="Profit Margin", tickformat=".0%", secondary_y=True)
    st.plotly_chart(fig, use_container_width=True)

    # Quarterly breakdown
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Quarterly Revenue by Year")
        quarterly = (df.groupby(["Year", "Quarter"])["Revenue"].sum().reset_index())
        quarterly["Q_Label"] = "Q" + quarterly["Quarter"].astype(str)
        fig_q = px.bar(quarterly, x="Q_Label", y="Revenue", color="Year",
                       barmode="group", template="plotly_dark",
                       color_discrete_sequence=px.colors.sequential.Plasma_r)
        fig_q.update_layout(height=350, paper_bgcolor="rgba(0,0,0,0)",
                            plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_q, use_container_width=True)

    with col_b:
        st.subheader("YoY Growth Rate")
        yearly = df.groupby("Year")["Revenue"].sum().reset_index()
        yearly["Growth"] = yearly["Revenue"].pct_change()
        fig_yoy = px.bar(yearly.dropna(subset=["Growth"]), x="Year", y="Growth",
                         template="plotly_dark",
                         color="Growth",
                         color_continuous_scale=["#ff6b6b", "#51cf66"],
                         text=yearly.dropna(subset=["Growth"])["Growth"].apply(lambda x: f"{x:.1%}"))
        fig_yoy.update_layout(height=350, paper_bgcolor="rgba(0,0,0,0)",
                              plot_bgcolor="rgba(0,0,0,0)", showlegend=False)
        fig_yoy.update_traces(textposition="outside")
        st.plotly_chart(fig_yoy, use_container_width=True)

# ════════════════════════════════════════════════════════════
# TAB 2: REGIONAL PERFORMANCE
# ════════════════════════════════════════════════════════════
with tab2:
    st.subheader("Regional Performance Overview")

    region_perf = (df.groupby("Region", dropna=False)
                   .agg(Revenue=("Revenue", "sum"),
                        Profit=("Profit", "sum"),
                        Units=("Units", "sum"),
                        Txn=("Revenue", "size"))
                   .reset_index())
    region_perf["ProfitMargin"] = np.where(region_perf["Revenue"] != 0,
                                           region_perf["Profit"] / region_perf["Revenue"], np.nan)
    region_perf = region_perf.sort_values("Revenue", ascending=False)

    col_r1, col_r2 = st.columns(2)
    with col_r1:
        fig_reg = px.bar(region_perf, x="Region", y="Revenue",
                         color="ProfitMargin",
                         color_continuous_scale="RdYlGn",
                         template="plotly_dark",
                         title="Revenue by Region (colored by Margin)")
        fig_reg.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)",
                              plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_reg, use_container_width=True)

    with col_r2:
        fig_scatter = px.scatter(region_perf, x="Revenue", y="ProfitMargin",
                                 size="Txn", color="Region",
                                 template="plotly_dark",
                                 title="Revenue vs Margin (bubble = transactions)",
                                 size_max=60)
        fig_scatter.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)",
                                  plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_scatter, use_container_width=True)

    # Region x Category heatmap
    st.subheader("🔥 Region × Category Profit Margin Heatmap")
    pivot = (df.groupby(["Region", "Category"])
             .agg(Revenue=("Revenue", "sum"), Profit=("Profit", "sum"))
             .reset_index())
    pivot["ProfitMargin"] = np.where(pivot["Revenue"] != 0, pivot["Profit"] / pivot["Revenue"], np.nan)
    heatmap_data = pivot.pivot_table(index="Region", columns="Category", values="ProfitMargin")

    fig_heat = px.imshow(heatmap_data, text_auto=True,
                         color_continuous_scale="RdYlGn",
                         template="plotly_dark",
                         aspect="auto")
    fig_heat.update_traces(texttemplate="1%")
    fig_heat.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)",
                           plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig_heat, use_container_width=True)

# ════════════════════════════════════════════════════════════
# TAB 3: PRODUCT ANALYTICS
# ════════════════════════════════════════════════════════════
with tab3:
    st.subheader("Product Category Performance")

    cat = (df.groupby("Category", dropna=False)
           .agg(Revenue=("Revenue", "sum"),
                Profit=("Profit", "sum"),
                Units=("Units", "sum"))
           .reset_index())
    cat["ProfitMargin"] = np.where(cat["Revenue"] != 0, cat["Profit"] / cat["Revenue"], np.nan)
    cat = cat.sort_values("Revenue", ascending=False)

    col_p1, col_p2 = st.columns(2)
    with col_p1:
        fig_cat = px.pie(cat, values="Revenue", names="Category",
                         template="plotly_dark",
                         title="Revenue Share by Category",
                         color_discrete_sequence=px.colors.sequential.Plasma)
        fig_cat.update_traces(textposition="inside", textinfo="percent+label")
        fig_cat.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)",
                              plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_cat, use_container_width=True)

    with col_p2:
        fig_cat_bar = px.bar(cat, x="Category", y=["Revenue", "Profit"],
                             barmode="group", template="plotly_dark",
                             title="Revenue vs Profit by Category",
                             color_discrete_sequence=["#667eea", "#f093fb"])
        fig_cat_bar.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)",
                                  plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_cat_bar, use_container_width=True)

    # Top 10 Products
    st.subheader("🏆 Top 10 Products by Revenue")
    top_prod = (df.groupby("Product", dropna=False)
                .agg(Revenue=("Revenue", "sum"),
                     Profit=("Profit", "sum"),
                     Units=("Units", "sum"))
                .reset_index()
                .sort_values("Revenue", ascending=False)
                .head(10))
    top_prod["ProfitMargin"] = np.where(top_prod["Revenue"] != 0,
                                        top_prod["Profit"] / top_prod["Revenue"], np.nan)

    fig_top = px.bar(top_prod, x="Revenue", y="Product", orientation="h",
                     color="ProfitMargin", color_continuous_scale="RdYlGn",
                     template="plotly_dark")
    fig_top.update_layout(height=450, paper_bgcolor="rgba(0,0,0,0)",
                          plot_bgcolor="rgba(0,0,0,0)", yaxis=dict(autorange="reversed"))
    st.plotly_chart(fig_top, use_container_width=True)

    # Pareto Analysis
    st.subheader("📊 Pareto Analysis (Revenue Concentration)")
    prod_rev = df.groupby("Product")["Revenue"].sum().sort_values(ascending=False).reset_index()
    prod_rev["CumulativePct"] = prod_rev["Revenue"].cumsum() / prod_rev["Revenue"].sum()
    prod_rev["ProductRank"] = range(1, len(prod_rev) + 1)
    prod_rev["ProductPct"] = prod_rev["ProductRank"] / len(prod_rev)

    fig_pareto = go.Figure()
    fig_pareto.add_trace(go.Scatter(x=prod_rev["ProductPct"], y=prod_rev["CumulativePct"],
                                    mode="lines", fill="tozeroy",
                                    line=dict(color="#667eea", width=2),
                                    fillcolor="rgba(102,126,234,0.2)"))
    fig_pareto.add_hline(y=0.8, line_dash="dash", line_color="#f093fb",
                         annotation_text="80% Revenue")
    fig_pareto.update_layout(
        height=350, template="plotly_dark",
        xaxis_title="% of Products", yaxis_title="Cumulative % Revenue",
        xaxis_tickformat=".0%", yaxis_tickformat=".0%",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_pareto, use_container_width=True)

# ════════════════════════════════════════════════════════════
# TAB 4: CHANNEL & DEVICE
# ════════════════════════════════════════════════════════════
with tab4:
    st.subheader("Traffic Channel & Device Analysis")

    col_c1, col_c2 = st.columns(2)

    with col_c1:
        chan = (df.groupby("TrafficChannel", dropna=False)
                .agg(Revenue=("Revenue", "sum"),
                     Profit=("Profit", "sum"),
                     Txn=("Revenue", "size"))
                .reset_index())
        chan["ProfitMargin"] = np.where(chan["Revenue"] != 0, chan["Profit"] / chan["Revenue"], np.nan)
        chan = chan.sort_values("Revenue", ascending=False)

        fig_chan = px.bar(chan, x="TrafficChannel", y="Revenue",
                         color="ProfitMargin", color_continuous_scale="Viridis",
                         template="plotly_dark",
                         title="Revenue by Traffic Channel")
        fig_chan.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)",
                              plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_chan, use_container_width=True)

    with col_c2:
        dev = (df.groupby("Device", dropna=False)
               .agg(Revenue=("Revenue", "sum"),
                    Profit=("Profit", "sum"),
                    Txn=("Revenue", "size"))
               .reset_index())
        dev["ProfitMargin"] = np.where(dev["Revenue"] != 0, dev["Profit"] / dev["Revenue"], np.nan)

        fig_dev = px.pie(dev, values="Revenue", names="Device",
                         template="plotly_dark",
                         title="Revenue by Device",
                         color_discrete_sequence=px.colors.sequential.Magma_r,
                         hole=0.4)
        fig_dev.update_traces(textposition="inside", textinfo="percent+label")
        fig_dev.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)",
                              plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_dev, use_container_width=True)

    # Channel Trend over time
    st.subheader("Channel Revenue Trend Over Time")
    chan_monthly = (df.groupby(["YearMonth", "TrafficChannel"])["Revenue"].sum().reset_index())
    chan_monthly["YearMonth_dt"] = pd.to_datetime(chan_monthly["YearMonth"] + "-01")
    chan_monthly = chan_monthly.sort_values("YearMonth_dt")

    fig_chan_trend = px.area(chan_monthly, x="YearMonth_dt", y="Revenue",
                            color="TrafficChannel", template="plotly_dark",
                            color_discrete_sequence=px.colors.qualitative.Set2)
    fig_chan_trend.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)",
                                plot_bgcolor="rgba(0,0,0,0)",
                                legend=dict(orientation="h", y=1.1))
    st.plotly_chart(fig_chan_trend, use_container_width=True)

# ════════════════════════════════════════════════════════════
# TAB 5: CUSTOMER SEGMENTS
# ════════════════════════════════════════════════════════════
with tab5:
    st.subheader("Customer Segmentation (RFM-lite)")

    cust_agg = (df.groupby("CustomerID", dropna=False)
                .agg(Txn=("Revenue", "size"),
                     Units=("Units", "sum"),
                     Revenue=("Revenue", "sum"),
                     Profit=("Profit", "sum"),
                     LastDate=("Date", "max"))
                .reset_index())
    cust_agg["ProfitMargin"] = np.where(cust_agg["Revenue"] != 0,
                                        cust_agg["Profit"] / cust_agg["Revenue"], np.nan)

    ref_date = df["Date"].max()
    cust_agg["RecencyDays"] = (ref_date - cust_agg["LastDate"]).dt.days

    # RFM scoring
    cust_agg["R_Score"] = pd.qcut(cust_agg["RecencyDays"], 4, labels=[4, 3, 2, 1])
    cust_agg["F_Score"] = pd.qcut(cust_agg["Txn"].rank(method="first"), 4, labels=[1, 2, 3, 4])
    cust_agg["M_Score"] = pd.qcut(cust_agg["Revenue"].rank(method="first"), 4, labels=[1, 2, 3, 4])
    cust_agg["RFM_Score"] = (cust_agg["R_Score"].astype(int) +
                             cust_agg["F_Score"].astype(int) +
                             cust_agg["M_Score"].astype(int))

    def label_segment(score):
        if score >= 10:
            return "🌟 High Value"
        elif score >= 7:
            return "🚀 Growth"
        elif score >= 5:
            return "📌 Regular"
        else:
            return "⚠️ Low Value"

    cust_agg["Segment"] = cust_agg["RFM_Score"].apply(label_segment)

    seg = (cust_agg.groupby("Segment")
           .agg(Customers=("CustomerID", "nunique"),
                Revenue=("Revenue", "sum"),
                Profit=("Profit", "sum"),
                AvgTxn=("Txn", "mean"))
           .reset_index())
    seg["ProfitMargin"] = np.where(seg["Revenue"] != 0, seg["Profit"] / seg["Revenue"], np.nan)
    seg = seg.sort_values("Revenue", ascending=False)

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        fig_seg = px.bar(seg, x="Segment", y="Revenue",
                         color="Segment", template="plotly_dark",
                         title="Revenue by Customer Segment",
                         color_discrete_sequence=["#667eea", "#764ba2", "#f093fb", "#ff6b6b"])
        fig_seg.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)",
                              plot_bgcolor="rgba(0,0,0,0)", showlegend=False)
        st.plotly_chart(fig_seg, use_container_width=True)

    with col_s2:
        fig_seg_pie = px.pie(seg, values="Customers", names="Segment",
                             template="plotly_dark",
                             title="Customer Count by Segment",
                             color_discrete_sequence=["#667eea", "#764ba2", "#f093fb", "#ff6b6b"],
                             hole=0.4)
        fig_seg_pie.update_traces(textposition="inside", textinfo="percent+label")
        fig_seg_pie.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)",
                                  plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_seg_pie, use_container_width=True)

    # Scatter: Txn vs Revenue colored by segment
    st.subheader("Customer Scatter: Frequency vs Revenue")
    sample_cust = cust_agg.sample(min(5000, len(cust_agg)), random_state=42)
    fig_cust_scatter = px.scatter(sample_cust, x="Txn", y="Revenue",
                                  color="Segment", opacity=0.6,
                                  template="plotly_dark",
                                  color_discrete_sequence=["#667eea", "#764ba2", "#f093fb", "#ff6b6b"],
                                  hover_data=["CustomerID", "ProfitMargin"])
    fig_cust_scatter.update_layout(height=450, paper_bgcolor="rgba(0,0,0,0)",
                                   plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig_cust_scatter, use_container_width=True)

    # Segment metrics table
    st.subheader("📋 Segment Summary")
    seg_display = seg.copy()
    seg_display["Revenue"] = seg_display["Revenue"].apply(lambda x: f"${x:,.0f}")
    seg_display["Profit"] = seg_display["Profit"].apply(lambda x: f"${x:,.0f}")
    seg_display["ProfitMargin"] = seg_display["ProfitMargin"].apply(lambda x: f"{x:.1%}" if pd.notna(x) else "-")
    seg_display["AvgTxn"] = seg_display["AvgTxn"].apply(lambda x: f"{x:.1f}")
    st.dataframe(seg_display, use_container_width=True, hide_index=True)

# ════════════════════════════════════════════════════════════
# TAB 6: PROFIT MARGIN ACTION PLAN
# ════════════════════════════════════════════════════════════
with tab6:
    st.subheader("Rencana menaikkan profit margin untuk kuartal berikutnya")
    st.caption(
        "Analisis mengikuti filter sidebar. Dataset historis berakhir pada 2019; "
        "kuartal terakhir dipakai sebagai baseline skenario, bukan sebagai ramalan."
    )

    analysis_df = df.dropna(subset=["Date"]).copy()
    if analysis_df.empty:
        st.info("Tidak ada data untuk kombinasi filter yang dipilih.")
    else:
        annual = (analysis_df.groupby("Year")
                  .agg(Revenue=("Revenue", "sum"),
                       Cost=("Cost", "sum"),
                       Profit=("Profit", "sum"))
                  .reset_index()
                  .sort_values("Year"))
        annual["ProfitMargin"] = np.where(
            annual["Revenue"] != 0, annual["Profit"] / annual["Revenue"], np.nan
        )

        quarterly = (analysis_df.groupby(["Year", "Quarter"])
                     .agg(Revenue=("Revenue", "sum"),
                          Cost=("Cost", "sum"),
                          Profit=("Profit", "sum"))
                     .reset_index()
                     .sort_values(["Year", "Quarter"]))
        baseline = quarterly.iloc[-1]
        baseline_margin = baseline["Profit"] / baseline["Revenue"] if baseline["Revenue"] else np.nan
        relative_target = baseline_margin * 1.10
        pp_target = baseline_margin + 0.10
        target_profit = baseline["Revenue"] * relative_target
        incremental_profit = target_profit - baseline["Profit"]
        cost_reduction_pct = (
            incremental_profit / baseline["Cost"] if baseline["Cost"] else np.nan
        )

        metric_cols = st.columns(4)
        metric_cols[0].metric(
            f"Margin baseline — Q{int(baseline['Quarter'])} {int(baseline['Year'])}",
            f"{baseline_margin:.1%}",
        )
        metric_cols[1].metric(
            "Target +10% relatif",
            f"{relative_target:.1%}",
            f"+{relative_target - baseline_margin:.1%} poin",
        )
        metric_cols[2].metric(
            "Laba tambahan yang dibutuhkan",
            f"${incremental_profit:,.0f}",
            "Jika revenue tetap seperti kuartal baseline",
        )
        metric_cols[3].metric(
            "Pembanding: +10 poin",
            f"{pp_target:.1%}",
            "Interpretasi target yang lebih agresif",
        )

        st.caption(
            f"Jika revenue kuartal berikutnya sama dengan baseline (${baseline['Revenue']:,.0f}), "
            f"target relatif memerlukan tambahan laba sekitar ${incremental_profit:,.0f}. "
            f"Setara pengurangan biaya {cost_reduction_pct:.1%} dari biaya baseline bila "
            "revenue dan volume tidak berubah. Ini simulasi matematis, bukan proyeksi permintaan."
        )

        chart_col, trend_col = st.columns([1.2, 1])
        with chart_col:
            st.markdown("#### Tren margin tahunan")
            fig_margin = px.line(
                annual, x="Year", y="ProfitMargin", markers=True,
                template="plotly_dark",
            )
            fig_margin.update_traces(line=dict(color="#f093fb", width=3))
            fig_margin.update_yaxes(tickformat=".0%")
            fig_margin.update_layout(
                height=330, paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)", yaxis_title="Profit margin",
                xaxis_title="Tahun",
            )
            st.plotly_chart(fig_margin, use_container_width=True)

        with trend_col:
            st.markdown("#### Perubahan tahun terakhir")
            if len(annual) >= 2:
                previous = annual.iloc[-2]
                latest = annual.iloc[-1]
                margin_change_pp = latest["ProfitMargin"] - previous["ProfitMargin"]
                revenue_change_pct = (
                    latest["Revenue"] / previous["Revenue"] - 1
                    if previous["Revenue"] else np.nan
                )
                profit_change_pct = (
                    latest["Profit"] / previous["Profit"] - 1
                    if previous["Profit"] else np.nan
                )
                st.write(
                    f"Dari **{int(previous['Year'])}** ke **{int(latest['Year'])}**, "
                    f"revenue berubah **{revenue_change_pct:+.1%}**, tetapi margin "
                    f"bergerak **{margin_change_pp:+.1%} poin** dan laba "
                    f"**{profit_change_pct:+.1%}**."
                )
                peak = annual.iloc[int(annual["ProfitMargin"].argmax())]
                st.write(
                    f"Margin tertinggi pada periode terpilih: **{peak['ProfitMargin']:.1%}** "
                    f"({int(peak['Year'])}). Gunakan sebagai benchmark historis, "
                    "bukan asumsi bahwa margin tersebut bisa dicapai tanpa perubahan biaya/harga."
                )
            else:
                st.write("Pilih setidaknya dua tahun agar perubahan tahunan dapat dibandingkan.")

        st.markdown("#### Prioritas SKU: revenue besar, margin tertinggal")
        latest_year = int(analysis_df["Year"].max())
        latest_year_df = analysis_df[analysis_df["Year"] == latest_year]
        sku = (latest_year_df.groupby("Product", dropna=False)
               .agg(Revenue=("Revenue", "sum"),
                    Profit=("Profit", "sum"))
               .reset_index())
        sku["ProfitMargin"] = np.where(
            sku["Revenue"] != 0, sku["Profit"] / sku["Revenue"], np.nan
        )
        portfolio_margin = (
            latest_year_df["Profit"].sum() / latest_year_df["Revenue"].sum()
            if latest_year_df["Revenue"].sum() else np.nan
        )
        materiality_floor = latest_year_df["Revenue"].sum() * 0.01
        sku["IllustrativeProfitUplift"] = (
            (portfolio_margin - sku["ProfitMargin"]).clip(lower=0) * sku["Revenue"]
        )
        priority_skus = (sku[sku["Revenue"] >= materiality_floor]
                         .sort_values("IllustrativeProfitUplift", ascending=False)
                         .head(8)
                         .copy())
        priority_skus = priority_skus.rename(columns={
            "Product": "Produk",
            "Revenue": "Revenue",
            "ProfitMargin": "Margin",
            "IllustrativeProfitUplift": "Potensi laba ilustratif",
        })
        priority_skus["Revenue"] = priority_skus["Revenue"].map(lambda value: f"${value:,.0f}")
        priority_skus["Margin"] = priority_skus["Margin"].map(lambda value: f"{value:.1%}")
        priority_skus["Potensi laba ilustratif"] = priority_skus[
            "Potensi laba ilustratif"
        ].map(lambda value: f"${value:,.0f}")
        st.dataframe(priority_skus[
            ["Produk", "Revenue", "Margin", "Potensi laba ilustratif"]
        ], use_container_width=True, hide_index=True)
        st.caption(
            f"SKU material didefinisikan sebagai ≥1% revenue {latest_year}. "
            f"Potensi ilustratif mengukur selisih laba jika margin SKU menyamai margin "
            f"portofolio {portfolio_margin:.1%} pada revenue yang sama; bukan target/hasil yang dijamin."
        )

        st.markdown("#### Rekomendasi eksekusi kuartal berikutnya")
        st.markdown(
            f"""
1. **Audit biaya dan harga SKU teratas pada tabel** — mulai dari SKU dengan potensi
   ilustratif terbesar. Validasi harga pokok, harga jual, dan promosi; uji kenaikan harga
   atau pengadaan ulang secara bertahap, lalu pantau margin dan volume mingguan.
2. **Tetapkan guardrail margin per SKU** berdasarkan biaya aktual. Minta persetujuan
   khusus untuk diskon yang membawa margin di bawah guardrail; hentikan promosi yang
   menambah revenue tetapi mengurangi laba kontribusi.
3. **Uji perubahan pada sebagian produk/pelanggan terlebih dahulu** dan bandingkan
   laba kontribusi dengan kelompok kontrol. Perluas hanya jika tambahan laba tercapai
   tanpa penurunan volume yang menghapus kenaikan margin.
4. **Tinjau progres mingguan terhadap target {relative_target:.1%}**:
   target laba kuartal = revenue rencana × {relative_target:.1%}. Pisahkan dampak harga,
   biaya, dan mix agar penyebab gap dapat ditindaklanjuti.
"""
        )
        st.info(
            "Data ini tidak memuat biaya pemasaran, diskon transaksi, atau elastisitas harga. "
            "Karena itu rekomendasi promo/kanal harus diuji dengan data eksperimen dan laba "
            "incremental, bukan dinilai dari revenue saja."
        )

# ─── Footer ────────────────────────────────────────────────
st.markdown("---")
st.markdown(
    "<div style='text-align:center; color:#888; font-size:0.85rem;'>"
    "Sales Analytics Dashboard"
    "</div>",
    unsafe_allow_html=True,
)
