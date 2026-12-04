"""Chunked EDA and statistical analysis for the cleaned transaction CSV."""
from __future__ import annotations
import argparse, csv, json, math
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import optimize, stats
ROOT=Path(__file__).resolve().parents[1]
DEFAULT_INPUT=ROOT/"data/processed/ecommerce-transactions-cleaned.csv"
USECOLS="user_id product_category_reporting product_price_numeric discount_percent_numeric final_price_numeric quantity_numeric transaction_date_parsed payment_mode_reporting order_status_reporting delivery_date_parsed delivery_days_recalculated return_flag_normalized return_reason_reporting return_date_parsed seller_rating_numeric customer_rating_numeric buyer_state_reporting seller_state_reporting customer_segment_reporting gst_amount_numeric shipping_cost_numeric refund_amount_numeric device_type_reporting session_duration_min_numeric loyalty_member_reporting derived_final_price derived_revenue_amount discount_below_zero_flag discount_above_100_flag final_price_mismatch_flag delivery_before_transaction_flag negative_shipping_cost_flag negative_refund_flag negative_gst_flag refund_amount_mismatch_over_3pct_flag".split()
GROUPS={"category":["product_category_reporting"],"category_reason":["product_category_reporting","return_reason_reporting"],"state":["buyer_state_reporting"],"state_payment":["buyer_state_reporting","payment_mode_reporting"],"state_category":["buyer_state_reporting","product_category_reporting"],"seller_state":["seller_state_reporting"],"category_delivery":["product_category_reporting"],"payment":["payment_mode_reporting"],"segment":["customer_segment_reporting"],"segment_payment":["customer_segment_reporting","payment_mode_reporting"],"segment_device":["customer_segment_reporting","device_type_reporting"],"segment_loyalty":["customer_segment_reporting","loyalty_member_reporting"],"device":["device_type_reporting"],"status":["order_status_reporting"],"monthly":["year_month"],"category_month":["product_category_reporting","year_month"],"year":["year"],"weekday":["weekday"],"monsoon":["monsoon"],"route":["route"],"route_category":["route","product_category_reporting"],"return_reason":["return_reason_reporting"],"seller_rating_band":["seller_rating_band"],"customer_rating_band":["customer_rating_band"],"return_lag_band":["return_lag_band"],"delivery_day":["delivery_day"],"weekend":["weekend"],"year_payment":["year","payment_mode_reporting"]}
METRICS=["rows","returned","return_known","value_sum","value_n","completed_sum","completed_n","price_sum","price_n","discount_sum","discount_n","seller_sum","seller_n","customer_sum","customer_n","ship_sum","ship_n","gst_sum","gst_n","gst_all","delivery_sum","delivery_n","qty_sum","session_sum","session_n","lag_sum","lag_n","lag7","lag15","lag30","neg_ship","neg_refund","neg_gst","bad_discount","price_mismatch","early_delivery","refund_mismatch"]
def num(s): return pd.to_numeric(s.replace("",pd.NA),errors="coerce")
def bool_col(s): return s.astype("string").str.upper().eq("TRUE").fillna(False)
def wilson(k,n,z=1.95996398454):
 if n<=0:return (math.nan,math.nan)
 p=k/n; den=1+z*z/n; center=(p+z*z/(2*n))/den; half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
 return max(0,center-half),min(1,center+half)
def merge_group(acc,name,d):
 keys=GROUPS[name]
 g=d.groupby(keys,dropna=False,sort=False,observed=True).agg(rows=("_one","sum"),returned=("_ret","sum"),return_known=("_known","sum"),value_sum=("_value","sum"),value_n=("_value","count"),completed_sum=("_completed","sum"),completed_n=("_completed","count"),price_sum=("_price","sum"),price_n=("_price","count"),discount_sum=("_discount","sum"),discount_n=("_discount","count"),seller_sum=("_seller","sum"),seller_n=("_seller","count"),customer_sum=("_customer","sum"),customer_n=("_customer","count"),ship_sum=("_ship","sum"),ship_n=("_ship","count"),gst_sum=("_gst_valid","sum"),gst_n=("_gst_valid","count"),gst_all=("_gst","sum"),delivery_sum=("_delivery","sum"),delivery_n=("_delivery","count"),qty_sum=("_qty","sum"),session_sum=("_session","sum"),session_n=("_session","count"),lag_sum=("_lag","sum"),lag_n=("_lag","count"),lag7=("_lag7","sum"),lag15=("_lag15","sum"),lag30=("_lag30","sum"),neg_ship=("_neg_ship","sum"),neg_refund=("_neg_refund","sum"),neg_gst=("_neg_gst","sum"),bad_discount=("_bad_discount","sum"),price_mismatch=("_price_mismatch","sum"),early_delivery=("_early","sum"),refund_mismatch=("_refund_mismatch","sum"))
 for key,row in g.iterrows():
  k=key if isinstance(key,tuple) else (key,); k=tuple("UNKNOWN" if pd.isna(x) else str(x) for x in k)
  dst=acc[name].setdefault(k,{m:0.0 for m in METRICS})
  for m in METRICS: dst[m]+=0 if pd.isna(row[m]) else float(row[m])
def table_frame(data,keys):
 out=[]
 for key,s in data.items():
  r=dict(zip(keys,key)); r.update(s); r["return_rate"]=s["returned"]/s["return_known"] if s["return_known"] else math.nan
  r["return_rate_ci_low"],r["return_rate_ci_high"]=wilson(s["returned"],s["return_known"])
  r["gross_eligible_value"]=s["value_sum"]
  r["completed_value"]=s["completed_sum"]
  r["recorded_gst_total_including_negative"]=s["gst_all"]
  r["completed_value"]=s["completed_sum"]
  for name,total,n in [("average_transaction_value","value_sum","value_n"),("average_completed_transaction_value","completed_sum","completed_n"),("average_unit_selling_price","price_sum","price_n"),("average_valid_discount_pct","discount_sum","discount_n"),("average_seller_rating","seller_sum","seller_n"),("average_customer_rating","customer_sum","customer_n"),("average_valid_shipping","ship_sum","ship_n"),("average_nonnegative_gst","gst_sum","gst_n"),("average_delivery_days","delivery_sum","delivery_n"),("average_session_minutes","session_sum","session_n"),("average_return_days","lag_sum","lag_n")]: r[name]=s[total]/s[n] if s[n] else math.nan
  r["average_transaction_value"]=s["value_sum"]/s["value_n"] if s["value_n"] else math.nan
  r["value_coverage"]=s["value_n"]/s["rows"] if s["rows"] else math.nan; r["delivery_coverage"]=s["delivery_n"]/s["rows"] if s["rows"] else math.nan
  r["within_7d_share"]=s["lag7"]/s["lag_n"] if s["lag_n"] else math.nan; r["within_15d_share"]=(s["lag7"]+s["lag15"])/s["lag_n"] if s["lag_n"] else math.nan; r["within_30d_share"]=(s["lag7"]+s["lag15"]+s["lag30"])/s["lag_n"] if s["lag_n"] else math.nan
  out.append(r)
 return pd.DataFrame(out)
def cramers(table):
 table=table[np.sum(table,axis=1)>0,:]; table=table[:,np.sum(table,axis=0)>0]
 n=table.sum()
 if n<=0 or min(table.shape)<2:return math.nan
 chi=stats.chi2_contingency(table,correction=False)[0]; r,c=table.shape; phi=chi/n-((c-1)*(r-1))/max(n-1,1); rc=r-(r-1)**2/max(n-1,1); cc=c-(c-1)**2/max(n-1,1); den=min(rc-1,cc-1)
 return math.sqrt(max(0,phi)/den) if den>0 else math.nan
