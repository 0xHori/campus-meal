import re, json, time, secrets, uuid, hashlib
from collections import Counter
from datetime import datetime,timezone
from passwords import encode,verify
from core import check, number, nutrition, allowed, groups, plan, tray, TAGS, GROUPS,DEALS,LUNCH_PERCENT
from storage import connection,catalog,version,PG


def profile(db,uid):
    row=db.execute('SELECT gender,age,weight,height,activity_level,goal,mode,daily,budget,groups_json FROM users WHERE user_id=?',(uid,)).fetchone()
    if not row or not row[6]:
        return None
    tags=[t for t, in db.execute('SELECT display_name FROM user_allergen JOIN allergen USING(allergen_id) WHERE user_id=?',(uid,))]
    return dict({k:v for k,v in zip('sex age weight height activity goal mode daily budget'.split(),row) if v is not None},
                groups=json.loads(row[-1]),tags=tags)


def save(db,uid,d):
    targets=nutrition(d)
    cats=groups(d)
    allowed([],d)
    budget=number(d.get('budget'),1,10000,'Бюджет')
    auto=d.get('mode')=='auto'
    values=[d[k] if auto else None for k in 'sex age weight height activity goal'.split()]
    db.execute("""UPDATE users SET gender=?,age=?,weight=?,height=?,activity_level=?,goal=?,mode=?,daily=?,
                  budget=?,groups_json=?,daily_targets=? WHERE user_id=?""",
               (*values,'auto' if auto else 'manual',targets['day'][0],budget,json.dumps(cats),json.dumps(targets),uid))
    db.execute('DELETE FROM user_allergen WHERE user_id=?',(uid,))
    for tag in set(d.get('tags',[])):
        db.execute('INSERT INTO user_allergen VALUES(?,?)',(uid,TAGS.index(tag)+1))


def remember(db,uid,d,order):
    check(order['matched'],'План не соответствует КБЖУ. Выберите ручной список.')
    mid=uuid.uuid4().hex
    db.execute('INSERT INTO meal_plan VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
               (mid,uid,datetime.now(timezone.utc).isoformat(),d['budget'],*order['total'],
                json.dumps(order['target']),order['discount'],int(order['matched']),order['deal']))
    counts=Counter(d['ids'])
    for pos,i in enumerate(counts):
        item=next(x for x in order['items'] if x['id']==i)
        db.execute('INSERT INTO meal_plan_item VALUES(?,?,?,?,?,?)',
                   (uuid.uuid4().hex,mid,i,counts[i],json.dumps(item,ensure_ascii=False),pos))


def manual_receipt(db,uid,d,order):
    counts=Counter(d['ids'])
    by_id={x['id']:x for x in order['items']}
    stamp=datetime.now(timezone.utc).isoformat()
    entry=dict(order,date=stamp,budget=d['budget'],
               items=[dict(by_id[i],quantity=q) for i,q in counts.items()])
    db.execute('INSERT INTO manual_receipt VALUES(?,?,?,?)',
               (uuid.uuid4().hex,uid,stamp,json.dumps(entry,ensure_ascii=False)))


def history(db,uid):
    result=[]
    for r in db.execute('SELECT * FROM meal_plan WHERE user_id=? ORDER BY created_at DESC LIMIT 50',(uid,)):
        rows=db.execute('SELECT snapshot,quantity FROM meal_plan_item WHERE meal_plan_id=? ORDER BY position_no',(r[0],))
        result.append(dict(date=r[2],budget=r[3],total=r[4:9],target=json.loads(r[9]),discount=r[10],
                           matched=bool(r[11]),deal=r[12],items=[dict(json.loads(x),quantity=q) for x,q in rows]))
    result.extend(json.loads(row[0]) for row in db.execute(
        'SELECT snapshot FROM manual_receipt WHERE user_id=? ORDER BY created_at DESC LIMIT 50',(uid,)))
    return sorted(result,key=lambda r:r['date'],reverse=True)[:50]


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def dispatch(action,data,token=''):
    check(type(data) is dict)
    if action=='nutrition':
        return nutrition(data)
    deadline=time.monotonic()+1.85
    now=int(time.time())
    with connection() as db:
        if action in ('register','login'):
            name,password=data.get('login'),data.get('password')
            check(type(name) is str and len(name)<=120 and
                  (re.fullmatch(r'[\w.-]{3,30}',name) or re.fullmatch(r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}',name)),
                  'Укажите почту или логин длиной 3–30 символов')
            check(type(password) is str and 8<=len(password)<=128,'Пароль — от 8 до 128 символов')
            name=name.lower()
            if action=='register':
                uid=uuid.uuid4().hex
                check(db.execute('INSERT INTO users(user_id,login,password_hash) VALUES(?,?,?) ON CONFLICT DO NOTHING',
                                 (uid,name,encode(password))).rowcount,'Логин или почта уже заняты')
            else:
                row=db.execute('SELECT user_id,password_hash FROM users WHERE login=?',(name,)).fetchone()
                check(row and verify(row[1],password),'Неверный логин или пароль')
                uid=row[0]
            key=secrets.token_hex(32)
            db.execute('DELETE FROM sessions WHERE expires<=?',(now,))
            db.execute('INSERT INTO sessions VALUES (?,?,?)',(digest(key),uid,now+86400))
            return dict(token=key)
        if action=='logout':
            db.execute('DELETE FROM sessions WHERE token=?',(digest(token),))
            return {}
        user=db.execute('SELECT user_id,login FROM sessions JOIN users USING(user_id) WHERE token=? AND expires>?',
                        (digest(token),now)).fetchone()
        if action in ('save','confirm','manual'):
            check(user,'Войдите в профиль ещё раз')
        if action=='save':
            save(db,user[0],data)
            return {}
        if action=='version':
            return dict(version=version(db))
        if not PG:
            db.execute('BEGIN IMMEDIATE' if action in ('confirm','manual') else 'BEGIN')
        if PG:
            db.execute('SELECT id FROM menu_revision FOR SHARE')
        rev=version(db)
        if action=='start':
            return dict(lunchPercent=LUNCH_PERCENT,menu=catalog(db),tags=TAGS,groups=GROUPS,version=rev,deals=DEALS,
                        login=user[1] if user else None,profile=profile(db,user[0]) if user else None,
                        history=history(db,user[0]) if user else [])
        check(data.get('version')==rev,'Каталог обновился. Вернитесь к настройкам и повторите подбор.')
        menu=catalog(db)
        if action=='plan':
            return plan(menu,data,deadline)
        check(action in ('tray','confirm','manual'))
        order=tray(menu,data)
        limit=number(data.get('budget'),1,10000,'Бюджет')
        check(order['total'][0]<=limit,'Подтвердите новый бюджет до изменения подноса')
        if action=='confirm':
            check(order['matched'],'Поднос вне допуска ±10%. Подтвердите ручной выбор.')
            remember(db,user[0],data,order)
        elif action=='manual':
            check(not order['matched'] and data.get('acceptDeviation') is True,'Требуется подтверждение ручного выбора')
            manual_receipt(db,user[0],data,order)
        return order
