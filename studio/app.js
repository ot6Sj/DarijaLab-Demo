'use strict';
const $=id=>document.getElementById(id);
const tags=['DAR','FR','MIX','AMB','OTHER'], names=['Darija','Français','Mot hybride','Ambigu','Autre'];
const defaults=['1','2','3','4','5','ArrowLeft','ArrowRight','Backspace','Enter',' ','s','f','h'];
const commands=['DAR','FR','MIX','AMB','OTHER','Précédent','Suivant','Annuler','Valider','Passer le token','Reporter','Signaler','Guide'];
let keys=JSON.parse(localStorage.demo_shortcuts||'null')||defaults.slice();
let group='messages',items=[],pos=0,page='work',lesson=false,versions=[],busy=false;
let pending=JSON.parse(localStorage.demo_queue||'[]'),saving=null,timer,dirtyTime=0,last=Date.now(),awake=last;
const row=()=>items[pos], state=()=>row().state;
const done=r=>r.state.validated&&!r.state.problem&&!r.state.flag&&!r.state.skipped&&r.state.labels.every(Boolean);
const count=a=>a.labels.filter(Boolean).length;
function node(tag,text,cls=''){let e=document.createElement(tag);e.textContent=text;e.className=cls;return e}
function button(txt,fn,cls=''){let b=node('button',txt,cls);b.onclick=fn;return b}
function toast(s){$('toast').textContent=s;$('toast').hidden=false;clearTimeout(timer);timer=setTimeout(()=>$('toast').hidden=true,3600)}
function dialog(title,...elements){$('title').textContent=title;$('body').replaceChildren(...elements);if(!$('modal').open)$('modal').showModal()}
$('close').onclick=()=>$('modal').close();
async function api(path,data){
 const r=await fetch('/studio/'+path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Studio':'local'},body:JSON.stringify(data)});
 if(!r.ok)throw Error((await r.json().catch(()=>({}))).detail||'Serveur indisponible');
 return r.json();
}
function status(s,error=false){$('saved').textContent=s;$('saved').classList.toggle('error',error)}
function persist(){
 if(lesson||!row())return;
 let r=row();r.state.seconds+=dirtyTime;dirtyTime=0;
 pending.push({id:r.id,rev:r.rev++,request:crypto.randomUUID(),state:structuredClone(r.state)});
 try{localStorage.demo_queue=JSON.stringify(pending)}catch{toast('Stockage du navigateur saturé. Gardez cette fenêtre ouverte.')}
 flush();
}
function flush(){
 if(saving)return saving;
 if(!pending.length)return Promise.resolve(true);
 status('Enregistrement…');
 saving=(async()=>{
  try{
   while(pending.length){
    await api('save',pending[0]);pending.shift();localStorage.demo_queue=JSON.stringify(pending);
   }
   status('✓ Enregistré en local');return true;
  }catch(e){status('⚠ À synchroniser · Réessayer',true);toast(e.message);return false}
  finally{saving=null}
 })();
 return saving;
}
$('saved').onclick=()=>flush();
window.addEventListener('beforeunload',e=>{if(pending.length){e.preventDefault();e.returnValue=''}});
window.addEventListener('online',flush);
function clock(seconds){
 let s=Math.round(seconds);
 return [Math.floor(s/3600),Math.floor(s/60)%60,s%60].map(x=>String(x).padStart(2,'0')).join(':');
}
function progress(){
 if(!row())return;
 let n=items.filter(done).length, pct=n/items.length*100;
 let tokens=items.reduce((v,r)=>v+count(r.state),0), all=items.reduce((v,r)=>v+r.tokens.length,0);
 let time=items.reduce((v,r)=>v+r.state.seconds,dirtyTime);
 $('number').textContent='Phrase '+(pos+1)+' sur '+items.length;
 $('percent').textContent=pct.toLocaleString('fr',{maximumFractionDigits:1})+' %';
 $('bar').value=pct;
 $('counts').replaceChildren(...[n+' validées',(items.length-n)+' restantes',tokens+' / '+all+' tokens annotés','Durée active '+clock(time),'Temps restant '+(tokens&&time?clock(time*(all-tokens)/tokens):'—')].map(s=>node('span',s)));
}
setInterval(()=>{
 let t=Date.now();
 if(!document.hidden&&!busy&&!lesson&&page==='work'&&row()&&!done(row())&&t-awake<60000&&!$('modal').open){
  dirtyTime+=Math.min(2,(t-last)/1000);progress();
 }
 last=t;
},1000);
for(let evt of ['keydown','pointerdown'])document.addEventListener(evt,()=>awake=Date.now());
function position(i){
 if(!row())return;
 state().active=(i+row().tokens.length)%row().tokens.length;render();
}
function render(){
 $('empty').hidden=!!items.length;$('workspace').hidden=!items.length;$('lesson').hidden=!lesson;
 if(!row())return;
 let r=row(),a=state(),i=a.active;
 progress();
 let start=0;
 for(let j=0;j<=i;j++){start=r.text.indexOf(r.tokens[j],start);if(start<0)break;if(j<i)start+=r.tokens[j].length}
 if(start<0)$('phrase').textContent=r.text;
 else $('phrase').replaceChildren(r.text.slice(0,start),node('mark',r.tokens[i]),r.text.slice(start+r.tokens[i].length));
 $('warnings').textContent=[...r.risks,a.flag?'Signalée':'',a.problem?'Découpage à revoir':'',a.skipped?'Reportée':'',a.comment].filter(Boolean).join(' · ');
 $('position').textContent='Token '+(i+1)+' sur '+r.tokens.length;
 $('filled').textContent=done(r)?'✓ Phrase validée':count(a)+' sur '+r.tokens.length+' annotés';
 $('tokens').replaceChildren(...r.tokens.map((t,j)=>{
  let b=button(t,()=>position(j),a.labels[j]+(i===j?' active':''));
  b.append(node('small',a.labels[j]||'—'));b.setAttribute('aria-current',String(i===j));return b;
 }));
 $('labels').replaceChildren(...tags.map((l,j)=>{
  let b=button('',()=>assign(l),l);b.append(node('kbd',keys[j]),l,node('span',names[j]));return b;
 }));
 $('flag').classList.toggle('on',a.flag);$('issue').classList.toggle('on',a.problem);
 $('undo').disabled=!a.undo.length;$('redo').disabled=!a.redo.length;
 $('validate').textContent=a.flag||a.problem?'Garder à revoir ↵':'Valider et continuer ↵';
 $('validate').disabled=!a.labels.every(Boolean);
}
function nextBlank(i){
 let a=state();for(let j=1;j<=a.labels.length;j++){
  let x=(i+j)%a.labels.length;if(!a.labels[x])return x;
 }return i;
}
function assign(label){
 let a=state(),i=a.active;
 a.undo.push([i,a.labels[i],a.dates[i]]);a.redo=[];a.labels[i]=label;a.dates[i]=new Date().toISOString();
 a.validated=false;a.skipped=false;a.active=nextBlank(i);persist();render();
}
function undo(redo=false){
 let a=state(),from=redo?a.redo:a.undo,to=redo?a.undo:a.redo;
 if(!from.length)return;
 let [i,l,d]=from.pop();to.push([i,a.labels[i],a.dates[i]]);
 a.labels[i]=l;a.dates[i]=d;a.active=redo?nextBlank(i):i;a.validated=false;persist();render();
}
function toggle(k){
 let a=state();a[k]=!a[k];a.validated=false;persist();render();
}
function go(i){
 if(i<0||i>=items.length)return;
 if(dirtyTime)persist();pos=i;page='work';showPage();persist();window.scrollTo(0,0);
}
function advance(){
 let indices=items.map((_,i)=>(i+pos+1)%items.length).filter(i=>i!==pos&&!done(items[i]));
 let first=indices.find(i=>!items[i].state.skipped&&!items[i].state.flag&&!items[i].state.problem);
 if(first===undefined)first=indices[0];
 if(first!==undefined)go(first);
 else if(lesson){endLesson();toast('Tutoriel terminé. À vous de jouer !')}
 else{render();if(!items.every(done))toast('Il reste cette phrase à revoir.')}
}
function validate(){
 let a=state();
 if(!a.labels.every(Boolean)){position(a.labels.indexOf(''));toast('Annotez tous les tokens avant de valider.');return}
 let old=items.filter(done).length;
 a.skipped=false;a.validated=!a.flag&&!a.problem;persist();
 let pct=items.filter(done).length/items.length*100;
 if(!lesson)for(let n of [25,50,75,100])if(old/items.length*100<n&&pct>=n)toast(n===100?'Bravo, toutes les phrases sont validées !':n+' % validés, beau travail !');
 advance();
}
function skip(){if(!done(row())){state().skipped=true;persist()}advance()}
function save(){persist();flush().then(ok=>{if(ok)toast(lesson?'Exercice sans enregistrement':'Enregistrement confirmé.')})}
function help(){if($('modal').open)$('modal').close();else dialog('Guide d’annotation',$('guide').content.cloneNode(true))}
function note(){
 let box=node('textarea','');box.rows=4;box.maxLength=4000;box.value=state().comment;
 dialog('Commentaire',box,button('Enregistrer',()=>{state().comment=box.value;persist();render();$('modal').close()},'primary'));box.focus();
}
const actions={flag:()=>toggle('flag'),issue:()=>toggle('problem'),prev:()=>go(pos-1),undo:()=>undo(),redo:()=>undo(true),pass:()=>position(state().active+1),skip,validate,note,help};
for(let [k,f] of Object.entries(actions))$(k).onclick=f;
function configure(){
 let list=node('div',''),working=keys.slice();
 function draw(){
  list.replaceChildren(...commands.map((name,i)=>{
   let b=button(name+' · '+(working[i]===' '?'Espace':working[i]),()=>{b.textContent='Appuyez sur une touche';b.onkeydown=e=>{
    e.stopPropagation();e.preventDefault();if(e.ctrlKey||e.altKey||e.metaKey||['Shift','Escape','AltGraph','CapsLock','Tab'].includes(e.key))return;
    working[i]=keyName(e);draw()
   }});
   return b;
  }));
 }
 draw();
 dialog('Raccourcis clavier',node('p','Cliquez sur une commande puis appuyez sur la nouvelle touche. AZERTY accepte aussi & é " ’ ( et le pavé numérique. Ctrl+Z annule, Ctrl+Y rétablit, Ctrl+S enregistre. Échap quitte la concentration.'),
 list,button('Réinitialiser AZERTY',()=>{working=defaults.slice();draw()}),button('Appliquer',()=>{
  if(new Set(working).size!==working.length)return toast('Chaque touche doit être unique.');
  keys=working;localStorage.demo_shortcuts=JSON.stringify(keys);$('modal').close();render()
 },'primary'));
}
function keyName(e){
 if(/^Numpad[1-5]$/.test(e.code))return e.code.slice(-1);
 if(/^Digit[1-5]$/.test(e.code))return e.code.slice(-1);
 return e.key.length===1?e.key.toLowerCase():e.key;
}
document.addEventListener('keydown',e=>{
 if($('modal').open){
  if((e.target.tagName!=='TEXTAREA'&&e.key.toLowerCase()==='h'&&$('title').textContent==='Guide d’annotation'))$('modal').close();
  if(e.ctrlKey&&e.key.toLowerCase()==='s')e.preventDefault();
  return;
 }
 if(e.key==='Escape')document.body.classList.remove('focus');
 if(page!=='work'||!row()||busy)return;
 let k=keyName(e),i=keys.indexOf(k),fn;
 if(e.ctrlKey||e.metaKey)fn={z:()=>undo(e.shiftKey),y:actions.redo,s:save}[k];
 else if(!e.altKey){
  if(/^Numpad[1-5]$/.test(e.code))i=Number(k)-1;
  fn=i>=0&&i<5?()=>assign(tags[i]):[()=>position(state().active-1),()=>position(state().active+1),actions.undo,validate,actions.pass,skip,actions.flag,help][i-5];
 }
 if(fn){e.preventDefault();if(!e.repeat||i===5||i===6)fn()}
});
$('keys').onclick=configure;
$('focus').onclick=()=>{document.body.classList.add('focus');toast('Échap pour quitter la concentration · Entrée pour valider')};
function practice(){
 if(lesson)return;
 if(dirtyTime)persist();
 lesson=true;page='work';dirtyTime=0;pos=0;
 items=['wach saliti le devoir ?','je rentre daba','ghda 3andna une réunion !'].map(text=>{
  let tokens=text.split(' ');return {text,tokens,risks:[],state:{active:0,labels:tokens.map(()=>''),dates:tokens.map(()=>''),seconds:0,undo:[],redo:[]}}
 });
 status('Exercice hors benchmark');showPage();
}
async function endLesson(){lesson=false;page='work';await load()}
$('practice').onclick=practice;$('leave').onclick=endLesson;
function queue(){
 let v=$('filter').value,box=$('queue');box.replaceChildren();
 items.forEach((r,i)=>{
  let a=r.state;
  if(!({all:true,todo:!done(r),done:done(r),flag:a.flag||a.problem,skip:a.skipped,issue:a.problem,risk:r.risks.length})[v])return;
  let b=button('',()=>go(i));b.append(node('span',i+1),node('span',r.text),node('span',a.problem?'Découpage':a.flag?'Signalée':a.skipped?'Reportée':done(r)?'Validée':count(a)+' / '+r.tokens.length));box.append(b)
 });
 if(!box.childElementCount)box.textContent='Aucune phrase dans cette liste.';
}
$('filter').onchange=queue;
async function dashboard(){
 let z=await api('stats/'+group);
 $('metrics').replaceChildren(...Object.entries({'Validées':z.completed,'Restantes':z.remaining,'Tokens':z.tokens,'Mixtes':z.mixed,'Bascules':z.switches,'Durée moyenne':clock(z.average_seconds),'Signalées':z.flagged}).map(([k,v])=>{
  let d=node('div',k);d.append(node('strong',v));return d
 }));
 $('examples').replaceChildren();
 $('chart').replaceChildren(...tags.map((k,i)=>{
  let b=button('',()=>{
   $('examples').replaceChildren(...items.flatMap((r,j)=>done(r)&&r.state.labels.includes(k)?[button((j+1)+' · '+r.text,()=>go(j))]:[]));
  },k),bar=node('i','');
  bar.style.width=z.percentages[k]+'%';b.title='Voir les phrases validées';b.append(node('span',names[i]),bar,node('span',z.counts[k]+' · '+z.percentages[k].toFixed(1)+' %'));return b
 }));
}
$('review').onclick=()=>{$('filter').value='flag';navigate('list')};
function exportsPage(){
 $('downloads').replaceChildren(...['human_annotations.csv','human_annotations.jsonl','gold_test.jsonl','annotation_statistics.json','flagged_sentences.csv'].map(f=>{
  let a=node('a',f);a.href='/studio/export/'+group+'/'+f;a.download=f;return a;
 }));
 $('versions').replaceChildren(...versions.map(v=>node('p',v.version+' · SHA-256 · '+v.sha256)));
 if(!versions.length)$('versions').textContent='Aucune version figée.';
}
$('freeze').onclick=()=>{
 let n=items.filter(done).length;
 if(!n)return toast('Validez au moins une phrase.');
 let input=node('input','');input.placeholder='FINALISER';
 dialog('Confirmer la finalisation',node('p',n+' phrases sur '+items.length+' seront incluses dans la référence. Les autres restent séparées. Cette copie horodatée sera conservée. Saisissez FINALISER pour confirmer.'),input,button('Créer la version figée',async e=>{
  if(input.value!=='FINALISER'){input.focus();return}
  e.currentTarget.disabled=true;
  try{
   let v=await api('freeze',{group,confirmation:input.value});
   versions.unshift({version:v.version,sha256:v.hashes['gold_test.jsonl']});exportsPage();$('modal').close();toast('Version créée dans runtime/studio/frozen')
  }catch(err){$('modal').close();toast(err.message)}
 },'primary'));input.focus()
};
$('backup').onclick=async()=>{let r=await api('backup',{});toast('Sauvegarde créée · '+r.file)};
$('import').onclick=async()=>{
 let f=$('file').files[0];
 if(f&&$('lines').value.trim())return toast('Choisissez le fichier ou la saisie manuelle.');
 let text=f?new TextDecoder('utf-8',{fatal:true}).decode(await f.arrayBuffer()):$('lines').value;
 if(!text.trim())return toast('Ajoutez des phrases.');
 let z=await api('import',{text,csv:!!f&&/\.csv$/i.test(f.name)});
 $('result').textContent=z.added+' ajoutées · '+z.duplicates+' doublons ignorés. Ouvrez Annotation pour commencer.';
 $('lines').value='';$('file').value='';group='messages';await load()
};
function showPage(){
 for(let id of ['work','list','stats','add','exports'])$(id).hidden=page!==id;
 for(let b of document.querySelectorAll('[data-page]'))b.classList.toggle('on',b.dataset.page===page);
 $('focus').hidden=page!=='work';
 if(page==='work')render();
 if(page==='list')queue();
 if(page==='stats')dashboard();
 if(page==='exports')exportsPage();
}
async function navigate(target){
 if(lesson)await endLesson();
 if(dirtyTime)persist();
 if(!await flush())return;
 page=target;showPage()
}
for(let b of document.querySelectorAll('[data-page]'))b.onclick=()=>navigate(b.dataset.page);
async function load(){
 busy=true;
 try{
  if(!await flush())return;
  let data=await api('api/'+group);
  items=data.items;versions=data.versions;dirtyTime=0;
  pos=items.findIndex(r=>r.id===data.current&&!done(r));
  if(pos<0)pos=items.findIndex(r=>!done(r)&&!r.state.skipped&&!r.state.flag&&!r.state.problem);
  if(pos<0)pos=Math.max(0,items.findIndex(r=>!done(r)));
  $('collection').value=group;localStorage.demo_collection=group;status('✓ Enregistré en local');showPage();
 }finally{busy=false}
}
$('collection').onchange=async e=>{
 if(!lesson&&dirtyTime)persist();
 if(!await flush())return;
 lesson=false;group=e.target.value;page='work';await load();e.target.blur()
};
window.addEventListener('unhandledrejection',e=>toast(e.reason.message));
async function start(){
 await load();
 if(!localStorage.demo_intro&&row()){
  localStorage.demo_intro='1';
  dialog('Bienvenue dans DarijaLab',node('p','Lisez la phrase puis classez le token souligné avec les touches 1 à 5. Entrée valide une phrase complète. Chaque décision est enregistrée localement. Appuyez sur H pour consulter le guide.'),
  button('Essayer sur trois phrases',()=>{$('modal').close();practice()},'primary'),button('Commencer le benchmark',()=>$('modal').close()));
 }
}
if(navigator.locks)navigator.locks.request('darijalab-demo-studio',{ifAvailable:true},async lock=>{
 if(!lock){document.body.replaceChildren(node('p','Studio déjà ouvert. Fermez l’autre onglet puis rechargez.'));return}
 await start();await new Promise(()=>{})
});else start();
