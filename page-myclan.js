/* page-myclan.js: the My clan page (myclan.html): its own views, state and rendering.
   Loads after the shared modules (extra.js, clanhub.js, ...) and BEFORE worldcup.js, which draws the page shell
   (header, sidebar, theme, footer) and calls the factory below. */
window.TPAGE = { kind: "myclan", brand: "My clan", page: "myclan.html" };
(window.WCX = window.WCX || { pages: {} }).pages.myclan = function () { return { noData: true, paint: () => render() }; };
let D=null,H=null;
const ex=(n,...a)=>{try{return window.X&&X[n]?X[n](...a):""}catch(e){console.error(n,e);return ""}};
const HX=(k,h)=>ex("hide",k)?"":h;
const view=n=>V[n]||(window.X&&X.views&&X.views[n])||V.home;
const $=s=>document.querySelector(s);
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const num=(v,d=0)=>v==null||v===""||isNaN(v)?"–":Number(v).toLocaleString("en-IN",{maximumFractionDigits:d,minimumFractionDigits:d});
const sgn=v=>`<span class="${v<0?"neg":v>0?"posv":""}">${v>0?"+":""}${num(v)}</span>`;
const state={tab:"table"};

/* ---------- tournament logic (same rules as coc_sync.py) ---------- */
const finished=m=>m.state==="warEnded"||m.source==="manual";
function winner(m){
  if(m.ff==="a"||m.ff==="b")return m.ff==="a"?"b":"a";
  if(m.aStars!==m.bStars)return m.aStars>m.bStars?"a":"b";
  const ap=m.aPct||0,bp=m.bPct||0;return ap>bp?"a":bp>ap?"b":"d";
}
const key=(a,b)=>[a,b].sort().join("\u0001");
function analyse(t){
  const win=t.win??3,draw=t.draw??1;
  const rows={};t.teams.forEach(x=>rows[x.name]={team:x.name,p:0,w:0,d:0,l:0,sf:0,sa:0,pct:0,pts:0});
  const league=t.matches.filter(m=>m.stage==="league");
  for(const m of league.filter(finished)){
    const a=rows[m.a],b=rows[m.b];if(!a||!b)continue;const w=winner(m);
    [[a,m.aStars,m.bStars,m.aPct,"a"],[b,m.bStars,m.aStars,m.bPct,"b"]].forEach(([r,o,p,pc,side])=>{
      r.p++;r.sf+=o;r.sa+=p;r.pct+=pc||0;
      if(w==="d"){r.d++;r.pts+=draw}else if(w===side){r.w++;r.pts+=win}else r.l++;
    });
  }
  const table=Object.values(rows).sort((x,y)=>y.pts-x.pts||(y.sf-y.sa)-(x.sf-x.sa)||y.sf-x.sf||(y.p?y.pct/y.p:0)-(x.p?x.pct/x.p:0));
  const n=t.teams.length,total=n*(n-1)/2;
  const played=new Set(league.map(m=>key(m.a,m.b)));
  const remaining=[];
  for(let i=0;i<n;i++)for(let j=i+1;j<n;j++)if(!played.has(key(t.teams[i].name,t.teams[j].name)))remaining.push([t.teams[i].name,t.teams[j].name]);
  const done=league.filter(finished).length;
  const leagueDone=done>=total&&total>0;
  const top=table.slice(0,4).map(r=>r.team);
  const find=(stage,x,y)=>x&&y?t.matches.filter(m=>m.stage===stage&&key(m.a,m.b)===key(x,y)).pop():null;
  const sfPairs=top.length===4?[[top[0],top[3]],[top[1],top[2]]]:[[null,null],[null,null]];
  const sf=sfPairs.map(([x,y])=>({x,y,m:leagueDone?find("SF",x,y):null}));
  const win_=m=>m&&finished(m)?(winner(m)==="b"?m.b:m.a):null;
  const fx=win_(sf[0].m),fy=win_(sf[1].m);
  const fin=fx&&fy?{x:fx,y:fy,m:find("F",fx,fy)}:{x:fx,y:fy,m:null};
  const champion=win_(fin.m);
  const any=t.matches.length>0;
  const status=champion?"Finished":leagueDone?"Knockout":any?"League":"Not started";
  return {table,total,done,remaining,leagueDone,top,sf,fin,champion,status,live:t.matches.filter(m=>m.state==="inWar")};
}

