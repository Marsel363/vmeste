const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const code=fs.readFileSync(path.join(__dirname,'../static/Vmeste.js'),'utf8');
const helpers=code.slice(code.indexOf('function moscowParts'),code.indexOf('// END PRESENTATION HELPERS'));
const context=vm.createContext({Date});vm.runInContext(helpers,context);const run=s=>vm.runInContext(s,context);
const fixture={version:1,connection_id:1,viewer_slot:'mai',members:[{slot:'mai',name:'Марсель'},{slot:'mgsu',name:'Аделина'}],events:[
 {slot:'mai',date:'2026-12-08',start:'11:30',end:'12:50',title:'Текущая пара',room:'А-101'},
 {slot:'mai',date:'2026-12-08',start:'13:00',end:'14:30',title:'Следующая пара',room:'Б-202'},
 {slot:'mgsu',date:'2026-12-09',start:'10:00',end:'11:20',title:'Завтрашняя пара',room:'124/КМК'}
],sources:{mai:{loaded:true,coverage_to:'2026-12-20'},mgsu:{loaded:true,coverage_to:'2026-12-20'}}};
context.fixture=fixture;
assert.equal(run('moscowParts("2026-12-08T21:30:00Z").day'),'2026-12-09');
assert.equal(run('widgetModel(fixture,"2026-12-08T08:45:00Z")[0].status'),'Сейчас');
assert.equal(run('widgetModel(fixture,"2026-12-08T09:50:00Z")[0].current'),undefined);
assert.equal(run('widgetModel(fixture,"2026-12-08T09:50:00Z")[0].next.title'),'Следующая пара');
assert.equal(run('widgetModel(fixture,"2026-12-08T08:45:00Z")[1].status'),'Завтра');
assert.equal(run('widgetModel({...fixture,viewer_slot:"mgsu"},"2026-12-08T08:45:00Z")[0].name'),'Аделина');
assert.equal(run('widgetModel({...fixture,events:fixture.events.map(e=>({...e,not_going:true}))},"2026-12-08T08:45:00Z")[0].lessons.length'),0);
assert.equal(run('widgetModel({...fixture,events:[]},"2027-01-08T08:45:00Z")[0].empty'),'Нужны новые даты');
assert.equal(run('widgetModel({...fixture,events:[],sources:{}},"2026-12-08T08:45:00Z")[0].empty'),'Расписание не загружено');
const token='vw_'+'a'.repeat(43),key='vmeste-widget-access-v1',cache='vmeste-widget-cache-v1.json';
async function exercise({mode='widget',family='medium',response=fixture,failure=false,status=200,stored=true,cacheAge=null,actions=[]}={}){
 const records=[],files=new Map(),keys=new Map(stored?[[key,token]]:[]);let shown=null,calls=[];
 if(cacheAge!==null)files.set('/docs/'+cache,JSON.stringify({saved:Date.now()-cacheAge,data:fixture}));
 class Stack{constructor(){this.children=[]}addText(value){const x={kind:'text',value};this.children.push(x);records.push(x);return x}addStack(){const x=new Stack();this.children.push(x);return x}addSpacer(){}layoutHorizontally(){}layoutVertically(){}topAlignContent(){}setPadding(){}async presentMedium(){}}
 class Color{constructor(value){this.value=value}static dynamic(a){return a}}
 class Request{constructor(url){this.url=url}async loadString(){calls.push(this);if(failure)throw Error('offline');this.response={statusCode:status};return JSON.stringify(response)}}
 class Alert{addAction(){}addCancelAction(){}addDestructiveAction(){}addSecureTextField(){}async presentSheet(){return actions.shift()??0}async presentAlert(){return 0}textFieldValue(){return token}}
 const APIs={ListWidget:Stack,Color,Font:{boldSystemFont:size=>({size,bold:true}),systemFont:size=>({size,bold:false})},FileManager:{local:()=>({joinPath:(a,b)=>a+'/'+b,documentsDirectory:()=>'/docs',fileExists:p=>files.has(p),remove:p=>files.delete(p),readString:p=>files.get(p),writeString:(p,s)=>files.set(p,s)})},Keychain:{contains:k=>keys.has(k),get:k=>keys.get(k),set:(k,v)=>keys.set(k,v),remove:k=>keys.delete(k)},Request,Alert,Size:class{constructor(width,height){this.width=width;this.height=height}},Device:{screenSize:()=>({width:390})},config:{runsInWidget:mode==='widget',runsInApp:mode==='app',widgetFamily:family},args:{widgetParameter:''},Script:{setWidget:w=>shown=w,complete(){}}};
 const names=Object.keys(APIs);await new Function(...names,'return (async()=>{'+code+'})()')(...names.map(k=>APIs[k]));
 return {records,files,keys,shown,calls,text:records.map(x=>x.value).join('\n')};
}
(async()=>{
 let result=await exercise();assert.match(result.text,/Марсель/);assert.match(result.text,/Аделина/);assert.doesNotMatch(result.text,/Общее|окно|свобод/i);
 assert.equal(result.calls[0].url,'https://vmeste-itzn.onrender.com/api/widget/schedule');assert.equal(result.calls[0].headers.Authorization,'Bearer '+token);assert.equal(result.calls[0].onRedirect(),null);
 assert.doesNotMatch([...result.files.values()].join(''),new RegExp(token));
 result=await exercise({family:'small'});assert.match(result.text,/Марсель/);assert.doesNotMatch(result.text,/Аделина/);
 result=await exercise({stored:false});assert.match(result.text,/подключить виджет/);assert.equal(result.calls.length,0);
 result=await exercise({status:401,cacheAge:60000});assert.equal(result.keys.size,0);assert.equal(result.files.size,0);assert.match(result.text,/Доступ отключён/);assert.doesNotMatch(result.text,/Марсель/);
 result=await exercise({failure:true,cacheAge:3600000});assert.match(result.text,/Сохранено/);assert.match(result.text,/Марсель/);
 result=await exercise({failure:true,cacheAge:86400001});assert.doesNotMatch(result.text,/Марсель/);
 result=await exercise({stored:false,mode:'app'});assert.equal(result.keys.get(key),token);assert.match(result.text,/Обновлено/);
 result=await exercise({mode:'app',actions:[2]});assert.equal(result.keys.size,0);assert.match(result.text,/Виджет отключён/);
 console.log('Scriptable: two accounts, Moscow dates, class transitions, read-only keychain setup, revocation, offline cache and no shared availability passed');
})().catch(error=>{console.error(error);process.exit(1)});
