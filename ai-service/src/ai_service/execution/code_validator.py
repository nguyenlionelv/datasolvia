import ast
from pathlib import PurePosixPath


MAX_CODE_BYTES = 100_000
MAX_AST_NODES = 10_000
FileRule = tuple[int, tuple[str, ...], bool]

ALLOWED_MODULES = {
    "collections", "datetime", "decimal", "fractions", "functools",
    "itertools", "json", "math", "re", "statistics",
    "numpy", "numpy.linalg", "numpy.random", "pandas",
    "scipy", "scipy.stats", "scipy.sparse", "scipy.optimize",
    "sklearn", "sklearn.base", "sklearn.compose", "sklearn.ensemble",
    "sklearn.feature_selection", "sklearn.impute", "sklearn.linear_model",
    "sklearn.metrics", "sklearn.model_selection", "sklearn.pipeline",
    "sklearn.preprocessing", "sklearn.svm", "sklearn.tree",
    "plotly", "plotly.express", "plotly.graph_objects", "plotly.io",
    "joblib",
}

FORBIDDEN_NAMES = {
    "eval", "exec", "compile", "__import__", "breakpoint", "input",
    "globals", "locals", "vars", "dir", "getattr", "setattr", "delattr",
    "os", "sys", "subprocess", "builtins", "importlib", "ctypes", "ctypeslib",
    "system", "popen", "Popen", "load_library", "query",
    "read_pickle", "read_sql", "read_sql_query", "read_sql_table",
    "read_html", "read_xml", "to_sql", "to_pickle", "write_html", "to_html",
}

# Mỗi thao tác có vị trí tham số đường dẫn, tên keyword và quyền ghi tương ứng
FILE_CALLS = {
    "open": (0, ("file",), False),
    "read_csv": (0, ("filepath_or_buffer",), False),
    "read_parquet": (0, ("path",), False),
    "read_json": (0, ("path_or_buf",), False),
    "loadtxt": (0, ("fname",), False),
    "genfromtxt": (0, ("fname",), False),
    "fromfile": (0, ("file",), False),
    "tofile": (0, ("fid",), True),
    "to_csv": (0, ("path_or_buf",), True),
    "to_parquet": (0, ("path",), True),
    "to_json": (0, ("path_or_buf",), True),
    "write_image": (0, ("file",), True),
    "write_json": (0, ("file",), True),
    "save": (0, ("file",), True),
    "savez": (0, ("file",), True),
    "savez_compressed": (0, ("file",), True),
    "savetxt": (0, ("fname",), True),
    "dump": (0, ("file", "filename"), True),
    "numpy.load": (0, ("file",), False),
    "joblib.dump": (1, ("filename",), True),
}


def _call_name(node: ast.AST, imports: dict[str, str]) -> str:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(imports.get(node.id, node.id))
    return ".".join(reversed(parts))


def _file_spec(name: str) -> FileRule | None:
    # json.load/dump làm việc với file handle đã được mở, không nhận tên file
    if name in {"json.load", "json.dump"}:
        return None
    return FILE_CALLS.get(name) or FILE_CALLS.get(name.rsplit(".", 1)[-1])


def _imports(nodes: list[ast.AST]) -> dict[str, str]:
    imports = {}
    for node in nodes:
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(node, ast.ImportFrom):
            if node.level or node.module not in ALLOWED_MODULES:
                raise ValueError("Chỉ được import module DS đã cho phép.")

        for alias in node.names:
            if any(
                part == "*" or part in FORBIDDEN_NAMES or part.startswith("_")
                for part in alias.name.split(".")
            ):
                raise ValueError("Không được import thành phần bị cấm hoặc nội bộ.")
            if isinstance(node, ast.Import):
                if alias.name not in ALLOWED_MODULES:
                    raise ValueError("Chỉ được import module DS đã cho phép.")
                name = alias.asname or alias.name.split(".")[0]
                qualified = alias.name if alias.asname else alias.name.split(".")[0]
            else:
                name = alias.asname or alias.name
                qualified = f"{node.module}.{alias.name}"

            if name in imports and imports[name] != qualified:
                raise ValueError("Không được dùng cùng alias cho nhiều import.")
            imports[name] = qualified
    return imports


