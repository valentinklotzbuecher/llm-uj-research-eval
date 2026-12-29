"""Combine the three GPT-6.3 Astra runs (60 papers) and compare with GPT-5 Pro and human ratings. Run from the repo root."""
import json,pandas as pd,numpy as np,pathlib
import glob,shutil
srcs=sorted(glob.glob("results/20261224_gpt-6.3-astra_modular_v2_*/json/*.response.json")); srcs=[s for s in srcs if "60paper" not in s]
F={pathlib.Path(s).name[:-14]:s for s in srcs}; assert len(F)==len(srcs)
ps=sorted(F); run=pathlib.Path("results/20261224_gpt-6.3-astra_modular_v2_60paper"); run.mkdir(exist_ok=True); print(len(ps),"papers")
PM="overall claims_evidence methods advancing_knowledge logic_communication open_science global_relevance".split()
M=[];T=[];A=[];cost=0
for p in ps:
    d=json.load(open(F[p])); u=d["usage"]; cw=u["input_tokens_details"].get("cache_write_tokens",0); ca=u["input_tokens_details"]["cached_tokens"]
    cost+=(cw*10+ca*.4+(u["input_tokens"]-cw-ca)*8+u["output_tokens"]*40)/1e6
    assert d["model"]=="gpt-6.3-astra" and d["reasoning"]["effort"]=="high"
    j=json.loads([c["text"] for o in d["output"] if o["type"]=="message" for c in o["content"] if "text" in c][0]); A.append((p,j["assessment_summary"],d["model"])); m=j["metrics"]
    for k in PM: v=m[k]; assert v["lower_bound"]<v["midpoint"]<v["upper_bound"]; M.append((p,k,v["midpoint"],v["lower_bound"],v["upper_bound"],d["model"]))
    for k in("tier_should","tier_will"): v=m[k]; assert v["ci_lower"]<v["score"]<v["ci_upper"],(p,k,v); T.append((p,k,v["score"],v["ci_lower"],v["ci_upper"],d["model"]))
m=pd.DataFrame(M,columns="paper metric midpoint lower_bound upper_bound model".split()); t=pd.DataFrame(T,columns="paper metric score ci_lower ci_upper model".split())
m.to_csv(run/"metrics_long.csv",index=False); t.to_csv(run/"tiers_long.csv",index=False)
C=pd.concat([m.assign(scale="percentile"),t.set_axis(m.columns,axis=1).assign(scale="tier")]); C.to_csv(run/"combined_long.csv",index=False)
pd.DataFrame(A,columns=["paper","assessment_summary","model"]).to_csv(run/"assessment_summaries.csv",index=False)
print("cost",round(cost,2),"rows",len(C),"dups",C.duplicated(["paper","metric"]).sum())
R=pd.read_csv("data/rsx_evalr_rating.csv"); mp=pd.read_csv("data/UJ_map.csv",sep=";"); mp["paper"]=mp.paper.str.replace(" ","_")
R=R.merge(mp,on="research"); R=R[R.paper.isin(ps)].dropna(subset=["middle_rating"])
print("human dup rows",R.duplicated(["paper","evaluator","criteria"]).sum()); print(sorted(R.criteria.unique()))
cm=dict(overall="overall",claims="claims_evidence",methods="methods",adv_knowledge="advancing_knowledge",logic_comms="logic_communication",open_sci="open_science",gp_relevance="global_relevance",merits_journal="tier_should",journal_predict="tier_will")
R["metric"]=R.criteria.map(cm); R=R.dropna(subset=["metric"]); H=R.groupby(["paper","metric"]).middle_rating.agg(["mean","count","min","max"])
o=pd.read_csv("results/gpt5_pro_updated_jan2026/combined_long.csv")
X=H.join(C.set_index(["paper","metric"])[["midpoint","lower_bound","upper_bound"]].add_prefix("A_")).join(o.set_index(["paper","metric"])[["midpoint","lower_bound","upper_bound"]].add_prefix("G_")).reset_index()
print("human count dist",X[X.metric=="overall"]["count"].value_counts().to_dict())
v=X[X.metric=="overall"].sort_values("mean"); v["lowhalf"]=v["mean"]<v["mean"].median()
print(v[["paper","mean","A_midpoint","G_midpoint"]].to_string())
for n,g in v.groupby("lowhalf"): print("low half" if n else "high half",len(g),"MAE A",abs(g.A_midpoint-g["mean"]).mean(),"G",abs(g.G_midpoint-g["mean"]).mean(),"bias",(g.A_midpoint-g["mean"]).mean(),(g.G_midpoint-g["mean"]).mean())
rows=[]
for k in PM+["tier_should","tier_will"]:
    g=X[X.metric==k]; two=g[g["count"]==2]
    f=lambda c:[abs(g[c]-g["mean"]).mean(),(g[c]-g["mean"]).mean(),g[c].corr(g["mean"],method="spearman"),((g[c[0]+"_lower_bound"]<=g["mean"])&(g["mean"]<=g[c[0]+"_upper_bound"])).mean()]
    rows.append([k,len(g)]+f("A_midpoint")+f("G_midpoint")+[(two["max"]-two["min"]).mean()])
print(pd.DataFrame(rows,columns="metric n A_mae A_bias A_rho A_cov G_mae G_bias G_rho G_cov hum_gap".split()).round(2).to_string())
q=X[X.metric.isin(PM)]; D=(abs(q.A_midpoint-q["mean"])-abs(q.G_midpoint-q["mean"])).groupby(q.paper).mean(); rng=np.random.default_rng(1)
b=rng.choice(D.values,(20000,len(D))).mean(1); print("all pct MAE A,G",abs(q.A_midpoint-q["mean"]).mean(),abs(q.G_midpoint-q["mean"]).mean(),"diff CI",np.percentile(b,[2.5,97.5]))
ov=X[X.metric=="overall"]; dv=(abs(ov.A_midpoint-ov["mean"])-abs(ov.G_midpoint-ov["mean"])).values; print("overall diff",dv.mean(),np.percentile(rng.choice(dv,(20000,len(dv))).mean(1),[2.5,97.5]))
b0=ov["mean"]; print("baseline: always guess sample mean MAE",abs(b0-b0.mean()).mean(),"A sd",ov.A_midpoint.std(),"G sd",ov.G_midpoint.std(),"H sd",b0.std())
for ex in [["Bettle_2023"]]:
    z=ov[~ov.paper.isin(ex)]; print("w/o",ex,"rho",z.A_midpoint.corr(z["mean"],method="spearman"),z.G_midpoint.corr(z["mean"],method="spearman"),"mae",abs(z.A_midpoint-z["mean"]).mean(),abs(z.G_midpoint-z["mean"]).mean())

z=X[X.metric=="overall"].reset_index(drop=True); rs=[]
sp=lambda x,y:x.corr(y,method="spearman")
for _ in range(4000):
    s=z.iloc[rng.integers(0,len(z),len(z))]; rs.append((sp(s.A_midpoint,s["mean"]),sp(s.G_midpoint,s["mean"])))
rs=np.array(rs); print("rho CI A",np.nanpercentile(rs[:,0],[2.5,97.5]),"G",np.nanpercentile(rs[:,1],[2.5,97.5]),"A-G",np.nanpercentile(rs[:,0]-rs[:,1],[2.5,97.5]))
for c in "AG": e=z[c+"_midpoint"]-z["mean"]; print(c,"MAE after removing mean bias",abs(e-e.mean()).mean())
print("A vs G rho overall",ov.A_midpoint.corr(ov.G_midpoint,method="spearman"),"words",np.mean([len(a[1].split()) for a in A]))
