import tkinter
import unittest

from rddl_ide.core.codearea import CTkCodeViewer


class TestToggleComment(unittest.TestCase):

    def setUp(self):
        try:
            self.root = tkinter.Tk()
        except tkinter.TclError:
            self.skipTest('no display')
        self.viewer = CTkCodeViewer(self.root, language='rddl')
        self.viewer.insert('1.0', 'reward = 1;\n')
        self.viewer.mark_set('insert', '1.0')

    def tearDown(self):
        self.root.destroy()

    def test_without_selection_in_mainloop(self):
        # a failed Tk call inside a callback must not be re-raised by mainloop
        self.root.after(0, self.viewer.toggle_comment)
        self.root.after(50, self.root.quit)
        self.root.mainloop()
        self.assertEqual(self.viewer.content(), '// reward = 1;\n')


if __name__ == '__main__':
    unittest.main()
