"""Shared Lambda building blocks: backend code asset, dependency layer, function factory.

Each `PythonHandler` is its own Lambda with its own IAM role; callers grant only
what that handler needs (least privilege).
"""

import shutil
import subprocess
import tempfile
from pathlib import Path

import jsii
from aws_cdk import BundlingOptions, DockerImage, Duration, ILocalBundling
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from constructs import Construct

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
BACKEND_SRC = BACKEND_DIR / "src"

RUNTIME = lambda_.Runtime.PYTHON_3_12
ARCHITECTURE = lambda_.Architecture.ARM_64
_WHEEL_PLATFORM = "aarch64-manylinux2014"


@jsii.implements(ILocalBundling)
class _UvLayerBundling:
    """Builds the dependency layer with `uv` on this machine (no Docker needed).

    Exports the backend's locked runtime deps and installs Linux ARM64 wheels into
    `<output>/python`, the folder Lambda adds to `sys.path` for layers.
    """

    def try_bundle(self, output_dir: str, *, image, **_kwargs) -> bool:  # noqa: ARG002
        if shutil.which("uv") is None:
            return False
        with tempfile.TemporaryDirectory() as tmp:
            requirements = Path(tmp) / "requirements.txt"
            subprocess.run(
                [
                    "uv",
                    "export",
                    "--quiet",
                    "--frozen",
                    "--no-dev",
                    "--no-hashes",
                    "--no-emit-project",
                    "--output-file",
                    str(requirements),
                ],
                cwd=BACKEND_DIR,
                check=True,
            )
            subprocess.run(
                [
                    "uv",
                    "pip",
                    "install",
                    "--quiet",
                    "--requirement",
                    str(requirements),
                    "--target",
                    str(Path(output_dir) / "python"),
                    "--python-platform",
                    _WHEEL_PLATFORM,
                    "--python-version",
                    "3.12",
                    "--only-binary",
                    ":all:",
                ],
                check=True,
            )
        return True


def dependency_layer(scope: Construct, construct_id: str) -> lambda_.LayerVersion:
    """Third-party runtime deps of the backend (from `backend/uv.lock`)."""
    return lambda_.LayerVersion(
        scope,
        construct_id,
        code=lambda_.Code.from_asset(
            str(BACKEND_DIR),
            # Only the lock decides the layer content (and its asset hash).
            exclude=["**", "!pyproject.toml", "!uv.lock"],
            bundling=BundlingOptions(
                image=DockerImage.from_registry("unused-local-bundling-only"),
                local=_UvLayerBundling(),
                command=["false"],
            ),
        ),
        compatible_runtimes=[RUNTIME],
        compatible_architectures=[ARCHITECTURE],
        description="AnnaSetu backend runtime dependencies",
    )


def backend_code() -> lambda_.Code:
    """The `annasetu` package (domain, handlers, adapters, config)."""
    return lambda_.Code.from_asset(
        str(BACKEND_SRC),
        exclude=["**/__pycache__", "**/*.pyc", "*.egg-info"],
    )


class PythonHandler(lambda_.Function):
    """One backend handler = one Lambda + one IAM role, with shared defaults."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        handler: str,
        code: lambda_.Code,
        layer: lambda_.ILayerVersion,
        environment: dict[str, str] | None = None,
        timeout: Duration | None = None,
        memory_size: int = 256,
        description: str | None = None,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            runtime=RUNTIME,
            architecture=ARCHITECTURE,
            handler=handler,
            code=code,
            layers=[layer],
            environment=environment or {},
            timeout=timeout or Duration.seconds(10),
            memory_size=memory_size,
            tracing=lambda_.Tracing.ACTIVE,
            log_group=logs.LogGroup(
                scope,
                f"{construct_id}Logs",
                retention=logs.RetentionDays.ONE_MONTH,
            ),
            description=description,
        )
