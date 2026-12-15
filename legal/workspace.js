const drafts=new Map(), codes=new Map()
let cases=[],linksVersion=0
function go(name){selectTab(document.querySelector('[data-tab="'+name+'"]'))}
function drawCases(names){
  cases=names
  const root=$('cases')
  root.replaceChildren()
  const dialog=$('dialog').value
  for(const name of new Set([dialog,...cases,'default'])){
    const b=add(root,'button',name)
    if(name===dialog)b.className='current'
    b.onclick=()=>switchCase(name)
  }
}
function switchCase(name,section='chat'){
  const previous=$('dialog').value
  drafts.set(previous,$('question').value)
  codes.set(previous,$('code').value)
  $('code').value=codes.get(name)||''
  $('dialog').value=name
  $('current').textContent='Дело · '+name
  $('question').value=drafts.get(name)||''
  $('materials').value=''
  $('phrase').value=''
  try{localStorage.setItem('legal.case',name)}catch{}
  drawCases(cases)
  refreshLinks()
  go(section)
  syncControls()
}
async function refreshLinks(){
  const stamp=++linksVersion
  const dialog=$('dialog').value
  for(const key of ['files','past','draftFiles'])$(key).replaceChildren()
  try{
    const links=await rpc('links',{dialog})
    if(stamp!==linksVersion)return
    for(const f of links.files){
      add($('files'),'button',f.name).onclick=()=>{
        go('documents')
        readCase({document_id:f.id})
      }
    }
    if(!links.files.length)add($('files'),'button','Добавить документы').onclick=()=>go('documents')
    for(const d of links.drafts)downloadButton($('draftFiles'),d,dialog)
    if(!links.drafts.length)add($('draftFiles'),'small','Попросите агента подготовить TXT, Word, Excel или PDF.')
    for(const r of links.history)add($('past'),'button',r.question).onclick=()=>openReport(r.id)
    if(!links.history.length)add($('past'),'small','Пока нет ответов')
  }catch(e){if(stamp===linksVersion)$('past').textContent=e.message}
}
function historyView(){
  run(async()=>{
    const reports=await post('history',{dialog:$('dialog').value})
    await reportTitles(reports)
    for(const report of reports.reverse())showReport(report)
  })
}
function openReport(id){
  go('chat')
  run(async()=>{
    const report=await post('report',{dialog:$('dialog').value,id})
    await reportTitles([report])
    showReport(report)
  })
}
async function appendAnswer(job){
  const stamp=view
  try{
    const result=await post('jobs/result',{id:job.id})
    const answer=await post('report',{dialog:job.dialog,id:result.id})
    await reportTitles([answer])
    if(stamp===view && !out.querySelector('[data-report="'+result.id+'"]')){
      showReport(answer)
      out.prepend(out.lastElementChild)
    }
  }catch(e){if(stamp===view)$('status').textContent=e.message}
}
async function openTask(job){
  switchCase(job.dialog,job.kind.startsWith('case/')?'documents':job.kind==='ask'?'chat':'csv')
  if(job.status!=='done')return
  if(job.kind==='extract')run(()=>generate(job.id))
  if(job.kind==='ask'){
    const stamp=view
    try{
      const result=await post('jobs/result',{id:job.id})
      if(view===stamp)openReport(result.id)
    }catch(e){if(view===stamp)$('status').textContent=e.message}
  }
  if(job.kind==='study')add(out,'p','Фрагмент сохранён в локальном архиве.')
}
async function importChecked(){
  if(!checked||importing)return
  importing=true
  const payload=checked
  updateSave()
  try{
    const result=await rpc('import',payload)
    if(checked===payload)checked=null
    $('policy').textContent='Обработано · '+result.processed
  }catch(e){$('policy').textContent=e.message}
  finally{importing=false;updateSave()}
}
$('newCase').onsubmit=e=>{
  e.preventDefault()
  const dialog=$('caseName').value
  run(async()=>{
    const res=await post('cases/new',{dialog})
    $('caseName').value=''
    switchCase(res.dialog)
  },false,e.submitter)
}
$('history').onclick=historyView
$('ask').onsubmit=e=>{
  e.preventDefault()
  if(!$('submitAsk').disabled)enqueue('ask',{question:$('question').value,code:$('code').value})
}
$('generate').onsubmit=e=>{
  e.preventDefault()
  enqueue('extract',{preview:true,node_id:$('target').value.trim()})
}
$('study').onsubmit=e=>{
  e.preventDefault()
  enqueue('study',Object.fromEntries(new FormData(e.target)))
}
async function startWorkspace(){
  try{
    info=await rpc('info')
    for(const [id,name] of Object.entries(info.sources))$('code').add(new Option(name,id))
    $('mode').textContent=info.connected?'Корпус включён · 10 кодексов':'Локальный архив · корпус выключен'
    $('policy').textContent=info.writable?'Запись доступна после проверки файла.':'Запись выключена · corpus.allow_import = false'
    let active='default'
    try{active=localStorage.getItem('legal.case')||active}catch{}
    switchCase(active)
    watch()
  }catch(e){$('status').textContent=e.message}
}
startWorkspace()
