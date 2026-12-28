#!/usr/bin/env python3
"""Project only information already visible in the static public profile.

Runs after the existing weekly update and before publishing the Pages artifact.
No spreadsheet, private CV file, model training dataset, or API credential read.
"""
from pathlib import Path
from lxml import html, etree
import argparse, datetime as dt, hashlib, json, re
from urllib.parse import urlparse
PROFILE_ORIGIN="https://ernestobatistasanchez.github.io"
SECTIONS={"research","teaching","impact","about","contact"}
SELECT=lambda c: 'contains(concat(" ",normalize-space(@class)," ")," '+c+' ")'
def elements(node, c): return node.xpath('.//*['+SELECT(c)+']')
def text(node):
    if node is None:return ""
    return " ".join(node.text_content().split())
def first(node,c):
    a=elements(node,c);return a[0] if a else None
def val(node,c):return text(first(node,c))
def heading(node, name):
    return next((e.getparent() for e in node.xpath(".//h3|.//h4") if text(e)==name),None)
def rows(node):return elements(node,"b-row") if node is not None else []
def safe_web_link(url):
    u=urlparse(url or '')
    # The citation always links to the actual profile anchor. External links
    # are not needed to answer questions and are intentionally not copied.
    return bool(u.scheme=="https" and u.hostname and not u.username and not u.password)
def endpoint_from(config):
    if not config or not config.is_file():return ""
    o=json.loads(config.read_text(encoding="utf-8"))
    if set(o)!={"endpoint"}:raise ValueError("Config may contain only the public endpoint")
    v=o["endpoint"]
    if v=="":return ""
    u=urlparse(v)
    if not re.fullmatch(r"https://[a-z0-9-]+(?:\.[a-z0-9-]+)+\.workers\.dev/ask",v) or not u.hostname or u.scheme!="https" or u.path!="/ask" or u.query or u.fragment:
        raise ValueError("Endpoint must be the exact HTTPS Workers.dev URL with /ask")
    return v
def add_id(element, key):
    # Source anchor deterministically follows the rendered content. Existing
    # meaningful IDs are retained for top-level sections, otherwise add ours.
    if element.get("id") and not element.get("id").startswith("xio-source-"):
        return element.get("id")
    element.set("id","xio-source-"+hashlib.sha256(key.encode()).hexdigest()[:16])
    return element.get("id")
