// Portable guest adapter. Generated data are embedded by build_demo.py.
function localNutrition(d){
  let k=d.daily||2000
  if(d.mode==='auto'&&d.age>=18){
    const base=10*d.weight+6.25*d.height-5*d.age+(d.sex==='m'?5:-161)
    k=evenRound(base*[1.2,1.375,1.55,1.725][d.activity]*(1+d.goal/10))
  }
  const v=[k,k*.2/4,k*.3/9,k*.5/4]
  return {day:v.map(evenRound),lunch:v.map(x=>evenRound(x*snapshot.lunchPercent/100))}
}
function evenRound(x){
  const n=Math.floor(x)
  return x-n===.5?n+n%2:Math.round(x)
}
async function api(action,d={}){
  if(action==='start')return snapshot
  if(action==='nutrition')return localNutrition(d)
  if(action==='version')return {version:snapshot.version}
  if(!Number.isInteger(d.budget)||d.budget<1||d.budget>10000)throw Error('Бюджет — от 1 до 10 000 ₽')
  const rows=snapshot.menu.filter(eligible)
  if(action==='tray'){
    const items=d.ids.map(id=>rows.find(x=>x.id===id))
    if(items.some(x=>!x||items.filter(y=>y===x).length>3))throw Error('Блюдо недоступно или выбрано больше трёх порций')
    const o=quote(items)
    if(o.total[0]>d.budget)throw Error('Превышен бюджет')
    return o
  }
  if(action!=='plan')throw Error('Для профиля запустите сервер')
  const cats=data.groups.filter(g=>d.groups.includes(g))
  const pools=cats.map(c=>rows.filter(x=>x.category===c))
  if(pools.some(a=>!a.length))throw Error('Не хватает блюд для полного набора. Проверьте меню.')
  const base=pools.map(pool=>pool.reduce((a,b)=>a.price<=b.price?a:b))
  const combos=[base]
  for(const s of data.deals){
    const fixed=s.ids.map(id=>rows.find(x=>x.id===id))
    if(fixed.every(x=>x&&cats.includes(x.category))){
      let variants=[[]]
      for(const pool of pools){
        const included=fixed.find(x=>x.category===pool[0].category)
        variants=variants.flatMap(prior=>(included?[included]:pool).map(it=>[...prior,it]))
      }
      combos.push(...variants)
    }
  }
  const minimum=Math.min(...combos.map(c=>quote(c).total[0]))
  const result={minimum,cheapest:Math.min(...rows.map(x=>x.price)),variants:[]}
  if(minimum>d.budget)return result
  const target=norm.lunch, ranked=[], seen=new Set()
  const sortByFit=(a,b)=>a.score-b.score||a.price-b.price
  function save(items){
    const o=quote(items)
    if(o.total[0]>d.budget)return
    const ids=[...items].sort((a,b)=>cats.indexOf(a.category)-cats.indexOf(b.category)).map(x=>x.id)
    if(seen.has(ids.join()))return
    seen.add(ids.join())
    const score=target.reduce((s,t,i)=>s+[5,2,1,1][i]*Math.abs(o.total[i+1]-t)/Math.max(1,t),0)
    ranked.push({ids,price:o.total[0],matched:o.matched,score})
    if(ranked.length>500){
      ranked.sort((a,b)=>Number(b.matched)-Number(a.matched)||sortByFit(a,b))
      ranked.length=20
    }
  }
  combos.forEach(save)
  const keys=['kcal','protein','fat','carbs']
  pools.sort((a,b)=>b.length-a.length)
  const bounds=pools.map((_,j)=>{
    const rest=pools.slice(j)
    const sum=(key,fn)=>rest.reduce((v,p)=>v+fn(...p.map(r=>r[key])),0)
    return {price:sum('price',Math.min),min:keys.map(k=>sum(k,Math.min)),max:keys.map(k=>sum(k,Math.max))}
  })
  const chosen=[], values=[0,0,0,0], deadline=performance.now()+1850
  let visits=0
  function visit(j,price){
    if(++visits%4096===0&&performance.now()>deadline)throw Error('Подбор занял больше времени. Уточните состав.')
    if(j===pools.length){
      if(target.every((t,i)=>Math.abs(values[i]-t)*10<=t)||visits<3000)save(chosen)
      return
    }
    const b=bounds[j]
    if(price+b.price>d.budget)return
    if(visits>3000&&target.some((t,i)=>(values[i]+b.min[i])*10>t*11||(values[i]+b.max[i])*10<t*9))return
    for(const x of pools[j]){
      if(price+x.price>d.budget)continue
      chosen[j]=x
      for(let i=0;i<4;i++)values[i]+=x[keys[i]]
      visit(j+1,price+x.price)
      for(let i=0;i<4;i++)values[i]-=x[keys[i]]
    }
  }
  visit(0,0)
  result.matched=ranked.some(x=>x.matched)
  result.variants=ranked.filter(x=>!result.matched||x.matched).sort(sortByFit).slice(0,20).map(x=>x.ids)
  return result
}
