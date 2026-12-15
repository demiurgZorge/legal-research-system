function caseRequest(action,data={}){
  const dialog=$('dialog').value
  if(!dialog.trim())throw Error('Укажите дело')
  return post('case/'+action,{dialog,...data})
}
function action(root,label,handler){
  const btn=add(root,'button',label)
  btn.type='button'
  btn.onclick=handler
  return btn
}
function showCase(){
  return run(async()=>renderCase(await caseRequest('list')))
}
function renderCase(data){
  const head=add(out,'article')
  add(head,'h2','Дело «'+$('dialog').value+'» · документов '+data.files.length)
  if(!data.files.length)add(head,'p','Выберите файлы и сохраните их в дело.')
  if(data.summary)add(head,'pre',data.summary)
  if(data.stale)add(head,'p','Материалы изменились. Обновите обзор дела.')
  for(const file of data.files){
    const card=add(out,'article')
    add(card,'h3',file.name)
    add(card,'small','Документ № '+file.id+' · фрагментов '+file.total+' · '+(file.model||'Без исследования'))
    if(file.summary)add(card,'pre',file.summary)
    const row=add(card,'div')
    row.className='row'
    const number=add(row,'input')
    number.type='number'
    number.min=1
    number.max=file.total
    number.value=1
    number.setAttribute('aria-label','Номер фрагмента')
    action(row,'Читать с фрагмента',()=>readCase({document_id:file.id,start:Number(number.value)}))
    const study=action(row,file.summary?'Исследовать заново':'Исследовать документ',
      ()=>enqueue('case/study',{document_id:file.id}))
    study.setAttribute('data-study',file.id)
  }
  if(typeof syncControls==='function')syncControls()
}
function readCase(params,offset=0){
  return run(async()=>{
    const parts=await caseRequest('read',{...params,offset})
    if(!parts.length)add(out,'p','Фрагментов не найдено')
    for(const part of parts.slice(0,20)){
      const card=add(out,'article')
      add(card,'strong',part.name+' · '+part.label)
      add(card,'small',' № '+part.num)
      add(card,'pre',part.body)
      if(params.query)action(card,'Читать в контексте',()=>readCase({document_id:part.document_id,start:Math.max(1,part.num-2)}))
    }
    if(offset)action(out,'Назад',()=>readCase(params,offset-20))
    if(parts.length>20)action(out,'Дальше',()=>readCase(params,offset+20))
    action(out,'К оглавлению',showCase)
    $('output').scrollIntoView()
  })
}
function fileContent(file){
  return new Promise((resolve,reject)=>{
    const reader=new FileReader()
    reader.onload=()=>resolve(reader.result.split(',')[1])
    reader.onerror=()=>reject(Error('Ошибка чтения'))
    reader.readAsDataURL(file)
  })
}
$('contents').onclick=showCase
$('brief').onclick=()=>enqueue('case/brief',{})
$('caseSearch').onsubmit=e=>{
  e.preventDefault()
  readCase({query:$('phrase').value})
}
$('upload').onsubmit=async e=>{
  e.preventDefault()
  const control=e.submitter, dialog=$('dialog').value
  if(control.disabled)return
  const stamp=view
  const files=Array.from($('materials').files)
  control.disabled=true
  const notes=[]
  try{
    for(const file of files){
      try{
        if(file.size>20*1024**2)throw Error('Файл больше 20 МиБ')
        const result=await rpc('case/upload',{dialog,name:file.name,content:await fileContent(file)})
        notes.push(file.name+(result.duplicate?' · использована сохранённая версия':' · сохранён'))
      }catch(error){notes.push(file.name+' · '+error.message)}
    }
    if(dialog===$('dialog').value){
      $('materials').value=''
      refreshLinks()
      if(tab==='documents' && view===stamp){
        await showCase()
        if(dialog===$('dialog').value && tab==='documents')$('status').textContent=notes.join(' · ')
      }
    }
  }finally{control.disabled=false}
}
