import re
import unittest

from rddl_ide.core.codearea import RDDL_GRAMMAR


def colored(line):
    '''The parts of the line that a pattern of the RDDL grammar colors.'''
    return sorted({(found.start(), found.group()) for (_, pattern) in RDDL_GRAMMAR
                   for found in re.finditer(pattern, line)})


class TestHighlighting(unittest.TestCase):

    def test_names_with_hyphens_are_not_partly_colored(self):
        for name in ('log-return', 'max-int', 'else-value', 'MAX-2', 'Normalized', 'sum-x'):
            self.assertEqual(colored(name), [], name)

    def test_words_and_numbers_are_colored_whole(self):
        self.assertEqual(colored("x' = -log(?my-var) + 5-y * 1.5;"),
                         [(6, 'log'), (10, '?my-var'), (21, '5'), (27, '1.5')])
        self.assertEqual(colored('if (@low-2) then Normal(0, 1) else sum_{?x : t} [x]'),
                         [(0, 'if'), (4, '@low-2'), (12, 'then'), (17, 'Normal'), (24, '0'),
                          (27, '1'), (30, 'else'), (35, 'sum'), (40, '?x')])
        self.assertEqual(colored('a : { non-fluent, int, default = pos-inf };'),
                         [(6, 'non-fluent'), (18, 'int'), (23, 'default'), (33, 'pos-inf')])


if __name__ == '__main__':
    unittest.main()
