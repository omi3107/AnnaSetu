"""domain/ is pure Python: it must import nothing from AWS (CLAUDE.md, D67).

Adapters wrap AWS calls; handlers wire adapters to the domain.
"""

import ast
from pathlib import Path

import annasetu.domain

BANNED = ("boto3", "botocore", "aioboto3", "aiobotocore", "moto", "aws_lambda_powertools")
DOMAIN_DIR = Path(annasetu.domain.__file__).parent


def aws_imports(source: str) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules = [node.module]
        else:
            continue
        found += [m for m in modules if m.split(".")[0] in BANNED]
    return found


def test_checker_catches_aws_imports():
    source = "import boto3\nfrom botocore.exceptions import ClientError\nimport json\n"
    assert aws_imports(source) == ["boto3", "botocore.exceptions"]


def test_domain_imports_nothing_from_aws():
    violations = {
        str(path.relative_to(DOMAIN_DIR)): found
        for path in DOMAIN_DIR.rglob("*.py")
        if (found := aws_imports(path.read_text(encoding="utf-8")))
    }
    assert violations == {}, f"AWS imports in domain/: {violations}"
