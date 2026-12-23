"""Pin one reviewed remote stack. No SSH, commits or deployment here."""
from pathlib import Path
import re

CONFIGS = {
    "beta": Path("servers/host001.turnie.re/turniere-beta/config.env"),
    "production": Path("servers/host001.turnie.re/turniere/config.env"),
}
REGISTRIES = {
    "ghcr": "ghcr.io/malaber/turniere-{component}:sha-{sha}",
    "gitlab": "registry.gitlab.com/turniere/turniere-{component}/production/commits:{sha}",
}


def pin_images(environment, backend, frontend, registry="ghcr", root=Path(".")):
    if environment not in CONFIGS or registry not in REGISTRIES:
        raise ValueError("Unknown environment or registry")
    path = root / CONFIGS[environment]
    original = updated = path.read_text()
    for component, sha in (("backend", backend), ("frontend", frontend)):
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError(f"Expected full published {component} commit SHA")
        key = f"TURNIERE_{component.upper()}_IMAGE"
        image = REGISTRIES[registry].format(component=component, sha=sha)
        updated, count = re.subn(rf"^{key}=.*$", f"{key}={image}", updated, flags=re.MULTILINE)
        if count != 1:
            raise ValueError(f"Expected exactly one {key} in {path}")
    if updated != original:
        path.write_text(updated)
