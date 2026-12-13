import os, csv, json, sqlite3, sys, uuid
from pathlib import Path
from ingredients import validate_labels
from contextlib import contextmanager
from urllib.request import urlopen,Request
from core import check,GROUPS,TAGS,KEYS,number

ROOT=Path(__file__).resolve().parent
ENGINE=os.environ.get('DB_ENGINE','sqlite')
DB=Path(os.environ.get('MEAL_DB',ROOT/'data'/'campus.sqlite3'))
PG=ENGINE=='postgresql'
if os.getenv('APP_ENV')=='production' and not PG:
    raise RuntimeError('Для production задайте DB_ENGINE=postgresql')
if ENGINE not in ('sqlite','postgresql'):
    raise RuntimeError('DB_ENGINE must be sqlite or postgresql')


class Connection:
    def __init__(self,db):
        self.db=db

    def execute(self,sql,params=()):
        return self.db.execute(sql.replace('?','%s') if PG else sql,params) if params else self.db.execute(sql)


@contextmanager
def connection():
    if PG:
        import psycopg
        raw=psycopg.connect(os.environ.get('DATABASE_URL',''),connect_timeout=6)
    else:
        DB.parent.mkdir(exist_ok=True,parents=True)
        raw=sqlite3.connect(DB,timeout=10)
        raw.execute('PRAGMA foreign_keys=ON')
    try:
        with raw:
            yield Connection(raw)
    finally:
        raw.close()


def load(path):
    with open(path,encoding='utf-8-sig',newline='') as f:
        return load_stream(f)


def load_stream(f):
    rows=[]
    errors=[]
    names=set()
    ids=set()
    for i,d in enumerate(csv.DictReader(f,delimiter=';'),2):
        try:
            check(None not in d,'Лишние поля в строке')
            for k in ('id','price','portion','available'):
                d[k]=number(int(d[k]),int(k=='id'),1 if k=='available' else 1000000,k)
            d['name']=d['name'].strip()
            check(d['name'] and d['name'].casefold() not in names and d['id'] not in ids,'Дубликат или нет названия')
            check(d['category'] in GROUPS and d['ingredients'].strip(),'Категория или состав')
            d['tags']=[t.strip() for t in d['tags'].split(',')] if d['tags'] else []
            check(set(d['tags'])<=set(TAGS) and len(d['tags'])==len(set(d['tags'])),'Проверьте теги')
            validate_labels(d)
            for k in KEYS[1:]:
                d[k]=number(int(d[k]),0,100000,k) if d[k].strip() else None
            names.add(d['name'].casefold())
            ids.add(d['id'])
            d['source']=d.get('source') or 'Импорт'
            rows.append(d)
        except (TypeError,KeyError,AttributeError,ValueError) as exc:
            errors.append(f'Строка {i} — {exc}')
    check(not errors,'\n'.join(errors))
    check(rows,'Пустой каталог')
    missing=[d for d in rows if any(d[k] is None for k in KEYS[1:])]
    if missing:
        payload=json.dumps([dict(name=d['name'],category=d['category']) for d in missing]).encode()
        request=Request(os.getenv('REF_URL','http://127.0.0.1:8766/lookup'),payload,{'Content-Type':'application/json'})
        try:
            with urlopen(request,timeout=5) as response:
                answers=json.load(response)
            check(isinstance(answers,list) and len(answers)==len(missing))
        except (OSError,ValueError) as exc:
            print('Справочник недоступен:',exc)
            answers=[None]*len(missing)
        for d,values in zip(missing,answers):
            valid=isinstance(values,list) and len(values)==4 and all(type(v) is int and 0<=v<=100000 for v in values)
            for k,v in zip(KEYS[1:],values if valid else [None]*4):
                if not valid or d[k] is None:
                    d[k]=v
            print(d['name'],'—','данные из справочника' if valid else 'нет данных')
    return rows


