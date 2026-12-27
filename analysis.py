"""Zippto Night Owl: cleaning + the 12 answers. Run: python analysis.py"""
import duckdb, json
db = duckdb.connect()
for t in ["orders","customers","stores","experiment_assignment","cost_rider_by_hour"]:
    db.execute(f"create table raw_{t} as select * from read_csv_auto('data/{t}.csv'" + (", all_varchar=true)" if t=="orders" else ")"))
cost = json.load(open("data/cost_sheet.json"))
M, PACK, STORE = cost["gross_margin_on_goods"], cost["packaging_cost_per_order"], cost["night_store_cost_per_store_per_night_inr"]

# Cleaning: UTC -> IST, fix city names, drop duplicates (same order_id + status), then test orders
db.execute("""
create table dedup as
with t as (
  select order_id, customer_id, store_id, status,
    case when created_at like '%Z'
         then strptime(created_at,'%Y-%m-%dT%H:%M:%SZ') + interval '330 minutes'
         else strptime(created_at,'%Y-%m-%d %H:%M:%S') end as ts,
    case lower(trim(city)) when 'bombay' then 'Mumbai' when 'mumbai' then 'Mumbai'
      when 'bangalore' then 'Bengaluru' when 'blr' then 'Bengaluru' when 'bengaluru' then 'Bengaluru'
      when 'gurgaon' then 'Gurugram' when 'gurugram' then 'Gurugram'
      when 'hyd' then 'Hyderabad' when 'hyderabad' then 'Hyderabad' end as city,
    gmv::double gmv, discount::double discount, delivery_fee::double fee,
    promised_minutes::int promised, try_cast(delivered_minutes as double) delivered,
    lower(is_test)='true' as is_test
  from raw_orders)
select * from t qualify row_number() over (partition by order_id, status order by ts)=1;
create table refunds as
  select regexp_replace(order_id,'-R$','') order_id, -sum(gmv) refund
  from dedup where status='REFUNDED' and not is_test group by 1;
create table clean as
  select d.*, coalesce(r.refund,0) refund,
    case when hour(ts)<4 then 'night' else 'day' end seg,
    ts >= timestamp '2026-09-28' as launched
  from dedup d left join refunds r using(order_id)
  where status='DELIVERED' and not is_test;
""")
nights = db.sql("select date_diff('day', date '2026-09-28', max(ts)::date)+1 from clean").fetchall()[0][0]
db.execute(f"""
create table store_cost as
  select city, count(*)*{STORE}*{nights} cost from raw_stores where night_enabled group by 1;
create view econ as
  select c.*, {M}*(gmv-discount)+fee as revenue, r.rider_cost_per_order + {PACK} as order_cost
  from clean c join raw_cost_rider_by_hour r on r.hour=hour(c.ts) where launched;
""")

Q = {
1:"select count(*) delivered_orders from clean",
2:"select city, round(sum(gmv-refund),2) net_gmv from clean where launched group by 1 order by 2 desc",
3:"select round(100.0*count(*) filter(seg='night')/count(*),2) night_share_pct from clean where launched",
4:"select seg, round(avg(gmv),2) aov from clean where launched group by 1 order by 1 desc",
5:"select seg, round(100*avg((delivered<=promised)::int),2) on_time_pct from clean where launched group by 1 order by 1 desc",
6:"""select seg, round((sum(revenue-order_cost)
      - case when seg='night' then (select sum(cost) from store_cost) else 0 end)/count(*),2) cm_per_order
     from econ group by seg order by 1 desc""",
7:"""select e.city, round((sum(revenue-order_cost)-any_value(s.cost))/count(*),2) cm_per_night_order
     from econ e join store_cost s using(city) where seg='night' group by 1 order by 2""",
8:"""with u as (select customer_id, count(*) n from clean where launched and seg='night' group by 1)
     select round(100.0*count(*) filter(n>=2)/count(*),2) night_repeat_pct from u""",
9:"select seg, round(100*sum(refund)/sum(gmv),2) refund_rate_pct from clean where launched group by 1 order by 1 desc",
10:"select (select count(*) from raw_orders)-(select count(*) from dedup) duplicate_rows_removed",
11:"select count(*) utc_raw_rows from raw_orders where created_at like '%Z'",
12:"""with o as (select customer_id, count(*) n from clean where launched and seg='night' group by 1),
     g as (select experiment_group, count(*) users, sum(coalesce(n,0)) orders
           from raw_experiment_assignment left join o using(customer_id) group by 1)
     select experiment_group, users, orders, round(orders/users,4) per_user,
       round(100*((orders/users)/max(orders/users) filter(experiment_group='control') over()-1),2) lift_pct
     from g order by 1""",
}
if __name__ == "__main__":
    for n,q in Q.items():
        print(f"\nQ{n}\n{db.sql(q).df().to_string(index=False)}")
    db.execute("""copy (select ts::date date, city, seg, count(*) orders, sum(gmv) gmv, sum(refund) refund,
      count(*) filter(delivered<=promised) on_time,
      sum(revenue-order_cost) margin_before_store from econ group by all order by all)
      to 'dashboard_data/daily.csv' (header)""")
    db.execute("copy store_cost to 'dashboard_data/store_cost.csv' (header)")
    db.execute(f"copy ({Q[12]}) to 'dashboard_data/experiment.csv' (header)")
