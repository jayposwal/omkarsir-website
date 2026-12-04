
(()=> {
  'use strict';
  const root=document.documentElement, body=document.body, KEY='nied-site-theme';
  const world=!!document.getElementById('quiz-theme') && !!document.querySelector('[data-quiz-lang]');
  const legacy=!!document.getElementById('themeTgl') ;
  const native=world||legacy;
  if(native) root.dataset.niedNativeDark='';
  const ns='http://www.w3.org/2000/svg', btn=document.createElement('button');
  btn.id='nied-site-theme-button'; btn.type='button';
  const icons={
    light:'<path d="M20.7 15.4A8.7 8.7 0 0 1 8.6 3.3 8.8 8.8 0 1 0 20.7 15.4Z"/>',
    dark:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'
  };
  const svg=document.createElementNS(ns,'svg');
  svg.setAttribute('viewBox','0 0 24 24'); svg.setAttribute('fill','none');
  svg.setAttribute('stroke','currentColor');svg.setAttribute('stroke-width','1.8');
  svg.setAttribute('stroke-linecap','round');svg.setAttribute('stroke-linejoin','round');
  svg.setAttribute('aria-hidden','true');btn.append(svg);
  function place(){
    const mount=world?document.getElementById('quiz-switches'):document.querySelector('.nied-nav-inner');
    if(mount){btn.classList.add('nied-theme-in-nav');if(btn.parentElement!==mount)mount.append(btn);}
    else if(!btn.isConnected)body.append(btn);
  }
  place();
  const layoutObs=new MutationObserver(()=>{place();if(btn.classList.contains('nied-theme-in-nav'))layoutObs.disconnect()});
  if(!btn.classList.contains('nied-theme-in-nav'))layoutObs.observe(body,{childList:true,subtree:true});
  const toggleLabels=()=>{
    const en=/^en(?:-|$)/i.test(root.lang),dark=root.dataset.niedTheme==='dark';
    btn.setAttribute('aria-label',en?'Dark mode':'डार्क मोड');
    btn.setAttribute('title',en?(dark?'Switch to light mode':'Switch to dark mode'):(dark?'लाइट मोड चालू करें':'डार्क मोड चालू करें'));
    btn.setAttribute('aria-pressed',String(dark)); svg.innerHTML=icons[dark?'dark':'light'];
  };
  const ignored='script,style,link,meta,noscript,svg,svg *,img,picture,picture *,canvas,video,audio,iframe,object,embed,template,#nied-site-theme-button';
  const rgb=/rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\)/g;
  const parse=s=>{const m=s.match(/^rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\)$/);return m?[+m[1],+m[2],+m[3],m[4]==null?1:+m[4]]:null};
  const lum=c=>c.slice(0,3).reduce((a,v,i)=>{let x=v/255;return a+[.2126,.7152,.0722][i]*(x<=.04045?x/12.92:((x+.055)/1.055)**2.4)},0);
  const str=c=>'rgba('+c.slice(0,3).map(Math.round).join(',')+','+c[3]+')';
  const mix=(a,b,t,alpha=a[3])=>[...a.slice(0,3).map((v,i)=>v*(1-t)+b[i]*t),alpha];
  const blend=(a,b)=>mix(b,a,a[3],1);
  const palette=[17,24,38,1], white=[245,248,255,1];
  const darken=c=>{
    if(!c||c[3]===0||lum(c)<.135) return c;
    return mix(c,[17,26,43],Math.max(.63,Math.min(.93,.6+lum(c)*.32)));
  };
  const contrast=(a,b)=>{const x=lum(a)+.05,y=lum(b)+.05;return Math.max(x,y)/Math.min(x,y)};
  const ink=(c,b)=>{
    if(!c||c[3]===0||contrast(blend(c,b),b)>=4.5) return c;
    // Keep recognizable hues on links, flags and solution labels.
    for(let n=.32;n<=1.01;n+=.11){const v=mix(c,white,Math.min(n,1),1);if(contrast(v,b)>=4.52)return v}
    return contrast(white,b)>contrast(palette,b)?white:palette;
  };
  const edge=c=>c&&c[3]>.01&&lum(c)>.16?mix(c,[73,91,122],.73):c;
  const queueAttrs=['surface','gradient','ink','border','shadow'];
  const cache=new WeakMap(), context=new WeakMap();
  function val(e,name,prop,value){
    if(value){e.setAttribute('data-nied-'+name,'');e.style.setProperty(prop,value);}
    else{e.removeAttribute('data-nied-'+name);e.style.removeProperty(prop);}
  }
  function refresh(full){
    if(native||root.dataset.niedTheme!=='dark')return;
    root.dataset.niedSampling='';
    try {
      const nodes=full?[body,...body.querySelectorAll('*')]:[...dirty].flatMap(e=>[e,...e.querySelectorAll('*')]);
      const unique=[...new Set(nodes)].filter(e=>e instanceof HTMLElement&&e.isConnected&&!e.matches(ignored)&&!e.closest('#nied-site-theme-button')).sort((a,b)=>a===b?0:a.compareDocumentPosition(b)&Node.DOCUMENT_POSITION_FOLLOWING?-1:1);
      const reads=[];
      for(const e of unique){
        const s=getComputedStyle(e);
        const orig=parse(s.backgroundColor), origFg=parse(s.color);
        const rawGradient=s.backgroundImage;
        const isPhoto=/url\s*\(|image-set\s*\(/i.test(rawGradient);
        const grad=!isPhoto&&/gradient\(/.test(rawGradient)?rawGradient.replace(rgb,v=>str(darken(parse(v)))):'';
        const bg=e===body&&(!orig||orig[3]===0)?palette:darken(orig);
        let backing=context.get(e.parentElement)||palette;
        if(bg&&bg[3])backing=blend(bg,backing);
        if(grad){const first=Array.from(grad.matchAll(rgb),m=>parse(m[0])).find(c=>c&&c[3]>.65);if(first)backing=blend(first,backing);}
        context.set(e,backing);
        const fg=ink(origFg,backing);
        const border=['Top','Right','Bottom','Left'].map(side=>{const c=parse(s['border'+side+'Color']);return c?str(edge(c)):s['border'+side+'Color']});
        const hasBorder=['Top','Right','Bottom','Left'].some(side=>parseFloat(s['border'+side+'Width'])>0);
        const shadow=s.boxShadow;
        const vals=[
          bg&&(e===body||orig&&str(bg)!==str(orig))?str(bg):null,
          grad&&grad!==rawGradient?grad:null,
          !isPhoto&&fg&&origFg&&str(fg)!==str(origFg)?str(fg):null,
          hasBorder&&border.some((v,i)=>{const n=['Top','Right','Bottom','Left'][i],c=parse(s['border'+n+'Color']);return c&&str(c)!==v;})?border.join(' '):null,
          shadow&&shadow!=='none'?shadow.replace(rgb,v=>{const c=parse(v);return lum(c)>.19?'rgba(8,12,22,.42)':v;}):null
        ];
        const checksum=JSON.stringify(vals);
        if(cache.get(e)!==checksum){cache.set(e,checksum);reads.push([e,vals]);}
      }
      const props=['--nied-bg','--nied-gradient','--nied-fg','--nied-edge','--nied-shade'];
      for(const [e,vals] of reads)vals.forEach((v,i)=>val(e,queueAttrs[i],props[i],v));
    } finally {root.removeAttribute('data-nied-sampling');dirty.clear()}
  }
  const dirty=new Set();let raf=0;
  const observer=new MutationObserver(changes=>{
    for(const m of changes) {
      const e=m.target.nodeType===1?m.target:m.target.parentElement;
      if(e&&e!==btn&&!e.closest('#nied-site-theme-button')) dirty.add(e);
    }
    if(dirty.size&&!raf)raf=requestAnimationFrame(()=>{
      raf=0;observer.disconnect();refresh(false);
      if(root.dataset.niedTheme==='dark'&&!native) watch();
    });
  });
  function watch(){observer.observe(body,{subtree:true,childList:true,attributes:true,attributeFilter:['style','class','hidden','open','aria-expanded','aria-selected']})}
  function apply(t,{persist=false}={}){
    const choice=t==='dark'?'dark':'light';
    observer.disconnect(); root.dataset.niedTheme=choice;
    if(persist)try{localStorage.setItem(KEY,choice)}catch{}
    if(world)root.dataset.theme=choice;
    if(legacy)body.classList.toggle('light-theme',choice==='light');
    if(choice==='dark'&&!native){refresh(true);watch();}
    toggleLabels();
  }
  btn.addEventListener('click',()=>apply(root.dataset.niedTheme==='dark'?'light':'dark',{persist:true}));
  window.addEventListener('storage',e=>{if(e.key===KEY)apply(e.newValue)});
  window.addEventListener('pageshow',e=>{if(e.persisted){let t;try{t=localStorage.getItem(KEY)}catch{}apply(t||root.dataset.niedTheme)}});
  new MutationObserver(toggleLabels).observe(root,{attributes:true,attributeFilter:['lang']});
  apply(root.dataset.niedTheme);
  root.dataset.niedReady='';
  if(!native) {
    const recalc=()=>{if(root.dataset.niedTheme==='dark'){observer.disconnect();refresh(true);watch()}};
    window.addEventListener('load',recalc,{once:true});
    let resize=0; window.addEventListener('resize',()=>{clearTimeout(resize);resize=setTimeout(recalc,90)},{passive:true});
  }
})();
