import ast
import copy
import subprocess
from typing import Any


def facts() -> dict[str, Any]:
    return {
        "self.platform()": "ethene",
        "self.chosen_observer()": None,
        "hasattr(self.inline, 'register_bot_update_handler')": False,
        "hasattr(self.inline, 'unregister_bot_update_handler')": False,
        "hasattr(self.inline.bot, 'edit_message')": False,
        "hasattr(event, 'builder')": False,
        "'text' in saved": False,
    }


def constant(node: ast.AST | None) -> bool:
    return isinstance(node, ast.Constant) or (
        isinstance(node, ast.Tuple) and all(isinstance(item, ast.Constant) for item in node.elts)
    )


def functions(body: list[ast.stmt]) -> list[Any]:
    return [node for node in body if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)]


def classes(tree: ast.Module) -> dict[str, ast.ClassDef]:
    return {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}


class Fold(ast.NodeTransformer):
    def __init__(self, echoes: dict[str, int | None]) -> None:
        self.facts = facts()
        self.echoes = echoes

    def visit_Call(self, node: ast.Call) -> ast.AST:
        self.generic_visit(node)
        source = ast.unparse(node)
        if source in self.facts:
            return ast.Constant(self.facts[source])
        if isinstance(node.func, ast.Attribute) and ast.unparse(node.func.value) == "self":
            if node.func.attr in self.echoes:
                index = self.echoes[node.func.attr]
                return ast.Constant(None) if index is None else node.args[index]
            if node.func.attr == "tl":
                return ast.parse(f"importlib.import_module({'ataraxiatl.' + node.args[1].value!r})", mode="eval").body
        if ast.unparse(node.func) == "utils.escape_html":
            node.func = ast.Name("escape_html", ast.Load())
        keywords = []
        for keyword in node.keywords:
            if keyword.arg is None and isinstance(keyword.value, ast.Dict):
                pairs = zip(keyword.value.keys, keyword.value.values, strict=True)
                keywords += [ast.keyword(key.value, value) for key, value in pairs]
            else:
                keywords.append(keyword)
        node.keywords = keywords
        return node

    def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
        self.generic_visit(node)
        return ast.Name("escape_html", ast.Load()) if ast.unparse(node) == "utils.escape_html" else node

    def visit_Await(self, node: ast.Await) -> ast.AST:
        self.generic_visit(node)
        return node if isinstance(node.value, ast.Call | ast.Attribute | ast.Name) else node.value

    def visit_Compare(self, node: ast.Compare) -> ast.AST:
        self.generic_visit(node)
        if ast.unparse(node) in self.facts:
            return ast.Constant(self.facts[ast.unparse(node)])
        if not all(constant(item) for item in (node.left, *node.comparators)):
            return node
        left, right, test = ast.literal_eval(node.left), ast.literal_eval(node.comparators[0]), node.ops[0]
        known = {
            ast.Eq: lambda: left == right,
            ast.NotEq: lambda: left != right,
            ast.In: lambda: left in right,
            ast.NotIn: lambda: left not in right,
            ast.Is: lambda: left is right,
            ast.IsNot: lambda: left is not right,
        }
        return ast.Constant(known[type(test)]())

    def visit_UnaryOp(self, node: ast.UnaryOp) -> ast.AST:
        self.generic_visit(node)
        if isinstance(node.op, ast.Not) and constant(node.operand):
            return ast.Constant(not ast.literal_eval(node.operand))
        return node

    def visit_BoolOp(self, node: ast.BoolOp) -> ast.AST:
        self.generic_visit(node)
        stop = isinstance(node.op, ast.Or)
        values: list[ast.expr] = []
        for value in node.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, bool):
                if value.value is stop:
                    values.append(value)
                    break
                continue
            values.append(value)
        if isinstance(values[0] if values else None, ast.Constant) or not values:
            return values[0] if values else ast.Constant(not stop)
        node.values = values
        return node if len(values) > 1 else values[0]

    def visit_IfExp(self, node: ast.IfExp) -> ast.AST:
        self.generic_visit(node)
        return (node.body if node.test.value else node.orelse) if isinstance(node.test, ast.Constant) else node

    def visit_If(self, node: ast.If) -> Any:
        self.generic_visit(node)
        if isinstance(node.test, ast.Constant):
            return node.body if node.test.value else node.orelse
        return node

    def visit_Expr(self, node: ast.Expr) -> ast.AST | None:
        self.generic_visit(node)
        idle = isinstance(node.value, ast.Constant) and not isinstance(node.value.value, str)
        return None if idle or isinstance(node.value, ast.Name) else node

    def cut(self, node: Any) -> Any:
        for index, item in enumerate(node.body):
            if isinstance(item, ast.Return | ast.Raise | ast.Continue | ast.Break):
                node.body = node.body[: index + 1]
                break
        if isinstance(node, ast.For) and isinstance(node.body[-1], ast.Continue) and len(node.body) > 1:
            node.body.pop()
        return node

    def visit_For(self, node: ast.For) -> ast.AST:
        self.generic_visit(node)
        return self.cut(node)

    def function(self, node: Any) -> Any:
        self.generic_visit(node)
        self.cut(node)
        if len(node.body) > 1 and isinstance(node.body[-1], ast.Return) and node.body[-1].value is None:
            node.body.pop()
        for item in list(node.body):
            if not isinstance(item, ast.Assign) or not isinstance(item.value, ast.Constant):
                continue
            name = ast.unparse(item.targets[0])
            stores = [
                other
                for other in ast.walk(node)
                if isinstance(other, ast.Name) and other.id == name and isinstance(other.ctx, ast.Store)
            ]
            if item.value.value is None and len(stores) == 1:
                node.body.remove(item)
                node = Replace(name, item.value).visit(node)
                return self.function(node)
        node.body = node.body or [ast.Return(ast.Constant(None))]
        return node

    visit_FunctionDef = visit_AsyncFunctionDef = function


