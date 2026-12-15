const states={running:'В работе',queued:'В очереди',stopping:'Остановка после текущего вызова',saving:'Сохранение',failed:'Ошибка',done:'Готово',cancelled:'Отменено'}
const live=j=>['running','queued','stopping','saving'].includes(j.status)
let jobs=[],lastList='',pollVersion=0
const sending=new Set(), submitted=new Set()
function key(dialog,kind,doc=''){return JSON.stringify([dialog,kind,String(doc??'')])}
function syncControls(){
  const dialog=$('dialog').value
  const busy=(kind,doc)=>sending.has(key(dialog,kind,doc))||jobs.some(j=>
    j.dialog===dialog && j.kind===kind && live(j) && (doc==null||String(j.document_id)===String(doc)))
  $('submitAsk').disabled=busy('ask')
  $('submitAsk').textContent=busy('ask')?'Исследование идёт…':'Исследовать'
  $('brief').disabled=busy('case/brief')
  document.querySelectorAll('[data-study]').forEach(b=>b.disabled=busy('case/study',b.dataset.study))
  for(const [form,kind] of [['study','study'],['generate','extract']]){
    $(form).querySelector('button').disabled=busy(kind)
  }
}
async function enqueue(kind,data){
  const dialog=$('dialog').value
  const id=key(dialog,kind,data.document_id)
  if(sending.has(id))return
  sending.add(id)
  syncControls()
  try{
    const result=await rpc('jobs/start',{kind,input:{...data,dialog},token:crypto.randomUUID()})
    if(!result.duplicate)submitted.add(result.id)
    if(dialog===$('dialog').value){
      if(!result.duplicate && kind==='ask' && $('question').value===data.question)$('question').value=''
      if(result.duplicate)$('status').textContent='Такая задача уже запущена.'
    }else if(!result.duplicate && kind==='ask' && drafts.get(dialog)===data.question)drafts.delete(dialog)
    await poll()
  }catch(error){$('network').textContent=error.message}
  finally{sending.delete(id);syncControls()}
}
function drawTask(job){
  const card=add($('jobs'),'div')
  card.className='job '+job.status
  const ended={limit:'Завершено по лимиту',repeated:'Остановлено при повторе'}
  const label=job.status==='done' && ended[job.stop] || states[job.status]
  add(card,'small',label+' · '+job.dialog).className='state'
  const jump=add(card,'button',job.title)
  jump.className='jump'
  jump.onclick=()=>openTask(job)
  const inspect=add(card,'button','Контекст')
  inspect.className='inspect-context'
  inspect.onclick=()=>{requestedJob=job.id;switchCase(job.dialog,'context')}
  const p=job.progress
  if(live(job)){
    if(job.stage)add(card,'span',job.stage)
    if(job.status==='stopping')add(card,'small','Дожидаемся ответа сервиса.')
    if(p.round)add(card,'small','Раунд '+p.round+' из '+job.rounds)
    if(p.candidates!=null)add(card,'small','Кандидатов '+p.candidates+' · источников '+(p.count||0))
    if(p.tool && job.stage==="Инструменты")add(card,'small',p.tool)
    if(p.actions?.length)add(card,'small',p.actions.join(' · '))
    for(const title of p.sources||[])add(card,'small',title)
    if(['queued','running'].includes(job.status)){
      const stop=add(card,'button',job.status==='queued'?'Снять с очереди':'Остановить')
      stop.className='stop'
      stop.onclick=async()=>{
        stop.disabled=true
        try{await rpc('jobs/cancel',{id:job.id});await poll()}
        catch(e){stop.disabled=false;$('network').textContent=e.message}
      }
    }
  }else if(job.error)add(card,'small',job.error)
  else if(job.status==='done'){
    if(job.stop==='limit')add(card,'small','Достигнут лимит раундов · '+job.rounds)
    const result=add(card,'button',job.kind==='extract'?'Открыть CSV':'Открыть результат')
    result.className='stop'
    result.onclick=jump.onclick
  }
}
async function poll(){
  const stamp=++pollVersion
  try{
    const data=await rpc('jobs')
    if(stamp!==pollVersion)return
    $('network').textContent=''
    const changed=data.jobs.filter(j=>!live(j) && (submitted.has(j.id)||jobs.some(old=>old.id===j.id && live(old))))
    const snapshot=JSON.stringify(data)
    if(snapshot===lastList && !changed.length)return
    for(const j of changed)submitted.delete(j.id)
    lastList=snapshot
    jobs=data.jobs
    if(JSON.stringify(data.cases)!==JSON.stringify(cases))drawCases(data.cases)
    $('queueSize').textContent='Активных · '+jobs.filter(live).length
    $('jobs').replaceChildren()
    if(!jobs.length)add($('jobs'),'small','Здесь появятся этапы исследования и готовые ответы.')
    for(const job of jobs)drawTask(job)
    syncControls()
    for(const job of changed)if(job.dialog===$('dialog').value && job.status==='done'){
      refreshLinks()
      if(job.kind==='ask' && tab==='chat')appendAnswer(job)
      if(job.kind.startsWith('case/') && tab==='documents' && $('output').querySelector('[data-study]'))showCase()
      if(job.kind==='extract' && tab==='csv')run(()=>generate(job.id))
    }
  }catch(e){$('network').textContent='Очередь недоступна · '+e.message}
}
async function watch(){
  await poll()
  setTimeout(watch,1300)
}
