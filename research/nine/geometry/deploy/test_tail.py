import unittest
from tail import bounds

class Censoring(unittest.TestCase):
    def test_threshold(self):
        self.assertEqual(bounds("finish",161,161,161),(1,1))
        self.assertEqual(bounds("finish",162,None,161),(0,0))
        self.assertEqual(bounds("topout",90,None,161),(0,0))
        self.assertEqual(bounds("excluded",107,161,161),(0,0))
        self.assertEqual(bounds("excluded",107,161,170),(0,1))
        for state in ('error','unknown','censored'):
            self.assertEqual(bounds(state,None,None,161),(0,1))
if __name__=='__main__':
    unittest.main()