def sync(db,rows):
    if PG:
        db.execute('SELECT id FROM menu_revision FOR UPDATE')
    # Deactivate absent positions without breaking foreign keys in history.
    db.execute('UPDATE dish SET is_available=0')
    for d in rows:
        db.execute("""INSERT INTO dish VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
          ON CONFLICT(dish_id) DO UPDATE SET category_id=excluded.category_id,name=excluded.name,
          price=excluded.price,weight_grams=excluded.weight_grams,calories=excluded.calories,
          proteins=excluded.proteins,fats=excluded.fats,carbs=excluded.carbs,ingredients=excluded.ingredients,
          source=excluded.source,is_available=excluded.is_available""",
          (d['id'],GROUPS.index(d['category'])+1,d['name'],d['price'],d['portion'],d['kcal'],d['protein'],
           d['fat'],d['carbs'],d['ingredients'],d['source'],d['available']))
        db.execute('DELETE FROM dish_allergen WHERE dish_id=?',(d['id'],))
        for t in d['tags']:
            db.execute('INSERT INTO dish_allergen VALUES (?,?)',(d['id'],TAGS.index(t)+1))
    db.execute('INSERT INTO menu_revision VALUES(1,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version',(uuid.uuid4().hex,))



def init():
    with connection() as db:
        for stmt in (ROOT/'schema.sql').read_text(encoding='utf8').split(';'):
            if stmt.strip():
                db.execute(stmt)
        for i,g in enumerate(GROUPS,1):
            db.execute('INSERT INTO category VALUES(?,?,?) ON CONFLICT DO NOTHING',(i,g,i))
        codes='milk nuts gluten fish eggs soy meat sesame celery seafood peanuts'.split()
        for i,t in enumerate(TAGS,1):
            db.execute('INSERT INTO allergen VALUES(?,?,?) ON CONFLICT DO NOTHING',(i,codes[i-1],t))
        if not db.execute('SELECT 1 FROM menu_revision').fetchone():
            sync(db,load(ROOT/'dishes.csv'))


def version(db):
    return db.execute('SELECT version FROM menu_revision').fetchone()[0]


def catalog(db):
    rows=db.execute("""SELECT dish_id,category.name,dish.name,price,weight_grams,calories,proteins,fats,carbs,ingredients,source
                       FROM dish JOIN category USING(category_id) WHERE is_available=1 ORDER BY display_order,dish_id""")
    menu={r[0]:dict(zip(['id','category','name','price','portion','kcal','protein','fat','carbs','ingredients','source'],r),tags=[]) for r in rows}
    for i,t in db.execute('SELECT dish_id,display_name FROM dish_allergen JOIN allergen USING(allergen_id) ORDER BY allergen_id'):
        if i in menu:
            menu[i]['tags'].append(t)
    return list(menu.values())


def demo(seed):
    from passwords import encode,verify
    check(os.getenv('APP_ENV')!='production','Тестовые учётные записи в production отключены')
    with connection() as db:
        for line in (ROOT/'TEST_USERS.txt').read_text(encoding='utf8').splitlines()[1:3]:
            login,password=line.split()
            if seed:
                db.execute('INSERT INTO users(user_id,login,password_hash) VALUES(?,?,?) ON CONFLICT DO NOTHING',
                           (uuid.uuid4().hex,login,encode(password)))
            row=db.execute('SELECT password_hash FROM users WHERE login=?',(login,)).fetchone()
            check(row and row[0].startswith('$argon2id$') and verify(row[0],password),'Проверка не пройдена')
            print(login,'Argon2id OK')


if __name__=='__main__':
    command=sys.argv[1] if len(sys.argv)>1 else 'init'
    if command=='import' and len(sys.argv)==3:
        from admin import main
        main(sys.argv[2])
    else:
        check(command in ('init','seed-demo','verify-demo'),'init | import FILE | seed-demo | verify-demo')
        init()
        if command!='init':
            demo(command=='seed-demo')
