'''Completes the word being typed in a code viewer from a list below it: in RDDL, the
names in the domain and instance and the reserved words, the ?variables in scope after ?
and the @enum values after @; in Python, the names in the text and the keywords.'''
import builtins
import keyword
import re
import tkinter
from typing import Iterable, List

from rddl_ide.core.popup import palette

MAX_ROWS = 8

# the word before the cursor, and the words of a text, of each language
PREFIX = {'rddl': re.compile(r'(?:[?@]?[A-Za-z_][\w-]*|[?@])$'),
          'python': re.compile(r'[A-Za-z_]\w*$')}
WORDS = {'rddl': re.compile(r'(?<![?@\w-])[A-Za-z_][\w-]*'),
         'python': re.compile(r'(?<!\w)[A-Za-z_]\w*')}
VARIABLE = re.compile(r'\?[A-Za-z_][\w-]*')
ENUM_VALUE = re.compile(r'@[\w-]+')


def suggestions(prefix: str, words: Iterable[str], reserved: Iterable[str]=()) -> List[str]:
    '''The words that complete the prefix, ignoring case: the names before the reserved
    words, and those in the case of the prefix first.'''
    (lower, reserved) = (prefix.lower(), set(reserved))
    found = {word for word in words if word != prefix and word.lower().startswith(lower)}
    return sorted(found, key=lambda word: (
        word in reserved, not word.startswith(prefix), word.lower()))


def candidates(language: str, prefix: str, before: str, texts: Iterable[str],
               reserved: Iterable[str]) -> Iterable[str]:
    '''The words that could follow, given the text before the cursor and the texts
    (comments blanked): after ?, the variables declared in the statement so far (the
    parameters of the CPF and of the aggregations around the cursor, as declarations
    come before their use); after @, the enum values; else the names and reserved words.'''
    if language == 'rddl' and prefix.startswith('?'):
        return VARIABLE.findall(before[before.rfind(';') + 1:])
    if language == 'rddl' and prefix.startswith('@'):
        return {word for text in texts for word in ENUM_VALUE.findall(text)}
    return {word for text in texts for word in WORDS[language].findall(text)} | \
        set(reserved)


def reserved_words(language: str) -> List[str]:
    '''The keywords and built-in names of the language.'''
    if language == 'python':
        return keyword.kwlist + [name for name in dir(builtins) if not name.startswith('_')]
    from pyRDDLGym.core.parser.parser import RDDLlex  # slow to import, so only on use
    from rddl_ide.core.codearea import RDDL_AGGREGATIONS, RDDL_FUNCTIONS
    return list(RDDLlex().reserved) + list(RDDL_FUNCTIONS) + list(RDDL_AGGREGATIONS)


class Completer:
    '''Shows the suggestions for the word being typed in a list below it, which the arrow
    keys move through, Tab or Return (or a click) takes, and Escape closes. Ctrl+Space
    shows them even before anything is typed. The texts() of the viewer give the words.'''

    def __init__(self, viewer, language: str):
        self.viewer = viewer
        self.language = language
        self.texts = lambda: (viewer.content(),)
        self.reserved = None
        self.prefix = ''
        self.listbox = None
        textbox = viewer._textbox
        textbox.bind('<KeyPress>', self._key, add='+')
        textbox.bind('<Control-space>', lambda _: self.show(explicit=True) or 'break')
        for sequence in ('<ButtonPress>', '<MouseWheel>', '<FocusOut>', '<Configure>'):
            textbox.bind(sequence, lambda _: self.hide(), add='+')

    @property
    def shown(self) -> bool:
        return self.listbox is not None

    def _key(self, event):
        '''Moves through, takes or closes the suggestions shown, instead of the key's
        usual action; else updates them once the key has typed or erased a character of
        a word, or closes them. Modifier keys alone change nothing.'''
        keysym = event.keysym
        if keysym.endswith(('_L', '_R')) or keysym == 'Caps_Lock':
            return None
        if self.shown and keysym in ('Up', 'Down'):
            index = self.listbox.curselection()[0] + (1 if keysym == 'Down' else -1)
            self._select(index % self.listbox.size())
        elif self.shown and keysym in ('Tab', 'Return', 'KP_Enter'):
            self.accept()
        elif self.shown and keysym == 'Escape':
            self.hide()
        else:
            typing = event.char and PREFIX[self.language].search(event.char)
            erasing = self.shown and keysym in ('BackSpace', 'Delete')
            self.viewer.after_idle(self.show if typing or erasing else self.hide)
            return None
        return 'break'

    def show(self, explicit: bool=False) -> None:
        '''Shows the suggestions for the word before the cursor, if there are any.'''
        viewer = self.viewer
        blank = lambda text: viewer.skipped.sub(lambda found: ' ' * len(found.group()), text)
        line = viewer.get('insert linestart', 'insert')
        found = PREFIX[self.language].search(blank(line))
        prefix = found.group() if found else ''
        if not prefix and not explicit:
            return self.hide()
        if self.reserved is None:
            self.reserved = reserved_words(self.language)
        words = suggestions(prefix, candidates(
            self.language, prefix, blank(viewer.get('1.0', 'insert')),
            [blank(text) for text in self.texts()], self.reserved), self.reserved)
        if not words:
            return self.hide()
        self.prefix = prefix
        self._place(words)

    def _place(self, words: List[str]) -> None:
        '''Shows the words below the start of the word being typed, else above it.'''
        textbox = self.viewer._textbox
        box = textbox.bbox(f'insert - {len(self.prefix)} chars')
        if box is None:
            return self.hide()
        if self.listbox is None:
            self.listbox = tkinter.Listbox(
                self.viewer, activestyle='none', exportselection=False, takefocus=0,
                relief='flat', borderwidth=0, highlightthickness=1)
            self.listbox.bind('<ButtonPress-1>', self._click)
        listbox = self.listbox
        listbox.configure(
            font=textbox.cget('font'), height=min(MAX_ROWS, len(words)),
            width=max(len(word) for word in words) + 1, background=palette('popup'),
            foreground=palette('text'), selectbackground=palette('accent'),
            selectforeground='#FFFFFF', highlightbackground=palette('popup_border'),
            highlightcolor=palette('popup_border'))
        listbox.delete(0, 'end')
        listbox.insert('end', *words)
        self._select(0)
        listbox.update_idletasks()
        (width, height) = (listbox.winfo_reqwidth(), listbox.winfo_reqheight())
        (x, y) = (textbox.winfo_x() + box[0], textbox.winfo_y() + box[1])
        below = y + box[3]
        y = below if below + height <= self.viewer.winfo_height() else max(0, y - height)
        listbox.place(x=max(0, min(x, self.viewer.winfo_width() - width)), y=y)
        listbox.lift()

    def _select(self, index: int) -> None:
        self.listbox.selection_clear(0, 'end')
        self.listbox.selection_set(index)
        self.listbox.see(index)

    def _click(self, event):
        self._select(self.listbox.nearest(event.y))
        self.accept()
        return 'break'

    def accept(self) -> None:
        '''Replaces the word being typed by the suggestion selected, as one undo step.'''
        word = self.listbox.get(self.listbox.curselection()[0])
        self.hide()
        with self.viewer._one_step():
            self.viewer.delete(f'insert - {len(self.prefix)} chars', 'insert')
            self.viewer.insert('insert', word)

    def hide(self) -> None:
        if self.listbox is not None:
            self.listbox.destroy()
            self.listbox = None
