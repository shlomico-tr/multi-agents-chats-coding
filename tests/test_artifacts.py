"""Tests for CHK-011: ArtifactManager — file-based artifact storage."""

import pytest

from app.core.artifacts import ArtifactManager
from app.core.models import ArtifactType, WorkflowRun
from app.core.storage import SQLiteStorage


@pytest.fixture
def storage(tmp_path):
    s = SQLiteStorage(str(tmp_path / "test.db"))
    yield s
    s.close()


@pytest.fixture
def wf_id(storage):
    wf = WorkflowRun(title="test", description="test")
    storage.save_workflow(wf)
    return wf.id


@pytest.fixture
def manager(storage, tmp_path):
    return ArtifactManager(storage, base_dir=str(tmp_path / "artifacts"))


class TestArtifactManager:
    def test_save_and_read(self, manager, wf_id):
        record = manager.save_artifact(wf_id, ArtifactType.SPEC, "# Spec\nHello")
        assert record.workflow_id == wf_id
        assert record.artifact_type == ArtifactType.SPEC
        assert record.version == 1

        content = manager.read_artifact(wf_id, ArtifactType.SPEC)
        assert content == "# Spec\nHello"

    def test_read_nonexistent(self, manager, wf_id):
        assert manager.read_artifact(wf_id, ArtifactType.SPEC) is None

    def test_get_artifact_path(self, manager, wf_id, tmp_path):
        path = manager.get_artifact_path(wf_id, ArtifactType.PLAN)
        assert path.endswith(f"{wf_id}/plan.md")

    def test_update_increments_version(self, manager, wf_id):
        manager.save_artifact(wf_id, ArtifactType.SPEC, "v1")
        record = manager.update_artifact(wf_id, ArtifactType.SPEC, "v2")
        assert record.version == 2

        content = manager.read_artifact(wf_id, ArtifactType.SPEC)
        assert content == "v2"

    def test_update_nonexistent_raises(self, manager, wf_id):
        with pytest.raises(FileNotFoundError):
            manager.update_artifact(wf_id, ArtifactType.SPEC, "content")

    def test_save_creates_directory(self, manager, wf_id, tmp_path):
        manager.save_artifact(wf_id, ArtifactType.SPEC, "content")
        assert (tmp_path / "artifacts" / wf_id / "spec.md").exists()

    def test_save_records_to_storage(self, manager, storage, wf_id):
        manager.save_artifact(wf_id, ArtifactType.SPEC, "content")
        records = storage.get_artifacts(wf_id)
        assert len(records) == 1
        assert records[0].artifact_type == ArtifactType.SPEC

    def test_multiple_artifact_types(self, manager, wf_id):
        manager.save_artifact(wf_id, ArtifactType.SPEC, "spec content")
        manager.save_artifact(wf_id, ArtifactType.PLAN, "plan content")

        assert manager.read_artifact(wf_id, ArtifactType.SPEC) == "spec content"
        assert manager.read_artifact(wf_id, ArtifactType.PLAN) == "plan content"
