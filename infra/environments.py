"""Per-environment deployment config — the single source of truth for resource naming.

Every named AWS resource (stacks, tables, user pool, API, Lambda, ...) is named via
`Environment.resource_name("<base>")`, which yields `bsm-<base><suffix>` — e.g. `bsm-outlets-dev`.
Never hand-build a resource name with the stage in it inside a stack.

Pick the environment at synth/deploy time with `-c stage=<name>` (defaults to `dev` via cdk.json).
"""

from dataclasses import dataclass

APP_PREFIX = "bsm"


@dataclass(frozen=True)
class Environment:
    name: str
    suffix: str
    # RETAIN stateful resources (tables, user pool) on stack deletion instead of destroying them.
    retain_data: bool

    def resource_name(self, base: str) -> str:
        return f"{APP_PREFIX}-{base}{self.suffix}"


ENVIRONMENTS: dict[str, Environment] = {
    "dev": Environment(name="dev", suffix="-dev", retain_data=False),
    "staging": Environment(name="staging", suffix="-staging", retain_data=False),
    "prod": Environment(name="prod", suffix="-prod", retain_data=True),
}


def get_environment(name: str) -> Environment:
    try:
        return ENVIRONMENTS[name]
    except KeyError:
        raise ValueError(
            f"Unknown stage '{name}'. Expected one of: {', '.join(ENVIRONMENTS)}"
        ) from None
