from unittest import TestCase
from unittest.mock import patch
import csv, io, os, tempfile, time
from pathlib import Path
import core, storage, admin
from api import dispatch


class Release(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for obj,key,value in [(storage,'DB',Path(tmp.name)/'db'),(storage,'PG',False)]:
            p=patch.object(obj,key,value)
            p.start()
            self.addCleanup(p.stop)
        storage.init()
        self.start=dispatch('start',{})
        self.req=dict(version=self.start['version'],budget=350,groups=core.GROUPS[:6])
        self.csv=(storage.ROOT/'dishes.csv').read_text(encoding='utf-8-sig')

    def test_priority_and_receipts(self):
        ids=dispatch('plan',self.req)['variants'][0]
        self.assertTrue(dispatch('tray',dict(self.req,ids=ids))['matched'])
        token=dispatch('register',dict(login='qa_user',password='example-3871'))['token']
        dispatch('confirm',dict(self.req,ids=ids),token)
        body=dict(self.req,ids=core.DEALS[0]['ids'],acceptDeviation=True)
        with self.assertRaises(ValueError):
            dispatch('confirm',body,token)
        with self.assertRaises(ValueError):
            dispatch('manual',dict(body,acceptDeviation=False),token)
        dispatch('manual',body,token)
        history=dispatch('start',{},token)['history']
        self.assertEqual([x['matched'] for x in history],[False,True])
        self.assertEqual(history[0]['total'][0],180)
        with storage.connection() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM meal_plan').fetchone()[0],1)

    def test_target_800(self):
        req=dict(self.req,groups=core.GROUPS[:4],daily=2286)
        ids=dispatch('plan',req)['variants'][0]
        result=dispatch('tray',dict(req,ids=ids))
        self.assertTrue(result['matched'])
        self.assertEqual(result['target'][0],800)
        self.assertLessEqual(result['total'][0],350)

    def test_budget_and_manual_mode(self):
        req=dict(self.req,groups=['Суп','Напиток'])
        self.assertEqual(dispatch('plan',dict(req,budget=1))['minimum'],85)
        self.assertFalse(dispatch('plan',dict(req,budget=100))['matched'])

    def test_time_limit(self):
        with self.assertRaisesRegex(ValueError,'времени'):
            core.plan(self.start['menu'],self.req,time.monotonic()-1)

    def test_settings(self):
        with patch.object(core,'LUNCH_PERCENT',40):
            self.assertEqual(core.nutrition({})['lunch'][0],800)

    def test_csv_report_and_atomicity(self):
        rows=list(csv.reader(io.StringIO(self.csv),delimiter=';'))
        for i in [13,36]:
            rows[i][3]='-1'
        buf=io.StringIO()
        csv.writer(buf,delimiter=';').writerows(rows)
        with self.assertRaises(ValueError) as err:
            admin.update(buf.getvalue())
        for n in ['14','37']:
            self.assertIn('Строка '+n,str(err.exception))
        self.assertEqual(self.start['version'],dispatch('version',{})['version'])

    def test_commit_and_stale_version(self):
        new=admin.update(self.csv)
        self.assertNotEqual(new['version'],self.req['version'])
        with self.assertRaisesRegex(ValueError,'обновился'):
            dispatch('plan',self.req)

    def test_admin_key(self):
        with patch.dict(os.environ,MENU_ADMIN_TOKEN='q'*50):
            self.assertFalse(admin.authorized(''))
            self.assertFalse(admin.authorized('q'))
            self.assertTrue(admin.authorized('q'*50))

    def test_food_labels(self):
        with self.assertRaisesRegex(ValueError,'Орехи'):
            admin.update(self.csv.replace('грецкий орех;Орехи;', 'грецкий орех;;'))

    def test_database_failure(self):
        sync=storage.sync
        def fail(db,rows):
            sync(db,rows)
            raise RuntimeError('test rollback')
        with patch.object(storage,'sync',fail),self.assertRaisesRegex(ValueError,'отменена'):
            admin.update(self.csv)
        self.assertEqual(self.start,dispatch('start',{}))

    def test_discount_with_extra(self):
        req=dict(self.req,groups=core.GROUPS,budget=215)
        variants=dispatch('plan',req)['variants']
        self.assertTrue(variants)
        self.assertEqual(dispatch('tray',dict(req,ids=variants[0]))['total'][0],215)
