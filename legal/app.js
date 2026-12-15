const $ = id => document.getElementById(id)
let tab, info, view=0, checked, importing=false
const out=$('output')
function add(root,tag,text=''){
  const n=document.createElement(tag)
  n.textContent=text
  root.append(n)
  return n
}
async function rpc(path,data={}){
  const res=await fetch('/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
  if(!res.ok && !res.headers.get('content-type')?.includes('json'))throw Error('HTTP '+res.status)
  const value=await res.json()
  if(!res.ok || value.status==='ERROR')throw Error(value.error||value.error_type||'Ошибка запроса')
  return value
}
class Superseded extends Error {}
async function post(path,data={}){
  const stamp=view
  const value=await rpc(path,data)
  if(stamp!==view)throw new Superseded()
  return value
}
async function run(fn,clear=true,control=null){
  if(control?.disabled)return
  if(control)control.disabled=true
  const stamp=clear?++view:view
  if(clear)out.replaceChildren()
  $('status').textContent='Выполняется запрос…'
  try{
    await fn()
    if(view===stamp)$('status').textContent=''
  }catch(e){
    if(view===stamp && !(e instanceof Superseded))$('status').textContent=e.message
  }finally{
    if(control)control.disabled=false
    updateSave()
  }
}
function updateSave(){$('save').disabled=importing || !(checked && info?.writable && info.connected)}
function selectTab(b){
  view++
  tab=b.dataset.tab
  document.querySelectorAll('nav button').forEach(n=>n.classList.toggle('active',n===b))
  $('heading').textContent=b.textContent
  for(const id of ['chat','graph','csv','documents','settings','context'])$(id).hidden=tab!==id
  $('search').hidden=!['find','concepts','summaries'].includes(tab)
  $('stats').hidden=tab==='find'
  $('query').placeholder=tab==='find'?'Номер статьи или слова из названия':'Фраза для семантического поиска'
  $('code').hidden=['csv','documents','settings','context'].includes(tab)
  $('casebar').hidden=!['chat','documents','context'].includes(tab)
  $('history').hidden=tab!=='chat'
  out.replaceChildren()
  $('status').textContent=''
  if(tab==='documents')showCase()
  if(tab==='settings')loadSettings()
  if(tab==='context')openContext()
  if(tab==='chat')historyView()
}
function tool(name,args){return post('tool',{tool:name,args})}
const titles=new Map()
const articleKey=id=>id.split(':').slice(0,2).join(':')
const sourceName=(id='')=>info?.sources[id.split(':')[0]]||''
function title(id,hint){
  const key=articleKey(id)
  if(hint && hint!==id && hint!==key)return titles.get(key)||hint
  return titles.get(key)||(key.includes(':art-')?'Статья '+key.split(':art-').pop():'Документ')
}
async function loadTitles(ids){
  const keys=[...new Set(ids.filter(id=>id?.includes(':art-')).map(articleKey))]
    .filter(k=>!titles.has(k))
  if(!keys.length || !info?.connected)return
  try{
    const rows=await post('titles',{ids:keys})
    for(const [id,name] of Object.entries(rows))titles.set(id,name)
  }catch(error){
    if(error instanceof Superseded)throw error
    add(out,'small','Не удалось получить заголовки из графа. Показаны доступные названия и номера.')
  }
}
function cleanText(text){
  return text.replace(/^[^\n]*?\[id: [a-z]+:art-[^\]\n]+\][ \t]*$/gm,
    line=>line.replace(/\s*\[id: .*$/,'').replace(/^[a-z]+:art-\S+$/,'')).trim()
}
function identity(id){
  const key=articleKey(id)
  return [sourceName(id),key,key===id?'':id].filter(Boolean).join(' · ')
}
function caption(root,id,hint,tag='h3'){
  add(root,tag,title(id,hint))
  add(root,'small',identity(id))
}
function openArticle(id,hint){
  return run(async()=>{
    const data=await tool('get_text',{node_id:id})
    if(!data.text)throw Error('Текст не найден')
    await loadTitles([id])
    const reader=$('reader')
    reader.querySelector('h2').textContent=title(id,hint)
    reader.querySelector('small').textContent=identity(id)
    reader.querySelector('pre').textContent=cleanText(data.text)
    reader.showModal()
    reader.scrollTop=0
  },false)
}
function article(root,id,hint,showId=true){
  const b=add(root,'button',title(id,hint))
  b.className='article-link'
  if(showId)add(b,'small',id)
  b.onclick=()=>openArticle(id,hint)
}
function showSpecialist(card,r){
  add(card,'small','№ '+r.id+' · Локально · без LLM')
  add(card,'h3',r.question)
  const result=r.special_result
  if(result.message)add(card,'p',result.message)
  if(result.path){
    add(card,'strong','Цепочка отсылок')
    for(const [i,id] of result.path.entries()){
      if(i)add(card,'small','↓ '+result.edges[i-1].source_id+' → '+result.edges[i-1].target_id)
      article(card,id)
    }
  }
  for(const e of r.evidence){
    caption(card,e.article,e.title)
    add(card,'pre',e.article.startsWith('case:')?e.original:cleanText(e.original))
  }
}
function reportTitles(reports){
  return loadTitles(reports.flatMap(r=>[...r.evidence,...r.candidates].map(x=>x.article).concat(r.special_result?.path||[])))
}
function showActivity(card,r){
  if(!r.activity)return
  const warning={
    limit:'Выполнено раундов · '+r.steps+'. Проверка может быть неполной. Лимит меняется в «Настройках».',
    repeated:'Агент повторил запросы без изменений. Повторная попытка остановлена.'
  }[r.stop]
  if(warning)add(card,'p',warning)
  const log=add(card,'details')
  const count=r.activity.filter(x=>x.requested).reduce((n,x)=>n+x.lines.length,0)
  add(log,'summary','Ход исследования · раундов '+r.steps+' · запросов модели к инструментам '+count)
  for(const step of r.activity){
    const block=add(log,'div')
    add(block,'strong',step.label)
    add(block,'small',' · '+(step.ms/1000).toFixed(2)+' с')
    for(const line of step.lines)add(log,'div',line)
  }
}
function showReport(r){
  if(out.querySelector?.('[data-report="'+r.id+'"]'))return
  const card=add(out,'article')
  card.setAttribute?.('data-report',r.id)
  if(r.status==='specialist'){
    showSpecialist(card,r)
    return
  }
  if(r.status==='blank_file'){
    add(card,'small','№ '+r.id+' · Создан пустой файл')
    add(card,'h3',r.question)
    for(const file of r.drafts)downloadButton(card,file,$('dialog').value)
    return
  }
  add(card,'small','№ '+r.id+' · '+(info.sources[r.code]||'Все кодексы')+' · Кандидатов '+r.candidates.length)
  add(card,'h3',r.question)
  for(const c of r.claims)add(card,'p',c.text+' ['+c.sources.join(', ')+']')
  if(r.drafts?.length)draftLinks(card,r.drafts)
  if(!r.claims.length && !r.drafts?.length)add(card,'p','Нет подтверждённых выводов.')
  for(const u of r.unknowns||[])add(card,'p','Уточнить · '+u)
  r.evidence.forEach((e,i)=>{
    const d=add(card,'details')
    const hint=e.title||r.candidates.find(h=>h.article===e.article)?.title
    add(d,'summary','['+(i+1)+'] '+title(e.article,hint))
    if(!e.article.startsWith('case:'))add(d,'small',[sourceName(e.article),e.article,e.point!==e.article?e.point:''].filter(Boolean).join(' · '))
    add(d,'pre',e.article.startsWith('case:')?e.original:cleanText(e.original))
  })
  showActivity(card,r)
  const d=add(card,'details')
  add(d,'summary','Поисковые фразы и отбор')
  for(const q of r.queries)add(d,'div',q)
  for(const h of r.candidates){
    const row=add(d,'p')
    if(r.selected.includes(h.article))add(row,'strong','Выбрано · ')
    add(row,'span',title(h.article,h.title))
    if(h.summary)add(row,'div',h.summary)
  }
}
function table(root,rows){
  const box=add(root,'div')
  box.className='scroll'
  const grid=add(box,'table')
  for(const row of rows){
    const tr=add(grid,'tr')
    for(const cell of row)add(tr,'td',cell??'')
  }
}
function tableName(t){
  return ['Таблица '+t.table_number,t.title].filter(Boolean).join(' · ')
}
function appendixPage(root,data){
  if(!data.rows?.length){add(root,'p','Нет строк');return}
  table(root,data.rows.map(r=>r.cells))
  if(data.has_more){
    const b=add(root,'button','Следующие строки')
    b.onclick=()=>run(async()=>{
      const page=await tool('get_appendix_table',{table_id:data.table_id,start_row:data.next_start_row})
      b.remove()
      appendixPage(root,page)
    },false)
  }
}
function renderAppendix(data){
  if(data.tables){
    for(const t of data.tables){
      const b=add(out,'button',tableName(t))
      b.className='line'
      b.onclick=()=>run(async()=>renderGraph(await tool('get_appendix_table',{table_id:t.table_id})))
    }
  }else if(data.rows){
    add(out,'h3',tableName(data))
    appendixPage(out,data)
  }else if(data.matches){
    add(out,'p','Показано '+data.matches.length+' из '+data.total_matches)
    for(const m of data.matches){
      add(out,'h3',tableName(m)+' · строка '+m.row_number)
      table(out,[m.row])
      if(m.context_rows?.length){
        const d=add(out,'details')
        add(d,'summary','Соседние строки')
        table(d,m.context_rows.map(r=>r.cells))
      }
    }
  }
}
function tree(root,nodes){
  if(!nodes.length)add(root,'p','Нет вложенных разделов')
  for(const n of nodes){
    const group=add(root,'div')
    group.className='branch'
    const name=n.name && n.name!==n.id?n.name:(n.level==='art'?title(n.id):'Без названия')
    const b=add(group,'button',name)
    b.className='line'
    const nested=add(group,'div')
    if(n.level==='art'){
      b.onclick=()=>openArticle(n.id,name)
      const expand=add(group,'button','Пункты')
      expand.className='parts'
      group.insertBefore(expand,nested)
      expand.onclick=()=>expandNode(nested,n.id)
    }else if(n.children?.length){
      tree(nested,n.children)
      b.onclick=()=>{nested.hidden=!nested.hidden}
    }else if(n.id.includes(':art-')){
      const label=n.id.split(':').at(-1).split('-').slice(1).join('-')
      if(label && !name.includes(label))b.textContent=name+' '+label
      b.onclick=()=>openArticle(n.id)
    }else b.onclick=()=>expandNode(nested,n.id)
  }
}
function expandNode(root,id){
  if(root.childElementCount){root.hidden=!root.hidden;return}
  return run(async()=>{
    const data=await tool('list_children',{node_id:id})
    tree(root,data.children||[])
  },false)
}
async function renderGraph(data){
  if(data.status!=='ok'){
    add(out,'p',data.message||'Ничего не найдено')
    return
  }
  if(data.toc||data.children){
    tree(out,data.toc||data.children)
    if(data.unlinked?.length){
      add(out,'h3','Другие разделы')
      tree(out,data.unlinked)
    }
  }else if(data.node){
    const n=data.node
    const path=Array.isArray(n.path)?n.path:[]
    path.filter(s=>s!==n.name && !/^[a-z]+:[a-z]+-/.test(s)).forEach((s,i)=>{
      add(out,'div',s).style.paddingLeft=i+'em'
    })
    if(n.name!==n.id && n.level!=='art')add(out,'h3',n.name)
    if(n.id.includes(':art-')){
      await loadTitles([n.id])
      article(out,n.id,n.level==='art'?n.name:undefined,false)
    }
  }else if(data.references){
    const ids=data.references.map(r=>r.target_id)
    if(!ids.length)add(out,'p','Ссылок нет')
    await loadTitles(ids)
    for(const id of ids)article(out,id,undefined,false)
  }else if(data.text){
    await loadTitles([data.node_id])
    caption(out,data.node_id)
    add(out,'pre',cleanText(data.text))
  }else renderAppendix(data)
}
async function samples(root,rows){
  await loadTitles(rows.map(r=>r.article_id||r.node_id))
  for(const row of rows){
    const id=row.article_id||row.node_id
    const item=add(root,'article')
    caption(item,id,row.article_title)
    add(item,'p',row.concept||row.summary)
    if(row.source_text){
      const d=add(item,'details')
      add(d,'summary','Исходный текст')
      add(d,'pre',cleanText(row.source_text))
    }
  }
}
async function inspectIndex(){
  const code=$('code').value
  const data=await tool('index_info',{kind:tab,source_id:code})
  const card=add(out,'article')
  add(card,'h3',data.message)
  add(card,'p',[data.db,data.schema,data.table].filter(Boolean).join(' · '))
  add(card,'p','Всего '+data.total+' → по кодексам '+data.scoped+' → по метке '+data.configured+' · '+data.matching)
  if(data.legacy_count!=null)add(card,'p','В отдельной старой таблице gk_concepts · '+data.legacy_count)
  const listed=new Set()
  for(const r of data.groups){
    add(card,'div',[r.code,r.model,r.dim+' измерений',r.n+' записей'].join(' · '))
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
  await loadTitles(rows.flatMap(row=>row.article_ids||[row.article_id||row.id]))
  for(const row of rows){
    const card=add(out,'article')
    if(row.concept)add(card,'h3',row.concept)
    else article(card,row.article_id||row.id,row.article_title||row.title)
    if(row.summary)add(card,'p',row.summary)
    if(row.distance!=null)add(card,'small','Косинусное расстояние '+row.distance.toFixed(4)+' · '+(info.sources[row.code_id]||sourceName(row.article_id)))
    const links=add(card,'div')
    for(const id of row.article_ids||[])article(links,id)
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
  await renderGraph(await tool(name,args))
}
async function generate(jobId){
  const data=await post('jobs/result',{id:jobId})
  const links=$('downloads')
  for(const a of links.children)URL.revokeObjectURL(a.href)
  links.replaceChildren()
  for(const [kind,csv] of Object.entries(data.files)){
    const a=add(links,'a','Скачать '+kind+'.csv')
    a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}))
    a.download=kind+'.csv'
    add(out,'h3',kind==='concepts'?'Понятия':'Резюме')
    if(kind==='concepts')add(out,'p',data.rows[kind].map(r=>r.concept).join(' · '))
    else await samples(out,data.rows[kind])
  }
}
async function preview(){
  checked=null
  const file=$('file').files[0]
  if(!file)throw Error('Выберите CSV')
  const data={kind:$('kind').value,csv:await file.text()}
  const result=await post('preview',data)
  add(out,'p','Строк '+result.rows+' · записей индекса '+result.unique)
  await samples(out,result.sample)
  if(result.unique)checked=data
}
function bind(id,fn){$(id).onsubmit=e=>{e.preventDefault();run(fn,true,e.submitter)}}
$('probe').onclick=()=>run(async()=>{
  const r=await post('check-embedding')
  add(out,'p','Сервис эмбеддингов ответил. Размерность вектора · '+r.dimension)
},false)
bind('lookup',search)

bind('inspect',inspect)
$('tool').onchange=()=>{$('term').hidden=$('tool').value!=='search_appendix_rows'}
$('file').onchange=$('kind').onchange=()=>{checked=null;updateSave()}
$('preview').onclick=()=>run(preview)
$('save').onclick=()=>{
  if(confirm('Записать проверенный CSV в базу? Связи понятий объединятся, резюме совпавших пунктов обновятся.'))
    importChecked()
}
$('close').onclick=()=>$('reader').close()
for(const b of document.querySelectorAll('nav button'))b.onclick=()=>selectTab(b)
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
