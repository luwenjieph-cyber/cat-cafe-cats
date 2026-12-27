import unittest
from catalog import build

def issue(i, author, text):
    return dict(number=i, state='open', user=dict(type='User',id=author), body=text)

class Tests(unittest.TestCase):
    key='d1ce1234567890ab'
    def test_whitelist(self):
        for bad in ('','http://example.org','CAT1:'+self.key+':5:0:0:0',
                    'CAT1:'+self.key+':1:0:0:0\n<script>', 'name, file or address'):
            self.assertEqual(build([issue(1,1,bad)])['cats'],[])
    def test_valid(self):
        row=issue(1,1,'CAT1:'+self.key+':4:3:2:3')
        self.assertEqual(build([row])['cats'][0]['hat'],3)
        row['state']='closed'
        self.assertEqual(build([row])['cats'],[])
    def test_counts(self):
        rows=[issue(1,1,'CAT1:'+self.key+':2:3:1:0'),issue(2,2,'CAT1:'+self.key+':0:0:0:0')]
        for k,(author,loc) in enumerate([(1,2),(2,10),(2,5),(3,0),(4,17)]):
            rows.append(issue(k+3,author,'CARD1:'+self.key+':'+str(loc)))
        cat=build(rows)['cats'][0]
        self.assertEqual((cat['fur'],cat['homes'],cat['cities']),(2,2,[5]))
        rows[4]['state']='closed'
        self.assertEqual(build(rows)['cats'][0]['cities'],[10])
    def test_update_and_no_echo(self):
        items=[issue(1,9,'CAT1:'+self.key+':1:0:1:1'),issue(2,9,'CAT1:'+self.key+':2:1:2:2')]
        self.assertEqual(build(items)['cats'][0]['fur'],2)
        self.assertNotIn('author',str(build(items)))

if __name__=='__main__':
    unittest.main()
