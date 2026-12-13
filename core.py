"""Domain rules shared by both HTTP entry points."""
from heapq import nsmallest
from time import monotonic
from itertools import product
import os
from optimizer import search, check_time

LUNCH_PERCENT=int(os.getenv("LUNCH_PERCENT","35"))
if not 1<=LUNCH_PERCENT<=100:
    raise ValueError("LUNCH_PERCENT должен быть от 1 до 100")

GROUPS = ['Суп', 'Горячее', 'Гарнир', 'Напиток', 'Салат', 'Хлеб', 'Буфет']
TAGS = ['Молоко', 'Орехи', 'Глютен', 'Рыба', 'Яйца', 'Соя', 'Мясо','Кунжут','Сельдерей','Морепродукты','Арахис']
KEYS = ['price', 'kcal', 'protein', 'fat', 'carbs']


def check(ok, message='Проверьте параметры запроса'):
    if not ok:
        raise ValueError(message)


def number(value, low, high, label):
    check(type(value) is int and low <= value <= high, f'{label} — от {low} до {high}')
    return value


def nutrition(data):
    check(isinstance(data, dict))
    if data.get('mode') == 'auto':
        w = number(data.get('weight'), 30, 250, 'Вес, кг')
        h = number(data.get('height'), 100, 250, 'Рост, см')
        a = number(data.get('age'), 14, 100, 'Возраст')
        check(data.get('sex') in ('m', 'f'))
        activity = number(data.get('activity'), 0, 3, 'Активность')
        goal = number(data.get('goal'), -1, 1, 'Цель')
        if a < 18:
            return nutrition(dict(daily=data.get('daily',2000)))
        base = 10*w + 6.25*h - 5*a + (5 if data['sex']=='m' else -161)
        kcal = round(base * [1.2, 1.375, 1.55, 1.725][activity] * (1 + goal/10))
    else:
        kcal = number(data.get('daily', 2000), 1000, 6000, 'Ккал в день')
    values = [kcal, kcal*.2/4, kcal*.3/9, kcal*.5/4]
    return dict(day=list(map(round, values)), lunch=[round(x*LUNCH_PERCENT/100) for x in values])


def allowed(menu, data):
    tags = data.get('tags', [])
    check(type(tags) is list and all(t in TAGS for t in tags))
    return [d for d in menu if all(d[k] is not None for k in KEYS[1:]) and not set(tags).intersection(d['tags'])]


def totals(items):
    return [sum(d[k] for d in items) for k in KEYS]


from collections import Counter
DEALS = [
    dict(name='Комплексный обед', ids=[107,113,118,120,54,121], price=180),
    dict(name='Вегетарианский комплекс', ids=[108,114,120,54,121], price=180),
    dict(name='Среда · плов с курицей', ids=[149,156,424,415,121], price=180),
    dict(name='Среда · морковная котлета', ids=[150,423,160,424,415,121], price=180),
    dict(name='Четверг · макароны по-флотски', ids=[429,437,51,53,121], price=180),
    dict(name='Четверг · кабачки с овощами', ids=[169,436,119,51,53,121], price=180),
    dict(name='Пятница · тефтели', ids=[187,450,455,424,444,121], price=180),
    dict(name='Пятница · брокколи', ids=[445,454,455,424,444,121], price=180),
    dict(name='Суббота · куриная котлета', ids=[149,17,117,51,427,121], price=180),
]


def groups(data):
    cats=data.get('groups', GROUPS[:4])
    check(isinstance(cats,list) and cats and all(c in GROUPS for c in cats) and len(cats)==len(set(cats)), 'Выберите категории обеда')
    return [c for c in GROUPS if c in cats]


def offer(menu):
    lookup={d['id']:d for d in menu}
    return [dict(deal,discount=sum(lookup[i]['price'] for i in deal['ids'])-deal['price'])
            for deal in DEALS if all(i in lookup and lookup[i]['source'].startswith('Основное меню') for i in deal['ids'])
            and len({lookup[i]['category'] for i in deal['ids']})==len(deal['ids'])
            and sum(lookup[i]['price'] for i in deal['ids'])>=deal['price']]


