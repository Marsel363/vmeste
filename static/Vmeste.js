// Vmeste Scriptable widget v1.5 — отдельные блоки по дням
// Создайте скрипт «Вместе» в Scriptable, вставьте этот код и нажмите ▶.
// Код подключения создаётся в «Вместе» → Настройки → Виджет iPhone.
// Пароль аккаунта не нужен. Секрет хранится только в Keychain этого iPhone.
const VMESTE_URL='https://vmeste-itzn.onrender.com';
const VMESTE_KEY='vmeste-widget-access-v1';
const VMESTE_CACHE='vmeste-widget-cache-v1.json';

// Pure presentation helpers are also exercised by the project's Node tests.
function moscowParts(value){const d=new Date(new Date(value).getTime()+10800000);return {day:d.toISOString().slice(0,10),clock:d.toISOString().slice(11,16)}}
function lessonTime(e,field){return new Date(`${e.date}T${e[field]}:00+03:00`).getTime()}
function lessonDayLabel(day,today){if(day===today)return 'Сегодня';const tomorrow=new Date(new Date(today+'T12:00:00Z').getTime()+86400000).toISOString().slice(0,10);if(day===tomorrow)return 'Завтра';const d=new Date(day+'T12:00:00Z');return `${['Вс','Пн','Вт','Ср','Чт','Пт','Сб'][d.getUTCDay()]}, ${d.getUTCDate()}.${String(d.getUTCMonth()+1).padStart(2,'0')}`}
function widgetModel(data,at=new Date()){
 const now=new Date(at).getTime(),today=moscowParts(at).day;
 const members=[...(data.members||[])].sort((a,b)=>Number(b.slot===data.viewer_slot)-Number(a.slot===data.viewer_slot));
 return members.map(person=>{
  const lessons=(data.events||[]).filter(e=>e.slot===person.slot&&!e.cancelled&&!e.not_going&&!e.conflict&&Number.isFinite(lessonTime(e,'start'))&&Number.isFinite(lessonTime(e,'end'))&&lessonTime(e,'end')>now).sort((a,b)=>lessonTime(a,'start')-lessonTime(b,'start'));
  const current=lessons.find(e=>lessonTime(e,'start')<=now),next=lessons.find(e=>lessonTime(e,'start')>now),source=data.sources?.[person.slot];
  const empty=!source?.loaded?'Расписание не загружено':!source.coverage_to||source.coverage_to<today?'Нужны новые даты':'В загруженных датах пар нет';
  return {...person,current,next,lessons,status:current?'Сейчас':next?lessonDayLabel(next.date,today):'',empty};
 });
}
function dayHeading(day,today){const afterTomorrow=new Date(new Date(today+'T12:00:00Z').getTime()+2*86400000).toISOString().slice(0,10);const label=day===afterTomorrow?'Послезавтра':lessonDayLabel(day,today);const date=day.slice(8)+'.'+day.slice(5,7);return /^(Сегодня|Завтра|Послезавтра)$/.test(label)?`${label} · ${date}`:label}
function pairCount(n){const last=n%10,teen=n%100;return `${n} ${last===1&&teen!==11?'пара':last>=2&&last<=4&&(teen<12||teen>14)?'пары':'пар'}`}
function lessonDayGroups(person,today,limit=3){
 const visible=person.lessons.slice(0,limit),groups=[];
 for(const event of visible){let group=groups.at(-1);if(!group||group.date!==event.date){const total=person.lessons.filter(e=>e.date===event.date).length;group={date:event.date,heading:dayHeading(event.date,today),total,events:[]};groups.push(group)}group.events.push(event)}
 for(const group of groups){const shown=group.events.length;group.count=shown<group.total?`${shown} из ${group.total} пар`:pairCount(group.total);if(group.date===today)group.count='Осталось: '+group.count}
 return groups;
}
// END PRESENTATION HELPERS

