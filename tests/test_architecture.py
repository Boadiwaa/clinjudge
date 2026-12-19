"""The core is study-independent: nothing in clinjudge.core imports a study or the web app."""
import ast
from pathlib import Path

CORE = Path(__file__).resolve().parents[1] / "src" / "clinjudge" / "core"


def imports(path: Path) -> list[str]:
    out = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom):
            out.append("." * node.level + (node.module or ""))
        elif isinstance(node, ast.Import):
            out += [a.name for a in node.names]
    return out


def test_core_never_imports_a_study_or_the_app():
    bad = []
    for f in sorted(CORE.glob("*.py")):
        for name in imports(f):
            if name.startswith(("..studies", "..app", "clinjudge.studies", "clinjudge.app")):
                bad.append(f"{f.name}: {name}")
    assert not bad, bad
