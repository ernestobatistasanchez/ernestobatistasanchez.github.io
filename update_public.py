#!/usr/bin/env python3
"""Build a static snapshot of genuinely public, already-present profile HTML.

This refresh deliberately does not fetch the original workbook or private
server data.  If the source is unavailable or changes structure, it fails
closed and the prior deployment is preserved. No executable remote script,
cookies, worker identifiers, stylesheets or hidden server state are copied.
"""
import argparse, copy, datetime as dt, pathlib, re, sys, time
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from lxml import etree, html

SOURCE = "https://ernestobatistasanchez-cv.share.connect.posit.cloud/"
ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSET_RE = re.compile(r"^background-image\s*:\s*url\(['\"]?((?:img/)?[A-Za-z0-9._-]+\.(?:jpg|jpeg|png|webp))['\"]?\)\s*;?$", re.I)
TAGS = set("header main footer section aside nav div p h1 h2 h3 h4 h5 h6 span a button label input details summary table thead tbody tr th td ul ol li figure figcaption svg path rect circle line polyline polygon g strong em b i small br hr img".split())
ATTRS = set("class id role type href target rel alt src title name width height viewbox fill stroke d x y x1 y1 x2 y2 rx ry r cx cy points stroke-width stroke-linecap stroke-linejoin placeholder autocomplete hidden".split())
ALLOWED_DATA = {"data-panel","data-audience-btn","data-goto","data-pubtab","data-pubpanel","data-chips","data-q"}
SECTIONS={"research","teaching","impact"}
def cls(name):
    return '//*[contains(concat(" ",normalize-space(@class)," ")," '+name+' ")]'
def normal(t):
    return " ".join((t or "").split())
