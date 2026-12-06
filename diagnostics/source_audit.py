"""Read-only, bounded provider audit; no bot startup, no signal delivery."""
import os, json, time, re, sys, datetime, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor
TODAY=datetime.datetime.now(datetime.timezone.utc).date()
UA="GOOL-source-audit/1.0"
def get(url,params=None,headers=None,fmt="json"):
    if params: url+=("?" if "?" not in url else "&")+urllib.parse.urlencode(params)
    start=time.monotonic()
    try:
        req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"application/json, text/plain, */*",**(headers or {})})
        with urllib.request.urlopen(req,timeout=10) as r:
            raw=r.read(8*1024*1024+1); code=r.status
        if len(raw)>8*1024*1024: return {"http":code,"ms":round(1000*(time.monotonic()-start)),"error":"RESPONSE_TOO_LARGE"},None
        body=raw.decode("utf-8",errors="replace")
        meta={"http":code,"ms":round(1000*(time.monotonic()-start)),"bytes":len(raw)}
        if fmt=="text":return meta,body
        try:return meta,json.loads(body)
        except ValueError:return {**meta,"error":"NOT_JSON"},None
    except urllib.error.HTTPError as e:return {"http":e.code,"ms":round(1000*(time.monotonic()-start))},None
    except Exception as e:return {"http":0,"error":type(e).__name__,"ms":round(1000*(time.monotonic()-start))},None
def fieldrows(body):
    return [dict(t.split("÷",1) for t in s.split("¬") if "÷" in t) for s in (body or "").split("~")]
def flash():
    hdr={"x-fsign":os.getenv("FLASHSCORE_FSIGN","SW9D1eZo"),"Origin":"https://www.flashscore.com","Referer":"https://www.flashscore.com/"}
    routes=[("local-global","f_1_0_3_en_1"),("global","f_1_0_0_en_1"),("2","f_1_0_3_en_1"),("46","f_1_0_3_en_1")]
    def check(route):
        host,path=route; base="https://"+host+".flashscore.ninja/2/x/feed/"
        a,b=get(base+path,headers=hdr,fmt="text")
        events=[x for x in fieldrows(b) if re.fullmatch(r"[a-zA-Z0-9]{8}",x.get("AA","")) and x.get("AE") and x.get("AF")]
        live=[x for x in events if x.get("AB")=="2"]; finished=[x for x in events if x.get("AB")=="3"]
        return {"host":host,"feed":path,**a,"events":len(events),"live":len(live),"finished":len(finished)},base,live,finished
    # Compare separate known legacy hosts; stop detail queries on authorization/rate denial.
    with ThreadPoolExecutor(max_workers=2) as p: lists=list(p.map(check,routes))
    out={"lists":[x[0] for x in lists],"unique_live":len({e["AA"] for x in lists for e in x[2]})}
    best=max(lists,key=lambda x:(len(x[2]),len(x[3])))
    if best[0]["http"]!=200:return out
    _,base,live,finished=best
    def detail(row):
        mid=row["AA"]; a,b=get(base+"df_st_1_"+mid,headers=hdr,fmt="text")
        ids={x.get("SD") for x in fieldrows(b) if "SH" in x and "SI" in x}
        return {"id":mid,"kind":"live" if row.get("AB")=="2" else "finished",**a,"stat_ids":sorted(x for x in ids if x),"xg":"432" in ids,"shots":"34" in ids,"target":"13" in ids}
    chosen=live[:4]+finished[:2]
    with ThreadPoolExecutor(max_workers=2) as p:out["details"]=list(p.map(detail,chosen))
    if finished:
        a,b=get(base+"df_sui_1_"+finished[0]["AA"],headers=hdr,fmt="text")
        out["timeline"]={**a,"has_minute_fields":bool(re.search(r"(?:IB|IBX)÷\d+",b or "")),"has_score_fields":bool(re.search(r"(?:INX|IOX)÷\d+",b or ""))}
    if live or finished:
        a,b=get(base+"df_hh_1_"+(live or finished)[0]["AA"],headers=hdr,fmt="text")
        out["history"]={**a,"rows":sum("KC" in x and "KU" in x and "KT" in x for x in fieldrows(b))}
    return out
