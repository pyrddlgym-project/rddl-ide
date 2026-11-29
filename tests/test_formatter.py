import unittest

from pyRDDLGym.core.formatter import format_rddl

MESSY = '''// header
domain d {
  pvariables {
 x : {state-fluent,real,default=0};// c
    action : {action-fluent,bool,default=false};


};
cpfs { x' = if(action) then x+ -1
else (sum_{?y : t}[ x ]); };
}
'''

FORMATTED = '''// header
domain d {
\tpvariables {
\t\tx      : { state-fluent, real, default = 0 }; // c
\t\taction : { action-fluent, bool, default = false };

\t};
\tcpfs { x' = if (action) then x + -1
\t\telse (sum_{?y: t} [x]); };
}
'''


class TestFormatter(unittest.TestCase):

    def test_formats_and_is_stable(self):
        self.assertEqual(format_rddl(MESSY), FORMATTED)
        self.assertEqual(format_rddl(FORMATTED), FORMATTED)

    def test_wraps_long_lines(self):
        text = "domain d { cpfs { x' = if (a) then b + c else d; }; }"
        self.assertEqual(format_rddl(text, width=20), (
            "domain d { cpfs { x' = if (a)\n"
            "\tthen b + c\n"
            "\telse d; }; }\n"))


if __name__ == '__main__':
    unittest.main()