def v_ci(table,reps=250,seed=47):
 table=table[np.sum(table,axis=1)>0,:]; table=table[:,np.sum(table,axis=0)>0]
 n=int(table.sum()); rng=np.random.default_rng(seed); probs=table.ravel()/n; vals=[cramers(rng.multinomial(n,probs).reshape(table.shape)) for _ in range(reps)]
 vals=np.asarray(vals); vals=vals[np.isfinite(vals)]
 return np.quantile(vals,[.025,.975]).tolist() if len(vals) else [math.nan,math.nan]
def chi_test(label,table,caveat):
 table=table[np.sum(table,axis=1)>0,:]; table=table[:,np.sum(table,axis=0)>0]
 if min(table.shape)<2 or table.sum()==0:return {"hypothesis":label,"n":int(table.sum()),"method":"Pearson chi-square","p_value":math.nan,"effect_size":math.nan,"assumptions":"Insufficient nonempty groups"}
 chi,p,dof,expected=stats.chi2_contingency(table,correction=False); ci=v_ci(table)
 return {"hypothesis":label,"n":int(table.sum()),"method":"Pearson chi-square test of independence","statistic":float(chi),"df":int(dof),"p_value":float(p),"effect_size":cramers(table),"effect_name":"bias-corrected Cramer's V","effect_ci_low":ci[0],"effect_ci_high":ci[1],"assumptions":f"Expected cells <5: {(expected<5).sum()}/{expected.size}; {caveat}"}
def logistic_cluster(x,y,cluster):
 ok=np.isfinite(x)&np.isfinite(y); x=x[ok].astype(float); y=y[ok].astype(float); cl=cluster[ok]; n=len(y); mu=x.mean(); sd=x.std()
 if n<10 or sd==0:return {"n":n,"method":"Cluster-robust logistic","p_value":math.nan}
 z=(x-mu)/sd; X=np.column_stack((np.ones(n),z))
 def fn(b):
  q=np.clip(X@b,-35,35); prob=1/(1+np.exp(-q)); return np.logaddexp(0,q).sum()-y@q,X.T@(prob-y)
 fit=optimize.minimize(fn,np.zeros(2),jac=True,method="L-BFGS-B"); q=np.clip(X@fit.x,-35,35); prob=1/(1+np.exp(-q)); w=prob*(1-prob); bread=np.linalg.inv(X.T@(X*w[:,None])); ids,inv=np.unique(cl,return_inverse=True); scores=np.zeros((len(ids),2)); np.add.at(scores,inv,X*(y-prob)[:,None]); cov=bread@(scores.T@scores)@bread
 b=fit.x[1]/sd; se=math.sqrt(max(cov[1,1],0))/sd; zz=b/se; p=2*stats.norm.sf(abs(zz)); lo,hi=b-1.96*se,b+1.96*se
 return {"n":n,"clusters":len(ids),"method":"Logistic regression; user-clustered sandwich SE","statistic":float(zz),"statistic_name":"robust z","p_value":float(p),"effect_size":float(np.exp(b)),"effect_name":"odds ratio per 1 rating point","effect_ci_low":float(np.exp(lo)),"effect_ci_high":float(np.exp(hi)),"assumptions":f"Converged={fit.success}; binary outcome; linear log-odds; {len(ids):,} user clusters."}
def holm(tests):
 valid=sorted([(i,t["p_value"]) for i,t in enumerate(tests) if isinstance(t.get("p_value"),(int,float)) and math.isfinite(t["p_value"])],key=lambda a:a[1]); run=0
 for j,(i,p) in enumerate(valid):run=max(run,min(1,(len(valid)-j)*p)); tests[i]["p_value_holm"]=run
 for t in tests:t.setdefault("p_value_holm",math.nan)
def corr_ci(r,n):
 z=np.arctanh(np.clip(r,-.999999,.999999)); h=1.96/math.sqrt(max(n-3,1)); return [float(np.tanh(z-h)),float(np.tanh(z+h))]
def make_chart(path,fn):
 fig,ax=plt.subplots(figsize=(10,5.5),constrained_layout=True); fn(fig,ax); fig.savefig(path,dpi=135); plt.close(fig); return str(path)
def _safe(o):
 if isinstance(o,dict):return {str(k):_safe(v) for k,v in o.items()}
 if isinstance(o,(list,tuple)):return [_safe(x) for x in o]
 if isinstance(o,(np.integer,)):return int(o)
 if isinstance(o,(np.floating,)):return float(o) if np.isfinite(o) else None
 if isinstance(o,(np.bool_,)):return bool(o)
 if isinstance(o,pd.Timestamp):return o.isoformat()
 return o