def scores365():
    root="https://webws.365scores.com/web/"
    params={"appTypeId":5,"langId":1,"timezoneName":"Etc/UTC","sports":1}
    h={"Referer":"https://www.365scores.com/"}
    a,d=get(root+"games/",params,h); rows=(d or {}).get("games",[]) if isinstance(d,dict) else []
    football=[x for x in rows if x.get("sportId")==1]
    live=[x for x in football if x.get("statusGroup")==3]; done=[x for x in football if x.get("statusGroup")==4]
    out={"list":{**a,"all":len(rows),"football":len(football),"live":len(live),"finished":len(done)}}
    def detail(x):
        gid=x["id"]; b,s=get(root+"game/stats/",{**params,"games":gid},h)
        stat=(s or {}).get("statistics",[]) if isinstance(s,dict) else []
        names=sorted({str(k.get("name")) for k in stat if isinstance(k,dict) and k.get("name")})
        c,z=get(root+"game/",{**params,"gameId":gid},h) if b["http"] not in (401,403,429) else ({"http":0,"error":"SKIPPED_DENIAL"},None)
        game=(z or {}).get("game",{}) if isinstance(z,dict) else {}
        shots=(game.get("chartEvents") or {}).get("events") or []
        ev=game.get("events") or []
        return {"id":gid,"kind":"live" if x.get("statusGroup")==3 else "finished","stats":{**b,"rows":len(stat),"names":names[:25]},"detail":{**c,"shotmap":len(shots),"xg_shots":sum(isinstance(y,dict) and y.get("xg") is not None for y in shots),"xgot_shots":sum(isinstance(y,dict) and y.get("xgot") is not None for y in shots),"events":len(ev)}}
    with ThreadPoolExecutor(max_workers=2) as p:out["details"]=list(p.map(detail,live[:4]+done[:2]))
    return out
def fotmob(proxy=False):
    h={"Referer":"https://www.fotmob.com/"}
    root="https://www.fotmob.com/api"
    if proxy:
        root="https://football-live-api.vercel.app/api/fotmob"
        a,d=get(root+"/matches/date/"+TODAY.isoformat())
        d=(d or {}).get("data") if isinstance(d,dict) else None
    else:a,d=get(root+"/matches",{"date":TODAY.strftime("%Y%m%d")},h)
    rows=[m for lg in (d or {}).get("leagues",[]) for m in lg.get("matches",[])] if isinstance(d,dict) else []
    live=[m for m in rows if (m.get("status") or {}).get("started") and not (m.get("status") or {}).get("finished")]
    done=[m for m in rows if (m.get("status") or {}).get("finished")]
    out={"list":{**a,"matches":len(rows),"live":len(live),"finished":len(done)}}
    def detail(m):
        mid=m.get("id")
        if proxy:
            b,z=get(root+"/match/"+str(mid));z=(z or {}).get("data") if isinstance(z,dict) else None
        else:b,z=get(root+"/matchDetails",{"matchId":mid},h)
        c=(z or {}).get("content",{}) if isinstance(z,dict) else {}
        shots=(c.get("shotmap") or {}).get("shots") or []
        momentum=((c.get("momentum") or {}).get("main") or {}).get("data") or []
        return {"id":mid,"kind":"live" if m in live else "finished",**b,"stats":bool(c.get("stats")),"shotmap":len(shots),"xg_shots":sum(isinstance(x,dict) and x.get("expectedGoals") is not None for x in shots),"xgot_shots":sum(isinstance(x,dict) and x.get("expectedGoalsOnTarget") is not None for x in shots),"momentum":len(momentum),"lineup":bool(c.get("lineup"))}
    with ThreadPoolExecutor(max_workers=2) as p:out["details"]=list(p.map(detail,live[:4]+done[:2]))
    return out
def sofa():
    root="https://www.sofascore.com/api/v1/"
    h={"Referer":"https://www.sofascore.com/"}
    a,d=get(root+"sport/football/events/live",headers=h)
    live=(d or {}).get("events",[]) if isinstance(d,dict) else []
    out={"live":{**a,"events":len(live)}}
    if a["http"]!=200:return out
    b,z=get(root+"sport/football/scheduled-events/"+TODAY.isoformat(),headers=h)
    rows=(z or {}).get("events",[]) if isinstance(z,dict) else []
    done=[x for x in rows if (x.get("status") or {}).get("type")=="finished"]
    out["day"]={**b,"events":len(rows),"finished":len(done)}
    def detail(x):
        eid=x["id"]; result={"id":eid,"kind":"live" if x in live else "finished"}
        for path,key in [("statistics","statistics"),("shotmap","shotmap"),("incidents","incidents"),("graph","graphPoints")]:
            p,data=get(root+f"event/{eid}/{path}",headers=h)
            v=(data or {}).get(key,[]) if isinstance(data,dict) else []
            result[path]={**p,"rows":len(v) if isinstance(v,list) else 0,"has_xg":"expectedgoals" in json.dumps(v).lower() or '"xg"' in json.dumps(v).lower()}
            if p["http"] in (401,403,429):break
        return result
    with ThreadPoolExecutor(max_workers=2) as p:out["details"]=list(p.map(detail,live[:3]+done[:2]))
    return out
