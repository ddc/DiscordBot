import pytest
import shutil
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_FILES = ("docker-compose.yml", "docker-compose-localdb.yml")
IMAGE_NAME = "discordbot-docker-test"
DOCKER = shutil.which("docker") or "docker"


@pytest.fixture(scope="session")
def project_root():
    return PROJECT_ROOT


@pytest.fixture(scope="session", params=COMPOSE_FILES)
def compose_file(request):
    return request.param


@pytest.fixture(scope="session")
def image_name():
    return IMAGE_NAME


@pytest.fixture(scope="session")
def docker_build(project_root, image_name):
    """Build the python-base stage once per session."""
    result = subprocess.run(
        [DOCKER, "build", "--target", "python-base", "-t", image_name, "."],
        cwd=project_root,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, f"Docker build failed:\n{result.stderr}"
    yield image_name
    subprocess.run([DOCKER, "rmi", "-f", image_name], capture_output=True)


@pytest.fixture(scope="session")
def docker_build_final(project_root, image_name):
    """Build the final stage once per session."""
    tag = f"{image_name}-final"
    result = subprocess.run(
        [DOCKER, "build", "--target", "final", "-t", tag, "."],
        cwd=project_root,
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert result.returncode == 0, f"Docker build failed:\n{result.stderr}"
    yield tag
    subprocess.run([DOCKER, "rmi", "-f", tag], capture_output=True)


def pytest_collection_modifyitems(config, items):
    if not shutil.which("docker"):
        skip_docker = pytest.mark.skip(reason="docker not available")
        for item in items:
            if "docker" in item.keywords:
                item.add_marker(skip_docker)