def safe_link(v):
    u=urlparse(v)
    if v.startswith("#"):
        return bool(re.fullmatch(r"#[a-zA-Z0-9_-]+",v))
    if u.scheme in ("https","http"):
        # A visible public link may lead to a document or external academic
        # service. Never accept userinfo or a workbook export URL.
        return bool(u.netloc and not u.username and not u.password and not
                    (u.netloc.endswith("google.com") and "/spreadsheets/" in u.path))
    return u.scheme=="mailto" and bool(re.fullmatch(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",u.path))
def sanitize(node, out, flat=False):
    if not isinstance(node.tag,str) or node.tag.lower() not in TAGS:
        return None
    tag=node.tag.lower()
    new=etree.Element(tag)
    for k,v in node.attrib.items():
        key=k.lower()
        if key in ("style",):
            m=ASSET_RE.fullmatch(v.strip())
            if m:
                path=pathlib.PurePosixPath(m.group(1)).name if flat else m.group(1)
                if (out/path).is_file() and (out/path).resolve().is_relative_to(out.resolve()):
                    new.set("style","background-image:url('"+path+"');")
            continue
        if key.startswith("aria-") or key in ATTRS or key in ALLOWED_DATA:
            if key=="href" and not safe_link(v): continue
            if key=="src" and (not re.fullmatch(r"(?:img/)?[A-Za-z0-9._-]+\.(?:jpg|jpeg|png|webp)",v,re.I) or not (out/v).is_file()): continue
            if key in {"href","src"} and len(v)>2048:continue
            if key in {"data-panel","data-audience-btn","data-goto","data-chips"} and v not in SECTIONS:continue
            if key=="class":
                v=" ".join(x for x in v.split() if not x.startswith("shiny-"))
                if not v: continue
            if key=="viewbox":key="viewBox"
            new.set(key,v)
    if tag=="a" and new.get("target")=="_blank":new.set("rel","noopener noreferrer")
    if tag=="input":
        if new.get("id")!="xio-b-input":return None
        new.set("maxlength","500")
    # Keep text and tails, including all ordinary <details> and audience tabs.
    new.text=node.text
    for child in node:
        c=sanitize(child,out,flat)
        if c is not None:
            c.tail=child.tail;new.append(c)
        elif child.tail:
            if len(new):new[-1].tail=(new[-1].tail or "")+child.tail
            else:new.text=(new.text or "")+child.tail
    return new

def fetch(source):
    u=urlparse(source)
    if (u.scheme!="https" or not u.hostname or not u.hostname.endswith(".share.connect.posit.cloud")
        or u.username or u.password or u.query or u.fragment):
        raise ValueError("Source must be a public HTTPS Posit Connect Cloud sharing URL")
    for attempt in range(3):
        try:
            req=Request(source,headers={"User-Agent":"Ernesto-public-profile-static-refresh/1.0","Accept":"text/html"})
            with urlopen(req, timeout=45) as r:
                final=urlparse(r.geturl())
                if final.hostname != u.hostname or final.scheme!="https":
                    raise ValueError("Unexpected source redirect")
                data=r.read(3_000_001)
            if len(data)>3_000_000:raise ValueError("Unexpectedly large public HTML")
            if b'b-profile-name' not in data: raise ValueError("Public profile not ready (loading or login page)")
            return data
        except Exception as e:
            if attempt==2:raise
            print(f"Source attempt {attempt+1} not ready; retry in 15 seconds.",file=sys.stderr)
            time.sleep(15)
def build(raw, out, flat=False):
    parser=html.HTMLParser(encoding="UTF-8",recover=True,no_network=True)
    s=html.fromstring(raw,parser=parser)
    core={t:s.xpath(f"//body/{t}") for t in ("header","main","footer")}
    if any(len(x)!=1 for x in core.values()):raise ValueError("Public page structure changed")
    if set(s.xpath('//body//*[@data-panel]/@data-panel'))!=SECTIONS:raise ValueError("Missing or unexpected audience sections")
    name=normal(s.xpath(cls("b-profile-name"))[0].text_content())
    if not name or "Ernesto Batista" not in name:raise ValueError("Unexpected identity")
    texts={normal(x.text_content()) for x in s.xpath("//h1|//h2|//h3")}
    required={"All publications","Modules taught","Dissertation supervision","More applied projects","Academic posts","About me"}
    if not required<=texts:raise ValueError("Profile incomplete; required sections missing")
    if not (out/"profile.jpeg").is_file() or not (out/"style.css").is_file() or not (out/"app.js").is_file():
        raise ValueError("Missing static dependencies")
    pieces=[sanitize(core[t][0],out,flat) for t in ("header","main","footer")]
    hdr,main,foot=pieces
    # Change only the AI claim: the static edition is on-device search, NOT an
    # OpenAI connection. No private answer bank is bundled.
    intro=main.xpath('.//*[contains(concat(" ",normalize-space(@class)," ")," b-xio-intro ")]/p')[0]
    intro.text="Ask about Ernesto’s research, teaching and impact. Xiomara searches the public content on this website."
    note=etree.SubElement(intro.getparent(),"p",{"class":"xio-local-note"})
    note.text="This edition answers locally from the published profile. It does not browse the web or send your questions to an AI service."
    thread=main.xpath('.//*[@id="xio_b_thread"]')[0]
    thread.set("aria-live","polite")
    thread.attrib.pop("class",None)
    menu=hdr.xpath('.//*[@id="menu-toggle"]')[0];menu.set("aria-expanded","false")
    input_=main.xpath('.//*[@id="xio-b-input"]')[0];input_.set("aria-label","Your question")
    # Keep public dissertation degree labels, but do not replicate personal grades.
    for badge in main.xpath('.//*[contains(concat(" ",normalize-space(@class)," ")," grade-badge ")]'):
        if normal("".join(badge.itertext())).lower() not in {"phd","undergraduate","postgraduate","masters","master","doctoral","doctorate"}:
            badge.getparent().remove(badge)
    # Give section links stable anchors for local assistant citations.
    for item,title in [("research","Research"),("teaching","Teaching"),("impact","Impact")]:
        p=main.xpath('.//*[@data-panel="'+item+'"]')[0]
        if p.get("id")!="panel-"+item:raise ValueError("Unexpected panel identifiers")
    stamp=etree.SubElement(foot,"span",{"class":"b-refresh-note"})
    stamp.text="Public profile snapshot · "+dt.datetime.now(dt.timezone.utc).date().isoformat()
    title=normal(s.xpath("//title")[0].text_content())
    doc=etree.Element("html",lang="en")
    head=etree.SubElement(doc,"head")
    etree.SubElement(head,"meta",charset="utf-8")
    etree.SubElement(head,"meta",name="viewport",content="width=device-width, initial-scale=1")
    etree.SubElement(head,"meta",name="description",content="Research, teaching and impact — Ernesto Batista Sánchez, tourism researcher and destination strategy specialist.")
    etree.SubElement(head,"meta",name="theme-color",content="#0B6B5E")
    etree.SubElement(head,"meta",{"http-equiv":"Content-Security-Policy","content":"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self'; connect-src 'none'; form-action 'none'; base-uri 'none'; object-src 'none'"})
    etree.SubElement(head,"link",rel="icon",href="favicon.svg",type="image/svg+xml")
    etree.SubElement(head,"link",rel="preconnect",href="https://fonts.googleapis.com")
    etree.SubElement(head,"link",rel="stylesheet",href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=IBM+Plex+Mono:wght@500&display=swap")
    etree.SubElement(head,"link",rel="stylesheet",href="style.css")
    etree.SubElement(head,"title").text=title
    script=etree.SubElement(head,"script",src="app.js",defer="")
    script.text="" # serialize explicit closing script tag
    body=etree.SubElement(doc,"body")
    etree.SubElement(body,"a",{"class":"skip-link","href":"#top"}).text="Skip to content"
    body.extend(pieces)
    ns=etree.SubElement(body,"noscript")
    etree.SubElement(ns,"p",{"class":"b-wrap"}).text="Enable JavaScript to switch between content panels and use Xiomara."
    output=etree.tostring(doc,method="html",encoding="unicode",doctype="<!doctype html>")
    # No worker state, server client, API secrets, original sheet links or external scripts.
    if re.search(r"_w_[a-f0-9]{20,}|shiny-server-client|OPENAI_API_KEY|docs\.google\.com/spreadsheets|<script(?![^>]*src=\"app\.js\")",output,re.I):
        raise ValueError("Unexpected non-public or executable material in export")
    if len(output)<50000:raise ValueError("Rendered content unusually small")
    temp=out/"index.html.tmp"
    temp.write_text(output,encoding="utf-8")
    temp.replace(out/"index.html")
    print(f"Exported {len(output):,} characters from the public profile with three audience panels.")
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",default=SOURCE)
    parser.add_argument("--input",type=pathlib.Path)
    parser.add_argument("--out",type=pathlib.Path,default=ROOT)
    parser.add_argument("--flat-assets",action="store_true",default=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    build(args.input.read_bytes() if args.input else fetch(args.source),args.out,args.flat_assets)
if __name__=="__main__":main()
