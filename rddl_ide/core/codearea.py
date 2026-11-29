from contextlib import contextmanager
import tkinter
from tkinter import TclError, font
from customtkinter import AppearanceModeTracker, CTkTextbox, CTkScrollbar
from pygments import token
from pygments.styles import get_style_by_name
import re

from rddl_ide.core import touch
from rddl_ide.core.completion import Completer
from rddl_ide.core.popup import palette
from rddl_ide.core.sections import FOLDED_TAG, SectionView
from rddl_ide.core.textfile import FileFormat

PYTHON_GRAMMAR = [
    (token.Keyword, (r"\b(?P<KEYWORD>False|None|True|and|as|assert|async|await|"
                     r"break|class|continue|def|del|elif|else|except|finally|for|"
                     r"from|global|if|import|in|is|lambda|nonlocal|not|or|pass|"
                     r"raise|return|try|while|with|yield)\b")),
    (token.Keyword, r"\b(?P<INSTANCE>super|self|cls)\b"),
    (token.Keyword.Type, r"\b(?P<TYPES>bool|bytearray|bytes|dict|float|int|list|str|tuple|object)\b"),
    (token.Name.Builtin, (r"([^.'\"\\#]\b|^)(?P<BUILTIN>abs|all|any|ascii|bin|"
                          r"breakpoint|callable|chr|classmethod|compile|complex|"
                          r"copyright|credits|delattr|dir|divmod|enumerate|eval|"
                          r"exec|exit|filter|format|frozenset|getattr|globals|"
                          r"hasattr|hash|help|hex|id|input|isinstance|issubclass|"
                          r"iter|len|license|locals|map|max|memoryview|min|next|"
                          r"oct|open|ord|pow|print|quit|range|repr|reversed|"
                          r"round|set|setattr|slice|sorted|staticmethod|sum|"
                          r"type|vars|zip)\b")),
    (token.Name.Decorator, r"(^[ \t]*(?P<DECORATOR>@[\w\d\.]+))"),
    (token.String, (r"(?P<STRING>(?i:r|u|f|fr|rf|b|br|rb)?'[^'\\\n]*"
                    r"(\\.[^'\\\n]*)*'?|(?i:r|u|f|fr|rf|b|br|rb)?\"[^\"\\\n]*"
                    r"(\\.[^\"\\\n]*)*\"?)")),
    (token.String.Doc, (r"(?P<DOCSTRING>(?i:r|u|f|fr|rf|b|br|rb)?'''[^'\\]*((\\.|'"
                        r"(?!''))[^'\\]*)*(''')?|(?i:r|u|f|fr|rf|b|br|rb)?\"\"\""
                        r"[^\"\\]*((\\.|\"(?!\"\"))[^\"\\]*)*(\"\"\")?)")),
    (token.Number, r"\b(?P<NUMBER>((0x|0b|0o|#)[\da-fA-F]+)|((\d*\.)?\d+))\b"),
    (token.Comment, r"(?P<COMMENT>#[^\n]*)")
]

# the built-in functions and aggregations of RDDL, which its lexer does not reserve
RDDL_FUNCTIONS = ('abs', 'sgn', 'round', 'floor', 'ceil', 'cos', 'sin', 'tan', 'acos', 'asin',
                  'atan', 'cosh', 'sinh', 'tanh', 'exp', 'ln', 'sqrt', 'lngamma', 'gamma',
                  'div', 'mod', 'fmod', 'min', 'max', 'pow', 'log', 'hypot', 'probe')
RDDL_AGGREGATIONS = ('sum', 'avg', 'prod', 'min', 'max', 'exists', 'forall', 'argmax',
                     'argmin')

# RDDL names may contain -, e.g. log-return, so a word starts where it does not follow a
# letter, digit or _ (nor a ? or @, which start variables and enum values), alone or with a
# - (as in -log(x) the - is a minus), and ends before none of them or a -; but a name
# cannot start with a digit, so a number ends before a - (as in 5-x)
_START = r'(?<![\w?@])(?<!\w-)'
_END = r'(?![\w-])'

