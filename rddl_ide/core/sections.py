'''The sections of a RDDL domain or instance, e.g. its types, pvariables and cpfs: the
light dashed lines between them, and folding them.'''
import bisect
import re
import tkinter
from typing import Dict, List, NamedTuple, Tuple

from rddl_ide.core import touch
from rddl_ide.core.popup import palette

# the hidden lines of folded sections, and the first lines of sections, which get room
# above them for their dashed line
FOLDED_TAG = 'folded'
GAP_TAG = 'section_gap'
GAP = 10  # pixels before scaling
DASH = (3, 3)

_COMMENT = re.compile(r'//[^\n]*')
_WORD = re.compile(r'\S')


class Section(NamedTuple):
    top: int  # the first line, which is that of any comments right above the header
    header: int  # the line of its first word
    last: int  # the line of its ;


def sections(text: str) -> List[List[Section]]:
    '''The statements of each outer block (domain, instance or non-fluents), e.g.
    types { ... }; or horizon = 40;, with their lines numbered from 1.'''
    blanked = _COMMENT.sub(lambda found: ' ' * len(found.group()), text)
    starts = [0] + [found.end() for found in re.finditer('\n', text)]
    line = lambda offset: bisect.bisect_right(starts, offset)
    (blocks, depth, start) = ([], 0, 0)
    for found in re.finditer(r'[{};]', blanked):
        char = found.group()
        if char == '{':
            depth += 1
            if depth == 1:
                blocks.append([])
                start = found.end()
        elif char == '}':
            depth = max(0, depth - 1)
        elif depth == 1:
            header = line(_WORD.search(blanked, start).start())
            after = text.find('\n', start) + 1
            comment = _WORD.search(text, after) if after else None
            top = min(header, line(comment.start())) if comment else header
            blocks[-1].append(Section(top, header, line(found.start())))
            start = found.end()
    return blocks


def separators(blocks: List[List[Section]]) -> List[int]:
    '''The lines above which a dashed line goes: the top of each section after the first
    of its block, if it or the section before it has several lines.'''
    return [section.top for block in blocks
            for (before, section) in zip(block, block[1:])
            if before.header < before.last or section.header < section.last]


def folds(text: str, blocks: List[List[Section]]) -> Dict[int, Tuple[int, int]]:
    '''The first and last line that folding the section of each header line hides,
    which leaves a last line of only its closing brace shown.'''
    lines = text.split('\n')
    found = {}
    for section in (section for block in blocks for section in block):
        last = section.last - lines[section.last - 1].strip().startswith('}')
        if last > section.header:
            found[section.header] = (section.header + 1, last)
    return found


class SectionView:
    '''Draws the dashed lines between the sections of the RDDL of a code viewer over it,
    and folds and unfolds sections, showing … after the header of a folded one. The
    gutter calls update() whenever it redraws, i.e. when the view or text changes.'''

    def __init__(self, viewer):
        self.viewer = viewer
        self.text = None
        self.gap = None
        self.lines: List[int] = []
        self.folds: Dict[int, Tuple[int, int]] = {}
        self.dashes: List[tkinter.Canvas] = []
        self.ellipses: List[tkinter.Label] = []

    def update(self) -> Dict[int, Tuple[int, int]]:
        '''Finds the sections if the text changed, draws their dashed lines and … where
        they are folded, and returns the folds of the header lines.'''
        viewer = self.viewer
        gap = round(GAP * viewer._get_widget_scaling())
        if gap != self.gap:
            self.gap = gap
            viewer.tag_config(GAP_TAG, spacing1=gap)
        text = viewer.content()
        if text != self.text:
            self.text = text
            blocks = sections(text)
            (self.lines, self.folds) = (separators(blocks), folds(text, blocks))
            viewer.tag_remove(GAP_TAG, '1.0', 'end')
            for line in self.lines:
                viewer.tag_add(GAP_TAG, f'{line}.0')
        self._draw_dashes()
        self._draw_ellipses()
        return self.folds

    def _draw_dashes(self) -> None:
        textbox = self.viewer._textbox
        shown = [info[1] + self.gap // 2 for info in
                 (textbox.dlineinfo(f'{line}.0') for line in self.lines) if info]
        (width, background) = (textbox.winfo_width(), textbox.cget('bg'))
        while len(self.dashes) < len(shown):
            self.dashes.append(tkinter.Canvas(
                self.viewer, height=1, highlightthickness=0, borderwidth=0))
        for (canvas, y) in zip(self.dashes, shown):
            canvas.configure(width=width, background=background)
            canvas.delete('all')
            canvas.create_line(0, 0, width, 0, fill=palette('border'), dash=DASH)
            canvas.place(x=textbox.winfo_x(), y=textbox.winfo_y() + y)
        for canvas in self.dashes[len(shown):]:
            canvas.place_forget()

    def _draw_ellipses(self) -> None:
        '''Shows … after the header of each folded section in view, which unfolds it.'''
        textbox = self.viewer._textbox
        font = textbox.cget('font')
        ascent = int(textbox.tk.call('font', 'metrics', font, '-ascent'))
        shown = []
        for header in (header for header in self.folds if self.folded(header)):
            (info, end) = (textbox.dlineinfo(f'{header}.0'), textbox.bbox(f'{header}.end'))
            if info and end:
                shown.append((header, end[0], info[1] + info[4] - ascent))
        while len(self.ellipses) < len(shown):
            label = tkinter.Label(self.viewer, text='…', pady=0, borderwidth=0,
                                  cursor='hand2')
            label.bind('<Button-1>', lambda _, label=label: self.toggle(label.header))
            self.ellipses.append(label)
        padding = round(touch.size(4, 14) * self.viewer._get_widget_scaling())
        for (label, (header, x, y)) in zip(self.ellipses, shown):
            label.header = header
            label.configure(font=font, background=palette('hover'), padx=padding,
                            foreground=palette('text_muted'))
            label.place(x=textbox.winfo_x() + x + 4, y=textbox.winfo_y() + y)
        for label in self.ellipses[len(shown):]:
            label.place_forget()

    def folded(self, header: int) -> bool:
        return FOLDED_TAG in self.viewer.tag_names(f'{header + 1}.0')

    def toggle(self, header: int) -> None:
        '''Folds the section of the header line, or unfolds it if folded; the cursor
        moves out of the lines it hides.'''
        viewer = self.viewer
        (first, last) = self.folds[header]
        (start, end) = (f'{first}.0', f'{last + 1}.0')
        if self.folded(header):
            viewer.tag_remove(FOLDED_TAG, start, end)
        else:
            viewer.tag_add(FOLDED_TAG, start, end)
            if FOLDED_TAG in viewer.tag_names('insert'):
                viewer.mark_set('insert', f'{header}.end')
        viewer.gutter.schedule()
