let initialLimits
function fillSettings(panel){
  initialLimits=panel.defaults
  const root=$('fields')
  root.replaceChildren()
  for(const [name,field] of Object.entries(panel.fields)){
    const row=add(root,'label')
    const text=add(row,'span',field.title)
    add(text,'small',field.help+' От '+field.low+' до '+field.high+'.')
    const input=add(row,'input')
    Object.assign(input,{name,type:'number',required:true,min:field.low,max:field.high,value:panel.values[name]})
  }
}
function loadSettings(){
  $('fields').replaceChildren()
  run(async()=>fillSettings(await post('settings')))
}
$('defaults').onclick=()=>{
  for(const input of $('fields').querySelectorAll('input'))input.value=initialLimits[input.name]
  $('status').textContent='Нажмите «Сохранить настройки», чтобы применить исходные значения.'
}
$('preferences').onsubmit=e=>{
  e.preventDefault()
  const values=Object.fromEntries([...new FormData(e.target)].map(([k,v])=>[k,Number(v)]))
  run(async()=>{
    const panel=await post('settings',{values})
    fillSettings(panel)
    add(out,'p','Настройки сохранены для новых задач.')
  },true,e.submitter)
}
