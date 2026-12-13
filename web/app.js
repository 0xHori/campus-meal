'use strict'
const $ = id => document.getElementById(id)
const app = $('app'), modal = $('modal')
const defaults = () => ({budget:350,tags:[],mode:'manual',daily:2000,groups:['Суп','Горячее','Гарнир','Напиток']})
let data, prefs=defaults(), norm, plans, order, index=0, category='', query='', timer
const escapeHTML = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const dish = id => data.menu.find(d=>d.id===id)
const units = d => d.portion+((d.category==='Напиток'||[301,306].includes(d.id))?' мл':' г')
const macros = d => d.kcal===null?'КБЖУ — нет данных':d.kcal+' ккал · Б '+d.protein+' · Ж '+d.fat+' · У '+d.carbs
const signed = n => (n>0?'+':'')+n

async function api(action,body={}) {
  const res=await fetch('/api/'+action,{signal:action==='plan'?AbortSignal.timeout(2000):undefined,method:'POST',headers:{'Content-Type':'application/json','X-Session':sessionStorage.token||''},body:JSON.stringify({...body,version:data?.version})}).catch(e=>{throw Error(e.name==='TimeoutError'?'Подбор занял больше 2 секунд. Повторите попытку.':'Сервер недоступен')})
  const value=await res.json()
  if(!res.ok) throw Error(value.error||'Ошибка сервера')
  return value
}
function note(text){
  if(modal.open) { $('error').textContent=text; return }
  clearTimeout(timer)
  $('notice').textContent=text
  timer=setTimeout(()=>$('notice').textContent='',4200)
}
window.onunhandledrejection=e=>note(e.reason.message==='Failed to fetch'?'Сервер недоступен. Проверьте запуск Python.':e.reason.message)
function popup(title,body){
  modal.innerHTML=`<div class="stack"><div class="split"><h2>${title}</h2><button aria-label="Закрыть" onclick="modal.close()">✕</button></div>${body}<div role="alert" style="color:#a03916" id="error"></div></div>`
  modal.showModal()
  modal.scrollTop=0
}
async function start(){
  data=await api('start')
  prefs=data.profile||prefs
  norm=await api('nutrition',prefs)
  $('user').textContent=data.login||'Войти'
  go('home')
}
function go(page){
  modal.close()
  for(const key of ['menu','home']) $(key).className=page===key?'active':''
  if(page==='home') home()
  else catalog()
  scrollTo(0,0)
}
function tags(){
  return data.tags.map((t,i)=>`<button class="chip ${prefs.tags.includes(t)?'selected':''}" aria-pressed="${prefs.tags.includes(t)}" onclick="toggleTag(${i})">${prefs.tags.includes(t)?'✓':'+'} ${t==='Молоко'?'Молоко / лактоза':t}</button>`).join('')
}
function toggleTag(i){
  const tag=data.tags[i]
  prefs.tags=prefs.tags.includes(tag)?prefs.tags.filter(t=>t!==tag):[...prefs.tags,tag]
  $('tags').innerHTML=tags()
  if($('cards')) filterMenu()
  if($('problem')) $('problem').innerHTML=''
  if($('composition')) $('composition').innerHTML=composition()
}
function metrics(nums){
  return '<div class="metrics">'+['Ккал','Белки, г','Жиры, г','Углев., г'].map((l,i)=>`<div><small>${l}</small><b>${nums[i]}</b></div>`).join('')+'</div>'
}
function home(){
  app.innerHTML=`<section class="hero"><img src="tray.svg" alt=""><div><span class="over">Столовая кампуса</span><h1>Соберите свой обед</h1><p>Укажите бюджет и продукты, которые нужно исключить.</p></div></section>
  <div class="grid"><section class="panel stack">
  <h2><label for="budget" style="font:inherit">Бюджет на обед</label></h2>
  <div class="money"><input id="budget" type="number" min="1" max="10000" value="${prefs.budget||''}" oninput="prefs.budget=Number(this.value);$('problem').innerHTML=''"><b>₽</b>
  <div class="chips">${[250,350,500].map(n=>`<button class="chip" onclick="$('budget').value=prefs.budget=${n};$('problem').innerHTML=''">${n} ₽</button>`).join('')}</div></div>
  <div><h3>Что исключить?</h3><small>Отметьте аллергены и нежелательные продукты</small></div>
  <div class="chips" id="tags">${tags()}</div>
  <div class="stack"><h3>Состав обеда</h3><div id="composition" class="stack">${composition()}</div></div>
  <div id="problem"></div><button class="primary" onclick="generate()">Собрать обед &nbsp; →</button></section>
  <section class="panel stack"><div class="split"><h2>Цель на обед</h2><button class="link" onclick="calculator()">Изменить</button></div>
  <div class="target"><div class="ring"><b>${norm.lunch[0]}</b><small>ккал</small></div><div class="legend">${['Белки','Жиры','Углеводы'].map((l,i)=>`<div class="split"><span><i class="dot" style="background:${['#307652','#ffa573','#b4d96e'][i]}"></i>${l}</span><b>${norm.lunch[i+1]} г</b></div>`).join('')}</div></div>
  <div><b>${data.lunchPercent}% от ${norm.day[0]} ккал в день</b><p class="muted">${prefs.mode==='auto'?'Расчёт по вашим параметрам':'Суточная цель задана вручную'}</p></div>
  <button class="soft" onclick="calculator('auto')">Рассчитать мою норму</button>
  ${data.login?'<button class="link" onclick="save()">Сохранить параметры в профиле</button>':'<small>Подбор доступен без регистрации. Войдите, чтобы сохранить настройки и историю.</small>'}</section></div>`
}
function field(key,title,v,min,max){
  return `<label>${title}<input type="number" name="${key}" required min="${min}" max="${max}" value="${prefs[key]??v}"></label>`
}
function selectField(key,label,values,initial){
  return `<label>${label}<select name="${key}">${Object.entries(values).map(([v,s])=>`<option value="${v}" ${String(prefs[key]??initial)===v?'selected':''}>${s}</option>`).join('')}</select></label>`
}
function calculator(mode=prefs.mode){
  const auto=mode==='auto'
  popup('Суточная цель',`<div class="row"><button class="${auto?'soft':''}" onclick="calculator('auto')">По параметрам</button><button class="${!auto?'soft':''}" onclick="calculator('manual')">Вручную</button></div>
  <form class="stack" id="calc">${auto?`<div class="fields">${selectField('sex','Пол',{m:'Мужской',f:'Женский'},'m')}${field('age','Возраст, лет',20,14,100)}${field('height','Рост, см',175,100,250)}${field('weight','Вес, кг',70,30,250)}</div>
  ${selectField('activity','Активность',['Минимальная','Лёгкая','Средняя','Высокая'],1)}
  ${selectField('goal','Цель',{'0':'Поддержание веса','-1':'Снижение веса','1':'Набор веса'},0)}`:field('daily','Ккал в день',Math.min(6000,Math.max(1000,norm.day[0])),1000,6000)}
  <div id="estimate"></div><small>Обед — ${data.lunchPercent}% от суточной цели. Б / Ж / У — 20 / 30 / 50% энергии. До 18 лет используется введённая суточная цель или стандартная цель демо 2000 ккал без поправок на вес.</small>
  <button class="primary">Применить</button></form>`)
  const form=$('calc')
  function read(){
    const obj={mode}
    for(const [k,v] of new FormData(form)) obj[k]=k==='sex'?v:Number(v)
    if(obj.age<18)obj.daily=Math.min(6000,Math.max(1000,prefs.daily||2000))
    return obj
  }
  let revision=0
  form.oninput=async()=>{
    const version=++revision
    if(!form.checkValidity()){ $('estimate').innerHTML='';return }
    const n=await api('nutrition',read())
    if(version===revision && form.isConnected) $('estimate').innerHTML=metrics(n.day)+'<p>На обед — <b>'+n.lunch[0]+' ккал</b></p>'
  }
  form.onsubmit=async e=>{
    e.preventDefault()
    const obj=read()
    norm=await api('nutrition',obj)
    Object.assign(prefs,obj)
    modal.close(); home()
  }
  form.oninput()
}
function choose(i){
  if(i<0) prefs.groups=i===-3?data.groups.slice(0,4):i===-1?data.groups.slice(0,6):['Суп','Горячее','Напиток','Салат','Хлеб']
  else {
    const c=data.groups[i]
    prefs.groups=prefs.groups.includes(c)?prefs.groups.filter(x=>x!==c):[...prefs.groups,c]
  }
  plans=null
  $('composition').innerHTML=composition()
  $('problem').innerHTML=''
}
function composition(){
  const chip=(name,i,on)=>`<button role="checkbox" aria-checked="${on}" class="chip ${on?'selected':''}" onclick="choose(${i})">${on?'✓':'+'} ${name}</button>`
  return '<div class="chips">'+data.groups.map((c,i)=>chip(c,i,prefs.groups.includes(c))).join('')+'</div><div class="chips">'+
    chip('Обед из 4 блюд',-3,prefs.groups.length===4&&data.groups.slice(0,4).every(c=>prefs.groups.includes(c)))+chip('Комплексный обед',-1,prefs.groups.length===6&&!prefs.groups.includes('Буфет'))+
    chip('Комплекс без гарнира',-2,prefs.groups.length===5&&data.groups.filter(c=>!['Буфет','Гарнир'].includes(c)).every(c=>prefs.groups.includes(c)))+'</div>'+
    '<small>Галочки задают категории для подбора. Для фиксированной цены выберите готовый набор.</small>'+dealPicker()
}
function dealPicker(){
  const fits=s=>s.ids.length===prefs.groups.length&&s.ids.every(id=>prefs.groups.includes(dish(id)?.category))
  const cards=data.deals.map((s,i)=>({s,i})).sort((a,b)=>Number(fits(b.s))-Number(fits(a.s))).map(({s,i})=>{
    const rows=s.ids.map(dish)
    if(!rows.every(d=>d&&eligible(d))||quote(rows).deal!==s.name)return ''
    return `<div class="line stack"><b>${s.name} · ${s.price} ₽</b>${fits(s)?'<small>✓ Совпадает с выбранными категориями</small>':''}
      <small>${rows.map(d=>escapeHTML(d.name)).join(' · ')}</small>
      <button class="soft" onclick="selectSet(${i})">На поднос · ${quote(rows).total[1]} ккал</button></div>`
  }).join('')
  return cards?'<details><summary>Готовые комплексы за 180 ₽</summary>'+cards+'</details>':'<small>Нет готовых комплексов с этими ограничениями.</small>'
}
async function selectSet(i){
  const s=data.deals[i]
  if(!Number.isInteger(prefs.budget)||prefs.budget<1||prefs.budget>10000)return note('Бюджет — от 1 до 10 000 ₽')
  if(s.price>prefs.budget&&!confirm('Не хватает '+(s.price-prefs.budget)+' ₽. Увеличить бюджет до '+s.price+' ₽?'))return
  const previous=[prefs.groups,plans]
  prefs.groups=s.ids.map(id=>dish(id).category)
  plans={variants:[s.ids]}
  try{await showTray(s.ids,Math.max(prefs.budget,s.price))}
  catch(e){[prefs.groups,plans]=previous;note(e.message)}
}
function eligible(d){
  return d.kcal!==null&&!d.tags.some(t=>prefs.tags.includes(t))
}
function quote(items){
  const total=['price','kcal','protein','fat','carbs'].map(k=>items.reduce((sum,d)=>sum+d[k],0))
  let discount=0, deal=''
  for(const s of data.deals){
    const fixed=s.ids.map(id=>items.find(x=>x.id===id))
    if(fixed.every(d=>d&&d.source.startsWith('Основное меню'))){
      const diff=fixed.reduce((a,x)=>a+x.price,0)-s.price
      if(diff>=discount){discount=diff;deal=s.name}
    }
  }
  total[0]-=discount
  return {total,discount,deal,items,target:norm.lunch,matched:norm.lunch.every((x,i)=>10*Math.abs(total[i+1]-x)<=x)}
}
function warn(o){
  const delta=o.total[1]-o.target[0]
  const issues=['Ккал','Белки','Жиры','Углеводы'].flatMap((t,i)=>Math.abs(o.total[i+1]-o.target[i])*10>o.target[i]?[t+' '+o.total[i+1]+' / '+o.target[i]]:[])
  if(!issues.length&&delta>=0)return '<b>КБЖУ в пределах ±10%</b>'
  if(!issues.length)return `<div class="warn stack" role="alert"><b>До цели не хватает ${-delta} ккал</b>На подносе ${o.total[1]} из ${o.target[0]} ккал. КБЖУ в пределах допуска ±10%.</div>`
  const title=delta>=0&&issues.length&&!issues.some(t=>t.startsWith('Ккал'))?'БЖУ вне диапазона':delta<0?'Не хватает '+(-delta)+' ккал':delta>0?'Выше цели на '+delta+' ккал':'БЖУ вне диапазона'
  return `<div class="${!o.matched||delta<0?'warn':'metrics'}" role="alert"><div><h3>${title}</h3>На подносе ${o.total[1]} из ${o.target[0]} ккал.<br>${issues.length?'За пределами ±10% (факт / цель) — '+issues.join(', '):'Все показатели в пределах ±10%.'}</div></div>`
}
let busy=false
async function generate(){
  if(busy)return
  const el=$('problem')
  busy=true
  el.innerHTML='Подбираем обед…'
  try{
    if(!prefs.groups.length)throw Error('Выберите хотя бы одну категорию.')
    const signature=JSON.stringify(prefs)
    const p=await api('plan',prefs)
    if(signature!==JSON.stringify(prefs)){el.innerHTML='Настройки изменились. Повторите подбор.';return}
    if(!el.isConnected)return
    if(!p.variants.length){
      el.innerHTML=`<div class="warn stack" role="alert"><b>Не хватает ${p.minimum-prefs.budget} ₽</b>Выбранный состав от ${p.minimum} ₽. Отдельная позиция от ${p.cheapest} ₽.<button class="soft" onclick="prefs.budget=${p.minimum};home();generate()">Установить ${p.minimum} ₽ и собрать</button></div>`
      return
    }
    plans=p;index=0
    if(p.matched===false){
      const o=quote(p.variants[0].map(dish))
      el.innerHTML='<div class="warn stack" role="alert"><b>Не удалось подобрать обед в пределах ±10% по всем показателям КБЖУ</b>'+warn(o)+'<button class="soft" onclick="showTray(plans.variants[0])">Открыть ручной вариант за '+o.total[0]+' ₽</button><small>Можно изменить бюджет, состав или цель и повторить подбор.</small></div>'
      return
    }
    await showTray(p.variants[0])
  }catch(e){
    el.innerHTML=`<div class="warn stack">${escapeHTML(e.message)}<button class="soft" onclick="refreshMenu()">Обновить меню и повторить</button></div>`
  }finally{busy=false;el.querySelector?.('[role=alert]')?.scrollIntoView({block:'center'})}
}
async function refreshMenu(){
  data=await api('start')
  go('home')
  generate()
}
function tagSummary(){
  return prefs.tags.length?'Исключено по тегам меню — '+prefs.tags.join(', '):'Ограничения не указаны'
}
function discountLine(o){
  return o.discount?`<div class="split"><b>${o.deal||'Скидка за комплекс'}</b><b>−${o.discount} ₽</b></div>`:''
}
async function showTray(ids,limit=prefs.budget){
  const response=await api('tray',{...prefs,budget:limit,ids})
  prefs.budget=limit
  order=response
  const [price,...values]=order.total
  const deals=data.deals.filter(s=>s.ids.every(id=>dish(id)&&eligible(dish(id)))&&s.ids.length===prefs.groups.length&&s.ids.every(id=>prefs.groups.includes(dish(id).category))&&quote(s.ids.map(dish)).deal)
  app.innerHTML=`<div class="stack"><div class="split"><h1>${order.matched?'Ваш обед':'Ручной выбор'}</h1><button class="soft" onclick="go('home')">К настройкам</button></div>
  <div id="stale"></div>${warn(order)}
  <div class="grid"><section class="panel"><div class="split"><h2>На подносе · ${ids.length}</h2><button class="soft" onclick="browse()">+ Добавить</button></div>
  ${order.items.map((d,i)=>`<div class="split line"><div><small>${d.category} · ${units(d)}</small><h3>${escapeHTML(d.name)} · ${d.price} ₽</h3><small>${macros(d)}</small><details><summary>Состав</summary>${details(d)}</details></div>
  <div class="actions"><button class="soft" onclick="browse(${i})">Заменить</button><button onclick="edit(-1,${i})" ${ids.length===1?'disabled':''}>Убрать</button></div></div>`).join('')}
  <button class="link" onclick="browse()">+ Добавить блюдо из меню</button></section>
  <section class="panel stack">${discountLine(order)}<div class="split"><h2>Итого</h2><h2>${price} ₽</h2></div>
  <p>Остаток бюджета — ${prefs.budget-price} ₽ из ${prefs.budget} ₽</p>${metrics(values)}
  <small>${tagSummary()}</small>
  <button class="primary" id="done" onclick="finish()">К списку для кассы →</button>
  ${plans.variants.length>1?`<button class="soft" onclick="nextTray()">Другой вариант · ${index+1} / ${plans.variants.length}</button>`:''}
  ${deals.filter(s=>s.name!==order.deal).map(s=>`<button class="soft" onclick="fixed(${data.deals.indexOf(s)})">${s.name} · 180 ₽</button>`).join('')}
  <small>Проверьте состав на раздаче. БЖУ рассчитаны ориентировочно.</small></section></div></div>`
  scrollTo(0,0)
}
function nextTray(){
  if(!plans||plans.variants.length<2)return
  do {index=(index+1)%plans.variants.length}
  while(plans.variants[index].join()===order.items.map(d=>d.id).join())
  showTray(plans.variants[index])
}
function fixed(i){
  const s=data.deals[i]
  const extra=Math.max(0,s.price-prefs.budget)
  if(confirm(s.ids.map(id=>dish(id).name).join(', ')+'. Заменить весь поднос за '+s.price+' ₽?'+(extra?' Увеличить бюджет на '+extra+' ₽?':'')))showTray(s.ids,Math.max(prefs.budget,s.price))
}
function updated(id,i){
  const items=order.items.slice()
  if(id===-1)items.splice(i,1)
  else if(i===-1)items.push(dish(id))
  else items[i]=dish(id)
  return items
}
function browse(i=-1){
  const current=order.items[i]
  popup(current?'Замена · '+current.category:'Добавить из меню',`<div class="fields"><input id="find" placeholder="Поиск блюда" oninput="optionsFor(${i})"><select id="group" onchange="optionsFor(${i})" ${current?'disabled':''}>${(current?[current.category]:['Все',...data.groups]).map(c=>'<option>'+c+'</option>').join('')}</select></div><small>Бюджет ${prefs.budget} ₽ · На подносе ${order.total[0]} ₽. До трёх порций одного блюда.</small><div id="picks"></div>`)
  optionsFor(i)
}
function optionsFor(i){
  const g=$('group').value, q=$('find').value.trim().toLowerCase()
  const choices=data.menu.filter(d=>eligible(d)&&(g==='Все'||d.category===g)&&d.id!==order.items[i]?.id&&d.name.toLowerCase().includes(q)&&order.items.filter(x=>x.id===d.id).length<3)
  $('picks').innerHTML=choices.map(d=>{
    const v=quote(updated(d.id,i)), delta=v.total.map((n,j)=>signed(n-order.total[j]))
    const extra=v.total[0]-prefs.budget
    return `<div class="line"><b>${escapeHTML(d.name)} · ${d.price} ₽</b><p>${units(d)} · ${macros(d)}</p><details><summary>Состав</summary>${details(d)}</details>
    <p class="muted">Изменение — ${delta[0]} ₽ · ${delta[1]} ккал · Б ${delta[2]} Ж ${delta[3]} У ${delta[4]}</p>
    <button class="soft" onclick="edit(${d.id},${i})">${extra>0?'Доплата '+extra+' ₽':i<0?'Добавить':'Выбрать'} · итог ${v.total[0]} ₽</button></div>`
  }).join('')||'Подходящих вариантов нет. Поднос останется прежним.'
}
async function edit(id,i){
  const items=updated(id,i)
  if(items.filter(x=>x.id===id).length>3)return note('Не более трёх порций одного блюда')
  if(items.length>30)return note('Максимум 30 порций на подносе')
  const v=quote(items),extra=v.total[0]-prefs.budget
  const lost=order.discount>v.discount?'Скидка за комплекс уменьшится на '+(order.discount-v.discount)+' ₽. ':''
  if((lost||extra>0)&&!confirm(lost+'Итого '+v.total[0]+' ₽. '+(extra>0?'Превышение на '+extra+' ₽. Увеличить бюджет с '+prefs.budget+' до '+v.total[0]+' ₽?':'Подтвердить изменение?')))return
  await showTray(items.map(d=>d.id),Math.max(v.total[0],prefs.budget))
  modal.close()
}
async function finish(){
  if(!order.matched&&!confirm('КБЖУ выходят за пределы ±10%. Оставить этот вариант вручную?'))return
  const btn=$('done')
  btn.disabled=true
  try{
    const body={...prefs,ids:order.items.map(d=>d.id),acceptDeviation:!order.matched}
    await api(data.login?(order.matched?'confirm':'manual'):'tray',body)
    app.innerHTML=`<section class="panel stack ticket"><span class="over">CampusMeal / столовая</span><h1>Список для кассы</h1><div>${order.items.map(d=>`<div class="split line"><b>${escapeHTML(d.name)}<br><small>${units(d)}</small></b><span>${d.price} ₽</span></div>`).join('')}</div>
    ${discountLine(order)}<div class="split"><h2>К оплате</h2><h2>${order.total[0]} ₽</h2></div>${metrics(order.total.slice(1))}<p>${tagSummary()}</p><small>Оплата на месте. ${data.login?'Список сохранён в истории.':''}</small>
    <button class="soft" onclick="go('home')">Новый подбор</button></section>`
    scrollTo(0,0)
    if(data.login)data.history=(await api('start')).history
  }finally{btn.disabled=false}
}
function details(d){
  return `<p class="muted">${escapeHTML(d.ingredients)}</p><small>Теги — ${d.tags.join(', ')||'нет отмеченных'}</small>`
}
function past(h){
  return `<details class="line"><summary>${new Date(h.date).toLocaleString('ru-RU')} · <b>${h.total[0]} ₽ · ${h.total[1]} ккал</b></summary>
  <p>${h.matched?"По норме":"Ручной список · вне допуска КБЖУ"}</p><p>Бюджет ${h.budget} ₽ · Цель ${h.target[0]} ккал</p>${metrics(h.total.slice(1))}${discountLine(h)}
  ${h.items.map(d=>`<div class="line"><h3>${escapeHTML(d.name)} × ${d.quantity}</h3><p>За порцию — ${units(d)} · ${d.price} ₽ · ${macros(d)}</p>${details(d)}<b>За ${d.quantity} шт. до скидки — ${d.quantity*d.price} ₽</b>${d.quantity>1?metrics([d.kcal,d.protein,d.fat,d.carbs].map(x=>x*d.quantity)):''}</div>`).join('')}</details>`
}
function catalog(){
  query='';category=''
  app.innerHTML=`<section class="stack"><h1>Меню столовой</h1><p class="muted">При аллергии уточните состав у сотрудника столовой.</p>
  <input type="search" placeholder="Поиск по названию или составу" oninput="query=this.value.toLowerCase().trim();filterMenu()">
  <div class="chips" id="categories"></div>
  <div class="chips"><button id="sourceFilter" class="chip" aria-pressed="false" onclick="this.setAttribute('aria-pressed',String(this.getAttribute('aria-pressed')!=='true'));this.classList.toggle('selected');filterMenu()">Только основное меню</button></div>
  <b>Исключить из меню и подбора</b><div class="chips" id="tags">${tags()}</div>
  <div class="split"><span id="count"></span><button class="soft" onclick="go('home')">К подбору →</button></div><div class="cards" id="cards"></div></section>`
  filterMenu()
}
function filterMenu(){
  const mainOnly=$('sourceFilter')?.getAttribute('aria-pressed')==='true'
  const rows=data.menu.filter(d=>(!mainOnly||d.source.startsWith('Основное меню'))&&(!category||category===d.category)&&!d.tags.some(t=>prefs.tags.includes(t))&&(d.name+' '+d.ingredients).toLowerCase().includes(query))
  $('categories').innerHTML=['',...data.groups].map((c,i)=>`<button class="chip ${category===c?'selected':''}" onclick="category=data.groups[${i-1}]||'';filterMenu()">${c||'Все'}</button>`).join('')
  $('count').textContent='Найдено позиций — '+rows.length
  $('cards').innerHTML=rows.map(d=>`<article class="panel stack"><div class="split"><span class="pill">${d.category} · ${units(d)}</span><b>${d.price} ₽</b></div><h3>${escapeHTML(d.name)}</h3><span>${macros(d)}</span>${details(d)}</article>`).join('')||'Совпадений нет'
}
function account(register=false){
  if(data.login){
    popup(escapeHTML(data.login),`<button class="soft" onclick="save()">Сохранить текущие настройки</button><h3>История обедов</h3><div>`+(data.history.map(past).join('')||'Пока нет сохранённых обедов.')+'</div><button onclick="logout()">Выйти</button>')
    return
  }
  popup(register?'Регистрация':'Вход в профиль',`<form class="stack" id="auth"><label>Логин или электронная почта<input required name="login" minlength="3" maxlength="120" autocomplete="username"></label>
  <label>Пароль<input required name="password" type="password" minlength="8" maxlength="128" placeholder="От 8 символов" autocomplete="${register?'new':'current'}-password"></label>
  <small>Локальный учебный аккаунт. Используйте вымышленные данные и отдельный пароль. При входе загрузятся сохранённые настройки.</small>
  <button class="primary">${register?'Зарегистрироваться':'Войти'}</button></form>
  <button onclick="account(${!register})">${register?'Уже есть аккаунт':'Создать аккаунт'}</button>`)
  $('auth').onsubmit=async e=>{
    e.preventDefault()
    const result=await api(register?'register':'login',Object.fromEntries(new FormData(e.target)))
    sessionStorage.token=result.token
    await start()
    note('Вход выполнен')
  }
}
async function save(){
  await api('save',prefs)
  modal.close()
  note('Параметры сохранены')
}
async function logout(){
  await api('logout')
  sessionStorage.removeItem('token')
  prefs=defaults()
  await start()
}
start()

setInterval(async()=>{
  const cards=$('cards')
  if(cards&&data){
    try{
      if((await api('version')).version!==data.version&&cards.isConnected){
        const fresh=await api('start')
        if(cards.isConnected){data=fresh;filterMenu();note('Меню обновлено')}
      }
    }catch{}
    return
  }
  const el=$('stale')
  if(!el||el.innerHTML||!data)return
  try{
    if((await api('version')).version!==data.version&&el.isConnected){
      const fresh=await api('start')
      const removed=order.items.filter(x=>!fresh.menu.some(d=>d.id===x.id&&eligible(d)))
      el.innerHTML='<div class="warn stack">Меню изменилось. '+(removed.length?'Снято с витрины или недоступно — '+removed.map(d=>escapeHTML(d.name)).join(', '):'Проверьте цены и состав заново.')+'<button class="soft" onclick="refreshMenu()">Обновить подбор</button></div>'
      if($('done'))$('done').disabled=true
    }
  }catch{}
},5000)
