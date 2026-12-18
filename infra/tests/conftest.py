import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Template

from app import build


@pytest.fixture(scope="session")
def stacks():
    # Skip asset bundling (uv layer build) in tests: assertions only need templates.
    app = cdk.App(context={"stage": "dev", "aws:cdk:bundling-stacks": []})
    return build(app)


@pytest.fixture(scope="session")
def templates(stacks):
    return {name: Template.from_stack(stack) for name, stack in stacks.items()}
