const sectionNames={
 system:'Инструкция',question:'Вопрос',history:'История дела',qualification:'Разбор',
 codes:'Кодексы',selected:'Выбранные статьи',candidates:'Кандидаты',menu:'Обзор статей',
 case_outline:'Оглавление дела',excerpts:'Выдержки',memory:'Сводка действий',
 tools:'Схемы инструментов',turns:'Вызовы и результаты',format:'Служебный формат',
 fragments:'Источники',research_note:'Заметка агента',stop:'Завершение',materials:'Материалы',
 input:'Параметры',result:'Результат',text:'Текст',title:'Заголовок'
}
let requestedJob=null,contextTimer,contextGeneration=0
function openContext(){
  const id=requestedJob
  requestedJob=null
  $('contextJob').replaceChildren()
  changeContext(id)
}
$('contextJob').onchange=()=>changeContext(Number($('contextJob').value))
function changeContext(job){
  clearTimeout(contextTimer)
  $('contextSteps').replaceChildren()
  $('contextStats').replaceChildren()
  $('contextHint').textContent='Загрузка…'
  readContext(++contextGeneration,view,$('dialog').value,job)
}
async function readContext(gen,stamp,dialog,job){
  const current=()=>tab==='context' && gen===contextGeneration && view===stamp
  if(!current())return
  try{
    const data=await rpc('context',{dialog,job})
    if(!current())return
    job=data.job
    const select=$('contextJob')
    if(!select.options.length){
      for(const task of data.tasks)select.add(new Option('№ '+task.id+' · '+task.title,task.id))
      select.value=job
    }
    const active=data.tasks.find(j=>j.id===job)
    const busy=active && live(active)
    $('contextHint').textContent=active?states[active.status]+' · '+active.title:'У этого дела пока нет задач.'
    const root=$('contextSteps')
    const stats=$('contextStats')
    stats.replaceChildren()
    if(!data.steps.length)add(stats,'p',busy?'Ожидание первого шага…':'Нет записей мониторинга.')
    else{
      const calls=data.steps.filter(s=>!s.local)
      add(stats,'strong','Запросов к LLM · '+calls.length+'   /   локальных шагов · '+(data.steps.length-calls.length))
      if(calls.length){
        const last=calls.at(-1)
        add(stats,'small','Окно '+last.window+' · резерв ответа '+last.reserve+' · запас '+last.margin+
          '. До ответа показана оценка. Фактический расход доступен при наличии usage.')
      }
    }
    for(const [i,s] of data.steps.entries()){
      const existing=document.getElementById('snapshot-'+s.id)
      if(existing?.dataset.status===s.status)continue
      const card=drawStep(i,s,dialog,job)
      if(existing)existing.replaceWith(card)
      else root.prepend(card)
    }
    if(busy)contextTimer=setTimeout(()=>readContext(gen,stamp,dialog,job),1200)
  }catch(e){if(current())$('contextHint').textContent=e.message}
}
function drawStep(index,s,dialog,job){
  const card=document.createElement('article')
  card.id='snapshot-'+s.id
  card.dataset.status=s.status
  const row=add(card,'div')
  row.className='row'
  add(row,'strong',(index+1)+' · '+s.label)
  add(row,'small',s.status==='running'?'В работе':s.status==='failed'?'Ошибка':(s.ms/1000).toFixed(2)+' с')
  if(s.local)add(card,'small','Локально · 0 токенов модели')
  else{
    const available=s.window-s.reserve-s.margin
    const actual=s.prompt_tokens
    const amount=actual??s.estimate
    add(card,'p',(actual!=null?'Вход '+actual+' · оценка '+s.estimate:'Оценка входа '+s.estimate)+' / '+available+
        ' токенов · '+s.counter+(s.completion_tokens!=null?' · ответ '+s.completion_tokens:''))
    const bar=add(card,'progress')
    bar.max=available
    bar.value=amount
    if(amount>available)add(card,'strong',' Превышен бюджет входа')
    if(s.before!==s.estimate)add(card,'small','До сокращения · '+s.before)
    const parts=add(card,'div')
    parts.className='budget-parts'
    for(const [key,count] of Object.entries(s.parts).sort((a,b)=>b[1]-a[1])){
      if(count)add(parts,'span',(sectionNames[key]||key)+' ≈ '+count)
    }
    for(const cut of s.cuts)add(card,'small',cut)
  }
  const details=add(card,'details')
  add(details,'summary',s.local?'Данные шага':'Что вошло в контекст')
  details.ontoggle=async()=>{
    if(!details.open||details.dataset.loaded)return
    details.dataset.loaded='1'
    const box=add(details,'div','Загрузка…')
    try{
      const data=await rpc('context',{dialog,job,step:s.id})
      box.textContent=''
      for(const [key,value] of Object.entries(data)){
        if(value==null || value==='' || Array.isArray(value)&& !value.length)continue
        const block=add(box,'details')
        add(block,'summary',sectionNames[key]||key)
        add(block,'pre',typeof value==='string'?value:JSON.stringify(value,null,2))
      }
    }catch(e){box.textContent=e.message;delete details.dataset.loaded}
  }
  return card
}
