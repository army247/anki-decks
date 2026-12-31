import copy, json, pathlib, shutil, tempfile, unittest, hashlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'sticky'))
import publisher as p
ROOT=pathlib.Path(__file__).resolve().parents[1]
BASE=json.loads((ROOT/'cards.json').read_text())[:56]
ORIGINAL=ROOT/'sticky/decks/English-Grammar-Sticky.apkg'
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def new(n=57): return {"card_id":f"en-{n:04}","front":f"Fill in: They ___ (work) at site {n}.","back":"They work.\nPlural subject + base verb.","tags":"grammar practice"}
class TestPublish(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=pathlib.Path(self.tmp.name)
        self.decks=self.root/'decks'; self.decks.mkdir()
        self.initial=self.decks/'English-Grammar-Sticky.apkg'
        shutil.copyfile(ORIGINAL,self.initial)
        self.cat=p.seed(BASE,self.initial)
    def tearDown(self): self.tmp.cleanup()
    def test_seed_original(self):
        self.assertEqual(sha(self.initial),"a2d13df159b377ab46f2ab82884f645ee5c43a726486b6fa5a8657ac98d829be")
        self.assertEqual(self.cat['batches'][0]['card_ids'],[c['card_id'] for c in BASE])
        self.assertEqual(self.cat['batches'][0]['id'],'English-Grammar-Sticky')
        p.validate_catalog(BASE,self.cat,self.decks)
    def test_append_and_idempotency(self):
        cand=BASE+[new(),new(58)]
        updated,file=p.prepare(cand,self.cat,self.decks)
        self.assertEqual(file.name,'en-0057-0058.apkg')
        self.assertEqual(updated['batches'][0]['card_ids'],['en-0057','en-0058'])
        self.assertEqual(updated['batches'][1],self.cat['batches'][0])
        self.assertEqual(p.prepare(cand,updated,self.decks),(updated,None))
        self.assertEqual(sha(self.initial),sha(ORIGINAL))
        p.validate_catalog(cand,updated,self.decks)
    def test_corruption_fails(self):
        self.initial.write_bytes(b'corrupted')
        with self.assertRaises(ValueError): p.prepare(BASE+[new()],self.cat,self.decks)
    def test_changed_old_card_fails(self):
        cand=copy.deepcopy(BASE); cand[0]['back']='altered'
        with self.assertRaises(ValueError): p.prepare(cand+[new()],self.cat,self.decks)
    def test_duplicate_fails(self):
        with self.assertRaises(ValueError): p.prepare(BASE+[new(),new()],self.cat,self.decks)
    def test_duplicate_prompt_fails(self):
        c=new(); c['front']=BASE[0]['front']
        with self.assertRaises(ValueError): p.prepare(BASE+[c],self.cat,self.decks)
    def test_catalog_path_fails(self):
        cat=copy.deepcopy(self.cat); cat['batches'][0]['id']='../bad'
        with self.assertRaises(ValueError): p.validate_catalog(BASE,cat,self.decks)
    def test_existing_unlisted_file_fails(self):
        (self.decks/'en-0057-0057.apkg').write_bytes(b'stale')
        with self.assertRaises(ValueError): p.prepare(BASE+[new()],self.cat,self.decks)
if __name__=='__main__':unittest.main()