def run_analysis(input_path=DEFAULT_INPUT,output_dir=ROOT,chunk_size=75000):
 input_path=Path(input_path); output_dir=Path(output_dir)
 if not input_path.is_file():raise FileNotFoundError(input_path)
 if chunk_size<=0:raise ValueError("chunk_size must be positive")
 rd=output_dir/"reports/eda"; vd=output_dir/"visualizations/eda"; rd.mkdir(parents=True,exist_ok=True); vd.mkdir(parents=True,exist_ok=True)
 with input_path.open(encoding="utf-8-sig",newline="") as f: header=next(csv.reader(f))
 missing=set(USECOLS)-set(header)
 if missing:raise ValueError(f"Missing required analytical columns: {sorted(missing)}")
 acc=defaultdict(dict); arr=defaultdict(list); count=defaultdict(int); userids=[]; userspend=[]; userloyal=[]; userseg=[]; buyer_pairs=[]
 states={v:i for i,v in enumerate(["AP","DL","GJ","HR","KA","MH","MP","OTHERS","PN","RJ","TN","UP","WB"])}; segs={"BASIC":1,"STANDARD":2,"PREMIUM":3}; loy={"YES":1,"NO":2}; nrows=0
 for part,d in enumerate(pd.read_csv(input_path,usecols=USECOLS,dtype="string",keep_default_na=False,chunksize=chunk_size),1):
  n=len(d); nrows+=n
  ret=d.return_flag_normalized.astype("string").str.upper().eq("TRUE").fillna(False); status=d.order_status_reporting.str.upper()
  revenue=num(d.derived_revenue_amount); price=num(d.derived_final_price); disc=num(d.discount_percent_numeric); valid_disc=disc.between(0,100)
  delivery=num(d.delivery_days_recalculated); seller=num(d.seller_rating_numeric); customer=num(d.customer_rating_numeric); shipping=num(d.shipping_cost_numeric); gst=num(d.gst_amount_numeric); refund=num(d.refund_amount_numeric); qty=num(d.quantity_numeric); session=num(d.session_duration_min_numeric)
  td=pd.to_datetime(d.transaction_date_parsed,format="%Y-%m-%d",errors="coerce"); rdate=pd.to_datetime(d.return_date_parsed,format="%Y-%m-%d",errors="coerce"); lag=(rdate-td).dt.days; validlag=ret&lag.ge(0)
  month=td.dt.strftime("%Y-%m").fillna("UNKNOWN"); year=td.dt.year.astype("Int64").astype("string").fillna("UNKNOWN")
  d["year_month"]=month; d["year"]=year; d["weekday"]=td.dt.day_name().fillna("UNKNOWN"); d["weekend"]=np.where(td.dt.dayofweek>=5,"WEEKEND","WEEKDAY"); d["monsoon"]=np.where(td.dt.month.between(6,9),"MONSOON_JUN_SEP","NON_MONSOON")
  d["route"]=np.where(d.buyer_state_reporting.str.upper()==d.seller_state_reporting.str.upper(),"INTRASTATE","INTERSTATE")
  d["seller_rating_band"]=pd.cut(seller,bins=[0,2,3,4,5.000001],labels=["1-<2","2-<3","3-<4","4-5"],right=False).astype("string").fillna("UNKNOWN")
  d["customer_rating_band"]=pd.cut(customer,bins=[0,2,3,4,5.000001],labels=["1-<2","2-<3","3-<4","4-5"],right=False).astype("string").fillna("UNKNOWN")
  d["return_lag_band"]=pd.cut(lag.where(validlag),bins=[-1,7,15,30,10000],labels=["0-7","8-15","16-30",">30"]).astype("string").fillna("UNKNOWN"); d["delivery_day"]=delivery.astype("Int64").astype("string").fillna("UNKNOWN")
  d["_one"]=1.; d["_ret"]=ret.astype(float); d["_known"]=1.; d["_value"]=revenue; d["_completed"]=revenue.where(status.eq("COMPLETED")); d["_price"]=price; d["_discount"]=disc.where(valid_disc); d["_seller"]=seller; d["_customer"]=customer
  d["_ship"]=shipping.where(shipping.ge(0)); d["_gst_valid"]=gst.where(gst.ge(0)); d["_gst"]=gst; d["_delivery"]=delivery; d["_qty"]=qty; d["_session"]=session; d["_lag"]=lag.where(validlag)
  d["_lag7"]=(validlag&lag.le(7)).astype(float); d["_lag15"]=(validlag&lag.gt(7)&lag.le(15)).astype(float); d["_lag30"]=(validlag&lag.gt(15)&lag.le(30)).astype(float)
  d["_neg_ship"]=d.negative_shipping_cost_flag.astype("string").str.upper().eq("TRUE").astype(float); d["_neg_refund"]=d.negative_refund_flag.astype("string").str.upper().eq("TRUE").astype(float); d["_neg_gst"]=d.negative_gst_flag.astype("string").str.upper().eq("TRUE").astype(float)
  d["_bad_discount"]=(d.discount_below_zero_flag.astype("string").str.upper().eq("TRUE")|d.discount_above_100_flag.astype("string").str.upper().eq("TRUE")).astype(float)
  d["_price_mismatch"]=d.final_price_mismatch_flag.astype("string").str.upper().eq("TRUE").astype(float); d["_early"]=d.delivery_before_transaction_flag.astype("string").str.upper().eq("TRUE").astype(float); d["_refund_mismatch"]=d.refund_amount_mismatch_over_3pct_flag.astype("string").str.upper().eq("TRUE").astype(float)
  for name in GROUPS:
   source=d
   if name in ("category_reason","return_reason"):source=d.loc[ret]
   elif name=="payment":source=d.loc[d.payment_mode_reporting.str.upper().ne("UNKNOWN")]
   elif name=="return_lag_band":source=d.loc[validlag]
   merge_group(acc,name,source)
  count["return_count"]+=int(ret.sum()); count["return_status_flag1_not_returned"]+=int((ret&status.ne("RETURNED")).sum()); count["return_status_returned_flag0"]+=int((~ret&status.eq("RETURNED")).sum())
  count["valid_lag"]+=int(validlag.sum()); count["early"]+=int(d._early.sum()); count["invalid_discount"]+=int(d._bad_discount.sum()); count["mismatch"]+=int(d._price_mismatch.sum()); count["negative_shipping"]+=int(d._neg_ship.sum()); count["negative_refund"]+=int(d._neg_refund.sum()); count["negative_gst"]+=int(d._neg_gst.sum()); count["refund_mismatch"]+=int(d._refund_mismatch.sum())
  count["eligible_revenue"]+=int(revenue.notna().sum()); count["gross_value"]+=float(revenue.sum()); count["completed_value"]+=float(revenue.where(status.eq("COMPLETED")).sum()); count["missing_payment"]+=int(d.payment_mode_reporting.str.upper().eq("UNKNOWN").sum()); count["missing_loyalty"]+=int(d.loyalty_member_reporting.str.upper().eq("UNKNOWN").sum()); count["missing_seller_rating"]+=int(seller.isna().sum()); count["missing_customer_rating"]+=int(customer.isna().sum()); count["missing_delivery"]+=int(d.delivery_date_parsed.eq("").sum()); count["valid_delivery"]+=int(delivery.notna().sum())
  source_price=num(d.product_price_numeric); source_final=num(d.final_price_numeric)
  count["price_over_50k"]+=int((source_price>50000).sum()); count["price_over_200k"]+=int((source_price>200000).sum()); count["price_over_500k"]+=int((source_price>500000).sum()); count["negative_final_price"]+=int((source_final<0).sum())
  count["rating_outside_range"]+=int(((seller<1)|(seller>5)|(customer<1)|(customer>5)).sum())
  count["quantity_over_10"]+=int((qty>10).sum()); count["quantity_over_100"]+=int((qty>100).sum()); count["delivery_over_30"]+=int((delivery>30).sum()); count["session_over_180"]+=int((session>180).sum()); count["session_over_600"]+=int((session>600).sum()); count["zero_gst"]+=int(gst.eq(0).sum())
  mx=seller.notna(); arr["seller_x"].append(seller[mx].to_numpy(float)); arr["seller_y"].append(ret[mx].to_numpy(float)); arr["seller_user"].append(num(d.loc[mx,"user_id"]).to_numpy(np.int64))
  mx=customer.notna(); arr["customer_return_x"].append(customer[mx].to_numpy(float)); arr["customer_return_y"].append(ret[mx].to_numpy(float))
  mx=delivery.notna()&customer.notna(); arr["duration_rating_x"].append(delivery[mx].to_numpy(float)); arr["duration_rating_y"].append(customer[mx].to_numpy(float))
  mx=delivery.notna(); arr["duration"].append(delivery[mx].to_numpy(float)); arr["route_is_inter"].append((d.loc[mx,"route"].to_numpy()=="INTERSTATE").astype(np.int8))
  mx=revenue.notna()&d.customer_segment_reporting.str.upper().isin(segs); arr["segment_value"].append(revenue[mx].to_numpy(float)); arr["segment_code"].append(d.loc[mx,"customer_segment_reporting"].str.upper().map(segs).to_numpy(np.int8))
  sample=d.sample(frac=.05,random_state=42)
  for col,key in [("product_price_numeric","price_sample"),("quantity_numeric","quantity_sample"),("session_duration_min_numeric","session_sample"),("delivery_days_recalculated","delivery_sample")]:arr[key].append(num(sample[col]).dropna().to_numpy(float))
  uid=num(d.user_id).fillna(-1).to_numpy(np.int64); userids.append(uid); userspend.append(revenue.fillna(0).to_numpy(float)); userloyal.append(d.loyalty_member_reporting.str.upper().map(loy).fillna(0).to_numpy(np.int8)); userseg.append(d.customer_segment_reporting.str.upper().map(segs).fillna(0).to_numpy(np.int8)); buyer_pairs.append(uid*16+d.buyer_state_reporting.str.upper().map(states).fillna(15).to_numpy(np.int64))
  if part%5==0:print(f"Scanned {nrows:,} rows",flush=True)
 if not nrows:raise ValueError("No data rows")
 tables={k:table_frame(acc[k],v) for k,v in GROUPS.items()}
 for k,t in tables.items():t.to_csv(rd/f"{k.replace('_','-')}.csv",index=False)
 arrs={k:np.concatenate(v) if v else np.array([]) for k,v in arr.items()}
 sx=arrs["seller_x"].astype(float); sy=arrs["seller_y"].astype(float); su=arrs["seller_user"].astype(np.int64)
 cx=arrs["customer_return_x"].astype(float); cy=arrs["customer_return_y"].astype(float); dx=arrs["duration_rating_x"].astype(float); dy=arrs["duration_rating_y"].astype(float)
 dur=arrs["duration"].astype(float); inter=arrs["route_is_inter"].astype(bool); vals=arrs["segment_value"].astype(float); valcodes=arrs["segment_code"].astype(int)
 uid=np.concatenate(userids); spend=np.concatenate(userspend); lc=np.concatenate(userloyal); sc=np.concatenate(userseg); pairs=np.concatenate(buyer_pairs)
 uu,inv,ucount=np.unique(uid,return_inverse=True,return_counts=True); uspend=np.bincount(inv,weights=spend,minlength=len(uu)); ly=np.bincount(inv,weights=(lc==1),minlength=len(uu)); ln=np.bincount(inv,weights=(lc==2),minlength=len(uu)); segcnt={c:np.bincount(inv,weights=(sc==c),minlength=len(uu)) for c in (1,2,3)}
 loyalty=np.where((ly>0)&(ln==0),1,np.where((ln>0)&(ly==0),2,np.where(ly+ln==0,0,3))); sm=np.vstack([segcnt[c] for c in (1,2,3)]).T; maxseg=sm.max(axis=1); ties=((sm==maxseg[:,None])&(sm>0)).sum(axis=1)>1; dominant=np.where(sm.sum(1)==0,0,np.where(ties,4,sm.argmax(1)+1)); repeat=ucount>=2
 user=pd.DataFrame({"user_id":uu,"transaction_count":ucount,"historical_eligible_spend":uspend,"loyalty_code":loyalty,"dominant_segment_code":dominant,"repeat":repeat})
 segrows=[]
 for code,label in [(1,"BASIC"),(2,"STANDARD"),(3,"PREMIUM"),(4,"MIXED")]:
  q=user[user.dominant_segment_code==code]; spenders=q[q.historical_eligible_spend>0]
  segrows.append({"segment":label,"unique_customers":len(q),"repeat_customers":int(q.repeat.sum()),"repeat_rate":q.repeat.mean() if len(q) else math.nan,"transactions_per_customer":q.transaction_count.mean() if len(q) else math.nan,"historical_total_eligible_spend_inr":q.historical_eligible_spend.sum(),"historical_spend_per_spender_inr":spenders.historical_eligible_spend.mean() if len(spenders) else math.nan,"spend_eligible_customers":len(spenders),"spend_coverage":len(spenders)/len(q) if len(q) else math.nan})
 segusers=pd.DataFrame(segrows); segusers.to_csv(rd/"customer-segment-ltv.csv",index=False)
 unique_pairs=np.unique(pairs); state_codes={v:i for i,v in enumerate(["AP","DL","GJ","HR","KA","MH","MP","OTHERS","PN","RJ","TN","UP","WB"])}; codestate={v:k for k,v in state_codes.items()}
 statecust=pd.Series(unique_pairs%16).value_counts(); statecust=pd.DataFrame([{"buyer_state_reporting":codestate.get(int(k),"UNKNOWN"),"unique_customers":int(v)} for k,v in statecust.items()])
 state=tables["state"].merge(statecust,on="buyer_state_reporting",how="left"); state["unique_customers"]=state.unique_customers.fillna(0); state=state.sort_values("gross_eligible_value",ascending=False).reset_index(drop=True)
 total_value=state.gross_eligible_value.sum(); state["gross_value_share"]=state.gross_eligible_value/total_value; top2=float(state.head(2).gross_eligible_value.sum()/total_value); state.to_csv(rd/"buyer-state-performance.csv",index=False); tables["state"]=state
 annual=tables["year"]; annual=annual[annual.year.str.fullmatch(r"20\d{2}",na=False)].sort_values("year").copy(); annual["yoy_growth"]=annual.gross_eligible_value.pct_change(); annual.to_csv(rd/"annual-performance.csv",index=False); tables["year"]=annual
 # Return lag denominators; 0-7, 8-15, 16-30 and >30 day bands.
 lagtab=tables["return_lag_band"].set_index("return_lag_band"); lag_n=int(count["valid_lag"]); lagcounts={b:int(lagtab.loc[b,"rows"]) if b in lagtab.index else 0 for b in ["0-7","8-15","16-30",">30"]}
 within7=lagcounts["0-7"]/lag_n if lag_n else math.nan; within15=(lagcounts["0-7"]+lagcounts["8-15"])/lag_n if lag_n else math.nan; within30=(lagcounts["0-7"]+lagcounts["8-15"]+lagcounts["16-30"])/lag_n if lag_n else math.nan
 returnlag={"returned_rows":int(count["return_count"]),"valid_nonnegative_return_lag":lag_n,"lag_coverage":lag_n/count["return_count"] if count["return_count"] else math.nan,**lagcounts,"cumulative_within_7_days":within7,"cumulative_within_15_days":within15,"cumulative_within_30_days":within30,"30_days_captures_80_percent":bool(within30>=.8) if lag_n else None}
 # H1-H7.
 tests=[]; ctab=tables["category"]; tests.append(chi_test("H1 Return likelihood differs by product category",np.column_stack([ctab.return_known-ctab.returned,ctab.returned]),"Repeated customer transactions may violate row independence."))
 ptab=tables["payment"]; tests.append(chi_test("H2 Payment mode associates with return likelihood",np.column_stack([ptab.return_known-ptab.returned,ptab.returned]),"Missing modes excluded; repeated users may violate row independence."))
 tests.append({"hypothesis":"H3 Seller rating associates with return likelihood",**logistic_cluster(sx,sy,su)})
 rho,pv=stats.spearmanr(dx,dy); pearson_r,pearson_p=stats.pearsonr(dx,dy); ci=corr_ci(float(rho),len(dx)); tests.append({"hypothesis":"H4 Delivery duration associates with customer rating","n":len(dx),"method":"Spearman rank correlation; Pearson reported as companion","statistic":float(rho),"p_value":float(pv),"effect_size":float(rho),"effect_name":"Spearman rho","effect_ci_low":ci[0],"effect_ci_high":ci[1],"pearson_r":float(pearson_r),"pearson_p_value":float(pearson_p),"assumptions":"Monotonic association primary; Pearson companion assumes linearity. Valid dates and observed ratings only; Fisher-z approximate CI; repeated customers may be dependent."})
 groups=[vals[valcodes==i] for i in (1,2,3)]; h,pv=stats.kruskal(*groups); eps=max(0,(h-3+1)/(len(vals)-3)); tests.append({"hypothesis":"H5 Segments differ in average transaction value","n":len(vals),"method":"Kruskal-Wallis test","statistic":float(h),"p_value":float(pv),"effect_size":float(eps),"effect_name":"epsilon-squared","assumptions":"Skewed transaction values; independent groups assumed, but repeat customers can violate row independence."})
 lv=user[user.loyalty_code.isin([1,2])]; tab=np.array([[((lv.loyalty_code==i)&(~lv.repeat)).sum() for i in (1,2)], [((lv.loyalty_code==i)&lv.repeat).sum() for i in (1,2)]]).T.astype(int); tests.append(chi_test("H6 Loyalty associates with repeat purchasing",tab,"One observation per customer; unknown/mixed loyalty omitted."))
 intr=dur[~inter]; interstate=dur[inter]; tw=stats.ttest_ind(interstate,intr,equal_var=False); m1,m0=interstate.mean(),intr.mean(); v1,v0=interstate.var(ddof=1),intr.var(ddof=1); n1,n0=len(interstate),len(intr); se=math.sqrt(v1/n1+v0/n0); df=(v1/n1+v0/n0)**2/((v1/n1)**2/(n1-1)+(v0/n0)**2/(n0-1)); half=stats.t.ppf(.975,df)*se; pooled=math.sqrt(((n1-1)*v1+(n0-1)*v0)/(n1+n0-2)); tests.append({"hypothesis":"H7 Interstate and intrastate delivery durations differ","n":n1+n0,"method":"Welch independent-samples t-test","statistic":float(tw.statistic),"p_value":float(tw.pvalue),"effect_size":float(m1-m0),"effect_name":"mean difference (interstate - intrastate days)","effect_ci_low":float(m1-m0-half),"effect_ci_high":float(m1-m0+half),"cohens_d":float((m1-m0)/pooled),"assumptions":f"Unequal variances allowed; intra n={n0:,}, inter n={n1:,}; repeated customers may violate row independence."})
 holm_order=sorted([(i,t["p_value"]) for i,t in enumerate(tests) if math.isfinite(t.get("p_value",math.nan))],key=lambda a:a[1]); running=0.0
 for j,(i,pval) in enumerate(holm_order):running=max(running,min(1.0,(len(holm_order)-j)*pval)); tests[i]["p_value_holm"]=running
 for t in tests:t.setdefault("p_value_holm",math.nan)
 pd.DataFrame(tests).to_csv(rd/"statistical-tests.csv",index=False)
 # Customer-level summaries and state distinct-customer counts.
 knownloy=user[user.loyalty_code.isin([1,2])]; loyalty_tab=np.array([[int(((knownloy.loyalty_code==c)&(~knownloy.repeat)).sum()),int(((knownloy.loyalty_code==c)&knownloy.repeat).sum())] for c in (1,2)])
 tests[-2]=chi_test("H6 Loyalty associates with repeat purchasing",loyalty_tab,"One observation per customer; unknown/mixed loyalty omitted.")
 # Reapply Holm after the customer-level contingency table is formed.
 holm_order=sorted([(i,t["p_value"]) for i,t in enumerate(tests) if math.isfinite(t.get("p_value",math.nan))],key=lambda a:a[1]); running=0.0
 for j,(i,pval) in enumerate(holm_order):running=max(running,min(1.0,(len(holm_order)-j)*pval)); tests[i]["p_value_holm"]=running
 for t in tests:
  sig=t.get("p_value_holm",1)<.05
  t["business_interpretation"]=("Evidence of an association at 5% family-wise level; assess effect magnitude before acting." if sig else "No statistically significant association/difference after Holm correction; estimated effect is descriptive and does not establish a business driver.")
 pd.DataFrame(tests).to_csv(rd/"statistical-tests.csv",index=False)
 # Add distinct users and historical segment measures to the segment table.
 segrows=[]
 for code,label in [(1,"BASIC"),(2,"STANDARD"),(3,"PREMIUM"),(4,"MIXED")]:
  q=user[user.dominant_segment_code==code]; spenders=q[q.historical_eligible_spend>0]
  segrows.append({"segment":label,"unique_customers":len(q),"repeat_customers":int(q.repeat.sum()),"repeat_rate":q.repeat.mean() if len(q) else math.nan,"transactions_per_customer":q.transaction_count.mean() if len(q) else math.nan,"historical_total_eligible_spend_inr":q.historical_eligible_spend.sum(),"historical_spend_per_spender_inr":spenders.historical_eligible_spend.mean() if len(spenders) else math.nan,"spend_eligible_customers":len(spenders),"spend_coverage":len(spenders)/len(q) if len(q) else math.nan})
 segusers=pd.DataFrame(segrows); segusers.to_csv(rd/"customer-segment-ltv.csv",index=False)
 def chart_bar(table,col,title,ylabel,file,rotate=0,top=None,color="#326B86"):
  f=table.copy().sort_values(col,ascending=False)
  if top:f=f.head(top)
  def draw(fig,ax):ax.bar(f.iloc[:,0].astype(str),f[col],color=color);ax.set_title(title);ax.set_ylabel(ylabel);ax.tick_params(axis="x",labelrotation=rotate);ax.grid(axis="y",alpha=.25)
  return make_chart(vd/file,draw)
 charts={}
 charts["return_category"]=chart_bar(tables["category"],"return_rate","Return rate by category","Return rate","return-rate-category.png",25)
 reason=tables["category_reason"].pivot(index="product_category_reporting",columns="return_reason_reporting",values="rows").fillna(0)
 charts["return_reasons"]=make_chart(vd/"return-reasons-category.png",lambda f,a:(reason.plot(kind="bar",stacked=True,ax=a,colormap="tab20"),a.set_title("Recorded return reasons by category"),a.set_ylabel("Returned transactions"),a.tick_params(axis="x",labelrotation=25),a.legend(title="Reason",bbox_to_anchor=(1.02,1),loc="upper left")))
 charts["return_state"]=chart_bar(state,"return_rate","Return rate by buyer state","Return rate","return-rate-state.png",25)
 charts["return_seller_rating"]=chart_bar(tables["seller_rating_band"],"return_rate","Return rate by seller rating band","Return rate","return-rate-seller-rating.png")
 charts["return_customer_rating"]=chart_bar(tables["customer_rating_band"],"return_rate","Return rate by customer rating band","Return rate","return-rate-customer-rating.png")
 charts["return_lag"]=chart_bar(tables["return_lag_band"],"rows","Returned transactions by days until return","Transactions","return-lag-bands.png")
 charts["return_payment"]=chart_bar(tables["payment"],"return_rate","Return rate by known payment mode","Return rate","return-rate-payment.png")
 charts["return_segment"]=chart_bar(tables["segment"],"return_rate","Return rate by customer segment","Return rate","return-rate-segment.png")
 charts["delivery_state"]=chart_bar(tables["state"],"average_delivery_days","Valid delivery duration by buyer state","Days","delivery-state.png",25)
 charts["delivery_seller_state"]=chart_bar(tables["seller_state"],"average_delivery_days","Valid delivery duration by seller state","Days","delivery-seller-state.png",25)
 charts["delivery_category"]=chart_bar(tables["category_delivery"],"average_delivery_days","Valid delivery duration by category","Days","delivery-category.png",25)
 charts["delivery_route"]=chart_bar(tables["route"],"average_delivery_days","Valid delivery duration by route type","Days","delivery-route.png")
 mon=tables["monsoon"]
 charts["delivery_monsoon"]=chart_bar(mon,"average_delivery_days","Valid delivery duration: June-Sept vs other months","Days","delivery-monsoon.png")
 month=tables["monthly"].sort_values("year_month")
 charts["monthly_delivery"]=make_chart(vd/"monthly-delivery.png",lambda f,a:(a.plot(month.year_month,month.average_delivery_days,marker=".",markersize=4),a.set_title("Monthly valid delivery duration"),a.set_ylabel("Days"),a.tick_params(axis="x",labelrotation=75),a.grid(alpha=.25)))
 pay=tables["payment"].copy(); unknown=count["missing_payment"]
 paydist=pd.concat([pay[["payment_mode_reporting","rows"]],pd.DataFrame([{"payment_mode_reporting":"UNKNOWN","rows":unknown}])],ignore_index=True); paydist["share_all_rows"]=paydist.rows/nrows; paydist.to_csv(rd/"payment-distribution.csv",index=False)
 charts["payment_distribution"]=chart_bar(paydist,"rows","Payment mode distribution (Unknown shows missing mode)","Transactions","payment-distribution.png",20)
 sp=tables["state_payment"].copy(); sp["share"]=sp.rows/sp.groupby("buyer_state_reporting").rows.transform("sum"); pivot=sp[sp.payment_mode_reporting!="UNKNOWN"].pivot(index="buyer_state_reporting",columns="payment_mode_reporting",values="share").fillna(0)
 charts["payment_state"]=make_chart(vd/"payment-by-state.png",lambda f,a:(pivot.plot(kind="bar",stacked=True,ax=a,colormap="Set2"),a.set_title("Known payment mix by buyer state"),a.set_ylabel("Within-state share"),a.tick_params(axis="x",labelrotation=25),a.legend(title="Mode",bbox_to_anchor=(1.02,1),loc="upper left")))
 charts["payment_segment"]=make_chart(vd/"payment-by-segment.png",lambda f,a:(tables["segment_payment"].pivot(index="customer_segment_reporting",columns="payment_mode_reporting",values="rows").fillna(0).plot(kind="bar",stacked=True,ax=a,colormap="Set2"),a.set_title("Payment mix by customer segment"),a.set_ylabel("Transactions"),a.legend(title="Mode",bbox_to_anchor=(1.02,1),loc="upper left")))
 charts["payment_device"]=make_chart(vd/"payment-by-device.png",lambda f,a:(tables["segment_device"].pivot(index="customer_segment_reporting",columns="device_type_reporting",values="rows").fillna(0).plot(kind="bar",stacked=True,ax=a,colormap="Pastel1"),a.set_title("Device mix by customer segment"),a.set_ylabel("Transactions"),a.legend(title="Device",bbox_to_anchor=(1.02,1),loc="upper left")))
 charts["revenue_state"]=chart_bar(state,"gross_eligible_value","Gross eligible value by buyer state","INR ex-GST, pre-refund","gross-value-state.png",25)
 charts["aov_state"]=chart_bar(state,"average_transaction_value","Average eligible transaction value by buyer state","INR ex-GST, pre-refund","aov-state.png",25)
 charts["state_customers"]=chart_bar(state,"unique_customers","Distinct customers by buyer state","Customers (not market penetration)","customers-state.png",25)
 charts["category_revenue"]=chart_bar(tables["category"],"gross_eligible_value","Gross eligible value by category","INR ex-GST, pre-refund","gross-value-category.png",25)
 charts["category_price"]=chart_bar(tables["category"],"average_unit_selling_price","Average valid derived selling price by category","INR per unit","unit-price-category.png",25)
 charts["category_discount"]=chart_bar(tables["category"],"average_valid_discount_pct","Average valid discount by category","Percent; invalid discounts excluded","discount-category.png",25)
 charts["category_ratings"]=chart_bar(tables["category"],"average_customer_rating","Average customer rating by category","Stars","customer-rating-category.png",25)
 charts["category_ship"]=chart_bar(tables["category"],"average_valid_shipping","Average nonnegative shipping cost by category","INR; negatives excluded","shipping-category.png",25)
 charts["category_gst"]=chart_bar(tables["category"],"average_nonnegative_gst","Average nonnegative recorded GST by category","INR; negatives excluded","gst-category.png",25)
 annual=tables["year"].copy(); annual=annual[annual.year.str.fullmatch(r"20\d{2}",na=False)].sort_values("year"); annual["yoy_growth_pct"]=annual.gross_eligible_value.pct_change(); annual.to_csv(rd/"annual-performance.csv",index=False)
 charts["annual_revenue"]=chart_bar(annual,"gross_eligible_value","Annual gross eligible value","INR ex-GST, pre-refund","annual-gross-value.png")
 charts["monthly_revenue"]=make_chart(vd/"monthly-gross-value.png",lambda f,a:(a.plot(month.year_month,month.gross_eligible_value,marker=".",markersize=4),a.set_title("Monthly gross eligible transaction value"),a.set_ylabel("INR ex-GST, pre-refund"),a.tick_params(axis="x",labelrotation=75),a.grid(alpha=.25)))
 charts["monthly_volume"]=make_chart(vd/"monthly-volume.png",lambda f,a:(a.plot(month.year_month,month.rows,marker=".",markersize=4),a.set_title("Monthly transaction volume"),a.set_ylabel("Transactions"),a.tick_params(axis="x",labelrotation=75),a.grid(alpha=.25)))
 charts["weekday"]=chart_bar(tables["weekday"],"rows","Transactions by weekday","Transactions","weekday-volume.png",20)
 charts["ltv_segment"]=chart_bar(segusers[segusers.segment.isin(["BASIC","STANDARD","PREMIUM"])],"historical_spend_per_spender_inr","Historical eligible spend per customer by segment","INR ex-GST, pre-refund","historical-spend-segment.png")
 charts["repeat_segment"]=chart_bar(segusers[segusers.segment.isin(["BASIC","STANDARD","PREMIUM"])],"repeat_rate","Customer repeat rate by segment","Share of customers with 2+ transactions","repeat-rate-segment.png")
 # H6 uses one independent row per customer, classified by a consistent observed loyalty value.
 loytab=np.array([[int(((user.loyalty_code==code)&(~user.repeat)).sum()),int(((user.loyalty_code==code)&user.repeat).sum())] for code in (1,2)])
 tests[5]=chi_test("H6 Loyalty membership associates with repeat purchasing",loytab,"One observation per customer; unknown/mixed loyalty excluded.")
 # H5 confidence intervals for average transaction value; effect CI from balanced customer-segment bootstrap.
 rng=np.random.default_rng(2026); boot=[]
 for _ in range(250):
  sample=[rng.choice(g,size=min(4000,len(g)),replace=True) for g in groups]
  hh=stats.kruskal(*sample).statistic; boot.append(max(0,(hh-3+1)/(sum(map(len,sample))-3)))
 h5ci=np.quantile(boot,[.025,.975]).tolist(); tests[4]["effect_ci_low"]=float(h5ci[0]); tests[4]["effect_ci_high"]=float(h5ci[1]); tests[4]["assumptions"]+=" Effect CI is percentile bootstrap using 4,000 resampled observations/group."
 # Holm family-wise correction across the seven planned tests.
 order=sorted([(i,t["p_value"]) for i,t in enumerate(tests) if math.isfinite(t.get("p_value",math.nan))],key=lambda x:x[1]); adj=0
 for rank,(i,pv) in enumerate(order):adj=max(adj,min(1,(len(order)-rank)*pv));tests[i]["p_value_holm"]=adj
 for t in tests:
  sig=t.get("p_value_holm",1)<.05
  t["business_interpretation"]=("Evidence of an association at 5% family-wise level; assess effect magnitude before acting." if sig else "No statistically significant association/difference after Holm correction; estimated effect is descriptive and does not establish a business driver.")
 pd.DataFrame(tests).to_csv(rd/"statistical-tests.csv",index=False)
 # Actual annual COD transaction counts, then clearly labeled hypothetical shift scenarios.
 yp=tables["year_payment"]; cy=yp[yp.payment_mode_reporting.str.upper().eq("COD")][["year","rows"]].rename(columns={"rows":"observed_cod_transactions"})
 annual=tables["year"]; annual=annual[annual.year.str.fullmatch(r"20\d{2}",na=False)].sort_values("year").copy();annual["yoy_growth_pct"]=annual.gross_eligible_value.pct_change();annual.to_csv(rd/"annual-performance.csv",index=False)
 cy=cy.merge(annual[["year","rows"]].rename(columns={"rows":"observed_transactions"}),on="year",how="right").fillna(0); scenarios=[]
 for _,r in cy.iterrows():
  for cost in (50,75,100):scenarios.append({"year":r.year,"observed_transactions":int(r.observed_transactions),"observed_cod_transactions":int(r.observed_cod_transactions),"assumed_share_shifted":.2,"assumed_saving_per_shifted_transaction_inr":cost,"scenario_savings_inr":r.observed_cod_transactions*.2*cost,"status":"Illustrative estimate; not realized historical savings"})
 avg_cod=float(cy.observed_cod_transactions.mean()) if len(cy) else 0.0
 avg_rows=int(cy.observed_transactions.mean()) if len(cy) else 0
 for cost in (50,75,100):scenarios.append({"year":"AVERAGE_ANNUAL_2022_2024","observed_transactions":avg_rows,"observed_cod_transactions":avg_cod,"assumed_share_shifted":.2,"assumed_saving_per_shifted_transaction_inr":cost,"scenario_savings_inr":avg_cod*.2*cost,"status":"Annualized estimate from observed annual mean; not realized historical savings"})
 savings=pd.DataFrame(scenarios);savings.to_csv(rd/"cod-shift-scenarios.csv",index=False)
 # Add value contribution shares and targeted diagnostics for parts D-G.
 category=tables["category"].copy(); category["gross_value_share"]=category.gross_eligible_value/category.gross_eligible_value.sum(); category.to_csv(rd/"category-performance.csv",index=False); tables["category"]=category
 upirows=tables["state_payment"]; known=upirows[upirows.payment_mode_reporting!="UNKNOWN"].groupby("buyer_state_reporting").rows.sum(); upi=upirows[upirows.payment_mode_reporting=="UPI"].set_index("buyer_state_reporting").rows
 upi_table=pd.DataFrame({"known_payment_transactions":known,"upi_transactions":upi.reindex(known.index).fillna(0)}); upi_table["upi_share_of_known_payments"]=upi_table.upi_transactions/upi_table.known_payment_transactions; upi_table.reset_index().to_csv(rd/"upi-adoption-state.csv",index=False)
 charts["seller_rating_category"]=chart_bar(tables["category"],"average_seller_rating","Average seller rating by category","Stars","seller-rating-category.png",25)
 daytable=tables["delivery_day"].copy(); daytable["sort_day"]=pd.to_numeric(daytable.delivery_day,errors="coerce"); daytable=daytable.sort_values("sort_day")
 charts["delivery_customer_rating"]=make_chart(vd/"delivery-duration-customer-rating.png",lambda f,a:(a.plot(daytable.delivery_day,daytable.average_customer_rating,marker="o"),a.set_title("Average customer rating by valid delivery duration"),a.set_xlabel("Recalculated delivery days"),a.set_ylabel("Customer rating (stars)"),a.grid(alpha=.25)))
 charts["weekend_weekday"]=chart_bar(tables["weekend"],"rows","Weekend versus weekday transaction volume","Transactions","weekend-weekday.png")
 cm=tables["category_month"].pivot(index="product_category_reporting",columns="year_month",values="rows").fillna(0).sort_index()
 def draw_category_month(fig,ax):
  ax.imshow(cm,aspect="auto",cmap="YlGnBu"); ax.set_title("Category transaction volume by month"); ax.set_ylabel("Category"); ax.set_xlabel("Year-month")
  ticks=np.arange(0,len(cm.columns),3); ax.set_xticks(ticks); ax.set_xticklabels([cm.columns[i] for i in ticks],rotation=45,ha="right"); ax.set_yticks(range(len(cm.index))); ax.set_yticklabels(cm.index)
 charts["category_seasonality"]=make_chart(vd/"category-month-volume.png",draw_category_month)
 for name,key,bins,title,xlab in [("price_sample","price_sample",40,"Product price distribution (5% deterministic sample)","INR listed price"),("quantity_sample","quantity_sample",np.arange(.5,12.5,1),"Quantity distribution (5% deterministic sample)","Units"),("session_sample","session_sample",40,"Session duration distribution (5% deterministic sample)","Minutes"),("delivery_sample","delivery_sample",np.arange(2.5,16.5,1),"Valid recalculated delivery-day distribution (5% sample)","Calendar days")]:
  values=arrs[key]
  charts[name]=make_chart(vd/f"{name.replace('_','-')}.png",lambda f,a,v=values,b=bins,t=title,x=xlab:(a.hist(v,bins=b,color="#51829A",edgecolor="white"),a.set_title(t),a.set_xlabel(x),a.set_ylabel("Sampled rows"),a.grid(axis="y",alpha=.2)))
 # Anomaly counts retain flags; price/quantity/session thresholds are descriptive thresholds.
 anomalies=pd.DataFrame([
  ("Invalid discount (<0 or >100%)",count["invalid_discount"]),("Price/discount mismatch",count["mismatch"]),("Early delivery",count["early"]),("Negative shipping",count["negative_shipping"]),("Negative refund",count["negative_refund"]),("Negative GST",count["negative_gst"]),("Refund mismatch flag (>3%)",count["refund_mismatch"]),("Product price > INR 50,000",count["price_over_50k"]),("Product price > INR 200,000",count["price_over_200k"]),("Product price > INR 500,000",count["price_over_500k"]),("Negative final price",count["negative_final_price"]),("Rating outside 1-5",count["rating_outside_range"]),("Quantity > 10",count["quantity_over_10"]),("Quantity > 100",count["quantity_over_100"]),("Valid delivery duration > 30 days",count["delivery_over_30"]),("Session > 180 minutes",count["session_over_180"]),("Session > 600 minutes",count["session_over_600"]),("Zero GST",count["zero_gst"])
 ],columns=["anomaly","count"]); anomalies["share_of_transactions"]=anomalies["count"]/nrows;anomalies.to_csv(rd/"anomaly-summary.csv",index=False)
 charts["anomalies"]=make_chart(vd/"anomaly-counts.png",lambda f,a:(a.barh(anomalies.anomaly[::-1],anomalies["count"][::-1],color="#B75B5B"),a.set_title("Observed quality flags and outlier counts"),a.set_xlabel("Transactions"),a.grid(axis="x",alpha=.25)))
 charts["category_mix_state"]=make_chart(vd/"category-mix-state.png",lambda f,a:(tables["state_category"].pivot(index="buyer_state_reporting",columns="product_category_reporting",values="rows").fillna(0).plot(kind="bar",stacked=True,ax=a,colormap="tab20"),a.set_title("Transaction category mix by buyer state"),a.set_ylabel("Transactions"),a.tick_params(axis="x",labelrotation=25),a.legend(title="Category",bbox_to_anchor=(1.02,1),loc="upper left")))
 charts["return_seasonality"]=make_chart(vd/"monthly-return-rate.png",lambda f,a:(a.plot(month.year_month,month.return_rate,marker=".",markersize=4),a.set_title("Monthly return-flag rate"),a.set_ylabel("Return rate"),a.tick_params(axis="x",labelrotation=75),a.grid(alpha=.25)))
 charts["monsoon_return"]=make_chart(vd/"monsoon-return-rate.png",lambda f,a:(a.bar(tables["monsoon"].monsoon,tables["monsoon"].return_rate,color="#658A52"),a.set_title("Return-flag rate by monsoon period"),a.set_ylabel("Return rate"),a.grid(axis="y",alpha=.25)))
 charts["weekday_value"]=chart_bar(tables["weekday"],"gross_eligible_value","Gross eligible value by transaction weekday","INR ex-GST/pre-refund","weekday-value.png",20)
 charts["monthly_aov"]=make_chart(vd/"monthly-average-transaction-value.png",lambda f,a:(a.plot(month.year_month,month.average_transaction_value,marker=".",markersize=4),a.set_title("Monthly average eligible transaction value"),a.set_ylabel("INR ex-GST/pre-refund"),a.tick_params(axis="x",labelrotation=75),a.grid(alpha=.25)))
 charts["segment_repeat"]=chart_bar(segusers[segusers.segment.isin(["BASIC","STANDARD","PREMIUM"])],"repeat_rate","Customer-level repeat rate by segment","Share with >=2 transactions","repeat-rate-segment.png")
 # Route, monthly, week-day and category visuals complement aggregate tables.
 # Scenario chart displays only the mid-case; exact low/mid/high estimates are in CSV.
 middle=savings[savings.assumed_saving_per_shifted_transaction_inr==75]
 charts["cod_savings"]=chart_bar(middle,"scenario_savings_inr","Hypothetical 20% COD shift: Rs 75 per shifted transaction","INR scenario estimate","cod-savings-scenario.png")
 charts["segment_aov"]=chart_bar(tables["segment"],"average_transaction_value","Average eligible transaction value by segment","INR ex-GST/pre-refund","aov-segment.png")
 charts["segment_returns"]=chart_bar(tables["segment"],"return_rate","Return rate by customer segment","Return rate","return-rate-segment.png")
 # Return lag cumulative percentages and H5 segment-level confidence intervals.
 aov_ci=[]
 for code,label in [(1,"BASIC"),(2,"STANDARD"),(3,"PREMIUM")]:
  x=vals[valcodes==code]; n=len(x)
  if n>1:
   mean=float(x.mean()); se=float(stats.sem(x)); half=float(stats.t.ppf(.975,n-1)*se); aov_ci.append({"segment":label,"n_valid_transaction_values":n,"mean_inr":mean,"ci95_low":mean-half,"ci95_high":mean+half})
 pd.DataFrame(aov_ci).to_csv(rd/"segment-aov-confidence-intervals.csv",index=False)
 # Return rate by payment excludes missing modes; return and order status remain distinct.
 payment_rates=tables["payment"].sort_values("return_rate",ascending=False)
 # Summary of categorical coverage and status cross-classification.
 status=tables["status"].copy();status.to_csv(rd/"order-status-summary.csv",index=False)
 # Scenario calculations use observed yearly COD counts, not an assumed COD proportion.
 findings={
  "rows":nrows,"columns":len(header),"input_bytes":input_path.stat().st_size,"unique_customers":int(len(uu)),
  "return_count":int(count["return_count"]),"return_rate":float(count["return_count"]/nrows),"return_lag":returnlag,
  "return_status_flag_true_but_status_not_returned":int(count["return_status_flag1_not_returned"]),"status_returned_but_flag_false":int(count["return_status_returned_flag0"]),
  "revenue_eligible_rows":int(count["eligible_revenue"]),"gross_eligible_value_inr_ex_gst_pre_refund":float(count["gross_value"]),"completed_status_gross_eligible_value_inr":float(count["completed_value"]),
  "valid_delivery_rows":int(count["valid_delivery"]),"early_delivery_rows":int(count["early"]),"missing_delivery_dates":int(count["missing_delivery"]),
  "missing_payment":int(count["missing_payment"]),"missing_loyalty":int(count["missing_loyalty"]),"missing_seller_rating":int(count["missing_seller_rating"]),"missing_customer_rating":int(count["missing_customer_rating"]),
  "top_two_state_value_share":float(top2),"top_states":state.head(5)[["buyer_state_reporting","gross_eligible_value","gross_value_share","average_transaction_value","unique_customers","return_rate","average_delivery_days"]].to_dict("records"),
  "categories_by_return":tables["category"].sort_values("return_rate",ascending=False)[["product_category_reporting","rows","returned","return_rate","return_rate_ci_low","return_rate_ci_high","value_coverage"]].to_dict("records"),
  "categories_by_value":tables["category"].sort_values("gross_eligible_value",ascending=False)[["product_category_reporting","gross_eligible_value","average_unit_selling_price","average_valid_discount_pct","return_rate","average_seller_rating","average_customer_rating","average_valid_shipping","average_nonnegative_gst","recorded_gst_total_including_negative","value_coverage"]].to_dict("records"),
  "annual":annual[["year","rows","gross_eligible_value","yoy_growth_pct"]].to_dict("records"),
  "payment_distribution":paydist.to_dict("records"),"payment_return_rates":payment_rates[["payment_mode_reporting","rows","return_rate","return_rate_ci_low","return_rate_ci_high"]].to_dict("records"),
  "cod_scenarios":savings.to_dict("records"),"cod_share_known_payment":float(pay.loc[pay.payment_mode_reporting=="COD","rows"].sum()/pay.rows.sum()),"upi_share_known_payment":float(pay.loc[pay.payment_mode_reporting=="UPI","rows"].sum()/pay.rows.sum()),"customer_segments":segusers.to_dict("records"),"segment_aov_ci":aov_ci,
  "status_counts":status[["order_status_reporting","rows","returned","return_rate","gross_eligible_value"]].to_dict("records"),"anomalies":anomalies.to_dict("records"),"tests":tests,
  "definitions":{"return":"return_flag_normalized True / rows; order_status analyzed separately.","value":"derived_revenue_amount = derived_final_price x quantity; valid 0-100 discount only, ex-GST and pre-refund; gross descriptive transaction value, not recognized revenue.","completed_value":"Eligible value limited to order_status COMPLETED; not net of return_flag/refunds.","AOV":"Mean eligible transaction value; invalid discount rows excluded; denominator/coverage supplied.","delivery":"Recalculated date difference only for valid, non-early delivery records; no SLA/on-time claim.","historical_LTV":"Observed cumulative eligible spend per user; ex-GST, pre-refund and not predictive.","missing":"Unknown payment included in distribution denominator; excluded from known-mode return rates; ratings never imputed."},
  "limitations":["No COGS: no profit/margin.","No promised date or SLA: no on-time rate.","No geographic distances: state comparisons are not distance estimates.","No population denominators: customer counts are not market penetration.","COD savings are hypothetical estimates, not realized savings.","Transaction-level tests may be dependent due to repeat users; H3 uses cluster-robust errors and H6 is at customer level; caveats are reported for other tests.","Holm correction is applied to H1-H7; large n can make small effects significant."],
  "charts":{k:str(Path(v).relative_to(output_dir)) for k,v in charts.items()},"tables":{k:str((rd/f"{k.replace('_','-')}.csv").relative_to(output_dir)) for k in tables}
 }
 findings["interpretations"]={
  "returns":f"Observed return-flag rate is {findings['return_rate']:.1%}; return-date lag coverage is {returnlag['lag_coverage']:.1%} of flagged returns. 30 days captures {within30:.1%} of valid return lags, so it {'does' if within30>=.8 else 'does not'} reach 80% among observed valid lags.",
  "revenue":f"Gross eligible transaction value is INR {findings['gross_eligible_value_inr_ex_gst_pre_refund']:,.0f}, ex-GST and pre-refund; {findings['revenue_eligible_rows']:,} rows have valid derived values.",
  "regional":f"Top two buyer states account for {top2:.1%} of gross eligible value, using the defined ex-GST/pre-refund metric.",
  "delivery":f"There are {count['early']:,} early delivery dates flagged; valid delivery-duration coverage is {count['valid_delivery']/nrows:.1%} of all transactions.",
 }
 (rd/"eda-results.json").write_text(json.dumps(_safe(findings),ensure_ascii=False,indent=2),encoding="utf-8")
 sample_schema=pd.read_csv(input_path,nrows=1000,keep_default_na=False)
 pd.DataFrame({"column":header,"sample_dtype":[str(sample_schema[c].dtype) for c in header],"field_origin":["original" if i<30 else "derived_or_validation" for i,_ in enumerate(header)]}).to_csv(rd/"cleaned-dataset-schema.csv",index=False)
 print(f"EDA complete: {nrows:,} rows / {len(header)} columns; {len(charts)} charts; {len(tests)} tests.",flush=True)
 return findings

def main(argv=None):
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--input",type=Path,default=DEFAULT_INPUT);parser.add_argument("--output-dir",type=Path,default=ROOT);parser.add_argument("--chunk-size",type=int,default=75000);args=parser.parse_args(argv)
 result=run_analysis(args.input,args.output_dir,args.chunk_size)
 print(json.dumps(_safe({k:v for k,v in result.items() if k not in ("charts","tables")}),ensure_ascii=False,indent=2));return 0
if __name__=="__main__":raise SystemExit(main())
