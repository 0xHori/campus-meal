import os, tempfile, unittest, threading, csv
from pathlib import Path
from unittest.mock import patch
import storage
from core import *
from api import dispatch
from passwords import verify
from reference import Handler,ThreadingHTTPServer


class TestMeal(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for key,val in [('DB',Path(tmp.name)/'test.sqlite3'),('PG',False)]:
            p=patch.object(storage,key,val)
            p.start()
            self.addCleanup(p.stop)
        storage.init()
        self.start=dispatch('start',{})
        self.req=dict(version=self.start['version'],budget=180,groups=GROUPS[:6],ids=DEALS[0]['ids'],acceptDeviation=True)
        self.menu=self.start['menu']

    def test_counts(self):
        self.assertEqual(len(self.menu),165)
        self.assertTrue(set(range(1,65))<={d['id'] for d in self.menu})

    def test_deal(self):
        plan1=dispatch('plan',self.req)
        self.assertEqual(plan1['minimum'],180)
        self.assertIn(DEALS[6]['ids'],plan1['variants'])
        self.assertEqual(dispatch('tray',self.req)['total'][0],180)
        self.assertFalse(plan(self.menu,dict(self.req,budget=179))['variants'])

    def test_custom(self):
        for cats in [['Суп','Напиток'],['Буфет'],GROUPS]:
            p=plan(self.menu,dict(budget=500,groups=cats))
            self.assertTrue(p['variants'])
            for ids in p['variants']:
                self.assertEqual([x['category'] for x in tray(self.menu,dict(ids=ids))['items']],cats)

    def test_filters(self):
        for tag in TAGS:
            p=plan(self.menu,dict(budget=500,groups=['Суп','Буфет'],tags=[tag]))
            for ids in p['variants']:
                for d in tray(self.menu,dict(ids=ids))['items']:
                    self.assertNotIn(tag,d['tags'])
        with self.assertRaises(ValueError):
            dispatch('tray',dict(self.req,tags=['Молоко']))

    def test_portions(self):
        body=dict(self.req,ids=self.req['ids']+[107])
        with self.assertRaises(ValueError):
            dispatch('tray',body)
        self.assertEqual(dispatch('tray',dict(body,budget=250))['total'][0],250)
        with self.assertRaises(ValueError):
            dispatch('tray',dict(body,budget=500,ids=[107]*4))

    def test_account_snapshot(self):
        auth=dict(login='test',password='safe-pass-837')
        tok=dispatch('register',auth)['token']
        with storage.connection() as db:
            h=db.execute('SELECT password_hash FROM users').fetchone()[0]
            self.assertTrue(h.startswith('$argon2id$') and verify(h,auth['password']))
            self.assertFalse(verify(h,'wrong'))
        dispatch('save',dict(self.req,tags=['Соя']),tok)
        token=dispatch('login',auth)['token']
        self.assertEqual(dispatch('start',{},token)['profile']['tags'],['Соя'])
        dispatch('manual',dict(self.req,ids=[107,107],budget=140),token)
        rows=storage.load(storage.ROOT/'dishes.csv')
        next(d for d in rows if d['id']==107)['price']=99
        with storage.connection() as db:
            storage.sync(db,rows)
        item=dispatch('start',{},token)['history'][0]['items'][0]
        self.assertEqual((item['price'],item['quantity']),(70,2))
        self.assertFalse(dispatch('start',{})['history'])
        with self.assertRaises(ValueError):
            dispatch('confirm',self.req,token)

    def test_reference(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        with patch.dict(os.environ,REF_URL='http://127.0.0.1:%s/lookup'%server.server_port):
            try:
                self.assertEqual(storage.load(storage.ROOT/'lookup-demo.csv')[0]['kcal'],130)
            finally:
                server.shutdown()
                server.server_close()
            row=storage.load(storage.ROOT/'lookup-demo.csv')[0]
            self.assertIsNone(row['kcal'])
            self.assertEqual(allowed([row],{}),[])

    def test_invalid_import(self):
        with self.assertRaises(Exception):
            with storage.connection() as db:
                rows=storage.load(storage.ROOT/'dishes.csv')
                rows[-1]['price']=-1
                storage.sync(db,rows)
        self.assertEqual(dispatch('start',{})['menu'],self.menu)

    def test_calculation(self):
        self.assertEqual(nutrition({})['lunch'],[700,35,23,88])
        with self.assertRaises(ValueError):
            nutrition(dict(mode='auto',weight=29))
        self.assertFalse(dispatch('tray',dict(self.req,ids=[120]))['matched'])
