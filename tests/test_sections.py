import unittest

from rddl_ide.core.sections import Section, folds, sections, separators

DOMAIN = '''domain d {
\trequirements = {reward-deterministic};
\ttypes { pos : object; };

\t// the fluents; { in a comment }
\tpvariables {
\t\tat(pos) : { state-fluent, bool, default = false };
\t};
\treward = sum_{?p : pos}
\t\t[at(?p)];
}
'''


class TestSections(unittest.TestCase):

    def test_sections_start_at_the_comments_above_them(self):
        self.assertEqual(sections(DOMAIN), [[
            Section(2, 2, 2), Section(3, 3, 3), Section(5, 6, 8), Section(9, 9, 10)]])

    def test_dashed_lines_go_around_sections_of_several_lines(self):
        self.assertEqual(separators(sections(DOMAIN)), [5, 9])

    def test_folding_keeps_the_closing_brace_shown(self):
        self.assertEqual(folds(DOMAIN, sections(DOMAIN)), {6: (7, 7), 9: (10, 10)})


if __name__ == '__main__':
    unittest.main()
