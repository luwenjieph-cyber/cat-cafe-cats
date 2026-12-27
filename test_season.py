import hashlib
import io
import unittest
from datetime import datetime
from season import ZONE, board, convert_png, entry, month, pool, review, stamp, update, votes
from PIL import Image

LIVE=datetime(2026,12,28,tzinfo=ZONE)
CLOSED=datetime(2027,1,1,0,17,tzinfo=ZONE)
NOW='2026-12-26T02:30:00Z'

def make(i,owner=None):
    return dict(number=i,title='[PET] P'+str(i),state='open',user=dict(id=owner or i,type='User'),
                created_at=NOW,body="### Art\n![sample](https://github.com/user-attachments/assets/01234567-89ab-4567-bcde-0123456789ab)\n- [X] ORIGINAL-ART — test")

def like(uid,ts=NOW,kind='User',reaction='+1'):
    return dict(user=dict(id=uid,type=kind),content=reaction,created_at=ts)

def count(i):
    return [like(x+100) for x in range({1:3,2:6,3:6,4:5,5:1}.get(i,0))]

def convert(art):
    return hashlib.sha256(str(art['issue']).encode()).hexdigest()

class Monthly(unittest.TestCase):
    def setUp(self):
        self.items=[make(i) for i in range(1,7)]
        self.doc=dict(current='2026-12',live=[],months={})
    def refresh(self,t=CLOSED):
        return update(self.doc,self.items,t,count,lambda url:"PNG")
    def rows(self):
        return self.doc['months']['2026-12']
    def test_auckland(self):
        self.assertEqual(month(stamp('2026-12-31T10:59:59Z')),'2026-12')
        self.assertEqual(month(stamp('2026-12-31T11:00:00Z')),'2027-01')
        self.assertEqual(month(stamp('2027-04-30T11:59:59Z')),'2027-04')
        self.assertEqual(month(stamp('2027-04-30T12:00:00Z')),'2027-05')
    def test_vote_eligibility(self):
        self.assertEqual(votes(entry(make(1)),[like(1),like(2),like(2),like(3,kind='Bot'),like(5,reaction='heart'),
            like(6,'2026-12-31T10:59:59Z'),like(7,'2026-12-31T11:00:00Z')]),2)
    def test_only_approved(self):
        valid=self.refresh(LIVE)
        self.assertFalse(pool(self.doc)['rounds'])
        self.assertIn('Provisional',board(self.doc))
        with self.assertRaises(ValueError): review(self.doc,valid,2,'approve',convert)
        valid=self.refresh()
        self.assertEqual([r['issue'] for r in self.rows()],[2,3,4,1,5,6])
        self.assertEqual(self.rows()[-1]['status'],'no-votes')
        self.assertFalse(pool(self.doc)['rounds'])
        with self.assertRaises(ValueError): review(self.doc,valid,4,'approve',convert)
        review(self.doc,valid,2,'reject',convert)
        for i in (3,4,1): review(self.doc,valid,i,'approve',convert)
        self.assertEqual([x['issue'] for x in pool(self.doc)['rounds'][0]['winners']],[3,4,1])
        with self.assertRaises(ValueError): review(self.doc,valid,5,'approve',convert)
        self.assertEqual(self.rows()[4]['status'],'reserve')
        update(self.doc,self.items,CLOSED,lambda i:[])
        self.assertEqual(self.rows()[1]['votes'],6)
        self.assertIn('pets/3.png',board(self.doc))
    def test_edits_and_withdrawal(self):
        valid=self.refresh()
        review(self.doc,valid,2,'approve',convert)
        self.items[1]['state']='closed'
        self.items[2]['body']+='\nchanged'
        valid=self.refresh()
        self.assertEqual([r['status'] for r in self.rows()][:2],['withdrawn','withdrawn'])
        self.assertFalse(pool(self.doc)['rounds'])
        review(self.doc,valid,4,'approve',convert)
        self.assertEqual(pool(self.doc)['rounds'][0]['winners'][0]['rank'],1)
    def test_previous_month_is_final(self):
        self.items=[];self.refresh()
        self.items=[make(1)];self.refresh()
        self.assertFalse(self.doc['months'])
    def test_distinct_authors(self):
        self.items.append(make(7,owner=1))
        self.refresh()
        self.assertEqual(len(self.rows()),6)
    def test_inputs(self):
        for change in [dict(title='[PET] <svg>'),dict(state='closed'),dict(body='CAT1:d1ce1234567890ab:1:1:2:1'),
            dict(body=make(1)['body'].replace('[X]','[ ]')),dict(body=make(1)['body'].replace('github.com','other.test')),
            dict(body=make(1)['body']+'\nhttps://example.org'),dict(pull_request={'url':'example'})]:
            self.assertIsNone(entry({**make(1),**change}))
    def test_normalized_png(self):
        # Synthetic geometry only. No user art, usernames, votes or posts.
        def fixture(size=96,opaque=False):
            im=Image.new("RGBA",(size,size),(255,180,50,255 if opaque else 0))
            im.paste((35,55,63,255),(10,8,size-10,size-5))
            data=io.BytesIO();im.save(data,format="PNG");return data.getvalue()
        with Image.open(io.BytesIO(convert_png(fixture()))) as normalized:
            self.assertEqual(normalized.size,(192,192))
            self.assertEqual(normalized.mode,'RGBA')
            self.assertFalse(normalized.info)
        for bad in [fixture(40),fixture(1025),fixture(96,True),b'not a PNG']:
            with self.assertRaises(ValueError): convert_png(bad)

if __name__=='__main__':
    unittest.main()