def _argument(
    call: ast.Call,
    index: int,
    keywords: tuple[str, ...],
) -> ast.expr | None:
    if len(call.args) > index:
        return call.args[index]
    return next(
        (item.value for item in call.keywords if item.arg in keywords),
        None,
    )


def _literal_string(node: ast.expr | None) -> str:
    if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
        raise ValueError("Đường dẫn và chế độ mở file phải là chuỗi cố định.")
    return node.value


def _check_file_call(call: ast.Call, name: str, spec: FileRule) -> None:
    forbidden_keywords = {None, "opener"} if name == "open" else {None}
    if any(item.arg in forbidden_keywords for item in call.keywords):
        raise ValueError("Lệnh file không được dùng **kwargs động hoặc opener riêng.")

    index, keywords, writing = spec
    path_node = _argument(call, index, keywords)
    method = name.rsplit(".", 1)[-1]
    if method in {"to_csv", "to_json"} and (
        path_node is None
        or isinstance(path_node, ast.Constant) and path_node.value is None
    ):
        return

    value = _literal_string(path_node)
    if name == "open":
        mode_node = _argument(call, 1, ("mode",))
        mode = "r" if mode_node is None else _literal_string(mode_node)
        writing = any(flag in mode for flag in "wax+")

    path = PurePosixPath(value)
    roots = {"output"} if writing else {"input", "output"}
    if (
        not path.is_absolute()
        or ".." in path.parts
        or "\\" in value
        or "\x00" in value
        or len(path.parts) < 2
        or path.parts[1] not in roots
    ):
        raise ValueError("Chỉ được đọc trong /input, /output và ghi trong /output.")

    if name == "numpy.load":
        allow_pickle = _argument(call, 2, ("allow_pickle",))
        if allow_pickle is not None and not (
            isinstance(allow_pickle, ast.Constant) and allow_pickle.value is False
        ):
            raise ValueError("numpy.load không được bật allow_pickle.")


def _check_name(node: ast.AST, imports: dict[str, str]) -> None:
    if isinstance(node, ast.Name):
        name = node.id
        forbidden = name in imports and isinstance(node.ctx, (ast.Store, ast.Del))
    elif isinstance(node, ast.Attribute):
        name = node.attr
        forbidden = name.startswith("_")
    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.arg)):
        name = node.arg if isinstance(node, ast.arg) else node.name
        forbidden = name in imports
    else:
        return

    if forbidden or name.startswith("__") or name in FORBIDDEN_NAMES:
        raise ValueError("Tên không được che import, truy cập nội bộ hoặc gọi thao tác bị cấm.")


def _check_file_reference(
    node: ast.Name | ast.Attribute,
    parent: ast.AST | None,
    imports: dict[str, str],
) -> None:
    if isinstance(node, ast.Name) and node.id not in imports and node.id != "open":
        return

    qualified = _call_name(node, imports)
    spec = _file_spec(qualified)
    member = qualified.rsplit(".", 1)[-1]
    if qualified == "joblib.load" or (
        member.startswith(("read_", "write_")) and spec is None
    ):
        raise ValueError("Thao tác đọc/ghi file này không được phép.")
    if spec is None:
        return
    if not isinstance(parent, ast.Call) or parent.func is not node:
        raise ValueError("Không được đặt alias hoặc truyền tiếp hàm đọc/ghi file.")
    _check_file_call(parent, qualified, spec)


def validate_code(code: str) -> None:
    if not code.strip() or len(code.encode("utf-8")) > MAX_CODE_BYTES:
        raise ValueError("Code phải khác rỗng và không vượt quá 100 KB.")

    try:
        tree = ast.parse(code, filename="<sandbox>", mode="exec")
        nodes = list(ast.walk(tree))
        if len(nodes) > MAX_AST_NODES:
            raise ValueError("Code có quá nhiều thành phần AST.")
        # compile chỉ kiểm tra cú pháp và ngữ cảnh, không thực thi code
        compile(tree, "<sandbox>", "exec", dont_inherit=True)
    except (SyntaxError, RecursionError) as error:
        raise ValueError("Code sai cú pháp hoặc lồng quá sâu.") from error

    imports = _imports(nodes)
    parents = {
        child: parent
        for parent in nodes
        for child in ast.iter_child_nodes(parent)
    }
    for node in nodes:
        _check_name(node, imports)
        if isinstance(node, (ast.Name, ast.Attribute)):
            _check_file_reference(node, parents.get(node), imports)
