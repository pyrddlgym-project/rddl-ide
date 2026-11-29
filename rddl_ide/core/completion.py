'''Completes the word being typed in a code viewer from a list below it: in RDDL, the
names in the domain and instance and the reserved words, the ?variables in scope after ?
and the @enum values after @; in Python, the names in the text and the keywords.'''
import builtins
import keyword
import re
import tkinter
from typing import Iterable, List, Set

from rddl_ide.core import touch
from rddl_ide.core.popup import palette

MAX_ROWS = 8
PADDING = 2  # around the text of a row, before scaling

# the word before the cursor, and the words of a text, of each language
PREFIX = {'rddl': re.compile(r'(?:[?@]?[A-Za-z_][\w-]*|[?@])$'),
          'python': re.compile(r'[A-Za-z_]\w*$')}
WORDS = {'rddl': re.compile(r'(?<![?@\w-])[A-Za-z](?:[\w-]*[A-Za-z0-9])?'),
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
               reserved: Iterable[str]) -> Set[str]:
    '''The words that could follow, given the text before the cursor and the texts
    (comments blanked): after ?, the variables declared in the statement so far (the
    parameters of the CPF and of the aggregations around the cursor, as declarations
    come before their use); after @, the enum values; else the names and reserved words.'''
    if language == 'rddl' and prefix.startswith('?'):
        return set(VARIABLE.findall(before[before.rfind(';') + 1:]))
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
    keys move through, Tab or Return (or a tap) takes, and Escape closes; dragging the
    list scrolls it. Ctrl+Space shows them even before anything is typed. The texts() of
    the viewer give the words. In tablet mode the rows are big enough for a finger.'''

    def __init__(self, viewer, language: str):
        self.viewer = viewer
        self.language = language
        self.texts = lambda: (viewer.content(),)
        self.reserved = None
        self.prefix = ''
        self.canvas = None
        (self.words, self.selected, self.top) = ([], 0, 0)
        self._pressed = None
        textbox = viewer._textbox
        textbox.bind('<KeyPress>', self._key, add='+')
        textbox.bind('<Control-space>', lambda _: self.show(explicit=True) or 'break')
        for sequence in ('<ButtonPress>', '<MouseWheel>', '<FocusOut>', '<Configure>'):
            textbox.bind(sequence, lambda _: self.hide(), add='+')
        touch.on_change(self.hide)

    @property
    def shown(self) -> bool:
        return self.canvas is not None

    def _key(self, event):
        '''Moves through, takes or closes the suggestions shown, instead of the key's
        usual action; else updates them once the key has typed or erased a character of
        a word, or closes them. Modifier keys alone change nothing.'''
        keysym = event.keysym
        if keysym.endswith(('_L', '_R')) or keysym == 'Caps_Lock':
            return None
        if self.shown and keysym in ('Up', 'Down'):
            step = 1 if keysym == 'Down' else -1
            self._select((self.selected + step) % len(self.words))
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
        # not the word the cursor is in, which the texts include
        current = prefix + re.match(r'[\w-]*', viewer.get('insert', 'insert lineend')).group()
        words = suggestions(prefix, candidates(
            self.language, prefix, blank(viewer.get('1.0', 'insert')),
            [blank(text) for text in self.texts()], self.reserved) - {current}, self.reserved)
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
        scale = self.viewer._get_widget_scaling()
        self.font = textbox.cget('font')
        measure = lambda what, *args: int(textbox.tk.call('font', what, self.font, *args))
        self.inset = round(PADDING * scale)
        self.row = max(measure('metrics', '-linespace') + 2 * self.inset,
                       round(touch.size(0, touch.TARGET) * scale))
        (self.words, self.selected, self.top) = (words, 0, 0)
        width = max(measure('measure', word) for word in words) + 6 * self.inset + 2
        height = self.row * min(MAX_ROWS, len(words)) + 2
        if self.canvas is None:
            self.canvas = canvas = tkinter.Canvas(
                self.viewer, highlightthickness=0, borderwidth=0, takefocus=0)
            canvas.bind('<ButtonPress-1>', self._press)
            canvas.bind('<B1-Motion>', self._drag)
            canvas.bind('<ButtonRelease-1>', self._release)
            canvas.bind('<MouseWheel>', lambda event: self._scroll(
                self.top - (1 if event.delta > 0 else -1)))
        self.canvas.configure(width=width, height=height, background=palette('popup'))
        self._draw()
        (x, y) = (textbox.winfo_x() + box[0], textbox.winfo_y() + box[1])
        below = y + box[3]
        y = below if below + height <= self.viewer.winfo_height() else max(0, y - height)
        self.canvas.place(x=max(0, min(x, self.viewer.winfo_width() - width)), y=y)
        tkinter.Misc.lift(self.canvas)  # Canvas.lift raises items, not the widget

    def _draw(self) -> None:
        '''Draws the rows in view, the one selected in the accent color, a border, and a
        thumb at the right if they do not all fit.'''
        canvas = self.canvas
        (width, height) = (int(canvas.cget('width')), int(canvas.cget('height')))
        canvas.delete('all')
        for i in range(self.top, min(self.top + MAX_ROWS, len(self.words))):
            y = 1 + (i - self.top) * self.row
            chosen = i == self.selected
            if chosen:
                canvas.create_rectangle(1, y, width - 1, y + self.row, outline='',
                                        fill=palette('accent'))
            canvas.create_text(1 + 2 * self.inset, y + self.row / 2, anchor='w',
                               text=self.words[i], font=self.font,
                               fill='#FFFFFF' if chosen else palette('text'))
        if len(self.words) > MAX_ROWS:
            (start, size) = (self.top / len(self.words), MAX_ROWS / len(self.words))
            x = width - 1 - self.inset
            canvas.create_line(x, 1 + start * (height - 2), x, 1 + (start + size) * (height - 2),
                               fill=palette('scrollbar'), width=max(2, self.inset),
                               capstyle='round')
        canvas.create_rectangle(0, 0, width - 1, height - 1, outline=palette('popup_border'))

    def _scroll(self, top: int) -> str:
        self.top = max(0, min(top, len(self.words) - MAX_ROWS))
        self._draw()
        return 'break'

    def _select(self, index: int) -> None:
        '''Selects the row, scrolling it into view.'''
        self.selected = index
        self._scroll(min(self.top, index) if index < self.top + MAX_ROWS else
                     index - MAX_ROWS + 1)

    def _press(self, event):
        self._pressed = (event.y, self.top, False)
        return 'break'

    def _drag(self, event):
        '''Scrolls the list by as many rows as the pointer moved, as a finger does.'''
        (y, top, _) = self._pressed
        if abs(event.y - y) > self.row / 3:
            self._pressed = (y, top, True)
            self._scroll(top + round((y - event.y) / self.row))
        return 'break'

    def _release(self, event):
        '''Takes the row tapped or clicked, unless the list was dragged.'''
        index = self.top + (event.y - 1) // self.row
        if self._pressed and not self._pressed[2] and 0 <= index < len(self.words):
            self.selected = index
            self.accept()
        return 'break'

    def accept(self) -> None:
        '''Replaces the word being typed by the suggestion selected, as one undo step.'''
        word = self.words[self.selected]
        self.hide()
        with self.viewer._one_step():
            self.viewer.delete(f'insert - {len(self.prefix)} chars', 'insert')
            self.viewer.insert('insert', word)

    def hide(self) -> None:
        if self.canvas is not None:
            self.canvas.destroy()
            self.canvas = None


