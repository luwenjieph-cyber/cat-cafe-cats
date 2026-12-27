"""Monthly Cat Café art contest. Issues supply data only; review is a maintainer action."""
import hashlib
import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import re
import urllib.error
from zoneinfo import ZoneInfo

from catalog import REPO, call
from submissions import classify, download, preview, submission

ZONE = ZoneInfo("Pacific/Auckland")
FIRST = "2026-12"
BASE = "https://github.com/" + REPO
NAME = re.compile(r"\[PET\] ([a-zA-Z0-9À-ÖØ-öø-ÿ一-鿿][a-zA-Z0-9À-ÖØ-öø-ÿ一-鿿 -]{0,13})")
PRICE = 30

def stamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

def month(instant):
    return instant.astimezone(ZONE).strftime("%Y-%m")

def period_start(key):
    return datetime.strptime(key,"%Y-%m").replace(tzinfo=ZONE)

def period_end(key):
    d=period_start(key)
    return d.replace(year=d.year+int(d.month==12),month=d.month%12+1)

def entry(issue):
    user=issue.get("user") or {}
    if issue.get("pull_request") or user.get("type")!="User" or not user.get("id") or issue.get("state")!="open":
        return None
    title=NAME.fullmatch((issue.get("title") or "").strip())
    body=(issue.get("body") or "").strip()
    if not title or len(body)>6000:
        return None
    url=submission(body)
    if url is None:
        return None
    key=month(stamp(issue["created_at"]))
    if key<FIRST:
        return None
    name=title[1].strip()
    ticket=hashlib.sha256((str(user["id"])+"|"+name+"|"+body).encode()).hexdigest()
    return dict(issue=issue["number"],owner=user["id"],month=key,name=name,url=url,ticket=ticket)

def votes(art, reactions):
    start=period_start(art["month"])
    end=period_end(art["month"])
    voters=set()
    for r in reactions:
        u=r.get("user") or {}
        if (r["content"]=="+1" and u.get("type")=="User" and u.get("id") and u["id"]!=art["owner"]
                and start<=stamp(r["created_at"])<end):
            voters.add(u["id"])
    return len(voters)

def ranking(arts,reactions):
    owners=set()
    rows=[]
    for art in sorted(arts,key=lambda x:x["issue"]):
        if art["owner"] in owners:
            continue
        owners.add(art["owner"])
        n=votes(art,reactions(art["issue"]))
        rows.append(dict(issue=art["issue"],name=art["name"],ticket=art["ticket"],kind=art["kind"],votes=n,status="pending"))
    return sorted(rows,key=lambda x:(-x["votes"],x["issue"]))

def update(doc,issues,now,reactions,inspect=classify):
    active=month(now)
    cached={(r["issue"],r["ticket"]):r.get("kind") for rows in [doc["live"],*doc["months"].values()] for r in rows}
    valid={}
    for a in map(entry,issues):
        if not a: continue
        previous=cached.get((a["issue"],a["ticket"]))
        if a["month"] < doc["current"] and not previous and a["month"] not in doc["months"]:
            continue
        try:
            a["kind"]=previous or (inspect(a["url"]) if a["url"] else "idea")
        except urllib.error.HTTPError as exc:
            if exc.code not in (404,410): raise
            continue
        except (ValueError,OverflowError):
            continue
        valid[a["issue"]]=a
    batches={}
    for a in valid.values():
        if a["month"]<=active:
            batches.setdefault(a["month"],[]).append(a)
    history=doc["months"]
    # After the first post-deadline snapshot the vote totals never move.
    for key,items in batches.items():
        if key<active and key not in history and key>=doc["current"]:
            batch=ranking(items,reactions)
            for row in batch:
                if not row["votes"]: row["status"]="no-votes"
            history[key]=batch
    doc["current"]=active
    doc["live"]=ranking(batches.get(active,[]),reactions)
    for key,rows in history.items():
        for row in rows:
            src=valid.get(row["issue"])
            if row["status"] in ("pending","selected","approved") and (not src or src["ticket"]!=row["ticket"]):
                row["status"]="withdrawn"
                row["name"]=""
        close_round(rows)
    return valid

def close_round(rows):
    approved=[r for r in rows if r["status"] in ("selected","approved")]
    for rank,row in enumerate(approved,1):
        row["rank"]=rank
    if len(approved)>=3:
        for row in rows:
            if row["status"]=="pending": row["status"]="reserve"

def review(doc,valid,number,decision,convert,final_url=""):
    if decision not in ("approve","reject","publish"): raise ValueError("Unknown decision")
    for key,rows in doc["months"].items():
        if decision=="publish":
            row=next((r for r in rows if r["issue"]==number and r["status"]=="selected"),None)
            if not final_url: raise ValueError("Supply reviewed transparent PNG")
        else:
            row=next((r for r in rows if r["status"]=="pending"),None)
        if not row or row["issue"]!=number: continue
        src=valid.get(number)
        if not src or src["ticket"]!=row["ticket"]: raise ValueError("Submission changed")
        if decision=="approve" and not final_url and src["kind"]!="PNG":
            row["status"]="selected"
        elif decision in ("approve","publish"):
            digest=convert(dict(src,url=final_url or src["url"]))
            for other in doc["months"].values():
                if any(x.get("digest")==digest for x in other):
                    raise ValueError("Duplicate image. Review and reject if appropriate.")
            row["digest"]=digest
            row["status"]="approved"
        else:
            row["status"]="rejected"
        close_round(rows)
        return
    raise ValueError("Choose the next pending issue from a completed month on BOARD.md")

