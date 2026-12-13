import unittest
from project import DATA, load, run, stripped
from summarize import series


class ProjectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=load(DATA/"projection.jsonl.gz")

    def test_same_source(self):
        for a,b in zip(self.rows[::2],self.rows[1::2],strict=True):
            for key in ("seed","roll","entry","extra"):
                self.assertEqual(a[key],b[key])
            for r in (a,b):
                o=r["exit"]
                self.assertEqual(o["spawned"]-o["garbage"],r["entry"]["spawned"])
                self.assertEqual(o["revealed"]-r["entry"]["revealed"],
                                 len(r["keys"])+int(r["entry"]["hold"] is None and o["hold"] is not None))
                for t in r["turns"]:
                    o=t["before"]
                    self.assertEqual(t["performance"]["searches"][0]["branches"]["actual_remaining"],
                                     100-o["spawned"]+o["garbage"])

    def test_witness(self):
        a,b=self.rows[-2:]
        self.assertEqual(series(a,b),[-2,2,4])
        self.assertEqual(a["exit"]["board_bottom_up"][:7],b["exit"]["board_bottom_up"][:7])
        for r,n in [(a,8),(b,20)]:
            o=r["exit"]
            self.assertEqual(o["garbage"],7)
            self.assertEqual(sum(c!="." for row in o["board_bottom_up"][7:] for c in row),n)

    def test_replay(self):
        # Include one empty-Hold entrance and a paired continuation.
        sample=[next(r for r in self.rows if r["entry"]["hold"] is None),*self.rows[-2:]]
        for r in sample:
            job={k:r[k] for k in ("seed","roll","entry","arm","extra","keys")}
            self.assertEqual(stripped([run(job)]),stripped([r]))


if __name__=="__main__":
    unittest.main()