class Replace(ast.NodeTransformer):
    def __init__(self, name: str, value: ast.expr) -> None:
        self.name = name
        self.value = value

    def visit_Name(self, node: ast.Name) -> ast.AST:
        return copy.deepcopy(self.value) if node.id == self.name else node


def echoes(tree: ast.Module) -> dict[str, int | None]:
    found: dict[str, int | None] = {}
    for cls in classes(tree).values():
        for method in functions(cls.body):
            if len(method.body) != 1 or not isinstance(method.body[0], ast.Return) or method.decorator_list:
                continue
            value = method.body[0].value
            names = [item.arg for item in method.args.args[1:]]
            if isinstance(value, ast.Constant) and value.value is None:
                found[method.name] = None
            elif isinstance(value, ast.Name) and value.id in names:
                found[method.name] = names.index(value.id)
    return found


def used(tree: ast.AST) -> set[str]:
    return {
        node.attr if isinstance(node, ast.Attribute) else node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute | ast.Name) and isinstance(node.ctx, ast.Load)
    }


def shake(tree: ast.Module, entry: str) -> None:
    while True:
        before = ast.dump(tree)
        known = classes(tree)
        names = used(tree) | {entry}
        for cls in known.values():
            if cls.name == entry or cls.name == "Settings":
                continue
            cls.body = [
                node
                for node in cls.body
                if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
                or node.name in names
                or node.name.startswith("__")
            ]
            for method in functions(cls.body):
                method.body = [
                    node
                    for node in method.body
                    if not (
                        isinstance(node, ast.Assign)
                        and isinstance(node.targets[0], ast.Attribute)
                        and node.targets[0].attr not in names
                        and isinstance(node.value, ast.Call)
                        and ast.unparse(node.value.func).startswith("FHeta")
                    )
                ]
        body = []
        for node in tree.body:
            if isinstance(node, ast.Import | ast.ImportFrom):
                node.names = [item for item in node.names if (item.asname or item.name).split(".")[0] in names]
                if not node.names:
                    continue
            elif isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) and node.name not in names:
                continue
            body.append(node)
        tree.body = body
        if ast.dump(tree) == before:
            return


def texts(main: ast.ClassDef) -> ast.expr:
    tables = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in main.body
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict)
    }
    docs = {
        method.name: {"en": ast.get_docstring(method)}
        | {item.arg.removesuffix("_doc"): item.value.value for call in method.decorator_list for item in call.keywords}
        for method in functions(main.body)
        if method.name in ("fheta", "fhetacmd")
    }
    return ast.parse(
        repr(
            {
                lang: {
                    "_cls_doc": ast.get_docstring(main) if lang == "en" else tables[f"strings_{lang}"]["_cls_doc"],
                    "_cmd_doc_fheta": docs["fhetacmd"].get(lang, docs["fhetacmd"]["en"]),
                    "_ihandle_doc_fheta": docs["fheta"].get(lang, docs["fheta"]["en"]),
                }
                for lang in ("en", "ru", "ua", "kz", "uz", "fr", "de", "jp")
            }
        ),
        mode="eval",
    ).body


def slim(source: str) -> str:
    tree = ast.parse(source)
    known = classes(tree)
    main, adapter = known["FHeta"], known["FHetaEthene"]
    factory = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "ethene")
    settings, module = (node for node in factory.body if isinstance(node, ast.ClassDef))
    for node in module.body:
        if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "strings":
            node.value = texts(main)
    module.bases = [ast.parse("api.Module", mode="eval").body]
    own = {method.name for method in functions(adapter.body)} - {"__init__"}
    main.body = [
        node
        for node in main.body
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) or node.name not in own
    ]
    for method in functions(main.body):
        if method.name in ("fheta", "fhetacmd"):
            method.decorator_list = []
            method.body.pop(0)
    main.bases, main.decorator_list = [], []
    main.body.pop(0)
    adapter.bases = [ast.Name("FHeta", ast.Load())]
    imports = [node for node in tree.body if isinstance(node, ast.Import | ast.ImportFrom)]
    version = next(
        node for node in tree.body if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "__version__"
    )
    helpers = ast.parse(
        "from ataraxia import api\n"
        "from ataraxia.api import utils\n"
        "def escape_html(text: Any) -> str:\n    return html.escape(str(text))\n"
    ).body
    parts = [known[name] for name in ("FHetaAPI", "FHetaSign", "FHetaUI")]
    tree.body = [*imports, *helpers[:2], version, helpers[2], *parts, main, adapter, settings, module]
    for node in ast.walk(module):
        if isinstance(node, ast.Call) and ast.unparse(node.func).startswith("type("):
            node.func = ast.Name("FHetaEthene", ast.Load())
    while True:
        before = ast.dump(tree)
        tree = Fold(echoes(tree)).visit(tree)
        shake(tree, module.name)
        if ast.dump(tree) == before:
            break
    code = ast.unparse(ast.fix_missing_locations(tree))
    command = ["ruff", "format", "--line-length", "120", "-"]
    return subprocess.run(command, input=code, capture_output=True, text=True, check=True).stdout
