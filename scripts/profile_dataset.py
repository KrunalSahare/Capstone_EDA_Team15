"""Memory-bounded, read-only CSV profiling for the capstone source dataset."""
from __future__ import annotations
import argparse
import csv
import json
import sqlite3
import tempfile
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
DEFAULT_INPUT=ROOT/'data/raw/ecommerce-transactions-raw.csv'
NUMERIC=['product_price','discount_percent','final_price','quantity','delivery_days','seller_rating','customer_rating','gst_amount','shipping_cost','refund_amount','session_duration_min']
DATES=['transaction_date','delivery_date','return_date']
def profile(input_path:Path,output_path:Path,chunk_size:int=100000)->dict:
 if chunk_size<1: raise ValueError('chunk_size must be positive')
 if not input_path.is_file(): raise FileNotFoundError(input_path)
 with input_path.open(encoding='utf-8-sig',newline='') as f: columns=next(csv.reader(f))
 missing={c:0 for c in columns}; nonblank={c:0 for c in columns}; num_invalid={c:0 for c in NUMERIC if c in columns}; num_min={c:None for c in num_invalid}; num_max={c:None for c in num_invalid}; cat=Counter(); date_invalid={c:0 for c in DATES if c in columns}; early_delivery=0; counts=Counter(); hash_matches=0; hash_mismatches=0
 with tempfile.TemporaryDirectory(prefix='ecommerce-profile-') as tmp:
  con=sqlite3.connect(str(Path(tmp)/'ids.sqlite'))
  con.execute('CREATE TABLE seen (transaction_id TEXT PRIMARY KEY, row_hash INTEGER NOT NULL)')
  for chunk in pd.read_csv(input_path,dtype='string',keep_default_na=False,chunksize=chunk_size):
   counts['rows']+=len(chunk)
   for col in columns:
    blanks=chunk[col].str.strip().eq('')
    missing[col]+=int(blanks.sum()); nonblank[col]+=int((~blanks).sum())
   if 'transaction_id' in chunk:
    ids=chunk.transaction_id.astype(str).tolist(); hashes=pd.util.hash_pandas_object(chunk,index=False).to_numpy(dtype=np.uint64).view(np.int64)
    for tid,h in zip(ids,hashes):
     if not tid.strip(): counts['blank_transaction_ids']+=1; continue
     try: con.execute('INSERT INTO seen VALUES (?,?)',(tid,int(h))); counts['distinct_transaction_ids']+=1
     except sqlite3.IntegrityError:
      counts['duplicate_transaction_id_rows']+=1
      prior=con.execute('SELECT row_hash FROM seen WHERE transaction_id=?',(tid,)).fetchone()[0]
      if prior==int(h): hash_matches+=1
      else: hash_mismatches+=1
   for col in NUMERIC:
    if col not in chunk: continue
    raw=chunk[col].str.strip(); parsed=pd.to_numeric(raw.where(raw.ne('')),errors='coerce'); nonempty=raw.ne('')
    num_invalid[col]+=int((nonempty&parsed.isna()).sum())
    if parsed.notna().any():
     lo=float(parsed.min()); hi=float(parsed.max()); num_min[col]=lo if num_min[col] is None else min(num_min[col],lo); num_max[col]=hi if num_max[col] is None else max(num_max[col],hi)
   for col in DATES:
    if col not in chunk: continue
    raw=chunk[col].str.strip(); nonempty=raw.ne(''); parsed=pd.to_datetime(raw.where(nonempty),format='mixed',errors='coerce')
    date_invalid[col]+=int((nonempty&parsed.isna()).sum())
   if 'product_category' in chunk: cat.update(chunk.product_category.str.strip().str.upper().replace('', 'MISSING').value_counts().to_dict())
   if {'transaction_date','delivery_date'}.issubset(chunk.columns):
    tx=pd.to_datetime(chunk.transaction_date,format='mixed',errors='coerce'); delivery=pd.to_datetime(chunk.delivery_date,format='mixed',errors='coerce'); early_delivery+=int((tx.notna()&delivery.notna()&delivery.lt(tx)).sum())
   for col,fn in [('discount_negative',lambda d:pd.to_numeric(d.get('discount_percent'),errors='coerce').lt(0)),('discount_over_100',lambda d:pd.to_numeric(d.get('discount_percent'),errors='coerce').gt(100)),('negative_final_price',lambda d:pd.to_numeric(d.get('final_price'),errors='coerce').lt(0)),('negative_shipping',lambda d:pd.to_numeric(d.get('shipping_cost'),errors='coerce').lt(0)),('negative_refund',lambda d:pd.to_numeric(d.get('refund_amount'),errors='coerce').lt(0))]:
    if col in ('discount_negative','discount_over_100') and 'discount_percent' not in chunk: continue
    if col=='negative_final_price' and 'final_price' not in chunk: continue
    if col=='negative_shipping' and 'shipping_cost' not in chunk: continue
    if col=='negative_refund' and 'refund_amount' not in chunk: continue
    counts[col]+=int(fn(chunk).fillna(False).sum())
   if counts['rows']%500000==0: print(f"Profiled {counts['rows']:,} rows",flush=True)
  con.commit(); con.close()
 result={'input':str(input_path),'file_bytes':input_path.stat().st_size,'rows':counts['rows'],'column_count':len(columns),'columns':columns,'missing_blank_counts':missing,'missing_blank_percent':{k:(v/counts['rows']*100 if counts['rows'] else 0) for k,v in missing.items()},'numeric_parse_invalid_counts':num_invalid,'numeric_ranges':{k:{'min':num_min[k],'max':num_max[k]} for k in num_min},'date_parse_invalid_counts':date_invalid,'duplicate_transaction_id_rows':counts['duplicate_transaction_id_rows'],'distinct_nonblank_transaction_ids':counts['distinct_transaction_ids'],'blank_transaction_ids':counts['blank_transaction_ids'],'duplicate_id_rows_with_identical_64bit_row_hash':hash_matches,'duplicate_id_rows_with_different_row_hash':hash_mismatches,'duplicate_hash_note':'64-bit pandas row hashes are a screening aid, not collision-proof byte-level equality; use the historical profile for exact full-row duplicate verification.','early_delivery_dates':early_delivery,'category_counts':dict(cat.most_common(50)),'checks':{k:int(counts[k]) for k in ['discount_negative','discount_over_100','negative_final_price','negative_shipping','negative_refund']},'method':'Pandas chunked scan; SQLite disk-backed transaction-ID uniqueness tracking; source CSV opened read-only.'}
 output_path.parent.mkdir(parents=True,exist_ok=True); output_path.write_text(json.dumps(result,indent=2),encoding='utf-8'); return result
def main()->None:
 p=argparse.ArgumentParser(description=__doc__); p.add_argument('--input',type=Path,default=DEFAULT_INPUT); p.add_argument('--output',type=Path,default=ROOT/'reports/data-profile-summary.json'); p.add_argument('--chunk-size',type=int,default=100000); a=p.parse_args(); result=profile(a.input,a.output,a.chunk_size); print(f"Profiled {result['rows']:,} rows x {result['column_count']} columns; wrote {a.output}")
if __name__=='__main__': main()