const colors={bg:Color.dynamic(new Color('FFFFFF'),new Color('171722')),text:Color.dynamic(new Color('242639'),new Color('F5F3FF')),muted:Color.dynamic(new Color('80859A'),new Color('A3A6B8')),mai:new Color('7364DF'),mgsu:new Color('D8788A')};
colors.section=Color.dynamic(new Color('F0EEF9'),new Color('292735'));
colors.divider=Color.dynamic(new Color('D9DDE7'),new Color('454557'));
const fm=FileManager.local(),cachePath=fm.joinPath(fm.documentsDirectory(),VMESTE_CACHE);
function removeCache(){if(fm.fileExists(cachePath))fm.remove(cachePath)}
function readCache(){try{const x=JSON.parse(fm.readString(cachePath)),age=Date.now()-x.saved;if(age>=0&&age<86400000&&Array.isArray(x.data?.events))return x}catch{}return null}
function cachedToken(){try{return Keychain.contains(VMESTE_KEY)?Keychain.get(VMESTE_KEY):null}catch{return null}}
async function remoteData(token){
 const req=new Request(VMESTE_URL+'/api/widget/schedule');
 req.headers={'Authorization':'Bearer '+token,'Accept':'application/json'};
 req.timeoutInterval=config.runsInWidget?8:45;
 req.onRedirect=()=>null;
 const body=await req.loadString(),status=req.response?.statusCode;
 if(status===401||status===403){const error=new Error('Подключите виджет заново');error.authentication=true;throw error}
 if(status!==200)throw new Error('Сервер пока недоступен');
 const data=JSON.parse(body);
 if(data.version!==1||!Array.isArray(data.events)||!Array.isArray(data.members)||!['mai','mgsu'].includes(data.viewer_slot))throw new Error('Не удалось прочитать расписание');
 return data;
}
async function connect(){
 const alert=new Alert();alert.title='Подключить «Вместе»';alert.message='Откройте «Вместе» → Настройки → Виджет iPhone → Создать код. Скопируйте код и вставьте сюда.';
 alert.addSecureTextField('Код вида vw_…');alert.addAction('Подключить');alert.addCancelAction('Отмена');
 if(await alert.presentAlert()===-1)return null;
 const token=alert.textFieldValue(0).trim();
 if(!/^vw_[A-Za-z0-9_-]{43}$/.test(token))throw new Error('Скопируйте код подключения целиком из настроек «Вместе»');
 const data=await remoteData(token);Keychain.set(VMESTE_KEY,token);removeCache();
 fm.writeString(cachePath,JSON.stringify({saved:Date.now(),data}));return data;
}
function text(stack,value,size,color=colors.text,bold=false,lines=1){const item=stack.addText(String(value||''));item.font=bold?Font.boldSystemFont(size):Font.systemFont(size);item.textColor=color;item.lineLimit=lines;item.minimumScaleFactor=.75;return item}
function timeText(e){return `${e.start} — ${e.end}`}
function lessonTypeInfo(value){
 const raw=String(value||'').trim();
 const type=raw.split(/\s*·\s*/)[0].trim().toUpperCase();
 if(['ПЗ','ПР','ПРАКТИКА','ПРАКТИЧЕСКОЕ ЗАНЯТИЕ','ПР.'].includes(type))return {label:'ПЗ',kind:'practice'};
 if(['ЛК','ЛЕКЦИЯ','Л.'].includes(type))return {label:'ЛК',kind:'lecture'};
 if(['ЛАБА','ЛР','ЛАБ','ЛАБ.','ЛАБОРАТОР.','ЛАБОРАТОРНАЯ','ЛАБОРАТОРНАЯ РАБОТА'].includes(type))return {label:'ЛАБА',kind:'lab'};
 return {label:raw?raw.split(/\s*·\s*/)[0]:'ТИП?',kind:'other'};
}
const badgeColors={
 lecture:Color.dynamic(new Color('#5743AC'),new Color('#C0B2FF')),
 practice:Color.dynamic(new Color('#247554'),new Color('#9AD9B7')),
 lab:Color.dynamic(new Color('#80591B'),new Color('#F1C677'))
};
function renderLessonTime(parent,lesson){
 const row=parent.addStack();
 row.layoutHorizontally();
 row.centerAlignContent();
 const type=lessonTypeInfo(lesson.lesson_type);
 const badge=row.addStack();
 badge.setPadding(1,4,1,4);
 badge.cornerRadius=4;
 badge.backgroundColor=colors.section;
 text(badge,type.label,8,badgeColors[type.kind]||colors.muted,true);
 row.addSpacer(4);
 text(row,timeText(lesson),11,colors.text,true);
}
function renderPerson(parent,person,width,large){
 const col=parent.addStack();col.layoutVertically();col.size=new Size(width,0);
 const accent=colors[person.slot],today=moscowParts(new Date()).day;
 text(col,person.name,12,accent,true);col.addSpacer(6);
 const event=person.current||person.next;
 if(!event){text(col,person.empty,11,colors.muted,false,3);col.addSpacer();return}
 if(large){
  const groups=lessonDayGroups(person,today);
  groups.forEach((group,index)=>{
   if(index){col.addSpacer(10);const line=col.addStack();line.size=new Size(width,1);line.backgroundColor=colors.divider;col.addSpacer(6)}
   const heading=col.addStack();heading.layoutVertically();heading.size=new Size(width,0);heading.backgroundColor=colors.section;heading.cornerRadius=6;heading.setPadding(5,6,5,6);
   text(heading,group.heading.toUpperCase(),9,accent,true);heading.addSpacer(2);text(heading,group.count,8,colors.muted);
   group.events.forEach((lesson,i)=>{
    col.addSpacer(i?10:7);
    if(lesson===person.current){text(col,'СЕЙЧАС ИДЁТ',8,accent,true);col.addSpacer(3)}
    text(col,lesson.title,11,colors.text,true,2);col.addSpacer(3);renderLessonTime(col,lesson);col.addSpacer(2);text(col,lesson.room||'Аудитория не указана',9,colors.muted);
   });
  });
 }else{
  text(col,(person.current?'Сейчас · '+event.date.slice(8)+'.'+event.date.slice(5,7):dayHeading(event.date,today)).toUpperCase(),8,accent,true);col.addSpacer(3);
  text(col,event.title,12,colors.text,true,2);col.addSpacer(3);renderLessonTime(col,event);col.addSpacer(2);text(col,event.room||'Аудитория не указана',9,colors.muted);
  if(person.current&&person.next){col.addSpacer(4);text(col,'Далее '+dayHeading(person.next.date,today).toLowerCase()+' '+person.next.start,8,colors.muted)}
 }
 col.addSpacer();
}
function buildWidget(data,saved,offline=false,message='',manual=false){
 const widget=new ListWidget();widget.backgroundColor=colors.bg;widget.setPadding(12,12,10,12);widget.url=VMESTE_URL+'/';
 const header=widget.addStack();header.layoutHorizontally();header.centerAlignContent();text(header,'Вместе ♥',12,colors.mai,true);header.addSpacer();text(header,moscowParts(new Date()).day.slice(8)+'.'+moscowParts(new Date()).day.slice(5,7),10,colors.muted);
 if(typeof header.setAction==='function'){
  header.addSpacer(6);
  const refresh=header.addStack();
  refresh.setPadding(4,5,4,5);
  refresh.centerAlignContent();
  refresh.cornerRadius=6;
  refresh.backgroundColor=colors.section;
  const icon=refresh.addImage(SFSymbol.named('arrow.clockwise').image);
  icon.imageSize=new Size(12,12);
  icon.tintColor=colors.mai;
  refresh.setAction('Обновить расписание',{id:'refresh'});
  header.addSpacer(5);
 }
 widget.addSpacer(6);
 if(message){text(widget,message,12,colors.muted,false,4);widget.addSpacer()}
 else{
  const family=config.widgetFamily||(config.runsInApp?'large':'medium'),small=family==='small',large=family==='large',parameter=String(args.widgetParameter||'').trim();
  let people=widgetModel(data);
  if(small)people=[people.find(p=>p.slot===parameter)||people.find(p=>p.slot===data.viewer_slot)].filter(Boolean);
  const row=widget.addStack();row.layoutHorizontally();row.topAlignContent();
  const width=small?128:Math.min(150,Math.max(124,Math.floor((Device.screenSize().width-104)/2)));
  people.slice(0,small?1:2).forEach((person,index)=>{if(index)row.addSpacer(12);renderPerson(row,person,width,large)});
  widget.addSpacer();
 }
 const timestamp=new Date(saved);
 const clock=moscowParts(timestamp).clock+':'+String(timestamp.getUTCSeconds()).padStart(2,'0');
 const status=offline?'Нет связи · сохранено':manual?'✓ Обновлено вручную':'Обновлено';
 text(widget,data?`${status} ${clock} · МСК`:'Расписание не обновлено',8,colors.muted);
 // iOS decides the actual refresh time. Request another snapshot at a class boundary or within 15 minutes.
 const boundary=data?(data.events||[]).flatMap(e=>[lessonTime(e,'start'),lessonTime(e,'end')]).filter(t=>t>Date.now()).sort((a,b)=>a-b)[0]:null;
 widget.refreshAfterDate=new Date(Math.max(Date.now()+60000,Math.min(Date.now()+900000,boundary||Infinity)));
 return widget;
}
async function runWidget(){
 const manual=args.widgetAction?.id==='refresh';
 let data=null,saved=Date.now(),offline=false,message='',manualSuccess=false;
 try{
  let token=cachedToken();
  if(config.runsInApp&&!manual&&token){
   const menu=new Alert();menu.title='Виджет «Вместе»';menu.addAction('Показать виджет');menu.addAction('Подключить другой код');menu.addDestructiveAction('Отключить на этом iPhone');menu.addCancelAction('Отмена');
   const action=await menu.presentSheet();if(action===-1)return;if(action===1)token=null;
   if(action===2){Keychain.remove(VMESTE_KEY);removeCache();token=null;message='Виджет отключён на этом iPhone. Запустите скрипт для подключения.'}
  }
  if(!token&&!message){if(config.runsInApp){data=await connect();if(!data)return;saved=Date.now()}else message='Откройте Scriptable и запустите «Вместе», чтобы подключить виджет.'}
  if(token&&!message){
   try{
    const previous=!manual&&config.runsInWidget?readCache():null;
    if(previous?.manual && Date.now()-previous.saved<30000){
     ({data,saved}=previous);
     manualSuccess=true;
    }else{
     data=await remoteData(token);
     saved=Date.now();
     fm.writeString(cachePath,JSON.stringify({saved,data,manual}));
     manualSuccess=manual;
    }
   }
   catch(error){
    if(error.authentication){Keychain.remove(VMESTE_KEY);removeCache();throw error}
    const cache=readCache();if(!cache)throw new Error('Не удалось обновить. Откройте «Вместе», затем запустите скрипт ещё раз.');
    data=cache.data;saved=cache.saved;offline=true;
   }
  }
 }catch(error){message=error.authentication?'Доступ отключён. Создайте новый код в настройках «Вместе» и запустите скрипт.':error.message==='Скопируйте код подключения целиком из настроек «Вместе»'?error.message:'Не удалось подключиться. Откройте «Вместе» и повторите запуск скрипта.'}
 const widget=buildWidget(data,saved,offline,message,manualSuccess);Script.setWidget(widget);
 if(config.runsInApp&&!manual){if(!config.widgetFamily||config.widgetFamily==='large')await widget.presentLarge();else await widget.presentMedium()}Script.complete();
}
await runWidget();
