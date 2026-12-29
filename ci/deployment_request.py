"""Read and validate the two immutable app images for one deployment."""
import re
import sys
from pathlib import Path

CONFIG_DIR = Path("servers/host001.turnie.re")
PROJECTS = {"beta": "turniere-beta", "production": "turniere"}
COMPONENTS = ("backend", "frontend")


def validate_images(images):
    if len(images) != len(COMPONENTS):
        raise ValueError("Exactly two image references are required")
    for component, image in zip(COMPONENTS, images):
        if not re.fullmatch(rf"ghcr\.io/malaber/turniere-{component}@sha256:[0-9a-f]{{64}}", image):
            raise ValueError(f"{component} requires its GHCR SHA-256 digest reference")
    return images


def load_images(environment):
    lines = (CONFIG_DIR / PROJECTS[environment] / "config.env").read_text().splitlines()
    images = []
    for component in COMPONENTS:
        prefix = f"TURNIERE_{component.upper()}_IMAGE="
        matches = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
        if len(matches) != 1:
            raise ValueError(f"Expected one {component} image pin")
        images.append(matches[0])
    return validate_images(images)


if __name__ == "__main__":
    print("\n".join(load_images(sys.argv[1])))
