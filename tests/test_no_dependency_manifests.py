"""Test AC-3: No dependency manifests created for hello_world.py."""

import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent

# Packaging files that would indicate hello_world.py was packaged
PACKAGING_MANIFESTS = [
    "setup.py",
    "pyproject.toml",
    "setup.cfg",
]


def test_no_packaging_manifests_in_project_root():
    """Verify no packaging files (setup.py, pyproject.toml, setup.cfg) exist."""
    found = [f for f in PACKAGING_MANIFESTS if (PROJECT_ROOT / f).exists()]
    assert found == [], (
        f"Packaging manifest(s) found in project root: {found}. "
        "AC-3 requires no dependency/packaging manifests for hello_world.py."
    )


def test_requirements_txt_does_not_reference_hello_world_deps():
    """If requirements.txt exists (pre-existing project file), verify it has
    no dependencies specific to hello_world.py. hello_world.py uses only
    builtins and should need zero third-party packages."""
    req_path = PROJECT_ROOT / "requirements.txt"
    if not req_path.exists():
        return  # No requirements.txt — AC-3 trivially satisfied

    # hello_world.py only uses print(), which is a builtin.
    # Verify that hello_world.py has no imports that would need entries
    # in requirements.txt.
    hw_path = PROJECT_ROOT / "hello_world.py"
    assert hw_path.exists(), "hello_world.py must exist"
    content = hw_path.read_text()
    assert "import" not in content, (
        "hello_world.py contains import statements — it should have no "
        "dependencies per AC-3."
    )
