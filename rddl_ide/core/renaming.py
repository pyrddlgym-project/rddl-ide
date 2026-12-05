'''Renames a symbol of RDDL (a pvariable, type, object, enum value or ?variable) in the
domain and instance, using the tokens of pyRDDLGym's lexer, so that only real
identifiers change, and not comments or longer names that contain the symbol.'''
from typing import List, Optional, Tuple

from rddl_ide.core.codearea import RDDL_AGGREGATIONS, RDDL_FUNCTIONS

NAME_TOKENS = ('IDENT', 'VAR', 'ENUM_VAL')

# names the lexer reads as identifiers, but that are functions of RDDL, e.g. exp or sum
BUILTINS = set(RDDL_FUNCTIONS + RDDL_AGGREGATIONS +
               ('det', 'inverse', 'pinverse', 'cholesky', 'row', 'col'))

Span = Tuple[int, int]


def _names(text: str) -> List[Tuple[int, str]]:
    '''The (offset, name) of the identifiers, ?variables and @values of the text.'''
    from pyRDDLGym.core.parser.parser import RDDLlex
    lexer = RDDLlex()
    lexer.build()
    lexer.input(text)
    return [(token.lexpos, token.value) for token in lexer() if token.type in NAME_TOKENS]


def symbol(name: str) -> str:
    '''The symbol a name refers to: x' is the next state of x, and @o1 is object o1.'''
    return name.rstrip("'").lstrip('@')


def symbol_at(text: str, offset: int) -> Optional[str]:
    '''The symbol at the offset, or ending there (as when the cursor is after it), else
    None, e.g. on a comment, keyword or built-in function.'''
    for (start, name) in _names(text):
        if start <= offset <= start + len(name):
            found = symbol(name)
            return None if found in BUILTINS else found
    return None


def occurrences(text: str, old: str) -> List[Span]:
    '''The (start, end) of each occurrence of the symbol, without its ' or @.'''
    spans = []
    for (start, name) in _names(text):
        if symbol(name) == old:
            start += name.startswith('@')
            spans.append((start, start + len(old)))
    return spans


def check_name(texts: Tuple[str, ...], old: str, new: str) -> Optional[str]:
    '''Why the symbol cannot be renamed to the new name, or None if it can.'''
    names = _names(new)
    if len(names) != 1 or names[0] != (0, new) or symbol(new) != new or \
            new.startswith('?') != old.startswith('?'):
        kind = 'a ?variable' if old.startswith('?') else 'an identifier'
        return f'{new} is not {kind} of RDDL'
    if new in BUILTINS:
        return f'{new} is a built-in function of RDDL'
    if new != old and any(symbol(name) == new for text in texts for (_, name) in _names(text)):
        return f'{new} is already used'
    return None


def rename(text: str, old: str, new: str) -> Tuple[str, List[Span]]:
    '''The text with the symbol renamed, and the spans of the old name it replaced.'''
    spans = occurrences(text, old)
    for (start, end) in reversed(spans):
        text = text[:start] + new + text[end:]
    return (text, spans)


def moved(offset: int, spans: List[Span], old: str, new: str) -> int:
    '''Where the offset is after the spans of the old name are replaced by the new.'''
    shift = len(new) - len(old)
    for (i, (start, end)) in enumerate(spans):
        if offset < end:
            return offset + i * shift if offset <= start else \
                start + i * shift + min(offset - start, len(new))
    return offset + len(spans) * shift