# variables and enum values as pyRDDLGym's lexer reads them, e.g. ?my-var or @low-2
_NAME = r'[\w-]*[A-Za-z0-9]'

RDDL_GRAMMAR = [
    (token.Keyword, rf'{_START}(if|then|else|switch|case|default|otherwise){_END}'),
    (token.Keyword, (rf'{_START}(domain|requirements|types|objects|pvariables|cpfs|cdfs|'
                     r'reward|action-preconditions|state-action-constraints|state-invariants|'
                     r'termination|terminate-when|terminal|policy|instance|init-state|'
                     rf'non-fluents|max-nondef-actions|horizon|discount){_END}')),
    (token.Keyword, (rf'{_START}(state-fluent|action-fluent|observ-fluent|interm-fluent|'
                     rf'derived-fluent|non-fluent|param-fluent){_END}')),
    (token.Keyword.Type, rf'{_START}(bool|int|real|object){_END}'),
    (token.Keyword.Constant, rf'{_START}(true|false|pos-inf|neg-inf){_END}'),
    (token.Name.Builtin, rf"{_START}({'|'.join(RDDL_FUNCTIONS)}){_END}"),
    (token.Name.Builtin, rf"{_START}({'|'.join(RDDL_AGGREGATIONS)})(?=_)"),
    (token.Name.Builtin, rf'{_START}(det|inverse|pinverse|cholesky|row|col){_END}'),
    (token.Name.Builtin, (rf'{_START}(KronDelta|DiracDelta|Bernoulli|Normal|Uniform|'
                          r'Poisson|Exponential|Weibull|Gamma|Binomial|NegativeBinomial|'
                          r'Beta|Geometric|Pareto|Student|Gumbel|Laplace|Cauchy|Gompertz|'
                          r'ChiSquare|Kumaraswamy|Discrete|UnnormDiscrete|'
                          rf'MultivariateNormal|MultivariateStudent|Dirichlet|Multinomial){_END}')),
    (token.Name.Variable, rf'\?{_NAME}'),
    (token.Literal, rf'@{_NAME}'),
    (token.Number, rf'{_START}((\d*\.)?\d+)(?!\w)'),
    (token.Comment, r'//[^\n]*')
]
        

# a muted red behind the text, which stays legible in both themes, underlined in red
ERROR_BACKGROUND = ('#ffdcdc', '#5a1d22')
ERROR_UNDERLINE = ('#d00000', '#ff6b6b')
ERROR_TAG = 'rddl_error'
FONT_SIZE = 14

# the bracket at the cursor and its partner, or in red if it has none
BRACKET_BACKGROUND = ('#d7dcef', '#3e4560')
BRACKET_TAG = 'bracket_match'
BRACKET_ERROR_TAG = 'bracket_unmatched'

# the lines edited since they were last highlighted
EDITED_TAG = 'edited'


def bracket_pairs(text):
    '''Maps the offset of each bracket to that of its partner, or None if it has none.'''
    (pairs, stack) = ({}, [])
    for found in re.finditer(r'[][(){}]', text):
        i = found.start()
        if text[i] in '([{':
            stack.append(i)
        elif stack and text[stack[-1]] + text[i] in ('()', '[]', '{}'):
            j = stack.pop()
            (pairs[i], pairs[j]) = (j, i)
        else:
            pairs[i] = None
    pairs.update((j, None) for j in stack)
    return pairs


# pygments styles that color the code in the light and the dark theme
SYNTAX_STYLES = ('default', 'monokai')


