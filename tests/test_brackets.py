import unittest

from rddl_ide.core.codearea import bracket_pairs


class TestBrackets(unittest.TestCase):

    def test_pairs_nested_and_unmatched(self):
        #                     0123456789
        pairs = bracket_pairs('{ ([x]) ]')
        self.assertEqual(pairs, {0: None, 2: 6, 6: 2, 3: 5, 5: 3, 8: None})


if __name__ == '__main__':
    unittest.main()
