"""Import every model so SQLAlchemy metadata and Alembic see all tables."""

from app.models.audit import AuditLog
from app.models.base import Base
from app.models.entity_resolution import EntityCandidate, EntityReview, ReviewDecision, ReviewStatus
from app.models.evidence import DocumentType, SourceDocument, SourceRecord, SourceType
from app.models.organization import AliasType, Organization, OrganizationAlias, OrganizationStatus
from app.models.procurement import (
    ImportJobStatus,
    ImportMode,
    ImportSeverity,
    MatchDecision,
    MatchStatus,
    NoticeEventType,
    NoticeRole,
    ProcurementImportError,
    ProcurementImportJob,
    ProcurementNotice,
    ProcurementNoticeEvent,
    ProcurementNoticeMatchReview,
    ProcurementNoticeOrganization,
    ProcurementNoticeStatus,
    ProcurementNoticeVersion,
    ProcurementSourceType,
)
from app.models.relationship import (
    Relationship,
    RelationshipEvidence,
    RelationshipReview,
    RelationshipReviewDecision,
    RelationshipStatus,
    RelationshipType,
)
from app.models.user import User, Workspace, WorkspaceMember, WorkspaceRole

__all__ = [
    "AliasType",
    "AuditLog",
    "Base",
    "DocumentType",
    "EntityCandidate",
    "EntityReview",
    "ImportJobStatus",
    "ImportMode",
    "ImportSeverity",
    "MatchDecision",
    "MatchStatus",
    "NoticeEventType",
    "NoticeRole",
    "Organization",
    "OrganizationAlias",
    "OrganizationStatus",
    "ProcurementImportError",
    "ProcurementImportJob",
    "ProcurementNotice",
    "ProcurementNoticeEvent",
    "ProcurementNoticeMatchReview",
    "ProcurementNoticeOrganization",
    "ProcurementNoticeStatus",
    "ProcurementNoticeVersion",
    "ProcurementSourceType",
    "Relationship",
    "RelationshipEvidence",
    "RelationshipReview",
    "RelationshipReviewDecision",
    "RelationshipStatus",
    "RelationshipType",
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