def pool(doc):
    rounds=[]
    for key,rows in sorted(doc["months"].items(),reverse=True):
        winners=[{k:r[k] for k in ("issue","rank","votes","name","digest")} for r in rows if r["status"]=="approved"]
        if winners: rounds.append(dict(period=key,winners=winners))
    return dict(version=1,rounds=rounds)

def board(doc):
    lines=["# Cat Café · Monthly picks / 月度榜单 / Clasificación", "",
           "[Submit · 投稿 · Participar]("+BASE+"/issues/new?template=original-pet.yml) · [Rules · 规则 · Reglas](README.md) · [Pet pool · 宠物池 · Colección](pool.json)","",
           "Pacific/Auckland · 👍 on the original issue · 图或创意均可，入选后备齐游戏图再上架 · Ideas o dibujos.",""]
    for key,rows in [(doc["current"],doc["live"])]+sorted(doc["months"].items(),reverse=True):
        live=key==doc["current"]
        lines+=["## "+key+(" · Live / 暂定 / Provisional" if live else " · Final votes / 已结票 / Votos cerrados"),""]
        if not rows:
            lines+=["No valid entries yet. 暂无有效投稿。 Aún no hay propuestas válidas.",""]
            continue
        lines+=["|#|Design / 作品 / Diseño|👍|Status / 状态 / Estado|","|---:|---|---:|---|"]
        next_review=True
        for idx,r in enumerate(rows,1):
            status=r["status"]
            if live: status="Voting · 投票中 · Votación"
            elif status=="pending" and next_review:
                status="**Review next · 下一件待审 · Revisar**"; next_review=False
            elif status=="selected": status="🏆 "+str(r["rank"])+" · Art pending / 入选待制图 / Falta ilustración"
            elif status=="approved": status="🏆 "+str(r["rank"])+" · [PNG](pets/"+str(r["issue"])+".png)"
            else: status={"pending":"Waiting · 候审 · En espera","withdrawn":"Withdrawn · 撤回 · Retirado",
                         "reserve":"Reserve · 候补 · Reserva","no-votes":"No votes · 无票 · Sin votos",
                         "rejected":"Not selected · 未通过 · No elegido"}[status]
            label="[#"+str(r["issue"])+" "+r["name"]+"]("+BASE+"/issues/"+str(r["issue"])+")"
            label+=" · "+("Idea / 创意" if r.get("kind")=="idea" else r.get("kind","PNG").split("-")[0])
            if r["status"]=="withdrawn": label="#"+str(r["issue"])
            lines.append("|"+str(idx)+"|"+label+"|"+str(r["votes"])+"|"+status+"|")
        lines+=[""]
    return "\n".join(lines).rstrip()+"\n"

def convert_png(raw):
    # Only this normalized single-frame PNG is distributed. Drop text and other metadata.
    from PIL import Image
    if len(raw)>2*1024*1024 or not raw.startswith(b"\x89PNG\r\n\x1a\n"): raise ValueError("Expected PNG, max 2 MiB")
    with Image.open(io.BytesIO(raw),formats=["PNG"]) as im:
        if im.n_frames!=1 or min(im.size)<64 or max(im.size)>1024: raise ValueError("Expected 64-1024 px static PNG")
        rgba=im.convert("RGBA")
        alpha=rgba.getchannel("A")
        if alpha.getextrema()[0]!=0 or alpha.getextrema()[1]<150: raise ValueError("Use a transparent background")
        rgba=rgba.crop(alpha.getbbox())
        rgba.thumbnail((180,180), Image.Resampling.LANCZOS)
        out=Image.new("RGBA",(192,192))
        out.alpha_composite(rgba,((192-rgba.width)//2,(192-rgba.height)//2))
        buf=io.BytesIO();out.save(buf,format="PNG")
        return buf.getvalue()

def prepare(art):
    raw=download(art["url"])
    if preview(raw)!="PNG": raise ValueError("Reviewed transparent PNG required")
    data=convert_png(raw)
    dest=Path("pets"); dest.mkdir(exist_ok=True)
    (dest/(str(art["issue"])+".png")).write_bytes(data)
    return hashlib.sha256(data).hexdigest()

def pages(path):
    for page in range(1,102):
        batch=call(path+"&per_page=100&page="+str(page))
        yield from batch
        if len(batch)<100: return
    raise RuntimeError("Capacity limit reached")

def save(path,obj):
    text=json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+"\n"
    if len(text.encode())>900000: raise ValueError("Review catalogue capacity")
    Path(path).write_text(text,encoding="utf-8",newline="\n")

def run():
    if os.getenv("GITHUB_REPOSITORY")!=REPO or os.getenv("GITHUB_REF")!="refs/heads/main":
        raise SystemExit("Run on the main branch of the catalogue only")
    now=datetime.now(timezone.utc)
    doc=json.loads(Path("standings.json").read_text(encoding="utf-8"))
    issues=pages("/issues?state=open&sort=created&direction=asc")
    valid=update(doc,issues,now,lambda n:pages(f"/issues/{n}/reactions?content=%2B1"))
    decision=os.getenv("DECISION") or "refresh"
    if decision not in ("refresh","notify"):
        if os.getenv("GITHUB_EVENT_NAME")!="workflow_dispatch": raise ValueError("Manual review only")
        review(doc,valid,int(os.environ["ISSUE_NUMBER"]),decision,prepare,os.getenv("FINAL_PNG","").strip())
    published=pool(doc)
    wanted={str(w["issue"])+".png" for b in published["rounds"] for w in b["winners"]}
    for old in Path("pets").glob("*.png"):
        if old.stem.isdigit() and old.name not in wanted: old.unlink()
    save("standings.json",doc); save("pool.json",published)
    Path("BOARD.md").write_text(board(doc),encoding="utf-8",newline="\n")

if __name__=="__main__": run()