def build(site, config):
    p=site/"index.html"; raw=p.read_bytes()
    source=html.fromstring(raw,parser=html.HTMLParser(encoding="UTF-8",no_network=True))
    records=[]; used=set()
    def add(section, title, el, description=None, kind="general"):
        if el is None:return
        title=" ".join(title.split())[:180]
        body=" ".join((description if description is not None else text(el)).split())[:1900]
        if len(title)<2 or len(body)<5:return
        # The answer engine must never ingest secret credentials or private IDs.
        if re.search(r'OPENAI_API_KEY|-----BEGIN PRIVATE KEY|sk-[A-Za-z0-9_-]{18,}|docs\.google\.com/spreadsheets|_w_[a-f0-9]{20,}',body,re.I):
            raise ValueError("Unexpected private data in public projection")
        # Never pass personalized question histories or scripts to an AI model.
        if len(records)>=350:raise ValueError("Public profile source limit exceeded")
        key="|".join((section,kind,title,body))
        record_id=hashlib.sha256(key.encode()).hexdigest()[:16]
        if record_id in used:return
        used.add(record_id)
        anchor=add_id(el,key)
        records.append({"id":record_id,"section":section,"kind":kind,"title":title,"text":body,"url":PROFILE_ORIGIN+"/#"+anchor})
    def add_rows(section, node, kind, *, public_student_titles_only=False):
        for el in rows(node):
            title=val(el,"b-row-title").removesuffix(" ↗")
            # Thesis topics/level are sufficient for Xiomara. Omit student
            # identity metadata and individual grade data from AI projection.
            if public_student_titles_only:
                grade=val(el,"grade-badge")
                body=title+((" — "+grade) if grade.lower() in {"phd","undergraduate","postgraduate","master","masters","doctoral","doctorate"} else "")
            else:
                body=" — ".join(v for v in [title,val(el,"b-row-meta"),val(el,"pub-badge"),val(el,"b-amount")] if v)
            add(section,title,el,body,kind)
    r=source.xpath('//*[@id="panel-research"]')[0]
    t=source.xpath('//*[@id="panel-teaching"]')[0]
    i=source.xpath('//*[@id="panel-impact"]')[0]
    a=source.xpath('//*[@id="about"]')[0]
    c=source.xpath('//*[@id="contact"]')[0]
    profile=first(source,"b-profile")
    name=val(profile,"b-profile-name")
    if "Ernesto Batista" not in name:raise ValueError("Unexpected profile identity")
    add("about",name,profile," — ".join(v for v in [name,val(profile,"b-profile-role"),val(profile,"b-profile-aff"),val(source,"b-hero-lead")] if v),"profile")
    add("about","About Ernesto",a," ".join(v for v in [val(a,"b-about-statement"),val(a,"b-about-body")] if v),"biography")
    for h in ("Education","Academic posts"):
        root=heading(a,h)
        if root is not None:
            for el in elements(root,"b-tl-item"):
                title=val(el,"b-tl-title")
                add("about",title,el,text(el),h.lower())
    for sec,node in [("research",r),("teaching",t),("impact",i)]:
        for el in elements(node,"b-stat"):
            add(sec,val(el,"b-stat-l"),el," — ".join([val(el,"b-stat-l"),val(el,"b-stat-v")]),"indicator")
    for el in r.xpath('.//*['+SELECT("b-grid3")+']//*['+SELECT("b-card-body")+']'):
        h=el.xpath("./h3")
        add("research",text(h[0]) if h else "Research line",el,text(el),"method")
    for pnel in elements(r,"b-pubpanel"):add_rows("research",pnel,"publication")
    for name_,kind in [("Academic conferences","academic_conference"),("Peer review","peer_review"),("Research grants","grant")]:
        root=heading(r,name_)
        if root is not None:
            if kind=="grant":
                parent=root.getparent() if SELECT("b-list-head") and "b-list-head" in root.get("class","").split() else root
                add_rows("research",parent,kind)
            else:add_rows("research",root,kind)
    for el in elements(t,"b-module"):
        title=val(el,"b-row-title")
        add("teaching",title,el,text(el),"module")
    add_rows("teaching",heading(t,"Dissertation supervision"),"dissertation",public_student_titles_only=True)
    add_rows("teaching",heading(t,"Guest & invited lectures"),"guest_lecture")
    case=first(i,"b-case")
    if case is not None:
        title=val(case,"b-case-title")
        kpis=first(case,"b-kpis")
        add("impact",title,case," — ".join([title,val(case,"b-case-text"),text(kpis)]),"case")
        for el in elements(case,"b-case-part"):
            add("impact",title+" · "+val(el,"b-case-part-l"),el,text(el),"case_detail")
    for el in elements(i,"b-project"):
        if "b-module" not in el.get("class","").split():
            add("impact",val(el,"b-row-title"),el,text(el),"project")
    add_rows("impact",heading(i,"Industry talks"),"industry_talk")
    media=first(i,"b-media")
    if media is not None:
        featured=first(media,"b-media-featured")
        if featured is not None:add("impact",val(featured,"b-media-title"),featured,text(featured),"media")
        add_rows("impact",media,"media")
    mail=next((x.get("href","")[7:] for x in c.xpath('.//a[starts-with(@href,"mailto:")]') if x.get("href")), "")
    add("contact","Academic contact",c,text(c)+(" · Public email: "+mail if re.fullmatch(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.ul\.ie|[a-zA-Z0-9._%+-]+@ul\.ie",mail) else ""), "contact")
    # Guard against a missing or partially rendered profile.
    counts={k:sum(x["kind"]==k for x in records) for k in ("publication","module","case_detail","grant","media")}
    if counts["publication"]<10 or counts["module"]<5 or counts["case_detail"]<2 or counts["grant"]<1 or counts["media"]<3:
        raise ValueError("Incomplete knowledge projection: "+str(counts))
    if len(used)!=len(records) or not all(urlparse(x["url"]).fragment for x in records):raise ValueError("Invalid source anchors")
    endpoint=endpoint_from(config)
    meta=source.xpath('//head/meta[@name="xiomara-ai-endpoint"]')
    for el in meta:el.getparent().remove(el)
    csp=source.xpath('//head/meta[translate(@http-equiv,"ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz")="content-security-policy"]')
    if len(csp)!=1:raise ValueError("Missing or unexpected CSP")
    old_csp=csp[0].get("content","")
    connect="connect-src 'none'"
    intro=first(source,"b-xio-intro")
    note=first(intro,"xio-local-note") if intro is not None else None
    if endpoint:
        u=urlparse(endpoint);connect="connect-src "+u.scheme+"://"+u.netloc
        etree.SubElement(source.xpath('//head')[0],"meta",name="xiomara-ai-endpoint",content=endpoint)
        if note is not None:note.text="Cloudflare AI answers from this published profile, with linked sources. It does not browse the web. Your question is sent to Cloudflare for inference; do not enter personal or confidential information. If the free AI service is unavailable, Xiomara uses the local profile search."
        if intro is not None:
            ps=intro.xpath("./p")
            if ps:ps[0].text="Ask about Ernesto’s research, teaching and impact. Xiomara combines AI with the public content on this website."
    else:
        if note is not None:note.text="This edition answers locally from the published profile. It does not browse the web or send your questions to an AI service."
    updated,n=re.subn(r"connect-src[^;]*",connect,old_csp)
    if n!=1:raise ValueError("CSP connect rule invalid")
    csp[0].set("content",updated)
    snapshot=val(source,"b-refresh-note")
    snapshot_date=re.search(r"\d{4}-\d{2}-\d{2}",snapshot)
    corpus={"schema":1,"profile":PROFILE_ORIGIN,"snapshot_date":snapshot_date.group(0) if snapshot_date else None,"records":records}
    out=json.dumps(corpus,ensure_ascii=False,separators=(",",":"))
    if len(out.encode())>220000:raise ValueError("Public projection too large")
    # Write both atomically after validation; publication only occurs after all
    # checks succeed. Every source URL must point to a real element in this HTML.
    for row in records:
        anchor=urlparse(row["url"]).fragment
        if len(source.xpath('//*[@id=$id]',id=anchor))!=1:raise ValueError("Broken source anchor")
    newhtml=etree.tostring(source,method="html",encoding="unicode",doctype="<!doctype html>")
    (site/"knowledge.json.tmp").write_text(out,encoding="utf-8")
    (site/"index.html.tmp").write_text(newhtml,encoding="utf-8")
    (site/"knowledge.json.tmp").replace(site/"knowledge.json")
    (site/"index.html.tmp").replace(p)
    print("Public knowledge projection:",len(records),"verified anchors;",counts,"bytes",len(out.encode()),"AI",bool(endpoint))
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--config",type=Path)
    args=parser.parse_args();build(args.out,args.config)
if __name__=="__main__":main()
