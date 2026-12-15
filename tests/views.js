// Run with node tests/views.js. Minimal DOM for checking visible labels and nesting.
const vm = require('node:vm')
const fs = require('node:fs')
const assert = require('node:assert/strict')

class Element {
  constructor(tag) {
    this.tag=tag
    this.children=[]
    this.textContent=''
  }
  append(n){this.children.push(n)}
  insertBefore(n,other){this.children.splice(this.children.indexOf(other),0,n)}
  text(){return [this.textContent,...this.children.map(x=>x.text())].join(' ')}
}
const output=new Element('div')
const document={getElementById:()=>output,createElement:t=>new Element(t)}
const code=fs.readFileSync('legal/app.js','utf8').split("$('stats').onclick")[0]
const ui=vm.runInNewContext(code+`
  info={connected:false,sources:{gk:'ГК'}}
  titles.set('gk:art-1','Статья 1. Пример')
  ;({renderGraph,showReport})
`,{document})

async function test(){
  await ui.renderGraph({status:'ok',toc:[{level:'sec',id:'gk:sec-I',name:'Раздел I',
    children:[{level:'ch',id:'gk:ch-1',name:'Глава 1',children:[]}]}]})
  assert.match(output.text(),/Раздел I.*Глава 1/)
  assert.doesNotMatch(output.text(),/gk:|level|children/)
  assert.equal(output.children[0].children[1].children[0].className,'branch')
  output.children=[]
  await ui.renderGraph({status:'ok',table_number:4,rows:[{cells:['Товар','Цена']}]})
  assert.equal(output.children[1].children[0].tag,'table')
  assert.match(output.text(),/Товар.*Цена/)
  assert.doesNotMatch(output.text(),/cells|row_number/)
  output.children=[]
  ui.showReport({claims:[],queries:[],selected:[],candidates:[],evidence:[],steps:1,
    activity:[{label:'Инструменты',requested:true,ms:3,lines:['Чтение текста']}]})
  assert.match(output.text(),/Ход исследования.*запросов модели к инструментам 1.*Чтение текста/s)
  const original='пункт [id: gk:art-1:p-1]\nТекст'
  for(const render of [
    ()=>ui.renderGraph({status:'ok',node_id:'gk:art-1',text:original}),
    ()=>ui.showReport({claims:[],candidates:[],selected:[],queries:[],
      evidence:[{article:'gk:art-1',point:'gk:art-1',original}]})
  ]){
    output.children=[]
    await render()
    assert.match(output.text(),/Статья 1. Пример.*gk:art-1.*Текст/s)
    assert.doesNotMatch(output.text(),/\[id:|queries|selected/)
  }
}
test().catch(err=>{console.error(err);process.exitCode=1})

const cards=new Element('section')
const caseUI=vm.runInNewContext(fs.readFileSync('legal/documents.js','utf8')+'\n;({renderCase})',{
  out:cards,$:()=>({value:'Договоры'}),add(root,tag,text=''){
    const node=new Element(tag)
    node.textContent=text
    node.setAttribute=()=>{}
    root.append(node)
    return node
  }
})
caseUI.renderCase({summary:'Спор об оплате',files:[{name:'Иск.docx',total:7,summary:'Взыскание долга'}]})
assert.match(cards.text(),/Спор об оплате.*Иск.docx.*Взыскание долга.*Читать с фрагмента/s)
