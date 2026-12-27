"""M1 data quality, M2 unit economics, M4 experiment, dashboard extract. Run: python extra.py"""
import numpy as np, pandas as pd
from scipy import stats
from analysis import *
q = lambda s: db.sql(s).df()

quality = pd.DataFrame([
 ["Raw rows", q("select count(*) from raw_orders").iat[0,0], "Starting point"],
 ["UTC timestamps (legacy_pos)", q(Q[11]).iat[0,0], "Added 5h30m to get IST"],
 ["Non-standard city spellings", q("select count(*) from raw_orders where city not in ('Mumbai','Bengaluru','Gurugram','Hyderabad')").iat[0,0], "Mapped to 4 cities"],
 ["Duplicate rows (order_id + status)", q(Q[10]).iat[0,0], "Kept one"],
 ["Test order rows (after de-duplication)", q("select count(*) from dedup where is_test").iat[0,0], "Removed"],
 ["Refund rows, negative GMV (after cleaning)", q("select count(*) from dedup where status='REFUNDED' and not is_test").iat[0,0], "Linked to the original order"],
 ["Cancelled rows (after cleaning)", q("select count(*) from dedup where status='CANCELLED' and not is_test").iat[0,0], "Excluded"],
 ["Clean delivered orders", q(Q[1]).iat[0,0], "Used for analysis"]], columns=["issue","rows","fix"])

o = q("""select c.order_id, c.customer_id, c.city, c.store_id, c.ts, c.seg, c.gmv, c.discount, c.fee, c.refund,
  c.delivered<=c.promised as on_time, c.launched,
  case when hour(ts)<4 then '00-04 night' when hour(ts)<12 then '04-12 morning' when hour(ts)<18 then '12-18 afternoon' else '18-24 evening' end band,
  r.rider_cost_per_order rider, coalesce(e.experiment_group,'unassigned') grp
  from clean c join raw_cost_rider_by_hour r on r.hour=hour(c.ts)
  left join raw_experiment_assignment e using(customer_id)""")
o["week"] = (o.ts.dt.normalize() - pd.Timestamp("2026-08-03")).dt.days//7 + 1
o["revenue"] = M*(o.gmv-o.discount) + o.fee
o["packaging"] = PACK
# store cost: shared over that city-week's night orders
stores = q("select city, count(*) n from raw_stores where night_enabled group by 1").set_index("city").n
night = o.seg.eq("night") & o.launched
per = night.groupby([o.city,o.week]).transform("sum")
o["store_cost"] = np.where(night, o.city.map(stores)*STORE*7/per.where(per>0,1), 0)
o["margin"] = o.revenue - o.rider - o.packaging - o.store_cost

eco = o[o.launched].groupby(["band","city"])[["gmv","discount","revenue","rider","packaging","store_cost","margin"]].mean().round(2).reset_index()

u = q("select e.customer_id, e.experiment_group grp, c.city, c.signup_date from raw_experiment_assignment e left join raw_customers c using(customer_id)").set_index("customer_id")
pre, post = o[~o.launched], o[o.launched]
nt = post[post.seg=="night"]
u["pre_orders"] = pre.groupby("customer_id").size()
u["pre_spend"] = pre.groupby("customer_id").gmv.sum()
u["night_orders"] = nt.groupby("customer_id").size()
u["night_aov"] = nt.groupby("customer_id").gmv.mean()
u["night_margin"] = nt.groupby("customer_id").margin.sum()
u["day_orders"] = post[post.seg=="day"].groupby("customer_id").size()
u["total_margin"] = post.groupby("customer_id").margin.sum()
u["night_margin"] = (nt.margin+nt.store_cost).groupby(nt.customer_id).sum()
u["total_margin"] = (post.margin+post.store_cost).groupby(post.customer_id).sum()
for c in ["pre_orders","pre_spend","night_orders","night_margin","day_orders","total_margin"]: u[c]=u[c].fillna(0)
u["converted"] = (u.night_orders>0).astype(float)
def compare(col, label):
    a = u.loc[u.grp=="free_delivery", col].dropna(); b = u.loc[u.grp=="control", col].dropna()
    diff = a.mean()-b.mean(); se = np.sqrt(a.var()/len(a)+b.var()/len(b))
    return [label, b.mean(), a.mean(), diff, diff-1.96*se, diff+1.96*se, stats.ttest_ind(a,b,equal_var=False).pvalue]
cols = ["metric","control","free","difference","ci_low","ci_high","p_value"]
balance = pd.DataFrame([compare("pre_orders","Pre-launch orders per user"), compare("pre_spend","Pre-launch spend per user")], columns=cols)
effect = pd.DataFrame([compare(*x) for x in [("converted","Night conversion"),("night_orders","Night orders per user"),("night_aov","Night AOV (ordering users)"),
  ("night_margin","Night margin per user, before fixed store cost"),("day_orders","Day orders per user"),("total_margin","Total margin per user, before fixed store cost")]], columns=cols)
srm = stats.chisquare(u.grp.value_counts()).pvalue
city_p = stats.chi2_contingency(pd.crosstab(u.city,u.grp)).pvalue
rows=[]
for w in range(9,17):
    c = nt[nt.week==w].groupby("customer_id").size().reindex(u.index, fill_value=0)
    a,b = c[u.grp=="free_delivery"], c[u.grp=="control"]
    se = np.sqrt(a.var()/len(a)+b.var()/len(b)); d=a.mean()-b.mean()
    rows.append([w, 100*d/b.mean(), 100*(d-1.96*se)/b.mean(), 100*(d+1.96*se)/b.mean()])
novelty = pd.DataFrame(rows, columns=["week","lift_pct","ci_low","ci_high"])

for n,t in [("quality",quality),("economics",eco),("balance",balance),("effect",effect),("novelty",novelty)]:
    t.to_csv(f"dashboard_data/{n}.csv", index=False)
o[["order_id","customer_id","city","store_id","week","band","seg","grp","gmv","refund","on_time","margin"]].to_parquet("dashboard_data/orders.parquet", index=False)

if __name__ == "__main__":
    for t in [quality,balance,effect,novelty]: print(t.round(4).to_string(index=False),"\n")
    print("sample ratio p",srm,"city mix p",city_p,"prelaunch night",int(((o.seg=="night")&~o.launched).sum()))
    print(o[night].margin.mean(), o[o.launched & (o.seg=="day")].margin.mean(), o[night].store_cost.sum())
    print(eco.groupby("band").margin.mean())
    print(o[o.launched].groupby("band").margin.mean())
