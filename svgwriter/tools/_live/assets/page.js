(()=>{const $=i=>document.getElementById('svgwriter-'+i);
const panel=$('panel'),canvas=$('canvas'),tabs=$('tabs'),status=$('status'),problem=$('error'),
build=$('build');
let state=JSON.parse($('state').textContent),form=state.form,tab=0,urls=[],sent=0,applied=0,ctl=null,timer=0;
const say=t=>{status.textContent=t};
const fail=t=>{problem.textContent=t||'';problem.hidden=!t};
const read=f=>{const k=f.dataset.kind,inputs=[...f.querySelectorAll('input,select')];
if(k==='number')return Number(inputs[0].value);
if(k==='pair')return inputs.map(i=>Number(i.value)).sort((a,b)=>a-b);
if(k==='bool')return inputs[0].checked;if(k==='text')return inputs[0].value;
const s=f.querySelector('select');
if(k==='indices')return [...s.selectedOptions].map(o=>Number(o.value));
return Number(s?s.value:f.querySelector('input:checked').value)};
const values=()=>{const v={};panel.querySelectorAll('.field').forEach(f=>{v[f.dataset.name]=read(f)});
return v};
const show=()=>{const v=state.views[tab];
[...tabs.children].forEach((b,i)=>{b.setAttribute('aria-selected',String(i===tab));b.tabIndex=i===tab?0:-1;if(i===tab)b.scrollIntoView({inline:'nearest',block:'nearest'})});
if(!v){canvas.replaceChildren();return}
let img=canvas.querySelector('img');if(!img){img=document.createElement('img');canvas.append(img)}
img.src=urls[tab];img.alt=v.name};
const pick=i=>{tab=i;show();tabs.children[i]?.focus()};
const apply=d=>{state={...state,...d};urls.forEach(u=>URL.revokeObjectURL(u));
urls=state.views.map(v=>URL.createObjectURL(new Blob([v.svg],{type:'image/svg+xml'})));
tab=Math.min(tab,Math.max(state.views.length-1,0));
tabs.replaceChildren(...(state.views.length>1?state.views.map((v,i)=>{
const b=document.createElement('button');b.type='button';b.setAttribute('role','tab');b.textContent=v.name;
b.onclick=()=>pick(i);return b}):[]));
for(const[n,t]of Object.entries(state.readouts||{})){
const o=panel.querySelector(`.field[data-name="${CSS.escape(n)}"] output`);if(o)o.textContent=t}
fail(state.error);show();
say(state.error?'Drawing failed; showing the last drawing that worked':`Rendered in ${state.ms} ms`)};
tabs.addEventListener('keydown',e=>{const n=state.views.length,step={ArrowRight:1,ArrowLeft:-1}[e.key];
if(step&&n){e.preventDefault();pick((tab+step+n)%n)}});
const send=()=>{const my=++sent;if(ctl)ctl.abort();ctl=new AbortController();const t0=performance.now();
say('Rendering…');
fetch('/values',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(values()),
signal:ctl.signal}).then(r=>r.json()).then(d=>{if(my<=applied)return;applied=my;
if(d.views===undefined){fail(d.error);say('Value not accepted');return}apply(d);
if(!d.error)say(`Rendered in ${d.ms} ms · ${Math.round(performance.now()-t0)} ms round trip`)})
.catch(e=>{if(e.name!=='AbortError')say('The preview server is not answering')})};
const later=()=>{clearTimeout(timer);timer=setTimeout(send,state.debounce)};
panel.addEventListener('input',later);panel.addEventListener('change',later);
panel.addEventListener('submit',e=>e.preventDefault());
build.addEventListener('click',()=>{build.disabled=true;say('Building outputs…');
fetch('/build',{method:'POST'}).then(r=>r.json()).then(d=>{if(d.error){fail(d.error);say('Build failed');
return}fail(state.error);say(`Wrote ${d.files.length} files in ${(d.ms/1000).toFixed(1)} s: ${d.files.join(', ')}`)})
.catch(()=>say('The preview server is not answering')).finally(()=>{build.disabled=false})});
setInterval(()=>fetch('/version').then(r=>r.text()).then(v=>{if(Number(v)===state.version)return;
return fetch('/state').then(r=>r.json()).then(d=>{if(d.follow)tab=d.views.length-1;if(d.form!==form){form=d.form;panel.innerHTML=form;
panel.hidden=!form}apply(d)})}).catch(()=>{}),state.poll);
if(state.follow)tab=state.views.length-1;apply(state)})();