class CTkCodeViewer(CTkTextbox):

    def __init__(self, *args, width: int=100, height: int=32,
                 language='python', theme=SYNTAX_STYLES, **kwargs):
        kwargs.setdefault('undo', True)
        kwargs.setdefault('maxundo', -1)
        super().__init__(*args, width=width, height=height, **kwargs)
        self.styles = theme
        if language == 'python':
            (self.patterns, self.comment) = (PYTHON_GRAMMAR, '#')
        else:
            (self.patterns, self.comment) = (RDDL_GRAMMAR, '//')

        # brackets in comments and strings are not matched; a docstring before a string
        self.skipped = re.compile('|'.join(
            f'(?:{pattern})' for (tag, pattern) in reversed(self.patterns)
            if tag in token.Comment or tag in token.String))
        self.bind("<KeyRelease>", lambda *_: self.apply())
        self.bind('<ButtonRelease-1>', self.match_brackets)
        self.bind('<KeyPress>', self._word_boundary)
        self.file_format = FileFormat()
        self.saved_text = ''
        self._modified = False
        self._check_pending = False
        self._textbox.bind('<<Modified>>', self._schedule_check, add='+')
        self._style_tags()
        self._highlight_pending = False
        self.gutter = None
        self.sections = None if language == 'python' else SectionView(self)
        self._track_edits()
        self.completer = Completer(self, 'python' if language == 'python' else 'rddl')

    def _track_edits(self):
        '''Marks the lines that each insertion or deletion changes with EDITED_TAG, which
        moves with the text, and highlights them once idle. It replaces the command of the
        text widget, so it sees every edit: typing, pasting, undo and code alike.'''
        textbox = self._textbox
        (widget, original) = (textbox._w, textbox._w + '_edits')
        call = self.tk.call
        call('rename', widget, original)

        def unfold(index):
            '''Shows the folded lines at the index, e.g. where a search or an edit is.'''
            if FOLDED_TAG in call(original, 'tag', 'names', index):
                call(original, 'tag', 'remove', FOLDED_TAG,
                     *call(original, 'tag', 'prevrange', FOLDED_TAG, f'{index} + 1 chars'))
                if self.gutter is not None:
                    self.gutter.schedule()

        def dispatch(operation, *args):
            if operation == 'see':
                unfold(args[0])
                return call(original, operation, *args)

            # marks where each change starts, which stay there as the text changes; text
            # inserted at the end goes before the last new line, which Tk always keeps
            starts = args[0::2] if operation == 'delete' else args[:1]
            marks = [f'{EDITED_TAG}{k}' for k in range(len(starts))]
            for (mark, start) in zip(marks, starts):
                call(original, 'mark', 'set', mark, start)
                if call(original, 'compare', mark, '==', 'end'):
                    call(original, 'mark', 'set', mark, 'end - 1 chars')
                call(original, 'mark', 'gravity', mark, 'left')
            result = call(original, operation, *args)
            inserted = sum(len(chars) for chars in
                           args[{'insert': 1, 'replace': 2}.get(operation, len(args))::2])
            for mark in marks:
                call(original, 'tag', 'add', EDITED_TAG, f'{mark} linestart',
                     f'{mark} + {inserted} chars lineend')
                unfold(mark)  # an edit in or right after folded lines shows them
                unfold(f'{mark} - 1 chars')
                call(original, 'mark', 'unset', mark)
            if not self._highlight_pending:
                self._highlight_pending = True
                self.after_idle(self._highlight_edits)
            return result

        # other operations are forwarded in Tcl: an error raised in a Python command is
        # re-raised by mainloop even when the caller catches it (e.g. index sel.first)
        python = widget + '_dispatch'
        self.tk.createcommand(python, dispatch)
        self.tk.eval(f'proc {widget} {{operation args}} {{\n'
                     f'  if {{$operation in {{insert delete replace see}}}} {{\n'
                     f'    return [{python} $operation {{*}}$args]\n'
                     f'  }}\n'
                     f'  return [{original} $operation {{*}}$args]\n'
                     f'}}')
        textbox._tclCommands = (textbox._tclCommands or []) + [python, widget]

    def _highlight_edits(self):
        self._highlight_pending = False
        try:
            self.apply()
        except TclError:
            pass

    def _word_boundary(self, event):
        '''Ends an undo step before each space, tab or new line typed, so that undo takes
        back about a word at a time rather than everything typed in one go.'''
        if event.char in (' ', '\t', '\r', '\n'):
            self.edit_separator()

    def set_text(self, text, file_format=FileFormat()):
        '''Replaces the whole text, as when a file is opened, which cannot be undone; the
        file_format is that of the file it was read from. Generates <<TextReplaced>>.'''
        self.delete('1.0', 'end')
        self.insert('1.0', text)
        self.edit_reset()
        self.file_format = file_format
        self.apply()
        self.mark_saved()
        self._textbox.event_generate('<<TextReplaced>>')

    @contextmanager
    def _one_step(self):
        '''Makes the edits inside one step, which undo takes back.'''
        self.edit_separator()
        self._textbox.configure(autoseparators=False)
        try:
            yield
        finally:
            self._textbox.configure(autoseparators=True)
        self.edit_separator()
        self.apply()

    def replace_text(self, text):
        '''Replaces the whole text as one step, which undo takes back.'''
        with self._one_step():
            self.delete('1.0', 'end')
            self.insert('1.0', text)
        self._textbox.event_generate('<<TextReplaced>>')

    def toggle_comment(self):
        '''Comments out the selected lines, else the line of the cursor, or uncomments them
        if all of them are comments, as one step for undo. Blank lines stay as they are.'''
        try:
            (first, last) = (self.index('sel.first'), self.index('sel.last'))
        except TclError:
            first = last = self.index('insert')
        (start, end) = (int(first.split('.')[0]), int(last.split('.')[0]))
        if end > start and last.endswith('.0'):
            end -= 1
        lines = [(i, self.get(f'{i}.0', f'{i}.end')) for i in range(start, end + 1)]
        lines = [(i, len(line) - len(line.lstrip()), line.lstrip())
                 for (i, line) in lines if line.strip()]
        uncomment = all(code.startswith(self.comment) for (_, _, code) in lines)
        with self._one_step():
            for (i, indent, code) in lines:
                if uncomment:
                    size = len(self.comment) + code[len(self.comment):].startswith(' ')
                    self.delete(f'{i}.{indent}', f'{i}.{indent + size}')
                else:
                    self.insert(f'{i}.{indent}', self.comment + ' ')

    def content(self):
        '''The text, without the new line that Tk always adds at the end.'''
        return self.get('1.0', 'end-1c')

    # ===========================================================================
    # unsaved changes
    # ===========================================================================

    def modified(self) -> bool:
        '''Whether the text differs from the text last loaded or saved.'''
        return self.saved_text is None or self.content() != self.saved_text

    def mark_saved(self, saved: bool=True) -> None:
        '''Takes the text as saved, or as never saved (e.g. a new grounded domain).'''
        self.saved_text = self.content() if saved else None
        self._check_modified()

    def _schedule_check(self, _=None):
        if not self._check_pending:
            self._check_pending = True
            self.after_idle(self._check_modified)

    def _check_modified(self):
        '''Generates <<ModifiedChanged>> when the text becomes modified or unmodified.'''
        self._check_pending = False
        try:
            modified = self.modified()
            if modified != self._modified:
                self._modified = modified
                self._textbox.event_generate('<<ModifiedChanged>>')
        except TclError:
            pass

    def _style_tags(self):
        '''Colors the syntax and error tags for the current theme.'''
        style = get_style_by_name(self._apply_appearance_mode(self.styles))
        for (tag, _) in self.patterns:
            color = style.style_for_token(tag)['color']
            self.tag_config(str(tag), foreground='#' + color if color else '')
        self.tag_config(
            ERROR_TAG, 
            background=self._apply_appearance_mode(ERROR_BACKGROUND),
            underline=True, 
            underlinefg=self._apply_appearance_mode(ERROR_UNDERLINE))
        self.tag_lower(ERROR_TAG, 'sel')
        self.tag_config(
            BRACKET_TAG, background=self._apply_appearance_mode(BRACKET_BACKGROUND))
        self.tag_config(
            BRACKET_ERROR_TAG, foreground=self._apply_appearance_mode(ERROR_UNDERLINE))
        self.tag_lower(BRACKET_TAG, 'sel')
        self.tag_config(FOLDED_TAG, elide=True)

    def _set_appearance_mode(self, mode_string):
        super()._set_appearance_mode(mode_string)
        self._style_tags()

    def show_error(self, start, end):
        '''Marks the source an error points to and scrolls it into view.'''
        self.clear_error()
        self.tag_add(ERROR_TAG, start, end)
        self.see(end)
        self.see(start)

    def clear_error(self):
        self.tag_remove(ERROR_TAG, '1.0', 'end')

    def apply(self):
        '''Highlights the syntax of the lines edited since it last did, removing the
        highlighting of text that no longer matches.'''
        edited = [str(index) for index in self.tag_ranges(EDITED_TAG)]
        self.tag_remove(EDITED_TAG, '1.0', 'end')
        tags = {str(tag) for (tag, _) in self.patterns}
        for (first, last) in zip(edited[0::2], edited[1::2]):
            (first, last) = (f'{first} linestart', f'{last} lineend')
            for tag in tags:
                self.tag_remove(tag, first, last)
            row = int(self.index(first).split('.')[0])
            for (i, line) in enumerate(self.get(first, last).split('\n'), row):
                for (tag, pattern) in self.patterns:
                    for found in re.finditer(pattern, line):
                        self.tag_add(str(tag), f'{i}.{found.start()}', f'{i}.{found.end()}')
        self.match_brackets()

    def match_brackets(self, _=None):
        '''Highlights the bracket before the cursor, else the one after it, and its partner.'''
        for tag in (BRACKET_TAG, BRACKET_ERROR_TAG):
            self.tag_remove(tag, '1.0', 'end')
        text = self.skipped.sub(lambda found: ' ' * len(found.group()), self.content())
        pairs = bracket_pairs(text)
        cursor = len(self.get('1.0', 'insert'))
        for i in (cursor - 1, cursor):
            if i in pairs:
                partner = pairs[i]
                tag = BRACKET_ERROR_TAG if partner is None else BRACKET_TAG
                for j in (i, partner):
                    if j is not None:
                        self.tag_add(tag, f'1.0+{j}c')
                break


