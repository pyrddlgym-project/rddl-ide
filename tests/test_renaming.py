import unittest

from rddl_ide.core.renaming import check_name, moved, rename, symbol_at

DOMAIN = '''domain d {
	types { obj : object; colour : { @red, @blue }; };
	pvariables {
		x(obj) : { state-fluent, real, default = 0 }; // x of each obj
		xx(obj) : { state-fluent, colour, default = @red };
	};
	cpfs {
		x'(?o) = exp[x(?o)] + sum_{?p: obj} [x(?p)];
		xx'(?o) = if (x(@o1) > 0) then @blue else xx(?o);
	};
	reward = 0;
}
'''
INSTANCE = 'non-fluents nf { domain = d; objects { obj : { o1, o2 }; }; }'


class TestRenaming(unittest.TestCase):

    def test_symbol_at(self):
        at = lambda word, shift=0: symbol_at(DOMAIN, DOMAIN.index(word) + shift)
        self.assertEqual(at("x'(?o)"), 'x')
        self.assertEqual(at("x'(?o)", 2), 'x')  # after the '
        self.assertEqual(at('@blue }'), 'blue')
        self.assertEqual(at('?p:'), '?p')
        self.assertIsNone(at('exp['))  # built-in
        self.assertIsNone(at('state-fluent'))  # keyword
        self.assertIsNone(at('of each'))  # comment

    def test_renames_identifiers_only(self):
        (text, spans) = rename(DOMAIN, 'x', 'height')
        self.assertEqual(len(spans), 5)
        self.assertIn("height'(?o) = exp[height(?o)] + sum_{?p: obj} [height(?p)];", text)
        self.assertIn('xx(obj)', text)
        self.assertIn('// x of each obj', text)

    def test_objects_and_enum_values_with_or_without_at(self):
        self.assertIn('x(@first)', rename(DOMAIN, 'o1', 'first')[0])
        self.assertIn('{ first, o2 }', rename(INSTANCE, 'o1', 'first')[0])
        self.assertIn('then @azure else', rename(DOMAIN, 'blue', 'azure')[0])

    def test_check_name(self):
        texts = (DOMAIN, INSTANCE)
        self.assertIsNone(check_name(texts, 'x', 'height'))
        self.assertIsNone(check_name(texts, 'x', 'x'))
        self.assertIsNone(check_name(texts, '?p', '?q'))
        for new in ('xx', 'o2', 'red', '?o', 'exp', 'if', 'a b', 'x-', '@y', "y'", '?y', '9'):
            self.assertIsNotNone(check_name(texts, 'x', new), new)
        self.assertIsNotNone(check_name(texts, '?p', 'q'))

    def test_moved(self):
        text = 'ab x ab'
        (renamed, spans) = rename(text, 'ab', 'abcd')
        for (old, new) in ((0, 0), (1, 1), (2, 4), (3, 5), (5, 7), (7, 11)):
            self.assertEqual(moved(old, spans, 'ab', 'abcd'), new)
        self.assertEqual(renamed, 'abcd x abcd')


if __name__ == '__main__':
    unittest.main()
