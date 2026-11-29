import unittest
import warnings

from rddl_ide.core.checking import summarize

try:
    from rddlrepository.core.manager import RDDLRepoManager
except ImportError:
    RDDLRepoManager = None


@unittest.skipIf(RDDLRepoManager is None, 'rddlrepository is not installed')
class TestSummarize(unittest.TestCase):

    def test_sections_are_rows_of_text(self):
        info = RDDLRepoManager(rebuild=False).get_problem('Highway_Continuous_physics')
        with open(info.get_domain()) as domain, open(info.get_instance(1)) as instance:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                sections = summarize(domain.read(), instance.read())
        self.assertEqual([title for (title, _) in sections],
                         ['Problem', 'Fluents', 'Constraints'])
        for (_, rows) in sections:
            self.assertTrue(rows)
            for (name, value) in rows:
                self.assertIsInstance(name, str)
                self.assertIsInstance(value, str)


if __name__ == '__main__':
    unittest.main()
