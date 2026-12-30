"""Post-definition class patches and their effect on method resolution (issue #314)."""

import ast

import pytest

from app.analyzers.call_graph import CallGraph
from app.analyzers.function_index import FunctionIndex

CLASSES = """
class Base:
    def work(self):
        return 1

class Child(Base):
    pass

class Other:
    def work(self):
        return 2

def replacement(self):
    return 3
"""


def work_sites(code):
    tree = ast.parse(CLASSES + code)
    before = ast.dump(tree)
    graph = CallGraph(FunctionIndex.from_ast(tree))
    assert ast.dump(tree) == before
    return [s for s in graph.call_sites if s.callee_name == "work"]


def resolved(code):
    return [s.is_resolved for s in work_sites(code)]


@pytest.mark.parametrize(
    "patch",
    [
        "Base.work = replacement",
        "Base.work = Other.work",
        "del Base.work",
        "Alias = Base\nAlias.work = replacement",
        "First = Base\nSecond = First\nSecond.work = replacement",
        "setattr(Base, 'work', replacement)",
        "setattr(Base, name, replacement)",
        "delattr(Base, name)",
        "Alias = Base\nsetattr(Alias, 'work', replacement)",
        "type.__setattr__(Base, 'work', replacement)",
    ],
)
@pytest.mark.parametrize("receiver", ["Base", "Child"])
def test_patched_method_is_not_resolved_for_the_class_or_its_subclass(patch, receiver):
    code = f"{patch}\ndef go(value: {receiver}):\n    value.work()\n"

    assert resolved(code) == [False]


def test_computed_patch_also_covers_super():
    code = """
setattr(Base, name, replacement)

class Grandchild(Base):
    def run(self):
        return super().work()
"""

    assert resolved(code) == [False]


@pytest.mark.parametrize(
    "patch",
    ["setattr(Other, name, replacement)", "setattr(unknown, name, 1)", "Other.extra = replacement"],
)
def test_write_to_something_else_leaves_base_resolved(patch):
    code = f"{patch}\ndef go(value: Base):\n    value.work()\n"

    assert resolved(code) == [True]


def test_call_written_before_the_patch_is_also_unresolved():
    code = """
def go(value: Base):
    value.work()

Base.work = replacement
"""

    assert resolved(code) == [False]
