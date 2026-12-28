#!/usr/bin/env python3
"""Fail before deployment if a static build contains unexpected material."""
import pathlib, re, sys, urllib.parse
from lxml import html
p=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else 'site')
s=(p/'index.html').read_text(encoding='utf-8')
r=html.fromstring(s)
assert set(r.xpath('//*[@data-panel]/@data-panel'))=={'research','teaching','impact'}
assert len(r.xpath('//h1'))==1
assert r.xpath('//script/@src')==['app.js']
assert not r.xpath('//iframe|//base|//object|//embed')
assert not re.search(r'OPENAI_API_KEY|docs\.google\.com/spreadsheets|_w_[a-f0-9]{20,}|shiny-server-client',s,re.I)
assert all(not k.lower().startswith('on') for e in r.iter() if isinstance(e.tag,str) for k in e.attrib)
for path in r.xpath('//script/@src|//img/@src|//link[@href and not(starts-with(@href,"https://"))]/@href'):
    assert (p/path).is_file(),path
for path in re.findall(r"background-image:url\('([^']+)'\)",s):
    assert (p/path).is_file(),path
assert 'does not browse the web' in s
assert len(r.xpath('//*[contains(@class,"b-pubpanel")]//*[contains(concat(" ",normalize-space(@class)," ")," b-row ")]'))>0
print("Static quality and public-only data checks passed.")