/* ---------- pieces ---------- */
const statusChip=s=>`<span class="chip ${s==="Finished"?"gold":s==="Not started"?"muted":"done"}">${s}</span>`;
const stageName={league:"League",SF:"Semi-final",F:"Final",extra:"Extra war"};
const botN=n=>{try{return D.tournaments.some(t=>t.teams.some(x=>x.name===n&&x.bot))||(((window.X&&X.evData&&X.evData.data&&X.evData.data.events)||[]).some(e=>e.teams.some(x=>x.name===n&&x.bot)))}catch(e){return false}};
const botChip=n=>botN(n)&&window.X&&X.isAdmin&&X.isAdmin()?` <span class="chip muted bot" title="Bot clan: its wars are simulated">BOT</span>`:"";
let FXLINK=false;
const cn=n=>(FXLINK?`<button type="button" class="fxc" data-s="fxClan" data-v="${esc(n)}" title="Only this clan's fixtures">${esc(n)}</button>`:esc(n))+ex("flag",n);
function matchRow(m){
  const f=finished(m),w=f?winner(m):null;
  const mid=f||m.state==="inWar"?`${num(m.aStars)} : ${num(m.bStars)}`:"vs";
  const cls=s=>w===s?"win":w==="d"?"draw":w?"lose":"";
  return `<div class="match ${w==="d"?"is-draw":""}"><div class="a ${cls("a")}"><span class="nm">${cn(m.a)}</span>${crest(m.a,26)}</div>
    <div class="vs ${f||m.state==="inWar"?"done":""}">${mid}${m.aPct!=null?`<span class="pct">${num(m.aPct,1)}% · ${num(m.bPct,1)}%</span>`:""}${m.state==="inWar"?`<span class="chip live">Live</span>`:""}${m.ff?`<span class="chip muted">Forfeit</span>`:m.ov?`<span class="chip muted">Manual</span>`:""}${m.id&&(f||m.state==="inWar")?`<a class="shr" href="#m-${encodeURIComponent(m.id)}">Details</a>`:""}${m.id&&(f||m.state==="inWar")?`<button class="shr" type="button" data-share="${esc(m.id)}" aria-label="Share this result as an image">Share</button>`:""}</div>
    <div class="b ${cls("b")}">${crest(m.b,26)}<span class="nm">${cn(m.b)}</span></div>${ex("phase",m)}</div>`;
}
function pairRow(x,y,label){
  return `<div class="match"><div class="a">${x?cn(x):"To be decided"}${x?crest(x,26):""}</div><div class="vs">vs</div><div class="b">${y?crest(y,26):""}${y?cn(y):"To be decided"}</div></div>`;
}
function table(cols,rows,rowCls){
  if(!rows.length)return `<div class="empty">No data yet.</div>`;
  return `<div class="tablewrap"><table><thead><tr>${cols.map(c=>`<th class="${c.l?"l":""}">${esc(c.h)}</th>`).join("")}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${rowCls?rowCls(r,i):""}">${cols.map(c=>`<td class="${c.l?"l":""} ${c.cls||""}">${c.f(r,i)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
const T=id=>D.tournaments.find(t=>t.id===id);
const scoped=()=>{const g=state.grp,a=D.tournaments,r=g==="academy"?a.filter(t=>t.size<=10):(g==="cpl"||String(g).startsWith("league-"))?a.filter(t=>t.size>10):a;return r.length?r:a};

/* ---------- pages ---------- */
const V={};
const TL=t=>t.size<=10?`Academy ${t.size}v${t.size}`:`CPL ${t.size}`;
const t12=s=>{const m=/^(\d{1,2}):(\d{2})$/.exec(s||"");if(!m)return"";let h=+m[1];const ap=h>=12?"PM":"AM";h=h%12||12;return h+":"+m[2]+" "+ap};
const winParts=(date,start,end)=>{if(!date||!start)return null;const s=new Date(date+"T"+start+":00Z");let e=end?new Date(date+"T"+end+":00Z"):null;if(isNaN(s))return null;if(e&&e<=s)e=new Date(e.getTime()+864e5);const u=d=>d.toLocaleTimeString("en-GB",{hour:"2-digit",minute:"2-digit",timeZone:"UTC"}),l=d=>d.toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"});return{day:s.toLocaleDateString("en-GB",{weekday:"short",day:"numeric",month:"short"}),utc:u(s)+(e?" – "+u(e):"")+" UTC",local:l(s)+(e?" – "+l(e):""),s,e}};
const winTxt=(date,start,end)=>{const p=winParts(date,start,end);return p?`${p.day} · ${p.local}`:(date||"")};
const fxTime=f=>f?winTxt(f.date,f.start,f.end):"";
const tMax=t=>3*t.size;
const byTime=(x,y)=>String(x.startTime||"").localeCompare(String(y.startTime||""));
const seg=(sk,items,cur)=>`<div class="seg">${items.map(([v,n])=>`<button data-s="${sk}" data-v="${esc(v)}" aria-pressed="${String(cur)===String(v)}">${esc(n)}</button>`).join("")}</div>`;
const tourSeg=(sk,cur,all)=>seg(sk,[...(all?[["all","All"]]:[]),...scoped().map(t=>[t.id,TL(t)])],cur);
const defTour=()=>(scoped().find(t=>analyse(t).status==="League")||scoped().find(t=>analyse(t).status==="Knockout")||scoped()[0]).id;
const inScope=id=>id&&scoped().some(x=>x.id===id);

/* ---------- logos: real clan badge from the game, or a drawn shield ---------- */
const hash=s=>{let h=0;for(const c of String(s))h=(h*31+c.codePointAt(0))>>>0;return h};
function crest(name,px){
  if(crest.d!==D){crest.d=D;crest.m={};D.tournaments.forEach(t=>t.teams.forEach(x=>{crest.m[x.name]=x}))}
  const x=crest.m[name],s=px||24;
  if(x&&x.badge&&!x.bot&&/^https:\/\//.test(x.badge))return `<img class="crest" src="${esc(x.badge)}" alt="" width="${s}" height="${s}" loading="lazy">`;
  if(x&&x.bot&&window.X&&X.lvBadge)return X.lvBadge(X.dirLevel(x.tag,x.lvl),s,x.badge);
  if(x&&x.bot&&window.X&&X.clanBadge)return X.clanBadge(X.badgeSpec(x),s);
  const h=hash(name)%360,w=String(name||"?").trim().split(/\s+/).filter(Boolean);
  const ini=(w.length>1?Array.from(w[0])[0]+Array.from(w[1])[0]:Array.from(w[0]||"?").slice(0,2).join("")).toUpperCase();
  const id="c"+h;return `<svg class="crest" width="${s}" height="${s}" viewBox="0 0 40 46" aria-hidden="true"><defs><linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="hsl(${h} 62% 46%)"/><stop offset=".55" stop-color="hsl(${h} 58% 28%)"/><stop offset="1" stop-color="hsl(${h} 60% 16%)"/></linearGradient><linearGradient id="${id}r" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFF0B0"/><stop offset=".5" stop-color="#E9A92A"/><stop offset="1" stop-color="#9A5F08"/></linearGradient></defs><path d="M20 1.5 38 7.5v16.5c0 10.500-8 17.500-18 21C10 41.500 2 34.500 2 24V7.500z" fill="url(#${id}r)"/><path d="M20 4 35.500 9.200v14.800c0 8.600-6.500 14.800-15.500 18.300C11 38.800 4.500 32.600 4.500 24V9.200z" fill="url(#${id}b)"/><path d="M20 4 35.500 9.200V17C28 14.500 12 14.500 4.500 17V9.200z" fill="#fff" opacity=".16"/><path d="M20 4 35.500 9.200v14.800c0 8.600-6.500 14.800-15.500 18.300" fill="none" stroke="hsl(${h} 80% 70%)" stroke-width=".8" opacity=".5"/><text x="20" y="${ini.length>1?29.500:31}" text-anchor="middle" font-family="Rajdhani,Arial Narrow,Arial,sans-serif" font-weight="700" font-size="${ini.length>1?15:19}" fill="#fff" stroke="rgba(0,0,0,.55)" stroke-width="1.6" paint-order="stroke">${esc(ini)}</text><path d="M14 36.500h12" stroke="#FFD76A" stroke-width="1.300" stroke-linecap="round" opacity=".85"/></svg>`;
}
const emblem=(n,px)=>{const s=px||36,id="g"+n+s;return `<svg class="emb" width="${s}" height="${Math.round(s*1.15)}" viewBox="0 0 40 46" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFE08A"/><stop offset="1" stop-color="#C98A12"/></linearGradient></defs><path d="M20 1 38 7v17c0 10-8 18-18 21C10 42 2 34 2 24V7z" fill="#0B1F4A" stroke="url(#${id})" stroke-width="3"/><path d="M8 14h24" stroke="url(#${id})" stroke-width="1.6"/><text x="20" y="${String(n).length>1?32:33}" text-anchor="middle" font-family="Rajdhani,Arial,sans-serif" font-weight="700" font-size="${String(n).length>1?19:22}" fill="url(#${id})">${n}</text><text x="20" y="12" text-anchor="middle" font-family="Rajdhani,Arial,sans-serif" font-weight="700" font-size="6.5" letter-spacing="1" fill="#BFD4FF">WAR</text></svg>`};
const teamLink=(t,name)=>{const i=t.teams.findIndex(x=>x.name===name);return crest(name,22)+" "+(i<0?esc(name):`<a href="#team-${esc(t.id)}-${i}">${esc(name)}</a>`)+botChip(name)};
const plLink=r=>r.tag?`<a href="#p-${esc(String(r.tag).replace(/^#/,""))}">${esc(r.name)}</a>`:`<a href="#players" data-pl="${esc(r.key)}">${esc(r.name)}</a>`;
const chipRes=r=>`<span class="chip ${r==="W"?"done":r==="L"?"bad":"muted"}">${r}</span>`;

function teamStats(t,name){
  const ms=t.matches.filter(m=>finished(m)&&(m.a===name||m.b===name)).sort(byTime);
  const s={team:name,wars:ms.length,w:0,d:0,l:0,sf:0,sa:0,best:0,bestM:null,bigWin:0,bigM:null,bestPct:0,bestPctM:null,maxStreak:0,form:[],titles:0};
  let run=0;
  for(const m of ms){
    const me=m.a===name?"a":"b",op=me==="a"?"b":"a",w=winner(m);
    const st=m[me+"Stars"],os=m[op+"Stars"],pc=m[me+"Pct"]||0;
    s.sf+=st;s.sa+=os;
    const res=w==="d"?"D":w===me?"W":"L";
    s[res.toLowerCase()]++;s.form.push(res);
    if(res==="W"){run++;s.maxStreak=Math.max(s.maxStreak,run);if(st-os>s.bigWin){s.bigWin=st-os;s.bigM=m}}else run=0;
    if(st>s.best){s.best=st;s.bestM=m}
    if(pc>s.bestPct){s.bestPct=pc;s.bestPctM=m}
  }
  s.form=s.form.slice(-5);
  if(analyse(t).champion===name)s.titles=1;
  return s;
}
/* all attackers of the chosen tournaments; `only` limits to one clan of one tournament */
function board(ts,only){
  const P={};
  for(const t of ts)for(const m of t.matches){
    if(!m.pl)continue;const fin=finished(m);
    for(const side of ["a","b"]){
      const team=m[side];if(only&&(only.t!==t.id||only.team!==team))continue;
      for(const p of m.pl[side]||[]){
        const k=p.t||p.n;
        const r=P[k]||(P[k]={key:k,tag:p.t,name:p.n,clans:[],th:0,wars:0,att:0,stars:0,three:0,perfect:0,pctSum:0,missed:0,best:0,log:[]});
        r.name=p.n;r.th=Math.max(r.th,p.h||0);
        const cl=`${team} (${TL(t)})`;if(!r.clans.includes(cl))r.clans.push(cl);
        let ws=0;
        p.a.forEach(([s,pc])=>{r.att++;r.stars+=s;ws+=s;if(s===3)r.three++;if(pc>=100)r.perfect++;r.pctSum+=pc});
        r.wars++;if(fin)r.missed+=Math.max(0,(m.apm||2)-p.a.length);
        r.best=Math.max(r.best,ws);
        r.log.push({t,m,team,opp:m[side==="a"?"b":"a"],att:p.a,ws});
      }
    }
  }
  return Object.values(P).map(r=>({...r,avg:r.att?r.pctSum/r.att:0})).sort((a,b)=>b.stars-a.stars||b.three-a.three||b.avg-a.avg||a.name.localeCompare(b.name));
}
const atk=([s,p])=>`${s}★ ${num(p)}%`;


const hero=()=>`<section class="hero"><h1 class="sr">MSK Tournaments · Clash of Clans Leagues</h1><img src="img/hero.svg" alt="MSK Tournaments, Clash of Clans Leagues" width="1280" height="698" fetchpriority="high" decoding="async"><div class="hero-t"><span>Real clan wars · 5v5, 10v10, 15v15 and 30v30${" · Session "+esc(D.season||"2026-11")}</span><div><a class="btn" href="#cpl">CPL</a><a class="btn ghost" href="#trophy">MSK Trophy</a><a class="btn ghost" href="#fixtures">Fixtures</a></div></div></section>`;
const ticker=()=>{
  const ms=D.tournaments.flatMap(t=>t.matches.map(m=>({...m,tn:TL(t)}))).sort((a,b)=>byTime(b,a)).slice(0,10);
  return `<div class="ticker" aria-label="Latest wars">${ms.length?ms.map(m=>`<span class="tk"><b>${esc(m.tn)}</b>${esc(m.a)}<i>${num(m.aStars)}–${num(m.bStars)}</i>${esc(m.b)}${m.state==="inWar"?"<em>LIVE</em>":""}</span>`).join(""):`<span class="tk">Scores appear here when the first wars are played.</span>`}</div>`;
};
const featured=(mode)=>{
  const m=D.tournaments.flatMap(t=>t.matches.filter(x=>x.state==="inWar").map(x=>({...x,tn:TL(t)})))[0];
  let a,b,mid="",lab;
  if(mode==="live"&&!m)return "";
  if(m&&mode!=="next"){a=m.a;b=m.b;mid=`<span class="sc">${num(m.aStars)} : ${num(m.bStars)}</span>`;lab=`Live now · ${m.tn}`}
  else{
    const t=T(defTour())||D.tournaments[0];if(!t)return "";
    const played=new Set(t.matches.filter(x=>x.stage==="league").map(x=>key(x.a,x.b)));
    const f=(t.fixtures||[]).find(f=>!played.has(key(f.a,f.b)));if(!f)return "";
    a=f.a;b=f.b;mid=`<span class="vs">VS</span>`;lab=`Next war · ${TL(t)} · Round ${f.round}`;
  }
  return `<section class="vsbox" style="background-image:url(img/vs.svg)"><div class="vslab">${esc(lab)}</div><div class="vsrow"><div class="s l">${crest(a,64)}<span>${esc(a)}</span></div><div class="m">${mid}</div><div class="s r">${crest(b,64)}<span>${esc(b)}</span></div></div></section>`;
};
const awards=()=>{
  const b=board(D.tournaments);if(!b.length)return "";
  const pick=(f,min)=>b.filter(r=>r.att>=(min||1)).map(r=>({r,v:f(r)})).filter(x=>x.v>0).sort((x,y)=>y.v-x.v||y.r.stars-x.r.stars)[0];
  const defs=[["Most stars",r=>r.stars,0,v=>v+" ★"],["Most 3★ attacks",r=>r.three,0,v=>v],["Highest average",r=>r.avg,4,v=>num(v,1)+"%"],["Best single war",r=>r.best,0,v=>v+" ★"],["Most 100% hits",r=>r.perfect,0,v=>v]];
  return `<section><h2>Top performers <small><a href="#players">all members</a></small></h2><div class="awards">${defs.map(([n,f,mn,fmt])=>{const x=pick(f,mn);return x?`<div class="award"><div class="k">${n}</div><div class="v big">${fmt(x.v)}</div><div class="who">${plLink(x.r)}</div><div class="note">${esc(x.r.clans[0]||"")}</div></div>`:""}).join("")}</div></section>`;
};
const hall=()=>{
  const cur=D.tournaments.map(t=>({t:TL(t),team:analyse(t).champion,season:D.season||""})).filter(x=>x.team);
  const past=((H&&H.seasons)||[]).flatMap(s=>(s.teams||[]).filter(r=>r.result==="Champion").map(r=>({t:String(r.tournament||"").replace(/\s*vs\s*/g,"v"),team:r.team,season:s.season}))).sort((a,b)=>b.season.localeCompare(a.season));
  const list=[...cur,...past],lead=list[0];
  return `<section><h2>Hall of fame <small><a href="#champions">all seasons</a></small></h2><div class="hall"><div class="hf" style="background-image:url(img/champions.webp)" role="img" aria-label="Champions"><div class="hf-n">${lead?`<small>${esc(lead.t)}</small>${esc(lead.team)}`:"To be decided"}</div><div class="hf-s">Season ${esc(lead?lead.season:(D.season||""))}</div></div>
  <div class="list"><div class="war-h"><span>Champions</span><span>${list.length}</span></div>${list.length?list.slice(0,12).map(x=>`<div class="match" style="grid-template-columns:64px 1fr auto"><b>${esc(x.t)}</b><span>${esc(x.team)}</span><span class="note">${esc(x.season)}</span></div>`).join(""):`<div class="empty">The first champions appear here.</div>`}</div></div></section>`;
};

V.home=()=>{
  const recent=D.tournaments.flatMap(t=>t.matches.filter(finished).map(m=>({...m,tn:t.name}))).sort((a,b)=>byTime(b,a)).slice(0,5);
  const next=D.tournaments.flatMap(t=>{
    const played=new Set(t.matches.filter(m=>m.stage==="league").map(m=>key(m.a,m.b)));
    return (t.fixtures||[]).filter(f=>!played.has(key(f.a,f.b))).slice(0,2).map(f=>({...f,t}));
  }).slice(0,6);
  const top=board(D.tournaments).slice(0,5);
  return `${D.sample?`<div class="banner"><b>Sample data.</b> The clans, members and results are examples so you can see how the site looks. Your real data replaces them.</div>`:""}
  ${ex("regAd")}${ex("warAd",true)}${ex("homeEvents",true)}${ex("appAd")}${hero()}${featured("live")}${ex("tvBox")}${ex("myClan")}${featured("next")}${ticker()}${ex("countdown")}${HX("predict",ex("predictBox"))}${HX("fantasy",ex("fantasyBox"))}
  <section><h2>Tournaments</h2><div class="grid">${HX("cpl",`<a class="tc" href="#cpl"><img class="lg sm" src="img/logo/cpl.svg" alt="" width="56" height="56"><div class="k">CPL</div><div class="v">Clan Premier League</div><div class="note">15v15 and 30v30 · all leagues</div></a>`)}${HX("academy",`<a class="tc" href="#academy"><img class="lg sm" src="img/logo/cpl5.svg" alt="" width="56" height="56" onerror="this.src='img/logo/cpl.svg'"><div class="k">Academy</div><div class="v">5v5 and 10v10 · friendly wars</div><div class="note">21st to 29th · 8 clans each</div></a>`)}${HX("trophy",`<a class="tc" href="#trophy"><img class="lg sm" src="img/logo/trophy.svg" alt="" width="56" height="56"><div class="k">MSK Trophy</div><div class="v">World Cup · Knockout · Triseries · Four Squares</div><div class="note">15v15 and 30v30 events</div></a>`)}${ex("isAdmin")?`<a class="tc" href="#test"><div class="k">Test · admin</div><div class="v">See how a tournament runs</div><div class="note">A made-up league you can play round by round</div></a>`:""}</div></section>
  <div class="two">
    ${HX("fixtures",`<section><h2>Next fixtures <small><a href="#fixtures">all fixtures</a></small></h2>${next.length?`<div class="list">${next.map(f=>`<div style="padding:6px 14px 0" class="note">${f.t.name} · Round ${f.round}${fxTime(f)?" · "+esc(fxTime(f)):""}</div>${pairRow(f.a,f.b)}`).join("")}</div>`:`<div class="list"><div class="empty">No fixtures left to play.</div></div>`}</section>`)}
    ${HX("players",`<section><h2>Top attackers <small><a href="#players">full ranking</a></small></h2>${top.length?table([{h:"#",cls:"pos",f:(r,i)=>i+1},{h:"Member",l:1,cls:"name",f:r=>plLink(r)},{h:"★",f:r=>r.stars},{h:"3★",f:r=>r.three},{h:"Avg %",f:r=>num(r.avg,1)}],top):`<div class="list"><div class="empty">Member stats appear after the first war.</div></div>`}</section>`)}
  </div>
  ${HX("records",awards())}
  ${HX("records",ex("mvp"))}${HX("news",ex("news"))}
  ${HX("fixtures",`<section><h2>Latest results</h2>${recent.length?`<div class="list">${recent.map(m=>`<div style="padding:6px 14px 0" class="note">${esc(m.tn)} · ${stageName[m.stage]||""}</div>${matchRow(m)}`).join("")}</div>`:`<div class="list"><div class="empty">No wars played yet. Results appear here a few minutes after each clan war ends.</div></div>`}</section>`)}
  ${HX("halloffame",hall())}
  ${ex("share")}
  ${ex("isAdmin")?adminBox():""}`;
};

V.tournament=id=>{
  const t=T(id);if(!t)return V.home();
  const a=analyse(t);
  const tabs=[["table","Table"],["results","Results"],["remaining","Remaining"],["knockout","Knockout"],["charts","Charts"],["teams","Clans"]];
  let body="";
  const ph=ex("cplPhase",t)||"run",mc=X.mineClan?X.mineClan():"",isMine=c=>mc&&String(c.tag||"").toUpperCase()===mc;
  const regList=rg=>`<div class="list">${rg.map(c=>`<div class="pn-r${isMine(c)?" mine":""}" style="padding:10px 14px;display:flex;align-items:center;gap:10px">${c.badge?`<img src="${esc(c.badge)}" alt="" width="32" height="32" loading="lazy">`:""}<b>${esc(c.name)}</b>${isMine(c)?` <span class="chip">Your clan</span>`:""}${c.bot?` <span class="chip muted bot">BOT</span>`:""}<small class="note">${c.bot?"":esc(c.tag)}</small></div>`).join("")}</div>`;
  if(ph==="before"){
    const rg=X.mineFirst?X.mineFirst(t.registered||[],c=>c.tag):(t.registered||[]);
    return `${D.sample?`<div class="banner"><b>Sample data.</b> Example clans and results.</div>`:""}
  <div class="page-title"><h1 class="lgh"><img class="lg" src="img/logo/cpl${t.size}.svg" alt="" width="84" height="84" onerror="this.replaceWith(Object.assign(document.createElement('span'),{innerHTML:emblem(${t.size},52)}))"><span>CPL ${t.size}</span></h1><p><span class="chip">Registration open</span> &nbsp;Fixtures, brackets and scores appear when the tournament starts.</p></div>
  ${ex("cplTop",t)}
  <section><h2>Registered clans (${rg.length} of 8)</h2>${rg.length?regList(rg):`<div class="list"><div class="empty">No clan has joined yet.</div></div>`}</section>`;
  }
  if(state.tab==="table"){
    const rg=X.mineFirst?X.mineFirst(t.registered||[],c=>c.tag):(t.registered||[]);
    body=(rg.length?`<section><h2>Registered clans (${rg.length} of 8)</h2>${regList(rg)}<p class="note">The league table starts when the 8th clan joins. The placeholder clans below are replaced then.</p></section>`:"")+table([
      {h:"#",cls:"pos",f:(r,i)=>i+1},{h:"Clan",l:1,cls:"name",f:r=>teamLink(t,r.team)},
      {h:"P",f:r=>r.p},{h:"W",f:r=>r.w},{h:"D",f:r=>r.d},{h:"L",f:r=>r.l},
      {h:"Stars",f:r=>`${r.sf}–${r.sa}`},{h:"Diff",f:r=>sgn(r.sf-r.sa)},{h:"Avg %",f:r=>r.p?num(r.pct/r.p,1):"–"},{h:"Pts",cls:"pts",f:r=>r.pts}
    ],a.table,(r,i)=>i<4?"q":"")+`<p class="note">Top 4 (marked) go to the semi-finals${a.leagueDone?"":" once all "+a.total+" league wars are played"}. Win ${t.win??3}, draw ${t.draw??1}. Ties are split by star difference, stars won, then average destruction.</p>`;
  }else if(state.tab==="results"){
    const groups=["F","SF","league","extra"].map(s=>[s,t.matches.filter(m=>m.stage===s).sort((x,y)=>byTime(y,x))]).filter(g=>g[1].length);
    body=groups.length?groups.map(([s,ms])=>`<div class="list" style="margin-bottom:14px"><div class="war-h"><span>${stageName[s]}</span><span>${ms.length} ${ms.length===1?"war":"wars"}</span></div>${ms.map(matchRow).join("")}</div>`).join(""):`<div class="list"><div class="empty">No wars played yet.</div></div>`;
  }else if(state.tab==="remaining"){
    body=a.remaining.length?`<div class="list"><div class="war-h"><span>League wars still to play</span><span>${a.remaining.length}</span></div>${a.remaining.map(([x,y])=>pairRow(x,y)).join("")}</div>`:`<div class="list"><div class="empty">All league wars are played.</div></div>`;
  }else if(state.tab==="knockout"){
    body=knockout(a);
  }else if(state.tab==="charts"){
    body=ex("tcharts",t,a);
  }else{
    const tl=t.teams.map((x,i)=>Object.assign({},x,{_i:i})),tm=X.mineFirst?X.mineFirst(tl,r=>r.tag):tl;
    body=table([{h:"#",cls:"pos",f:(r,i)=>i+1},{h:"Clan",l:1,cls:"name",f:r=>`${crest(r.name,22)} <a href="#team-${esc(t.id)}-${r._i}">${esc(r.name)}</a> ${isMine(r)?`<span class="chip">Your clan</span>`:""} ${ex("flag",r.name)}`},...(ex("isAdmin")?[{h:"Clan tag",l:1,f:r=>esc(r.tag||"–")}]:[])],tm,r=>isMine(r)?"mine":"");
  }
  return `${D.sample?`<div class="banner"><b>Sample data.</b> Example clans and results.</div>`:""}
  <div class="page-title"><h1 class="lgh"><img class="lg" src="img/logo/cpl${t.size}.svg" alt="" width="84" height="84" onerror="this.replaceWith(Object.assign(document.createElement('span'),{innerHTML:emblem(${t.size},52)}))"><span>CPL ${t.size}</span></h1><p>${statusChip(a.status)} &nbsp;${a.done} of ${a.total} league wars played${a.live.length?` · ${a.live.length} live now`:""}${D.updated?` · updated ${esc(new Date(D.updated).toLocaleString("en-GB",{dateStyle:"medium",timeStyle:"short",timeZone:"UTC"})+" UTC")}`:""}</p></div>
  ${ex("cplTop",t)}
  <section><div class="controls">${seg("tab",tabs,state.tab)}</div>${body}</section>`;
};
function knockout(a){
  const box=(title,p,cls)=>`<div class="bk ${cls||""}${p.m&&finished(p.m)?" win":""}"><div class="war-h"><span>${title}</span><span>${p.m?(finished(p.m)?"Final result":"Live"):""}</span></div>${p.m?matchRow(p.m):pairRow(p.x,p.y)}</div>`;
  return `${a.champion?`<div class="champ"><span class="note">Champion</span><b>${esc(a.champion)}</b></div>`:""}
    ${a.leagueDone?"":`<p class="note">Provisional. These pairings follow the table now and can change until all league wars are played.</p>`}
    <div class="bracket"><div class="bk-l">${box("Semi-final 1 · 1st vs 4th",a.sf[0],"bk-s bk-s1")}${box("Semi-final 2 · 2nd vs 3rd",a.sf[1],"bk-s bk-s2")}</div>${box("Final",a.fin,"bk-f"+(a.sf.every(x=>x.m&&finished(x.m))?" ready":"")+(a.champion?" champ":""))}</div>`;
}

V.fixtures=()=>{
  const id=inScope(state.fx)?state.fx:defTour();const t=T(id)||D.tournaments[0];const a=analyse(t);
  const lg=t.matches.filter(m=>m.stage==="league");
  const fc=t.teams.some(x=>x.name===state.fxClan)?state.fxClan:"";
  const mine=f=>!fc||f.a===fc||f.b===fc;
  const rounds=[...new Set((t.fixtures||[]).filter(mine).map(f=>f.round))].sort((x,y)=>x-y);
  FXLINK=true;
  const sched=rounds.map(r=>{
    const fs=t.fixtures.filter(f=>f.round===r&&mine(f));
    const rows=fs.map(f=>({f,m:lg.find(m=>key(m.a,m.b)===key(f.a,f.b))}));
    const played=rows.filter(x=>x.m&&finished(x.m)).length;
    return `<div class="list" style="margin-bottom:14px"><div class="war-h"><span>Round ${r}</span><span>${played} of ${rows.length} played</span></div>${rows.map(({f,m})=>m?matchRow(m):`${f.date?`<div style="padding:8px 14px 0" class="note">📅 ${esc(fxTime(f))}</div>`:""}${pairRow(f.a,f.b)}`).join("")}</div>`;
  }).join("");
  FXLINK=false;
  const clanBar=fc?`<div class="fxbar">Showing only <b>${crest(fc,22)} ${esc(fc)}</b> <button type="button" class="btn ghost" data-s="fxClan" data-v="">Show all clans</button></div>`:`<p class="note">Tap a clan name to see only that clan's fixtures.</p>`;
  return `<div class="page-title"><h1>Fixtures</h1><p>League schedule and the knockout. Played wars show the score.</p></div>
  <section><div class="controls">${tourSeg("fx",t.id)}</div>${clanBar}
  ${sched||`<div class="list"><div class="empty">No schedule yet. Add the <b>fixtures</b> sheet to the Excel file.</div></div>`}
  ${fc?"":`<h2 style="font-size:22px;text-transform:uppercase;margin:24px 0 12px">Knockout</h2>${knockout(a)}`}</section>`;
};

V.teams=()=>{
  const id=inScope(state.tm)?state.tm:defTour();const t=T(id)||D.tournaments[0];
  const hb=ex("hideBots"),rows=t.teams.map((x,i)=>({i,name:x.name,s:teamStats(t,x.name),bot:x.bot})).filter(r=>!(hb&&r.bot)).sort((p,q)=>q.s.w-p.s.w||(q.s.sf-q.s.sa)-(p.s.sf-p.s.sa)||p.i-q.i);
  return `<div class="page-title"><h1>Clans</h1><p>Record of every clan: wars, results, best performances and form.</p></div>
  <section>${ex("botSwitch")}<div class="controls">${tourSeg("tm",t.id)}</div>
  ${table([{h:"#",cls:"pos",f:(r,i)=>i+1},{h:"Clan",l:1,cls:"name",f:r=>`${crest(r.name,22)} <a href="#team-${esc(t.id)}-${r.i}">${esc(r.name)}</a> ${ex("flag",r.name)}`},
    {h:"Wars",f:r=>r.s.wars},{h:"W",f:r=>r.s.w},{h:"D",f:r=>r.s.d},{h:"L",f:r=>r.s.l},{h:"Win %",f:r=>r.s.wars?num(r.s.w/r.s.wars*100):"–"},
    {h:"Stars",f:r=>`${r.s.sf}–${r.s.sa}`},{h:"Best war",f:r=>r.s.best?`${r.s.best}/${tMax(t)}`:"–"},{h:"Biggest win",f:r=>r.s.bigWin?"+"+r.s.bigWin:"–"},{h:"Streak",f:r=>r.s.maxStreak||"–"},
    {h:"Form",l:1,f:r=>r.s.form.map(chipRes).join(" ")||"–"},{h:"Titles",f:r=>r.s.titles?`<span class="chip gold">${r.s.titles}</span>`:"–"}],rows)}</section>${ex("dirBox")}`;
};

V.team=(id,i)=>{
  const t=T(id),name=t.teams[i].name,s=teamStats(t,name),a=analyse(t);
  const pos=a.table.findIndex(r=>r.team===name)+1;
  const hist=t.matches.filter(m=>m.a===name||m.b===name).sort((x,y)=>byTime(y,x));
  const pl=board([t],{t:t.id,team:name});
  const card=(k,v,sub)=>`<div class="card"><div class="k">${k}</div><div class="v big">${v}</div>${sub?`<div class="note">${sub}</div>`:""}</div>`;
  const opp=m=>m&&esc(m.a===name?m.b:m.a);
  return `<div class="page-title"><div><div class="note"><a href="#teams" data-s="tm" data-v="${esc(t.id)}">← Clans</a> · CPL ${t.size}</div><h1 style="display:flex;align-items:center;gap:12px">${crest(name,48)}<span>${esc(name)}</span></h1></div><p>${t.teams[i].tag?esc(t.teams[i].tag)+" · ":""}${a.done?`League position ${pos} of ${t.teams.length}`:"League not started"}${s.titles?` · <span class="chip gold">Champion</span>`:""}</p></div>
  ${ex("teamLinks",t,i)}
  <section><h2>Record</h2><div class="grid">
    ${card("Wars",s.wars,`${s.w}W ${s.d}D ${s.l}L`)}
    ${card("Stars won",`${s.sf}`,`${s.sa} against`)}
    ${card("Best war",s.best?`${s.best} of ${tMax(t)} ★`:"–",s.bestM?"vs "+opp(s.bestM):"")}
    ${card("Biggest win",s.bigWin?"+"+s.bigWin+" ★":"–",s.bigM?"vs "+opp(s.bigM):"")}
    ${card("Best destruction",s.bestPct?num(s.bestPct,1)+"%":"–",s.bestPctM?"vs "+opp(s.bestPctM):"")}
    ${card("Win streak",s.maxStreak||"–",s.form.length?"Form "+s.form.join(" "):"")}
  </div></section>
  ${ex("teamCharts",t,name)}
  <section><h2>Members <small>${pl.length} attackers</small></h2>${pl.length?table([{h:"#",cls:"pos",f:(r,k)=>k+1},{h:"Member",l:1,cls:"name",f:r=>plLink(r)},{h:"TH",f:r=>r.th||"–"},{h:"Wars",f:r=>r.wars},{h:"★",f:r=>r.stars},{h:"3★",f:r=>r.three},{h:"Avg %",f:r=>num(r.avg,1)},{h:"Missed",f:r=>r.missed}],pl):`<div class="list"><div class="empty">No member data yet.</div></div>`}</section>
  <section><h2>War history</h2>${hist.length?`<div class="list">${hist.map(m=>`<div style="padding:6px 14px 0" class="note">${stageName[m.stage]||""}</div>${matchRow(m)}`).join("")}</div>`:`<div class="list"><div class="empty">No wars played yet.</div></div>`}</section>`;
};

function bestCards(b){
  const top=(f,minAtt)=>b.filter(r=>r.att>=(minAtt||1)).map(r=>({r,v:f(r)})).filter(x=>x.v>0).sort((x,y)=>y.v-x.v||y.r.stars-x.r.stars).slice(0,3);
  const defs=[["Most stars",r=>r.stars,0,v=>v+" ★"],["Most 3★ attacks",r=>r.three,0,v=>v],["Highest average",r=>r.avg,4,v=>num(v,1)+"%"],["Most 100% hits",r=>r.perfect,0,v=>v],["Best single war",r=>r.best,0,v=>v+" ★"]];
  return `<div class="grid">${defs.map(([n,f,mn,fmt])=>{const t3=top(f,mn);return `<div class="card"><div class="k">${n}${mn?` (min ${mn} attacks)`:""}</div>${t3.length?t3.map((x,i)=>`<div class="lb"><span class="n">${i+1}</span><span class="who">${plLink(x.r)}</span><b>${fmt(x.v)}</b></div>`).join(""):`<div class="note">No data yet</div>`}</div>`}).join("")}</div>`;
}
V.players=()=>{
  const pt=state.pt||"all";
  const ts=pt==="all"?scoped():[T(pt)].filter(Boolean);
  const b=board(ts);
  const q=(state.pq||"").toLowerCase();
  const sel=state.player&&b.find(r=>r.key===state.player);
  const list=b.map((r,i)=>({...r,rank:i+1})).filter(r=>!q||r.name.toLowerCase().includes(q)||r.clans.join(" ").toLowerCase().includes(q));
  const shown=state.pAll||q?list.slice(0,100):list.slice(0,50);
  let card="";
  if(sel){
    const rank=b.findIndex(r=>r.key===sel.key)+1;
    const c=(k,v)=>`<div class="card"><div class="k">${k}</div><div class="v big">${v}</div></div>`;
    card=`<section class="pcard"><div class="controls" style="justify-content:space-between"><h2 style="font-size:26px;text-transform:uppercase">${esc(sel.name)} <small>#${rank} · ${esc(sel.tag||"")} · ${esc(sel.clans.join(", "))}</small></h2><button class="btn ghost" data-s="player" data-v="">Close</button></div>
      <div class="grid">${c("Wars",sel.wars)}${c("Attacks",sel.att)}${c("Stars",sel.stars)}${c("3★ attacks",sel.three)}${c("100% hits",sel.perfect)}${c("Average",num(sel.avg,1)+"%")}${c("Missed attacks",sel.missed)}${c("Best war",sel.best+" ★")}</div>
      <div style="margin-top:12px">${table([{h:"War",l:1,f:r=>`${esc(r.t.name)} · ${stageName[r.m.stage]||""}`},{h:"Clan",l:1,f:r=>esc(r.team)},{h:"Against",l:1,f:r=>esc(r.opp)},{h:"Attacks",l:1,f:r=>r.att.length?r.att.map(atk).join(" · "):"No attack"},{h:"★",f:r=>r.ws}],[...sel.log].sort((x,y)=>byTime(y.m,x.m)))}</div></section>`;
  }
  return `<div class="page-title"><h1>Members</h1><p>Member ranking and best attackers. Ranked by stars, then 3★ attacks, then average destruction.</p></div>
  ${card}
  <section><div class="controls">${tourSeg("pt",pt,true)}<input type="search" id="pq" placeholder="Search a member or clan" value="${esc(state.pq||"")}" aria-label="Search a member or clan"></div>
  ${b.length?`<h2>Best members</h2>${bestCards(b)}<h2 style="margin-top:28px">Ranking <small>${list.length} players</small></h2>
  ${table([{h:"Rank",cls:"pos",f:r=>r.rank},{h:"Member",l:1,cls:"name",f:r=>plLink(r)},{h:"Clan",l:1,f:r=>esc(r.clans[r.clans.length-1])},{h:"TH",f:r=>r.th||"–"},{h:"Wars",f:r=>r.wars},{h:"Attacks",f:r=>r.att},{h:"★",cls:"pts",f:r=>r.stars},{h:"3★",f:r=>r.three},{h:"100%",f:r=>r.perfect},{h:"Avg %",f:r=>num(r.avg,1)},{h:"Missed",f:r=>r.missed}],shown)}
  ${!state.pAll&&!q&&list.length>50?`<p><button class="btn ghost" data-s="pAll" data-v="1">Show all ${list.length} players</button></p>`:""}`:`<div class="list"><div class="empty">Member stats appear after the first war is read from the API.</div></div>`}</section>`;
};

{const _pl=V.players;V.players=()=>{const h=_pl();return window.X&&X.playersFill?X.playersFill(h):h}}
V.records=()=>{
  const rt=state.rt||"all";
  const ts=rt==="all"?scoped():[T(rt)].filter(Boolean);
  const C=[];ts.forEach(t=>t.teams.forEach((x,i)=>{const s=teamStats(t,x.name);if(s.wars)C.push({t,i,s,name:x.name})}));
  const pick=f=>{let b=null;for(const c of C){const v=f(c);if(v&&v.value>0&&(!b||v.rate>b.rate))b={c,...v}}return b};
  const tcard=(label,r)=>{
    if(!r)return `<div class="card"><div class="k">${label}</div><div class="note">No data yet</div></div>`;
    const opp=r.m?` vs ${esc(r.m.a===r.c.name?r.m.b:r.m.a)}`:"";
    return `<div class="card"><div class="k">${label}</div><div class="v big">${r.show}</div><div class="v"><a href="#team-${esc(r.c.t.id)}-${r.c.i}">${esc(r.c.name)}</a></div><div class="note">${TL(r.c.t)}${opp}</div></div>`;
  };
  const teamCards=[
    tcard("Most stars in a war",pick(c=>c.s.best?{value:c.s.best,rate:c.s.best/tMax(c.t),show:`${c.s.best} of ${tMax(c.t)} ★`,m:c.s.bestM}:null)),
    tcard("Biggest win",pick(c=>c.s.bigWin?{value:c.s.bigWin,rate:c.s.bigWin/tMax(c.t),show:`+${c.s.bigWin} ★`,m:c.s.bigM}:null)),
    tcard("Highest destruction",pick(c=>c.s.bestPct?{value:c.s.bestPct,rate:c.s.bestPct,show:num(c.s.bestPct,1)+"%",m:c.s.bestPctM}:null)),
    tcard("Longest win streak",pick(c=>c.s.maxStreak?{value:c.s.maxStreak,rate:c.s.maxStreak+c.t.size/1000,show:c.s.maxStreak+" wars"}:null)),
    tcard("Best win rate (5+ wars)",pick(c=>c.s.wars>=5&&c.s.w?{value:c.s.w,rate:c.s.w/c.s.wars+c.s.wars/1e4,show:num(c.s.w/c.s.wars*100)+"%"}:null))
  ].join("");
  const b=board(ts);
  const bp=(label,f,fmt,mn)=>{
    const x=b.filter(r=>r.att>=(mn||1)).map(r=>({r,v:f(r)})).filter(x=>x.v>0).sort((p,q)=>q.v-p.v)[0];
    return x?`<div class="card"><div class="k">${label}</div><div class="v big">${fmt(x.v)}</div><div class="v">${plLink(x.r)}</div><div class="note">${esc(x.r.clans[x.r.clans.length-1])}</div></div>`:`<div class="card"><div class="k">${label}</div><div class="note">No data yet</div></div>`;
  };
  const playerCards=[bp("Most stars",r=>r.stars,v=>v+" ★"),bp("Most 3★ attacks",r=>r.three,v=>v),bp("Highest average (4+ attacks)",r=>r.avg,v=>num(v,1)+"%",4),bp("Most 100% hits",r=>r.perfect,v=>v),bp("Best single war",r=>r.best,v=>v+" ★")].join("");
  const hof=D.tournaments.map(t=>{
    const a=analyse(t),f=a.fin.m,ru=f&&finished(f)?(winner(f)==="b"?f.a:f.b):null,top=board([t])[0];
    return {t,champ:a.champion,ru,top};
  });
  return `<div class="page-title"><h1>Records</h1><p>Best clan and member performances${rt==="all"?" across all tournaments. Clan records compare by share of the maximum possible stars, so a 5v5 war and a 50v50 war are fair to each other":""}.</p></div>
  <section><div class="controls">${tourSeg("rt",rt,true)}</div>
  <h2>Clan records</h2><div class="grid">${teamCards}</div>
  <h2 style="margin-top:28px">Member records</h2><div class="grid">${playerCards}</div></section>
  <section><h2>Hall of fame</h2>${table([{h:"Tournament",l:1,cls:"name",f:r=>`<a href="#t-${esc(r.t.id)}">${r.t.size} vs ${r.t.size}</a>`},{h:"Champion",l:1,f:r=>r.champ?`<b>${teamLink(r.t,r.champ)}</b>`:"–"},{h:"Runner-up",l:1,f:r=>r.ru?teamLink(r.t,r.ru):"–"},{h:"Top attacker",l:1,f:r=>r.top?`${plLink(r.top)} <span class="note">${r.top.stars} ★</span>`:"–"}],hof)}</section>`;
};

V.rules=()=>`<img class="strip" src="img/rules.svg" loading="lazy" decoding="async" width="1280" height="714" alt="How to register and rules" style="aspect-ratio:1376/768;object-fit:cover;max-height:340px"><div class="page-title"><h1>Rules</h1><p>How every tournament is played.</p></div>
  ${ex("rulesLang")}
  ${ex("cplRules")}
  ${D.rules.map(s=>`<section class="rule-sec"><h2 style="font-size:22px;text-transform:uppercase">${esc(s.section)}</h2><ol>${s.items.map(i=>`<li>${esc(i)}</li>`).join("")}</ol></section>`).join("")}
  ${ex("rulesExtra")}`;

function adminBox(){return `<div class="admin"><div><b>Preview an Excel file</b><div class="note">Upload the clans, fixtures and matches workbook to see it here. It stays on this device only.</div></div><div style="display:flex;gap:8px"><button class="btn" id="up">Upload Excel</button><button class="btn ghost" id="reset">Reset</button><a class="btn ghost" href="https://raw.githubusercontent.com/CPLTOURNAMENT/coc-data/main/TCPL_backup.xlsx" style="text-decoration:none">Download backup</a></div></div>`}

/* ---------- router ---------- */
const MAIN=[["home","Home"],["myclan","My clan overview"],["cplpoints","CPL points table"],["cplscores","CPL scoreboard"],["leagues","CPL"],["league-uscpl","US League"],["league-acpl","Americas League"],["league-sacpl","South Asia League"],["league-apcpl","Asia-Pacific League"],["league-ecpl","European League"],["league-macpl","MENA & Africa League"],["mskpoints","MSK Trophy points table"],["mskscores","MSK Trophy scoreboard"],["acpoints","Academy points table"],["acscores","Academy scoreboard"],["intpoints","Internal 5v5 points table"],["intscores","Internal 5v5 scoreboard"],["intteams","Internal 5v5 teams"],["intplayers","Internal 5v5 players"],["intrank","Internal 5v5 ranking"],["intfixtures","Internal 5v5 fixtures"],["intrules","Internal 5v5 rules"],["intcompare","Internal 5v5 compare"],["intchamps","Internal 5v5 champions"],["inth2h","Internal 5v5 head to head"],["fixtures","Fixtures"],["tournaments","Tournaments"],["fantasy","Fantasy"],["teams","Clans"],["players","Members"],["rank","Rankings"],["calendar","Calendar"],["news","News"],["h2h","Head to head"],["chat","Chat"],["account","Account"],["records","Records"],["champions","Champions"],["compare","Compare"],["rules","Rules"],["register","Register"],["clanhub","Clan hub"],["find","Find a clan"],["recruit","Recruiting"],["internal","Internal 5v5"],["academy","Academy"],["warhub","War report"],["board","Leaderboards"],["insights","Insights"],["halloffame","Hall of Fame"],["heroplanner","Hero & CWL readiness"],["alliance","Clan family"],["warplan","War plan"],["warlog","War log"],["speedrun","Clan Games"],["warroom","War room"],["scoutnews","COC Events"],["about","About us"],["notifications","Notifications"],["app","Get the app"],["freerewards","Free rewards"],["cotw","Clan of the week"],["profile","Profiles"],["activity","Donations & activity"],["raids","Capital raids"],["cwlbonus","CWL bonus"]];
function route(){
  const h=(location.hash||"#home").slice(1);let m;
  if(D){
    if((m=/^t-(\w+)$/.exec(h))&&T(m[1]))return {page:"t",id:m[1]};
    if((m=/^team-(\w+)-(\d+)$/.exec(h))&&T(m[1])&&T(m[1]).teams[+m[2]])return {page:"team",id:m[1],i:+m[2]};
    if((m=/^tn-([\w-]+)$/.exec(h)))return {page:"tn",id:m[1]};
    if((m=/^p-(\w+)$/.exec(h)))return {page:"player",tag:m[1]};
    if((m=/^profile-(\w+)$/.exec(h)))return {page:"profile",tag:m[1]};
    if((m=/^clan-(\w+)$/.exec(h)))return {page:"clan",tag:m[1]};
    if((m=/^m-(.+)$/.exec(h)))return {page:"match",id:decodeURIComponent(m[1])};
    if((m=/^overlay(?:-(\w+))?$/.exec(h)))return {page:"overlay",id:m[1]||""};
  }
  return {page:MAIN.some(x=>x[0]===h)||["admin","all","screen","panel",...((window.X&&X.hiddenPages)||[])].includes(h)?h:"myclan"};
}
/* ---------- header: top tabs, and the second row with the pages of the open tab ---------- */
const SUB_T=[["teams","Clans"],["players","Members"],["rank","Ranking"],["calendar","Calendar"],["fixtures","Fixtures"],["h2h","Head to head"],["chat","Chat"],["records","Records"],["champions","Champions"],["compare","Compare"],["predict","Predict"],["rules","Rules"],["freerewards","Rewards"]];
const NAVG=[["home","Home"],["trophy","MSK Trophy",[["mskpoints","Points table"],["mskscores","Scoreboard"],...SUB_T]],["cpl","CPL",[["leagues","Overview"],["cplpoints","Global points table"],["cplscores","Global scoreboard"],...SUB_T]],["internal","Internal 5v5",[["internal","Internal 5v5"],["intpoints","Points table"],["intscores","Scoreboard"],["intteams","Teams"],["intplayers","Players"],["intrank","Ranking"],["intfixtures","Fixtures"],["intrules","Rules"],["intcompare","Compare"],["intchamps","Champions"],["inth2h","Head to head"]]],["academy","Academy",[["academy","Academy"],["acpoints","Points table"],["acscores","Scoreboard"],["teams","Teams"],["players","Players"],["rank","Ranking"],["fixtures","Fixtures"],["rules","Rules"],["compare","Compare"],["champions","Champions"],["records","Records"],["h2h","Head to head"]]],["tournaments","Tournaments"],
  ["clanhub","My clan",[["myclan","Overview"],["clanhub","Clan hub"],["speedrun","Clan games"],["register","Register your clan"],["cwlbonus","CWL bonus"],["raids","Capital raids"],["activity","Donations & activity"],["profile","Member profiles"],["warroom","War room"],["warlog","War logs"],["warplan","War plan"],["alliance","Clan family"],["heroplanner","Hero & CWL readiness"],["account","My profile"]]],["scoutnews","COC Events"],["fantasy","Fantasy"],["news","News"],["insights","Insight"],
  ["teams","Clans",[["teams","Clans"],["players","Members"],["find","Find a clan"],["recruit","Recruiting"],["board","Leaderboards"]]],["halloffame","Hall of fame"],["cotw","Clan of the week"],["app","Get the app"],["about","About us"]];
function pageKey(r){const p=r.page;return p==="player"?"players":p==="team"||p==="clan"?"teams":p==="match"?"fixtures":p==="t"||p==="tn"||p==="all"?"tournaments":String(p).indexOf("league-")===0?"leagues":p}
function activeGroup(r){
  const k=pageKey(r);
  if(k==="cpl"||k==="trophy"||k==="internal"||k==="academy"){state.grp=k;return k}
  const has=g=>g[0]===k||(g[2]&&g[2].some(x=>x[0]===k));
  const cur=NAVG.find(g=>g[0]===state.grp);
  if(cur&&has(cur))return cur[0];
  const c=NAVG.find(has);return c?c[0]:"";
}
document.addEventListener("click",e=>{const a=e.target.closest("#nav a, #drawer .dr-sub a");if(!a)return;const sb=a.closest(".dr-sub");if(!sb)state.grp=a.getAttribute("href").slice(1);else if({"dr-cpl":1,"dr-trophy":1,"dr-internal":1,"dr-academy":1,"dr-myclan":1}[sb.id])state.grp=sb.id==="dr-myclan"?"clanhub":sb.id==="dr-cpl"?"cpl":sb.id==="dr-internal"?"internal":sb.id==="dr-academy"?"academy":"trophy"});
const TOPHIDE=["notifications","trophy","cpl","academy","internal","clanhub","fantasy","insights","teams","halloffame","cotw","news","app","about","home","tournaments","scoutnews"];            // MSK Trophy and CPL are opened from the sidebar menu, not from the top bar
function myClanOf(){const so=window.X&&X.social,m=so&&so.me&&so.me(),u=so&&so.user&&so.user();if(!u||!m)return "";return ["captain","vice"].includes(m.role)&&m.clan?m.clan:(m.chatOk&&m.chatClan?m.chatClan:"")}
const SIDE_IC=new Set(["teams","players","calendar","h2h","chat","records","champions","compare","rules","register","clanhub","insights","speedrun","scoutnews","freerewards","cotw","raids","cwlbonus","activity","account","rank","power"]);
function drawNav(r){
  /* the My clan pages go into the shared page shell (worldcup.js): sidebar list + the tab bar above the page */
  const k=pageKey(r),mine=myClanOf(),staff=!!(window.X&&X.staff&&X.staff());
  const myPages=NAVG.find(g=>g[0]==="clanhub")[2];
  const list=(mine||staff?myPages.filter(x=>x[0]!=="register"||staff):myPages.filter(x=>x[0]==="myclan"||x[0]==="register")).filter(x=>!ex("hide",x[0]));
  window.__mcList=list;
  const on=h=>h===k?' aria-current="page"':"";
  /* same look as the CPL page: a label + plain links on top (main pages), then the icon list (the rest) */
  const MAIN=["myclan","clanhub","warroom","warlog","warplan"];
  const main=list.filter(x=>MAIN.includes(x[0])),more=list.filter(x=>!MAIN.includes(x[0]));
  const IC={speedrun:"M4 20V10M10 20V4M16 20v-7M22 20H2",register:"M12 5v14M5 12h14",cwlbonus:"m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z",raids:"M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z",activity:"M3 12h4l3-8 4 16 3-8h4",profile:"M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0",alliance:"M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 20a6 6 0 0 1 12 0M16 5a3 3 0 0 1 0 6M17 14a5 5 0 0 1 4 6",heroplanner:"M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM9 12l2 2 4-4",account:"M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0"};
  const ic=h=>`<svg viewBox="0 0 24 24"><path d="${IC[h]||"M3 5h18v14H3zM3 10h18"}"/></svg>`;
  const sb=$("#wc-side-nav");
  if(sb){
    let ev=$("#wc-ev-nav");
    if(!ev){ev=document.createElement("nav");ev.id="wc-ev-nav";ev.className="wc-side-nav wc-ev";ev.setAttribute("aria-label","My clan pages");
      const k1=document.createElement("div");k1.className="wc-side-k";k1.textContent="My clan";
      const k2=document.createElement("div");k2.className="wc-side-k";k2.id="wc-more-k";k2.style.marginTop="12px";k2.textContent="More";
      sb.parentNode.insertBefore(k1,sb);sb.parentNode.insertBefore(ev,sb);sb.parentNode.insertBefore(k2,sb)}
    ev.innerHTML=main.map(([h,n])=>`<a href="#${h}" data-k="${h}"${on(h)} class="${h===k?"on":""}">${n}</a>`).join("");
    sb.hidden=false;const mk=$("#wc-more-k");if(mk)mk.hidden=!more.length;
    sb.innerHTML=more.map(([h,n])=>`<a href="#${h}" data-k="${h}"${on(h)} class="${h===k?"on":""}">${ic(h)}${n}</a>`).join("");
  }
  const tn=$("#mc-nav");if(tn)tn.innerHTML=main.map(([h,n])=>`<a href="#${h}"${h===k?' class="on"':""}>${n}</a>`).join("");
  const tb=$("#mc-tabs");if(tb){tb.innerHTML=list.map(([h,n])=>`<a href="#${h}" data-k="${h}"${on(h)} class="${h===k?"on":""}">${n}</a>`).join("");const cur=tb.querySelector(".on");if(cur)tb.scrollLeft=cur.offsetLeft-(tb.clientWidth-cur.offsetWidth)/2}
  if(X.mcNav)X.mcNav(k,staff,!!mine);
  const bl=$("#wc-bell");if(bl)bl.style.display="none";
  document.title=((list.find(x=>x[0]===k)||list[0]||[0,"My clan"])[1])+" · MSK My clan";
}
document.addEventListener("click",e=>{const b=e.target.closest("#side .sidebtn");if(b){const s=$("#side");s.classList.toggle("open");b.setAttribute("aria-expanded",s.classList.contains("open"));return}if(e.target.closest("#side .sidelist a"))$("#side").classList.remove("open")});
const hubHtml=(kick,title,intro,btns,h2,cards)=>`<section class="wc-hero wc-sec" id="overview" style="padding-top:0"><div class="wc-hero-t"><div class="wc-kick">Clash of Clans · ${kick}</div><h1>${title}</h1>
    <p>${intro}</p>
    <div class="wc-cta">${btns.map(([h,n,g])=>`<a class="wc-btn${g?" ghost":""}" href="${h}">${n}</a>`).join("")}</div></div>
    <div class="wc-hero-img"><img src="img/hero.svg" alt="" loading="eager" decoding="async"></div></section>
    ${cards.length?`<section class="wc-sec"><h2 class="wc-h2">${h2} <small>tap one to open it</small></h2><div class="wc-evg">${cards.map(([h,n,i])=>`<a class="wc-evc" href="${h}"><span class="wc-evc-i">${i}</span><span><b>${n}</b></span></a>`).join("")}</div></section>`:""}`;
const MC_IC={clanhub:"🏠",speedrun:"⚡",register:"➕",cwlbonus:"⭐",raids:"🏰",activity:"📈",profile:"👤",warroom:"⚔️",warlog:"📜",warplan:"🗺️",alliance:"🤝",heroplanner:"🛡️",account:"⚙️"};
function mcHub(){const l=(window.__mcList||[]).filter(x=>x[0]!=="myclan");const has=h=>l.some(x=>x[0]===h);const first=has("warroom")?["#warroom","Open the war room"]:["#register","Register your clan"];const btns=[first];if(first[0]!=="#register"&&has("register"))btns.push(["#register","Register your clan",1]);return hubHtml("Your clan","MSK My clan","Your clan hub: war room, war logs, war plan, clan games, donations and member profiles. Sign in with Google to see your own clan.",btns,"",[])}
function render(){
  const r=route();
  drawNav(r);
  const hubTop=pageKey(r)==="myclan"?mcHub():"";
  document.body.classList.toggle("screen",r.page==="screen");
  if(!D){$("#app").innerHTML=`<div class="empty">Loading…</div>`;return}
  $("#app").innerHTML=hubTop+ex("announce")+ex("stale")+ex("liveBar",r.page==="home")+""+(ex("gate",r)||((r.page==="t"?V.tournament(r.id):r.page==="team"?V.team(r.id,r.i):r.page==="player"?view("player")(r.tag):r.page==="profile"?view("profile")(r.tag):r.page==="clan"?view("clan")(r.tag):r.page==="match"?view("match")(r.id):r.page==="overlay"?view("overlay")(r.id):view(r.page)())));
  $("#up")?.addEventListener("click",()=>$("#file").click());
  $("#reset")?.addEventListener("click",()=>load(true));
  const pq=$("#pq");if(pq)pq.addEventListener("input",e=>{state.pq=e.target.value;const p=e.target.selectionStart;render();const i=$("#pq");i.focus();i.setSelectionRange(p,p)});
  ex("after");
}
$("#app").addEventListener("click",e=>{
  const pl=e.target.closest("[data-pl]");if(pl){state.player=pl.dataset.pl;state.pt="all"}
  const b=e.target.closest("[data-s]");
  if(b){state[b.dataset.s]=b.dataset.v;if(b.dataset.s==="pt")state.pAll=false;if(b.tagName==="BUTTON")render()}
  if(pl&&location.hash==="#players")render();
});
function toast(m){const t=$("#toast");t.textContent=m;t.hidden=false;clearTimeout(toast.t);toast.t=setTimeout(()=>t.hidden=true,3500)}
async function load(msg){
  try{D=await (await fetch("data.json")).json();if(msg)toast("Original data restored")}
  catch(e){$("#app").innerHTML=`<div class="empty">Could not load the data file.</div>`;return}
  try{H=await (await fetch("history.json")).json()}catch(e){H=null}
  render();
}
function schedule(names){let arr=[...names];const n=arr.length,out=[];for(let r=1;r<n;r++){out.push(Array.from({length:n/2},(_,i)=>[arr[i],arr[n-1-i]]));arr=[arr[0],arr[n-1],...arr.slice(1,n-1)]}return out}
/* Excel preview: sheets "teams", "fixtures" and "matches" */
$("#file").addEventListener("change",async e=>{
  const f=e.target.files[0];e.target.value="";if(!f)return;
  try{
    const wb=XLSX.read(await f.arrayBuffer(),{type:"array"});
    const nd=JSON.parse(JSON.stringify(D));const id=v=>String(v??"").replace(/\D/g,"");
    const rows=n=>wb.Sheets[n]?XLSX.utils.sheet_to_json(wb.Sheets[n],{defval:null}):[];
    const by={};rows("teams").forEach(r=>{const k=id(r.tournament);if(k&&r.team)(by[k]=by[k]||[]).push({name:String(r.team),tag:r.tag||""})});
    const fx={};rows("fixtures").forEach(r=>{const k=id(r.tournament);if(k&&r.teamA&&r.teamB)(fx[k]=fx[k]||[]).push({round:+r.round||1,a:String(r.teamA),b:String(r.teamB),date:r.date||""})});
    nd.tournaments.forEach(t=>{
      if(by[t.id])t.teams=by[t.id];
      const names=new Set(t.teams.map(x=>x.name));
      const ok=fx[t.id]&&fx[t.id].every(x=>names.has(x.a)&&names.has(x.b));
      if(ok)t.fixtures=fx[t.id];
      else if(by[t.id]){t.fixtures=[];schedule(t.teams.map(x=>x.name)).forEach((ps,r)=>ps.forEach(([a,b])=>t.fixtures.push({round:r+1,a,b,date:""})))}
    });
    if(wb.Sheets.matches){
      nd.tournaments.forEach(t=>t.matches=t.matches.filter(m=>m.source!=="manual"));
      rows("matches").forEach(r=>{const t=nd.tournaments.find(x=>x.id===id(r.tournament));
        if(t&&r.teamA&&r.teamB&&r.aStars!=null&&r.bStars!=null)t.matches.push({a:String(r.teamA),b:String(r.teamB),aStars:+r.aStars,bStars:+r.bStars,aPct:r.aPct==null?null:+r.aPct,bPct:r.bPct==null?null:+r.bPct,stage:r.stage||"league",state:"warEnded",source:"manual"})});
    }
    nd.sample=false;nd.__preview=1;D=nd;render();toast("Showing "+f.name);
  }catch(err){toast("Could not read that file: "+err.message)}
});
$("#theme")?.addEventListener("click",()=>{
  const r=document.documentElement;r.dataset.theme=r.dataset.theme==="light"?"dark":"light";
  try{localStorage.setItem("theme",r.dataset.theme)}catch(e){}
});
addEventListener("hashchange",()=>{state.tab="table";render();scrollTo(0,0)});
render();load();
