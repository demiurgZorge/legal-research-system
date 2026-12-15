const $ = id => document.getElementById(id)
let tab, info, pending=false, checked
const out=$('output')
function add(root,tag,text=''){
  const n=document.createElement(tag)
  n.textContent=text
  root.append(n)
  return n
}
function details(root,label,data){
  const d=add(root,'details')
  add(d,'summary',label)
  add(d,'pre',typeof data==='string'?data:JSON.stringify(data,null,2))
}
async function post(path,data={}){
  const res=await fetch('/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
  if(!res.ok && !res.headers.get('content-type')?.includes('json'))throw Error('HTTP '+res.status)
  const value=await res.json()
  if(!res.ok || value.status==='ERROR')throw Error(value.error||value.error_type||'Ошибка запроса')
  return value
}
async function run(fn,clear=true){
  if(pending)return
  pending=true
  if(clear)out.replaceChildren()
  $('status').textContent='Выполняется запрос…'
  const controls=[...document.querySelectorAll('button,input,select,textarea')].filter(n=>!n.disabled)
  controls.forEach(n=>n.disabled=true)
  try{await fn();$('status').textContent=''}
  catch(e){$('status').textContent=e.message}
  finally{controls.forEach(n=>n.disabled=false);pending=false;updateSave()}
}
function updateSave(){$('save').disabled=!(checked && info?.writable && info.connected)}
function selectTab(b){
  tab=b.dataset.tab
  document.querySelectorAll('nav button').forEach(n=>n.classList.toggle('active',n===b))
  $('heading').textContent=b.textContent
  for(const id of ['chat','graph','csv'])$(id).hidden=tab!==id
  $('search').hidden=!['find','concepts','summaries'].includes(tab)
  $('stats').hidden=tab==='find'
  $('query').placeholder=tab==='find'?'Номер статьи или слова из названия':'Фраза для семантического поиска'
  $('code').hidden=tab==='csv'
  out.replaceChildren()
  $('status').textContent=''
}
function tool(name,args){return post('tool',{tool:name,args})}
function article(root,id){
  const b=add(root,'button',id)
  b.onclick=()=>run(async()=>{
    const data=await tool('get_text',{node_id:id})
    $('reader').querySelector('h2').textContent=id
    $('reader').querySelector('pre').textContent=data.text||data.status
    $('reader').showModal()
  },false)
}
function showReport(r){
  const card=add(out,'article')
  add(card,'small','№ '+r.id+' · '+(r.code||'Все кодексы')+' · Кандидатов '+r.candidates.length)
  add(card,'h3',r.question)
  for(const c of r.claims)add(card,'p',c.text+' ['+c.sources.join(', ')+']')
  if(!r.claims.length)add(card,'p','Нет подтверждённых выводов · '+r.status)
  for(const u of r.unknowns||[])add(card,'p','Уточнить · '+u)
  r.evidence.forEach((e,i)=>details(card,'['+(i+1)+'] '+e.point,e.original))
  details(card,'Поисковые фразы и отбор',{queries:r.queries,selected:r.selected,candidates:r.candidates})
}
async function inspectIndex(){
  const code=$('code').value
  const data=await tool('index_info',{kind:tab,source_id:code})
  const card=add(out,'article')
  add(card,'h3',data.message)
  add(card,'p',[data.db,data.schema,data.table].filter(Boolean).join(' · '))
  add(card,'p','Всего '+data.total+' → по кодексам '+data.scoped+' → по метке '+JSON.stringify(data.configured)+' · '+data.matching)
  if(data.legacy_count!=null)add(card,'p','В отдельной старой таблице gk_concepts · '+data.legacy_count)
  const listed=new Set()
  for(const r of data.groups){
    add(card,'div',[r.code,JSON.stringify(r.model),r.dim+' измерений',r.n+' записей'].join(' · '))
    if(!r.model||r.model===data.configured||listed.has(r.model)||(code&&r.code!==code))continue
    listed.add(r.model)
    const b=add(card,'button','Попробовать '+r.model)
    b.onclick=()=>{
      if(!$('query').reportValidity())return
      if(confirm('Использовать эту метку только для текущего поиска? Подтвердите, что индекс создан той же моделью. Одинаковой размерности недостаточно.'))
        run(()=>search(r.model))
    }
  }
}
$('stats').onclick=()=>run(inspectIndex)
async function search(model){
  const code=$('code').value, query=$('query').value.trim()
  const rows=tab==='find'?(await tool('find_articles',{query,sources:code?[code]:null,limit:40})).articles||[]
    :await tool(tab,{query,source_id:code,model})
  add(out,'p','Результатов · '+rows.length)
  if(model)add(out,'p','Разовый поиск · '+model)
  if(!rows.length && tab!=='find')await inspectIndex()
  for(const row of rows){
    const card=add(out,'article')
    add(card,'h3',row.concept||row.article_title||row.title||row.article_id)
    if(row.summary)add(card,'p',row.summary)
    if(row.distance!=null)add(card,'small','Косинусное расстояние '+row.distance.toFixed(4)+' · '+(row.code_id||row.point_id))
    const links=add(card,'div')
    for(const id of row.article_ids||[row.article_id||row.id])article(links,id)
  }
}
async function inspect(){
  const name=$('tool').value, id=$('node').value.trim(), code=$('code').value
  let args={node_id:id}
  if(name==='get_toc'||(name==='list_children'&&!id)){
    if(!code)throw Error('Выберите один кодекс')
    args={source_id:code}
  }else if(name==='get_appendix_tables')args={appendix_number:id}
  else if(name==='get_appendix_table')args={table_id:Number(id)}
  else if(name==='search_appendix_rows')args={appendix_number:id,query:$('term').value}
  const data=await tool(name,args)
  if(data.children){
    for(const child of data.children){
      const card=add(out,'article')
      add(card,'h3',child.name||child.id)
      if(child.level==='art')article(card,child.id)
      const b=add(card,'button','Раскрыть · '+child.id)
      b.onclick=()=>{$('node').value=child.id;run(inspect)}
    }
  }else add(out,'pre',data.text||JSON.stringify(data,null,2))
}
async function generate(){
  const data=await post('extract',{node_id:$('target').value.trim()})
  const links=$('downloads')
  for(const a of links.children)URL.revokeObjectURL(a.href)
  links.replaceChildren()
  for(const [kind,csv] of Object.entries(data)){
    const a=add(links,'a','Скачать '+kind+'.csv')
    a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}))
    a.download=kind+'.csv'
    details(out,kind,csv)
  }
}
async function preview(){
  checked=null
  const file=$('file').files[0]
  if(!file)throw Error('Выберите CSV')
  const data={kind:$('kind').value,csv:await file.text()}
  const result=await post('preview',data)
  add(out,'p','Строк '+result.rows+' · записей индекса '+result.unique)
  details(out,'Примеры',result.sample)
  if(result.unique)checked=data
}
function bind(id,fn){$(id).onsubmit=e=>{e.preventDefault();run(fn)}}
$('probe').onclick=()=>run(async()=>{
  const r=await post('check-embedding')
  add(out,'p','Сервис эмбеддингов ответил. Размерность вектора · '+r.dimension)
},false)
bind('lookup',search)
bind('generate',generate)
bind('inspect',inspect)
bind('study',async()=>add(out,'p',(await post('study',Object.fromEntries(Array.from($('study').elements).filter(n=>n.name).map(n=>[n.name,n.value])))).study))
bind('ask',async()=>{
  const r=await post('ask',{question:$('question').value,dialog:$('dialog').value,code:$('code').value})
  showReport(r)
  $('question').value=''
},false)
$('history').onclick=()=>run(async()=>{for(const r of await post('history',{dialog:$('dialog').value}))showReport(r)})
$('dialog').oninput=()=>out.replaceChildren()
$('tool').onchange=()=>{$('term').hidden=$('tool').value!=='search_appendix_rows'}
$('file').onchange=$('kind').onchange=()=>{checked=null;updateSave()}
$('preview').onclick=()=>run(preview)
$('save').onclick=()=>{
  if(confirm('Записать проверенный CSV в базу? Связи понятий объединятся, резюме совпавших пунктов обновятся.'))
    run(async()=>{add(out,'p','Обработано · '+(await post('import',checked)).processed);checked=null})
}
$('close').onclick=()=>$('reader').close()
for(const b of document.querySelectorAll('nav button'))b.onclick=()=>selectTab(b)
selectTab(document.querySelector('nav button'))
run(async()=>{
  info=await post('info')
  for(const [id,name] of Object.entries(info.sources))$('code').add(new Option(name,id))
  $('mode').textContent=info.connected?'Корпус включён · 10 кодексов':'Локальный архив · корпус выключен'
  $('policy').textContent=info.writable?'Запись доступна после проверки файла.':'Запись выключена · corpus.allow_import = false'
})

function applyTheme(value) {
  document.documentElement.dataset.theme = value
}
const themePicker = $('theme')
try {
  const saved = localStorage.getItem('legal.theme')
  if (Array.from(themePicker.options).some(o => o.value === saved)) themePicker.value = saved
} catch {}
applyTheme(themePicker.value)
themePicker.onchange = () => {
  applyTheme(themePicker.value)
  try { localStorage.setItem('legal.theme', themePicker.value) } catch {}
}
