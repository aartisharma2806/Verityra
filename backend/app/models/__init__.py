"""Import every model so SQLAlchemy metadata and Alembic see all tables."""

from app.models.audit import AuditLog
from app.models.base import Base
from app.models.entity_resolution import EntityCandidate, EntityReview, ReviewDecision, ReviewStatus
from app.models.evidence import DocumentType, SourceDocument, SourceRecord, SourceType
from app.models.organization import AliasType, Organization, OrganizationAlias, OrganizationStatus
from app.models.user import User, Workspace, WorkspaceMember, WorkspaceRole

__all__ = [
    "AliasType",
    "AuditLog",
    "Base",
    "DocumentType",
    "EntityCandidate",
    "EntityReview",
    "Organization",
    "OrganizationAlias",
    "OrganizationStatus",
    "ReviewDecision",
    "ReviewStatus",
    "SourceDocument",
    "SourceRecord",
    "SourceType",
    "User",
    "Workspace",
    "WorkspaceMember",
    "WorkspaceRole",
]
