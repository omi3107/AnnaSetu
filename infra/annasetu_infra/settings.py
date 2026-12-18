"""Deployment settings: region, stage and per-stage choices."""

from dataclasses import dataclass

from aws_cdk import RemovalPolicy

REGION = "ap-south-1"  # all data stays in India (D63)
STAGES = ("dev", "demo")  # prod: Designed


@dataclass(frozen=True)
class Settings:
    stage: str

    def __post_init__(self) -> None:
        if self.stage not in STAGES:
            raise ValueError(f"Unknown stage {self.stage!r}; use one of {STAGES}")

    @property
    def prefix(self) -> str:
        """Stack name prefix, e.g. `AnnaSetu-dev`."""
        return f"AnnaSetu-{self.stage}"

    @property
    def keep_data(self) -> bool:
        """Demo data survives `cdk destroy`; dev data does not."""
        return self.stage != "dev"

    @property
    def removal_policy(self) -> RemovalPolicy:
        return RemovalPolicy.RETAIN if self.keep_data else RemovalPolicy.DESTROY