class LineNumbers(tkinter.Canvas):
    '''A gutter showing the number of each visible line of a code viewer at the height
    of that line, redrawn whenever the view scrolls, the text changes or it resizes.'''

    PADDING = 8
    FOLD_WIDTH = 12
    FOLD_TOUCH_WIDTH = 28

    def __init__(self, master, viewer: CTkTextbox):
        super().__init__(master, highlightthickness=0, bd=0, width=1)
        self.viewer = viewer
        self.textbox = viewer._textbox
        self._pending = False
        self.tag_bind('fold', '<Button-1>', self._fold_clicked)
        self.tag_bind('fold', '<Enter>', lambda _: self.configure(cursor='hand2'))
        self.tag_bind('fold', '<Leave>', lambda _: self.configure(cursor=''))
        touch.on_change(self.schedule)

        # the text calls its yscrollcommand whenever its view changes, however scrolled
        scrollbar_set = viewer._y_scrollbar.set
        def scrolled(*args):
            scrollbar_set(*args)
            self.schedule()

        self.textbox.configure(yscrollcommand=scrolled)
        self.textbox.bind('<<Modified>>', self._modified, add='+')
        self.textbox.bind('<Configure>', self.schedule, add='+')
        self.bind('<Configure>', self.schedule, add='+')
        self.bind('<MouseWheel>', lambda event: self.textbox.event_generate(
            '<MouseWheel>', delta=event.delta))
        AppearanceModeTracker.add(self.schedule, self)
        self.bind(
            '<Destroy>', lambda _: AppearanceModeTracker.remove(self.schedule), add='+')
        self.schedule()

    def _modified(self, _=None):
        self.textbox.edit_modified(False)
        self.schedule()

    def schedule(self, *_):
        '''Redraws once the text has laid out its lines.'''
        if not self._pending:
            self._pending = True
            self.after_idle(self.redraw)

    def redraw(self):
        self._pending = False
        try:
            color = self.viewer._apply_appearance_mode
            text_font = self.textbox.cget('font')
            last = int(self.textbox.index('end-1c').split('.')[0])
            digits_width = int(
                self.tk.call('font', 'measure', text_font, '0' * len(str(last))))
            sections = self.viewer.sections
            scale = self.viewer._get_widget_scaling()
            fold_width = round(touch.size(self.FOLD_WIDTH, self.FOLD_TOUCH_WIDTH) * scale) \
                if sections else 0
            width = digits_width + 2 * self.PADDING + fold_width
            background = color(self.viewer.cget('fg_color'))
            self.configure(width=width, bg=background)
            self.delete('all')
            folds = sections.update() if sections else {}
            ascent = int(self.tk.call('font', 'metrics', text_font, '-ascent'))

            # dlineinfo is relative to the text, which is inset in the viewer; the lines
            # of folded sections are not shown, so the numbers skip from their first line
            # to the line after them
            top = self.textbox.winfo_rooty() - self.winfo_rooty()
            ranges = [int(str(index).split('.')[0])
                      for index in self.textbox.tag_ranges(FOLDED_TAG)]
            hidden = dict(zip(ranges[0::2], ranges[1::2]))
            (line, last_shown) = (int(self.textbox.index(index).split('.')[0]) for index in
                                  ('@0,0', f'@0,{self.textbox.winfo_height()}'))
            for line in range(line, last_shown + 1):
                if any(first <= line < end for (first, end) in hidden.items()):
                    continue
                info = self.textbox.dlineinfo(f'{line}.0')
                if info is None:
                    continue
                y = top + info[1] + info[4] - ascent  # the top of the text, below any gap
                self.create_text(self.PADDING + digits_width, y, anchor='ne',
                                 text=str(line), font=text_font,
                                 fill=color(self.viewer.cget('text_color')))
                if line in folds:
                    self._chevron(line, digits_width + self.PADDING * 3 // 2 + fold_width // 2,
                                  y + ascent // 2, fold_width, sections.folded(line), scale,
                                  background)
        except TclError:
            pass

    def _chevron(self, line, x, y, width, folded, scale, background):
        '''Draws ▸ for a folded section's header, else ▾, centred on (x, y), which a click
        or tap toggles anywhere in a target as wide as the fold column and at least as
        tall as a line (in tablet mode, as tall as a finger needs).'''
        tags = ('fold', f'line{line}')
        half = max(self.textbox.tk.call('font', 'metrics', self.textbox.cget('font'),
                                        '-linespace'), touch.size(0, touch.TARGET) * scale) / 2
        self.create_rectangle(x - width / 2, y - half, x + width / 2, y + half,
                              fill=background, outline='', tags=tags)
        s = touch.size(3.5, 5) * scale
        points = ((x - s / 2, y - s), (x + s / 2, y), (x - s / 2, y + s)) if folded else \
            ((x - s, y - s / 2), (x, y + s / 2), (x + s, y - s / 2))
        self.create_line(*points, fill=palette('text_muted'), width=max(1, round(1.5 * scale)),
                         capstyle='round', joinstyle='round', tags=tags)

    def _fold_clicked(self, _):
        line = next(tag for tag in self.gettags('current') if tag.startswith('line'))
        self.viewer.sections.toggle(int(line[4:]))


# monospace fonts in order of preference: Windows, macOS, then common Linux fonts
MONOSPACE_FAMILIES = ('Consolas', 'Menlo', 'SF Mono', 'DejaVu Sans Mono', 'Liberation Mono',
                      'Ubuntu Mono', 'Noto Sans Mono', 'Courier New')


def monospace_family() -> str:
    '''The first installed font of MONOSPACE_FAMILIES, else Courier, which Tk maps to a
    monospace font on every platform.'''
    installed = set(font.families())
    return next(
        (family for family in MONOSPACE_FAMILIES if family in installed), 'Courier')


class CodeEditor:
    
    def __init__(self, window, language, theme=SYNTAX_STYLES):
        my_font = monospace_family()
        text_area = CTkCodeViewer(
            window, font=(my_font, FONT_SIZE), language=language, theme=theme, wrap='none')
        self.text = text_area
        
        text_area.gutter = LineNumbers(window, text_area)
        text_area.gutter.pack(side='left', fill='y')
        text_area.pack(expand=True, fill='both')
        CTkScrollbar(window, command=text_area.xview)
        CTkScrollbar(window, command=text_area.yview)
        touch.drag_to_scroll(text_area._textbox)
        
