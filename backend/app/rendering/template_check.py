"""Whether a template only shows a personal text, or decides something by it.

A send builds a mail once with placeholders and fills it in per person
(`shared_mail.py`). That is only right for a template that shows the text: one
that compares it, measures it or changes it would have to see the real value.
No test value can prove the absence of such a condition, so the template's
structure is read instead, with Jinja's own parser (task-452).
"""
from functools import lru_cache

from jinja2 import Environment, nodes

# Private-use characters around a number: nothing escapes or formats them.
OPEN, CLOSE = "\ue000", "\ue001"
#: These treat every text alike; whether the result can be filled in is what
#: the proof in `shared_mail.py` finds out.
_ALIKE_FILTERS = frozenset({"safe", "e", "escape"})
_ALIKE_TESTS = frozenset({"defined", "undefined", "none"})


class DecidesByPersonalText(Exception):
    """This mail has to be built with the person's real texts."""


def require_only_shown(source: str, values: dict) -> None:
    """Called for every template with the values it is about to get. Only a
    placeholder makes it look, so a mail built for one person passes."""
    personal = frozenset(name for name, value in values.items() if _holds_place(value))
    if personal and not _only_shown(source, personal):
        raise DecidesByPersonalText


def _holds_place(value) -> bool:
    if isinstance(value, str):
        return OPEN in value
    return isinstance(value, dict) and any(_holds_place(v) for v in value.values())


@lru_cache(maxsize=1024)
def _only_shown(source: str, personal: frozenset) -> bool:
    # Parsed, never rendered: autoescaping has nothing to protect here.
    tree = Environment().parse(source)  # noqa: S701
    names = set(personal)

    def reads(node) -> bool:
        return any(name.name in names for name in _names(node))

    def alike(node) -> bool:
        """An expression that comes out the same for every text that is not empty."""
        if not reads(node) or isinstance(node, nodes.Name):
            return True
        if isinstance(node, nodes.Getattr):
            return alike(node.node)
        if isinstance(node, nodes.Getitem):     # side["headline"], never name[0]
            return isinstance(node.arg, nodes.Const) and isinstance(node.arg.value, str) and alike(node.node)
        if isinstance(node, (nodes.And, nodes.Or)):
            return alike(node.left) and alike(node.right)
        if isinstance(node, nodes.Not):
            return alike(node.node)
        if isinstance(node, nodes.CondExpr):
            return all(part is None or alike(part) for part in (node.test, node.expr1, node.expr2))
        if isinstance(node, nodes.Filter):
            return node.name in _ALIKE_FILTERS and node.node is not None and alike(node.node)
        if isinstance(node, nodes.Test):
            return node.name in _ALIKE_TESTS and alike(node.node)
        return False

    # A personal text under another name (`{% set %}`, `{% with %}`) stays one.
    # In the order they are written, which is the order they run in; one kept
    # in a namespace, which could outlive a round of a loop, is refused below.
    for node in tree.find_all((nodes.Assign, nodes.With)):
        pairs = [(node.target, node.node)] if isinstance(node, nodes.Assign) else zip(node.targets, node.values)
        for target, value in pairs:
            if reads(value):
                names.update(name.name for name in _names(target))

    # A loop goes through the text letter by letter. What a block or a macro
    # does with one is not followed: such a mail is built per person.
    if any(reads(loop.iter) for loop in tree.find_all(nodes.For)):
        return False
    if any(tree.find_all((nodes.AssignBlock, nodes.FilterBlock, nodes.Macro, nodes.CallBlock))):
        return False

    def checked(node) -> bool:
        return all(alike(child) if isinstance(child, nodes.Expr) else checked(child)
                   for child in node.iter_child_nodes())

    return checked(tree)


def _names(node):
    """Every name in it, `{% set space.text = … %}` counting for all of `space`."""
    kinds = (nodes.Name, nodes.NSRef)
    return ([node] if isinstance(node, kinds) else []) + list(node.find_all(kinds))
