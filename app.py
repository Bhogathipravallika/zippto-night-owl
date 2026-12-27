import pandas as pd, streamlit as st
st.set_page_config(page_title="Zippto Night Owl", layout="wide")
@st.cache_data
def load(name):
    p = f"dashboard_data/{name}"
    return pd.read_parquet(p) if name.endswith("parquet") else pd.read_csv(p)
o = load("orders.parquet")
st.title("Zippto Night Owl: are late nights making money?")
st.caption("Weeks 1-16 from 3 Aug 2026; night delivery launched in week 9. Night = 00:00-04:00 IST. Night store cost is shared over each city-week's night orders.")
f = o
for col, label in [("city","City"),("band","Hour band"),("grp","Experiment group")]:
    pick = st.sidebar.multiselect(label, sorted(o[col].unique()), help="Empty means all")
    if pick: f = f[f[col].isin(pick)]
lo, hi = st.sidebar.slider("Week", 1, 16, (9, 16))
f = f[f.week.between(lo, hi)]
if f.empty:
    st.info("No orders match these filters."); st.stop()
n = len(f)
vals = [("Orders", f"{n:,}"), ("GMV", f"₹{f.gmv.sum()/1e7:.2f} cr"), ("AOV", f"₹{f.gmv.mean():.0f}"),
        ("Margin per order", f"₹{f.margin.mean():.2f}"), ("Repeat rate", f"{100*(f.customer_id.value_counts()>=2).mean():.1f}%"),
        ("On-time", f"{100*f.on_time.mean():.1f}%")]
for c, (k, v) in zip(st.columns(6), vals): c.metric(k, v)
def table(keys):
    return f.groupby(keys).agg(orders=("gmv","size"), gmv=("gmv","sum"), aov=("gmv","mean"), margin_per_order=("margin","mean"), on_time=("on_time","mean")).round(2)
st.subheader("Margin per order by hour band and city (₹)")
st.dataframe(f.pivot_table(index="band", columns="city", values="margin", aggfunc="mean").round(2))
st.subheader("Weekly margin per order")
st.line_chart(f.pivot_table(index="week", columns="seg", values="margin", aggfunc="mean"))
st.subheader("Weekly orders")
st.bar_chart(f.pivot_table(index="week", columns="seg", values="gmv", aggfunc="size"))
st.subheader("Drill down: city to stores")
city = st.selectbox("City", sorted(f.city.unique()))
f = f[f.city == city]
st.dataframe(table(["store_id","seg"]))
st.header("Experiment (since launch, all cities; filters do not apply)")
st.dataframe(load("effect.csv").round(4), hide_index=True)
st.subheader("Lift in night orders per user by week (%)")
st.line_chart(load("novelty.csv").set_index("week"))
st.header("Data quality")
st.dataframe(load("quality.csv"), hide_index=True)
