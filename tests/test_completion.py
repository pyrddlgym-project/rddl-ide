import unittest

from rddl_ide.core.completion import candidates, suggestions

DOMAIN = '''types { pos : object; dir : {@north, @south}; };
pvariables { MAX-X : { non-fluent, int, default = 3 };
             at(pos) : { state-fluent, bool, default = false }; };
cpfs { at'(?p) = exists_{?q : pos} [at(?q) ^ '''


class TestCompletion(unittest.TestCase):

    def test_names_ignore_case_and_put_same_case_first(self):
        words = candidates('rddl', 'ma', DOMAIN, [DOMAIN], ['max', 'exp'])
        self.assertEqual(suggestions('ma', words), ['max', 'MAX-X'])

    def test_names_come_before_reserved_words(self):
        words = candidates('rddl', 'p', DOMAIN, [DOMAIN], ['param-fluent', 'pow'])
        self.assertEqual(suggestions('p', words, ['param-fluent', 'pow']),
                         ['pos', 'pvariables', 'param-fluent', 'pow'])

    def test_variables_in_scope_are_those_declared_in_the_statement(self):
        words = candidates('rddl', '?', DOMAIN, [DOMAIN], [])
        self.assertEqual(suggestions('?', words), ['?p', '?q'])
        before = DOMAIN + '?q]; x\'(?r) = ?'
        self.assertEqual(suggestions('?', candidates('rddl', '?', before, [], [])), ['?r'])

    def test_enum_values(self):
        words = candidates('rddl', '@s', DOMAIN, [DOMAIN], [])
        self.assertEqual(suggestions('@s', words), ['@south'])

    def test_the_word_typed_is_not_suggested(self):
        self.assertEqual(suggestions('at', ['at', 'atan']), ['atan'])


if __name__ == '__main__':
    unittest.main()
