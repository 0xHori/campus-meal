"""Integration probe. Insert, read and roll back in the selected database."""
import uuid
import storage
from passwords import verify,encode
from api import manual_receipt,remember,history,save,profile
from core import tray, plan, DEALS, GROUPS


class RollbackProbe(Exception):
    pass


def check_db():
    uid=uuid.uuid4().hex
    password=uuid.uuid4().hex
    with storage.connection() as db:
        if storage.PG:
            print(db.execute('SELECT version()').fetchone()[0])
        print('Engine:',storage.ENGINE)
        print('Menu:',len(storage.catalog(db)))
    try:
        with storage.connection() as db:
            db.execute('INSERT INTO users(user_id,login,password_hash) VALUES(?,?,?)',(uid,uid,encode(password)))
            h=db.execute('SELECT password_hash FROM users WHERE user_id=?',(uid,)).fetchone()[0]
            assert h.startswith('$argon2id$') and verify(h,password)
            menu=storage.catalog(db)
            item=next(x for x in menu if x['kcal'] is not None and x['price']<=5000)
            req=dict(budget=10000,ids=[item['id']]*2,tags=[])
            save(db,uid,req)
            assert profile(db,uid)['budget']==10000
            order=tray(menu,req)
            (remember if order['matched'] else manual_receipt)(db,uid,req,order)
            assert history(db,uid)[0]['items'][0]['quantity']==2
            if {i for d in DEALS for i in d['ids']} <= {x['id'] for x in menu}:
                args=dict(groups=GROUPS[:6],budget=350,tags=[],daily=2000)
                picked=plan(menu,args)
                if picked.get('matched'):
                    args['ids']=picked['variants'][0]
                    chosen=tray(menu,args)
                    remember(db,uid,args,chosen)
                    assert any(h['matched'] and h['deal']==chosen['deal'] and
                               list(h['total'])==chosen['total'] for h in history(db,uid))
            raise RollbackProbe
    except RollbackProbe:
        with storage.connection() as db:
            assert not db.execute('SELECT 1 FROM users WHERE user_id=?',(uid,)).fetchone()
        print('Argon2id, profile, history, rollback OK')


if __name__=='__main__':
    check_db()
