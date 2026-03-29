"""CHK-011: Artifact management — write, read, and version spec/plan files on disk."""

from __future__ import annotations

import os

from app.core.events import EventLog, EventType, create_event
from app.core.models import AgentRole, ArtifactRecord, ArtifactType, _now
from app.core.storage import SQLiteStorage


class ArtifactManager:
    """Manages artifact files on disk and their metadata in storage."""

    def __init__(self, storage: SQLiteStorage, base_dir: str = "artifacts") -> None:
        self.storage = storage
        self.base_dir = base_dir

    def get_artifact_path(self, workflow_id: str, artifact_type: ArtifactType) -> str:
        return os.path.join(self.base_dir, workflow_id, f"{artifact_type.value}.md")

    def save_artifact(
        self,
        workflow_id: str,
        artifact_type: ArtifactType,
        content: str,
    ) -> ArtifactRecord:
        file_path = self.get_artifact_path(workflow_id, artifact_type)
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w") as f:
            f.write(content)

        record = ArtifactRecord(
            workflow_id=workflow_id,
            artifact_type=artifact_type,
            file_path=file_path,
        )
        self.storage.save_artifact(record)
        return record

    def read_artifact(
        self, workflow_id: str, artifact_type: ArtifactType
    ) -> str | None:
        file_path = self.get_artifact_path(workflow_id, artifact_type)
        if not os.path.exists(file_path):
            return None
        with open(file_path) as f:
            return f.read()

    def update_artifact(
        self,
        workflow_id: str,
        artifact_type: ArtifactType,
        content: str,
    ) -> ArtifactRecord:
        file_path = self.get_artifact_path(workflow_id, artifact_type)
        if not os.path.exists(file_path):
            raise FileNotFoundError(
                f"Artifact {artifact_type.value} for workflow {workflow_id} not found"
            )
        with open(file_path, "w") as f:
            f.write(content)

        # Find existing record and increment version
        records = self.storage.get_artifacts(workflow_id)
        existing = next(
            (r for r in records if r.artifact_type == artifact_type), None
        )
        if existing is None:
            raise ValueError(
                f"No artifact record for {artifact_type.value} in workflow {workflow_id}"
            )
        existing.version += 1
        existing.updated_at = _now()
        self.storage.save_artifact(existing)
        return existing
