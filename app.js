/* Ernesto Batista Sánchez — static profile conversational navigator.
 * Searches only text already rendered in this public page. No network calls.
 */
(() => {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const tidy = (s) => (s || '').replace(/\s+/g,' ').trim();
  const value = (s, r = document) => tidy($(s,r)?.textContent);
  const norm = s => tidy(s).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  const sections = ['research','teaching','impact'];
  const panel = (key) => $('#panel-'+key);
  let current = 'research';
  const menu = $('#menu-toggle');
  function closeMenu() {
    document.body.classList.remove('menu-open');
    menu?.setAttribute('aria-expanded', 'false');
  }
  function selectAudience(key, scroll=false) {
    if (!sections.includes(key)) return;
    current = key;
    $$('[data-audience-btn]').forEach(b => {
      const active = b.dataset.audienceBtn === key;
      b.classList.toggle('is-active', active);
      b.setAttribute('aria-pressed',String(active));
    });
    $$('[data-panel]').forEach(p => p.hidden = p.dataset.panel !== key);
    $$('[data-chips]').forEach(c => c.hidden = c.dataset.chips !== key);
    try { localStorage.setItem('ebs-audience',key); } catch {}
    if (scroll) $('#paths')?.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
  }
  function pubTab(button) {
    const box=button.closest('.b-pubs');
    if (!box) return;
    $$('[data-pubtab]',box).forEach(b=> {
      const active = b===button;
      b.classList.toggle('is-active',active);
      b.setAttribute('aria-pressed',String(active));
    });
    $$('[data-pubpanel]',box).forEach(p => p.hidden = p.dataset.pubpanel !== button.dataset.pubtab);
  }
  // Section-aware answers: exact public words, no fabricated claims and no
  // hidden workbook data. Any changed public content is picked up on refresh.
  const rowSummary = (el) => {
    const title=value('.b-row-title',el);
    const meta=value('.b-row-meta',el);
    const badge=value('.pub-badge,.b-amount,.grade-badge',el);
    return [title.replace(/\s*↗$/,''),meta,badge].filter(Boolean).join(' — ');
  };
  const dedup = xs => [...new Set(xs.filter(Boolean))];
  const lines = (arr,max=12) => dedup(arr).slice(0,max).map(x=>'• '+x).join('\n');
  const bodyWithHeading = (r,heading) =>
    $$('h3,h4',r).find(x => norm(x.textContent)===norm(heading))?.parentElement;
  const listSection = (r,heading) => bodyWithHeading(r,heading)?.closest('.b-list') || bodyWithHeading(r,heading);
  const response = (text,key,source) => ({text,key,source});
  function answer(q) {
    const z=norm(q);
    const es= /\b(que|cuales?|donde|como|cuanto|sobre|quien|dime|hola|investigacion|publicaciones|ensenanza|docencia|subvenciones|proyectos|entrevistas)\b/.test(z);
    const intro = es?'Según el perfil público de Ernesto:':'From Ernesto’s public profile:';
    const list = (arr) => intro+'\n'+lines(arr);
    const r=panel('research'), t=panel('teaching'), i=panel('impact');
    const allPubs=$$('.b-pubpanel .b-row',r);
    const byRank=rank=>allPubs.filter(x=>new RegExp('(^|[^0-9])Q'+rank+'([^0-9]|$)','i').test(value('.pub-badge',x))).map(rowSummary);
    let matching;
    if (/\bq[1-4]\b/.test(z) && /publ|journal|paper|articul|revista|q[1-4]/.test(z)) {
      const rank=z.match(/\bq([1-4])\b/)[1];
      matching=byRank(rank);
      return response(matching.length?list(matching):(es?'No encontré publicaciones de esa clasificación en el perfil.':'No publications with that classification are listed.'),'research','Publications');
    }
    if (/\b(grant|grants|funding|funded|subvencion|financiacion|beca|fondos)\b/.test(z)) {
      const g=listSection(r,'Research grants');
      return response(list($$('.b-row',g||r).map(rowSummary)),'research','Research grants');
    }
    if (/\b(methods?|methodology|methodologies|metodologia|metodos|research lines|lineas|analytics|analitica)\b/.test(z) && !/moher|wi.fi/.test(z)) {
      return response(list($$('.b-grid3 .b-card-body',r).map(x=>value('h3',x)+' — '+value('p',x))),'research','Research lines');
    }
    if (/\b(modules?|courses?|subjects?|modulos?|asignaturas?|materias?)\b/.test(z)) {
      return response(list($$('.b-module',t).map(rowSummary)),'teaching','Modules taught');
    }
    if (/\b(dissertations?|supervis|supervision|tesis|doctorandos?|tutoria)\w*/.test(z)) {
      const d=bodyWithHeading(t,'Dissertation supervision');
      return response(list($$('.b-row',d||t).map(rowSummary)),'teaching','Dissertation supervision');
    }
    if (/lecture|invited|guest|conferencia invitada|charlas invitadas/.test(z)) {
      const g=bodyWithHeading(t,'Guest & invited lectures');
      return response(list($$('.b-row',g||t).map(rowSummary)),'teaching','Guest & invited lectures');
    }
    if (/\b(moher|cliffs)\b/.test(z)) {
      const cs=$('.b-case',i);
      const parts=$$('.b-case-part',cs).flatMap(x=>{
        const title=value('.b-case-part-l',x);
        const detail=$$('p,li',x).map(y=>tidy(y.textContent)).join('; ');
        return title&&detail?[title+': '+detail]:[];
      });
      const out=[value('.b-case-title',cs),value('.b-case-text',cs),...parts];
      return response(list(out),'impact','Cliffs of Moher case study');
    }
    if (/wi[\s-]?fi|visitor data|datos de visitantes|datos wifi/.test(z)) {
      const rec=$$('.b-grid3 .b-card-body',r).find(x=>/wi.fi/.test(norm(x.textContent)));
      const cs=$('.b-case',i);
      const facts=[value('p',rec||r),...$$('.b-case-part.is-delivered li,.b-case-part.is-delivered p,.b-case-part.is-impact li,.b-case-part.is-impact p',cs).map(x=>tidy(x.textContent))];
      return response(list(facts),'impact','Visitor Intelligence & Segmentation');
    }
    if (/interview|media|podcast|press|entrevist|prensa/.test(z)) {
      const m=$('.b-media',i);
      return response(list([value('.b-media-title',m)+' — '+value('.b-row-meta',m),...$$('.b-row',m).map(rowSummary)]),'impact','Media and interviews');
    }
    if (/contact|email|correo|contacto|escribir/.test(z)) {
      const mail=$('#contact a[href^="mailto:"]')?.getAttribute('href')?.slice(7);
      return response((es?'Puedes contactar por correo: ':'You can contact Ernesto by email: ')+(mail||'See the Contact section.'),'contact','Contact');
    }
    if (/\b(education|degree|phd|qualifications|formacion|estudios|doctorado|titulacion)\b/.test(z)) {
      const a=$('#about');
      return response(list($$('.b-timeline:first-of-type .b-tl-item',a).map(x=>[value('.b-tl-title',x),value('.b-tl-place',x),value('.b-tl-dates',x)].filter(Boolean).join(' — '))),'about','Education and academic posts');
    }
    if (/\b(publication|publications|papers|articles|publicacion|publicaciones|articulos)\b/.test(z)) {
      return response(list(allPubs.map(rowSummary)),'research','Publications');
    }
    if (/\b(teaching|teach|docencia|ensenanza)\b/.test(z)) {
      return response(list($$('.b-stat',t).map(x=>value('.b-stat-v',x)+' — '+value('.b-stat-l',x))),'teaching','Teaching profile');
    }
    if (/\b(citations|scholar|citas)\b/.test(z)) {
      const stat=$$('.b-stat',r).find(x=>/citations/.test(norm(x.textContent)));
      return response(intro+' '+tidy(stat?.textContent),'research','Research indicators');
    }
    if (/\b(who|quien|about|profile|perfil|biography|biografia)\b/.test(z)) {
      return response(intro+' '+value('.b-profile-role')+' — '+value('.b-profile-aff')+'. '+value('.b-about-statement')+' '+value('.b-about-body'),'about','About Ernesto');
    }
    // Retrieve only relevant public rows. Strict threshold stops hallucinations:
    // return matching excerpts, not a purported generated answer.
    const stop=new Set('the and what which where how does did have had can tell about from this that those with who is was are been give explain please me ernesto show que cuales donde como sobre para con los las una uno del por quien dime puede info informacion'.split(' '));
    const tokens=[...new Set(z.match(/[a-z0-9]+/g)||[])].filter(x=>x.length>2 && !stop.has(x));
    if (tokens.length) {
      const items=[];
      for (const k of sections) {
        const scope=panel(k);
        for (const el of $$('.b-row,.b-module,.b-project:not(.b-module),.b-case-part,.b-grid3 .b-card-body',scope)) {
          const content=tidy(el.textContent);
          const normalized=norm(content);
          const score=tokens.reduce((s,x)=>s+(normalized.includes(x)?1:0),0);
          if(score>=Math.min(2,tokens.length))items.push({k,content,score});
        }
      }
      items.sort((a,b)=>b.score-a.score);
      if (items.length) {
        const k=items[0].k;
        return response((es?'Encontré estos pasajes relacionados en el sitio público:':'I found these relevant excerpts on the public profile:')+'\n'+lines(items.filter(x=>x.k===k).map(x=>x.content.slice(0,320)),5),k,'Matching public content');
      }
    }
    return response(es?'No encuentro esa información en el perfil público. Puedo ayudarte con publicaciones, proyectos, docencia, subvenciones y medios. Para otras preguntas, consulta el contacto de Ernesto.':'I cannot find that information in the published profile. Try asking about publications, teaching, projects, research grants or media. For other questions, use Ernesto’s contact details.','contact','Contact');
  }
  const thread=$('#xio_b_thread');
  function appendMessage(role,text,reply) {
    const container=document.createElement('div'); container.className='b-msg b-msg-'+role;
    if(role==='bot') {
      const label=document.createElement('div');label.className='b-msg-who';label.textContent='Xiomara';container.append(label);
    }
    const content=document.createElement('div');content.className='b-msg-text';content.textContent=text; container.append(content);
    if(reply?.key) {
      const source=document.createElement('div');source.className='b-msg-sources';
      const link=document.createElement('a');link.textContent=reply.source+' ↗';
      link.href=sections.includes(reply.key)?'#paths':'#'+reply.key;
      if(sections.includes(reply.key))link.dataset.goto=reply.key;
      source.append('Public profile: ',link);container.append(source);
    }
    return container;
  }
  function ask(q) {
    q=tidy(q).slice(0,500);if(!q || !thread)return;
    let box=$('.b-thread',thread);
    if(!box){box=document.createElement('div');box.className='b-thread';thread.replaceChildren(box);}
    $('.b-thread-actions',box)?.remove();
    const res=answer(q);
    box.append(appendMessage('user',q),appendMessage('bot',res.text,res));
    const action=document.createElement('div');action.className='b-thread-actions';
    const clear=document.createElement('button');clear.type='button';clear.className='b-thread-clear';clear.id='xio_b_clear';clear.textContent='Clear conversation';
    action.append(clear);box.append(action);box.scrollTop=box.scrollHeight;
  }
  document.addEventListener('click',e=>{
    const pt=e.target.closest('[data-pubtab]');if(pt){pubTab(pt);return;}
    const b=e.target.closest('[data-audience-btn]');if(b){selectAudience(b.dataset.audienceBtn);return;}
    const n=e.target.closest('[data-goto]');if(n){e.preventDefault();closeMenu();selectAudience(n.dataset.goto,true);return;}
    if(e.target.closest('.b-nav a'))closeMenu();
    if(e.target.closest('#menu-toggle')){const active=document.body.classList.toggle('menu-open');menu?.setAttribute('aria-expanded',String(active));return;}
    const c=e.target.closest('.xio-chip');if(c){ask(c.dataset.q);return;}
    if(e.target.closest('#xio-b-send')){const input=$('#xio-b-input');if(input?.value.trim()){ask(input.value);input.value='';}return;}
    if(e.target.closest('#xio_b_clear')){thread.replaceChildren();$('#xio-b-input')?.focus();}
  });
  document.addEventListener('keydown',e=>{
    if(e.key==='Enter'&&e.target?.id==='xio-b-input'){e.preventDefault();$('#xio-b-send')?.click();}
    if(e.key==='Escape')closeMenu();
  });
  let active='research';try {active=localStorage.getItem('ebs-audience')||active;} catch {}
  selectAudience(sections.includes(active)?active:'research');
})();