def soccerstats():
    def detail(slug):
        a,b=get("https://www.soccerstats.com/timing.asp",{"league":slug},fmt="text")
        text=re.sub(r"<[^>]+>"," ",b or "").replace("&nbsp;"," ")
        segs={}
        for seg in ("0-15","16-30","31-45","46-60","61-75","76-90"):
            m=re.search(rf"\b{seg}\b\s+(?:\d+\s+)?(\d{{1,2}}(?:\.\d+)?)%",text,re.I) or re.search(rf"\b{seg}\b[\s\S]{{0,80}}?(\d{{1,2}}(?:\.\d+)?)%",text,re.I)
            if m:segs[seg]=float(m.group(1))
        return {"league":slug,**a,"legacy_segments":segs,"sum_pct":round(sum(segs.values()),2)}
    with ThreadPoolExecutor(max_workers=2) as p:return {"leagues":list(p.map(detail,["england","germany","spain"]))}
def goal():
    key=os.getenv("GOAL_API_KEY","").strip()
    if not key:return {"status":"NO_CONFIGURED_KEY"}
    root="https://api.goal-api.com/v1"; h={"Authorization":"Bearer "+key}
    a,d=get(root+"/fixtures/live",headers=h)
    rows=(d or {}).get("data",[]) if isinstance(d,dict) else []
    if not isinstance(rows,list):rows=[]
    out={"list":{**a,"matches":len(rows)}}
    def detail(row):
        fid=row.get("id") or row.get("fixtureId") or row.get("matchId")
        if not fid:return {"error":"NO_ID"}
        b,z=get(root+f"/fixtures/{fid}/statistics",headers=h)
        stats=((((z or {}).get("data") or {}).get("match") or {}).get("fullTime") or []) if isinstance(z,dict) else []
        return {"id":fid,**b,"rows":len(stats),"types":sorted({str(x.get("type")) for x in stats if isinstance(x,dict)})[:25]}
    out["details"]=[detail(x) for x in rows[:3]]
    return out
def safe(fn):
    try:return fn()
    except Exception as e:return {"error":type(e).__name__}

def fotmob_legacy():
    h={"Referer":"https://www.fotmob.com/"}
    root="https://www.fotmob.com/api/data"
    a,d=get(root+"/matches",{"date":TODAY.strftime("%Y%m%d")},h)
    rows=[m for lg in (d or {}).get("leagues",[]) for m in lg.get("matches",[])] if isinstance(d,dict) else []
    live=[m for m in rows if (m.get("status") or {}).get("started") and not (m.get("status") or {}).get("finished")]
    done=[m for m in rows if (m.get("status") or {}).get("finished")]
    out={"list":{**a,"matches":len(rows),"live":len(live),"finished":len(done)}}
    for m in live[:3]+done[:2]:
        b,z=get(root+"/matchDetails",{"matchId":m.get("id")},h)
        c=(z or {}).get("content",{}) if isinstance(z,dict) else {}
        shots=(c.get("shotmap") or {}).get("shots") or []
        momentum=((c.get("momentum") or {}).get("main") or {}).get("data") or []
        out.setdefault("details",[]).append({"id":m.get("id"),**b,"stats":bool(c.get("stats")),"shotmap":len(shots),"xg_shots":sum(isinstance(x,dict) and x.get("expectedGoals") is not None for x in shots),"momentum":len(momentum)})
        if b["http"] in (401,403,429):break
    return out
tasks={"FotMob_legacy":fotmob_legacy}
results={k:safe(v) for k,v in tasks.items()}
for k,v in results.items(): print("AUDIT "+k+" "+json.dumps(v,ensure_ascii=False),flush=True)
with open("source-audit-results.json","w",encoding="utf-8") as f:json.dump({"at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"sources":results},f,ensure_ascii=False,indent=2)