def billing(items,deals):
    ids={d['id'] for d in items}
    return max((d for d in deals if ids.issuperset(d['ids'])),key=lambda d:d['discount'],default={'discount':0,'name':''})


def plan(menu,data,deadline=None):
    deadline=deadline if deadline is not None else monotonic()+1.85
    check_time(deadline)
    budget=number(data.get('budget'),1,10000,'Бюджет')
    target=nutrition(data)['lunch']
    rows=allowed(menu,data)
    check(rows,'Нет подходящих блюд с известным КБЖУ. Уточните состав на раздаче.')
    cats=groups(data)
    pools=[[d for d in rows if d['category']==c] for c in cats]
    missing=[c for c,p in zip(cats,pools) if not p]
    check(not missing,'Нет подходящих блюд — '+', '.join(missing)+'. Измените состав обеда.')
    lookup={x['id']:x for x in rows}
    deals=offer(rows)
    # Always retain each applicable fixed-price set with the lowest-priced extras.
    special=[]
    for deal in deals:
        base={lookup[i]['category']:lookup[i] for i in deal['ids']}
        if set(base)<=set(cats):
            special.append([base.get(c) or min(pool,key=lambda d:d['price']) for c,pool in zip(cats,pools)])
    cheapest=[min(p,key=lambda d:d['price']) for p in pools]
    def cost(items):
        return sum(d['price'] for d in items)-billing(items,deals)['discount']
    minimum=min(map(cost,[cheapest]+special))
    result=dict(minimum=minimum,cheapest=min(d['price'] for d in rows),variants=[])
    if minimum>budget:
        return result

    factors=[w/max(1,t) for w,t in zip((5,2,1,1),target)]
    def score(v):
        return sum(abs(a-b)*w for a,b,w in zip(v,target,factors))
    packed=tuple(tuple(tuple(d[k] for k in KEYS)+(d['id'],) for d in pool) for pool in pools)
    states=search(packed,budget,target,deadline)
    candidates={}
    def add(items):
        ids=tuple(x['id'] for x in sorted(items,key=lambda d:cats.index(d['category'])))
        price=cost(items)
        if price<=budget:
            values=totals(items)[1:]
            miss=any(abs(x-y)*10>y for x,y in zip(values,target))
            candidates[ids]=(miss,score(values),price,ids)
    for combo in special+[cheapest]:
        add(combo)
    # A discounted set can fit even when its individual prices exceed the budget.
    for deal in deals:
        base={lookup[i]['category']:lookup[i] for i in deal['ids']}
        if set(base)<=set(cats):
            for combo in product(*[([base[c]] if c in base else pool) for c,pool in zip(cats,pools)]):
                check_time(deadline)
                add(combo)
    for ids in states:
        add([lookup[i] for i in ids])
    best=nsmallest(20,candidates,key=candidates.get)
    for combo in special:
        ids=tuple(x['id'] for x in combo)
        if ids in candidates and ids not in best:
            best.append(ids)
    result['matched']=any(not candidates[i][0] for i in best)
    result['variants']=[list(i) for i in best if not candidates[i][0] or not result['matched']]
    check_time(deadline)
    return result


def tray(menu,data):
    ids=data.get('ids')
    check(type(ids) is list and 1<=len(ids)<=30 and all(type(i) is int for i in ids),'На подносе должно быть от 1 до 30 порций')
    check(max(Counter(ids).values())<=3,'Не более трёх порций одного блюда')
    lookup={d['id']:d for d in allowed(menu,data)}
    check(all(i in lookup for i in ids),'Блюдо недоступно или не подходит по ограничениям.')
    items=[lookup[i] for i in ids]
    deal=billing(items,offer(list(lookup.values())))
    total=totals(items)
    total[0]-=deal['discount']
    target=nutrition(data)['lunch']
    matched=all(abs(x-y)*10<=y for x,y in zip(total[1:],target))
    return dict(items=items,total=total,target=target,matched=matched,discount=deal['discount'],deal=deal['name'])
