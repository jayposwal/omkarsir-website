(() => {
'use strict';
const q=[...document.querySelectorAll('.question')], el=id=>document.getElementById(id);
if(!q.length)return;
const all=q.flatMap((item,i)=>item.dataset.answer!==""?[i]:[]), visible=q.map((_,i)=>i), answers=new Map();
let set=all, retry=false, initial=null;
const get=(i)=>Number(q[i].dataset.answer);
const isCorrect=(i)=>answers.get(i)===get(i);
const stats=()=>{const solved=set.filter(i=>answers.has(i)), right=solved.filter(isCorrect).length;return {count:solved.length,right,wrong:solved.length-right,max:set.length}};
const line=s=>'सही '+s.right+' · गलत '+s.wrong+' · हल किए '+s.count+'/'+s.max;
function render(){
 const s=stats(), wrong=set.filter(i=>answers.has(i)&&!isCorrect(i));
 el('score').textContent=line(s);el('progress').value=s.count;el('progress').max=s.max;
 el('sum').textContent=line(s)+(s.count===s.max?' · टेस्ट पूरा':'');
 el('retry').hidden=wrong.length===0;el('return-all').hidden=!retry;el('retry-mode').hidden=!retry;
 el('first-score').hidden=!initial;if(initial)el('first-score').textContent='पहले प्रयास का स्कोर: '+line(initial);
}
function paint(i){
 const a=answers.get(i), correct=get(i), done=answers.has(i), f=q[i].querySelector('.feedback');
 q[i].querySelectorAll('.opt').forEach((b,j)=>{
   const right=done&&j===correct, wrong=done&&j===a&&a!==correct;
   b.classList.toggle('correct',right);b.classList.toggle('wrong',wrong);
   b.querySelector('.mark').textContent=right?'✓':wrong?'✕':'';
   if(done)b.setAttribute('aria-disabled','true');else b.removeAttribute('aria-disabled');
 });
 f.textContent=done?(a===correct?'सही उत्तर!':'गलत। सही विकल्प '+String.fromCharCode(65+correct)+' है।'):'';
 f.classList.toggle('good',done&&a===correct);f.classList.toggle('bad',done&&a!==correct);
}
q.forEach((item,i)=>item.querySelectorAll('.opt').forEach((b,j)=>b.addEventListener('click',()=>{
 if(item.dataset.answer===""||answers.has(i))return;if(b.hasAttribute("data-skip"))return;answers.set(i,j);paint(i);render();
})));
function show(next,focus=true){
 const vis=new Set(next);q.forEach((item,i)=>item.hidden=!vis.has(i));
 if(focus){const h=q[next[0]]?.querySelector('h2');h?.focus({preventScroll:true});q[next[0]]?.scrollIntoView({block:'start'});}
}
function clear(i){answers.delete(i);q[i].querySelectorAll('details[open]').forEach(d=>d.open=false);paint(i);}
el('retry').addEventListener('click',()=>{
 const w=set.filter(i=>answers.has(i)&&!isCorrect(i));if(!w.length)return;
 if(!retry&&!initial)initial=stats();retry=true;set=w;w.forEach(clear);show(set);render();
});
el('return-all').addEventListener('click',()=>{retry=false;set=all;show(visible);render();});
el('restart').addEventListener('click',()=>{retry=false;initial=null;all.forEach(clear);set=all;show(visible);render();});
render();
})();
