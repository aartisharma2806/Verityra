"""Relationship graph queries, evidence attachment and review decisions.

Authorization is not implemented yet. Reviewer identity is passed to the
service and resolved to a real user row, so authentication can replace the
lookup later without changing route or service signatures.
"""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import get_settings
from app.models.evidence import SourceRecord, SourceType
from app.models.organization import Organization
from app.models.user import User
from app.models.relationship import (
    Relationship,
    RelationshipEvidence,
    RelationshipReview,
    RelationshipReviewDecision,
    RelationshipStatus,
    RelationshipType,
)
from app.schemas.relationship import (
    GraphEdge,
    GraphNode,
    GraphResponse,
    RelationshipCreate,
    RelationshipDetail,
    RelationshipEvidenceCreate,
    RelationshipEvidenceRead,
    RelationshipListResponse,
    RelationshipOrganizationRef,
    RelationshipReviewListResponse,
    RelationshipReviewRead,
    RelationshipStats,
    RelationshipSummary,
)
from app.services.audit import record_audit
from app.services.relationship_types import (
    ensure_type_enabled,
    get_type_info,
    is_directed,
)
from app.services.reviewers import resolve_reviewer

FINAL_STATUSES = {RelationshipStatus.VERIFIED, RelationshipStatus.REJECTED}
DECISION_TO_STATUS = {
    RelationshipReviewDecision.SUBMIT_FOR_REVIEW: RelationshipStatus.PROPOSED,
    RelationshipReviewDecision.VERIFY: RelationshipStatus.VERIFIED,
    RelationshipReviewDecision.REJECT: RelationshipStatus.REJECTED,
}
DECISION_AUDIT_ACTION = {
    RelationshipReviewDecision.SUBMIT_FOR_REVIEW: "relationship.submitted_for_review",
    RelationshipReviewDecision.VERIFY: "relationship.verified",
    RelationshipReviewDecision.REJECT: "relationship.rejected",
}


def _pages(total: int, page_size: int) -> int:
    return math.ceil(total / page_size) if total > 0 else 0


def _page_meta(total: int, page: int, page_size: int) -> dict:
    pages = _pages(total, page_size)
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": pages,
        "has_next": page < pages,
        "has_previous": page > 1,
    }


def _org_ref(organization: Organization) -> RelationshipOrganizationRef:
    return RelationshipOrganizationRef(
        id=organization.id,
        canonical_name=organization.canonical_name,
        country=organization.country,
        sector=organization.sector,
        status=organization.status,
        registration_identifier=organization.registration_identifier,
    )


def _evidence_count_expression():
    return (
        select(func.count(RelationshipEvidence.id))
        .where(
            RelationshipEvidence.relationship_id == Relationship.id,
            RelationshipEvidence.workspace_id == Relationship.workspace_id,
        )
        .correlate(Relationship)
        .scalar_subquery()
    )


def _filter_conditions(
    *,
    workspace_id: uuid.UUID,
    status_filter: RelationshipStatus | None = None,
    relationship_type: RelationshipType | None = None,
) -> list:
    conditions = [Relationship.workspace_id == workspace_id]
    if status_filter is not None:
        conditions.append(Relationship.status == status_filter)
    if relationship_type is not None:
        conditions.append(Relationship.relationship_type == relationship_type)
    return conditions


def _to_summary(relationship: Relationship, evidence_count: int) -> RelationshipSummary:
    return RelationshipSummary(
        id=relationship.id,
        source_organization=_org_ref(relationship.source_organization),
        target_organization=_org_ref(relationship.target_organization),
        relationship_type=relationship.relationship_type,
        directed=is_directed(relationship.relationship_type),
        description=relationship.description,
        status=relationship.status,
        evidence_count=int(evidence_count or 0),
        created_at=relationship.created_at,
        updated_at=relationship.updated_at,
    )


def _to_evidence(evidence: RelationshipEvidence) -> RelationshipEvidenceRead:
    record = evidence.source_record
    document = evidence.source_document or (record.source_document if record is not None else None)
    return RelationshipEvidenceRead(
        id=evidence.id,
        relationship_id=evidence.relationship_id,
        source_record_id=evidence.source_record_id,
        source_document_id=evidence.source_document_id,
        source_document_title=document.title if document is not None else None,
        source_name=record.source_name if record is not None else "Unknown source",
        source_type=record.source_type if record is not None else SourceType.OTHER,
        external_reference=record.external_reference if record is not None else None,
        evidence_excerpt=evidence.evidence_excerpt,
        source_url=evidence.source_url,
        retrieved_at=evidence.retrieved_at,
        claim_supported=evidence.claim_supported,
        created_at=evidence.created_at,
    )


def _to_review(review: RelationshipReview) -> RelationshipReviewRead:
    return RelationshipReviewRead(
        id=review.id,
        relationship_id=review.relationship_id,
        reviewer_id=review.reviewer_id,
        reviewer_name=review.reviewer.full_name if review.reviewer is not None else None,
        decision=review.decision,
        review_notes=review.review_notes,
        created_at=review.created_at,
    )


def _allowed_actions(relationship_status: RelationshipStatus) -> list[RelationshipReviewDecision]:
    if relationship_status == RelationshipStatus.PROPOSED:
        return [
            RelationshipReviewDecision.SUBMIT_FOR_REVIEW,
            RelationshipReviewDecision.VERIFY,
            RelationshipReviewDecision.REJECT,
        ]
    return []


def _loaded_relationship_query():
    return select(Relationship).options(
        joinedload(Relationship.source_organization),
        joinedload(Relationship.target_organization),
        selectinload(Relationship.evidence)
        .joinedload(RelationshipEvidence.source_record)
        .joinedload(SourceRecord.source_document),
        selectinload(Relationship.evidence).joinedload(RelationshipEvidence.source_document),
        selectinload(Relationship.reviews).joinedload(RelationshipReview.reviewer),
    )


def get_relationship_or_404(
    db: Session, workspace_id: uuid.UUID, relationship_id: uuid.UUID
) -> Relationship:
    relationship = (
        db.scalars(
            _loaded_relationship_query().where(
                Relationship.id == relationship_id,
                Relationship.workspace_id == workspace_id,
            )
        )
        .unique()
        .first()
    )
    if relationship is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Relationship not found")
    return relationship


def _relationship_detail(relationship: Relationship) -> RelationshipDetail:
    evidence = sorted(relationship.evidence, key=lambda item: (item.created_at, str(item.id)))
    reviews = sorted(
        relationship.reviews,
        key=lambda item: (item.created_at, str(item.id)),
        reverse=True,
    )
    summary = _to_summary(relationship, len(evidence))
    return RelationshipDetail(
        **summary.model_dump(),
        evidence=[_to_evidence(item) for item in evidence],
        review_history=[_to_review(item) for item in reviews],
        allowed_actions=_allowed_actions(relationship.status),
        type_caution=get_type_info(relationship.relationship_type).caution,
    )


def _load_source_record(
    db: Session, workspace_id: uuid.UUID, source_record_id: uuid.UUID
) -> SourceRecord:
    record = db.scalars(
        select(SourceRecord)
        .options(joinedload(SourceRecord.source_document))
        .where(
            SourceRecord.id == source_record_id,
            SourceRecord.workspace_id == workspace_id,
        )
    ).first()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source record not found")
    return record


def _build_evidence(
    db: Session,
    workspace_id: uuid.UUID,
    relationship: Relationship,
    payload: RelationshipEvidenceCreate,
) -> RelationshipEvidence:
    record = _load_source_record(db, workspace_id, payload.source_record_id)
    if record.organization_id not in (
        relationship.source_organization_id,
        relationship.target_organization_id,
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The source record must belong to the source or target organization.",
        )

    document = record.source_document
    excerpt = payload.evidence_excerpt if payload.evidence_excerpt else record.excerpt
    if not excerpt or not excerpt.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="An evidence excerpt is required because the source record has no excerpt.",
        )

    source_url = payload.source_url
    if source_url is None:
        source_url = record.source_url or (document.url if document is not None else None)
    retrieved_at = payload.retrieved_at
    if retrieved_at is None:
        retrieved_at = record.retrieved_at or (
            document.retrieved_at if document is not None else None
        )

    return RelationshipEvidence(
        workspace_id=workspace_id,
        source_record_id=record.id,
        source_document_id=record.source_document_id,
        evidence_excerpt=excerpt.strip(),
        source_url=source_url,
        retrieved_at=retrieved_at,
        claim_supported=payload.claim_supported,
        # Explicit application time keeps evidence order deterministic inside one transaction.
        created_at=datetime.now(timezone.utc),
    )


def _get_organization_or_404(
    db: Session, workspace_id: uuid.UUID, organization_id: uuid.UUID, label: str
) -> Organization:
    organization = db.scalar(
        select(Organization).where(
            Organization.id == organization_id,
            Organization.workspace_id == workspace_id,
        )
    )
    if organization is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{label} organization not found",
        )
    return organization


def create_relationship(
    db: Session, workspace_id: uuid.UUID, payload: RelationshipCreate, *, actor: User
) -> RelationshipDetail:
    """Create a proposed relationship with at least one evidence row in one transaction."""
    source = _get_organization_or_404(db, workspace_id, payload.source_organization_id, "Source")
    target = _get_organization_or_404(db, workspace_id, payload.target_organization_id, "Target")
    if source.id == target.id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Source and target organizations must be different.",
        )

    type_info = ensure_type_enabled(payload.relationship_type)

    # Shared addresses are symmetric, so they are stored in one fixed order.
    if (
        payload.relationship_type == RelationshipType.SHARED_ADDRESS
        and str(source.id) > str(target.id)
    ):
        source, target = target, source

    duplicate = db.scalar(
        select(Relationship.id)
        .where(
            Relationship.workspace_id == workspace_id,
            Relationship.source_organization_id == source.id,
            Relationship.target_organization_id == target.id,
            Relationship.relationship_type == payload.relationship_type,
        )
        .limit(1)
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A relationship of this type already exists between these organizations.",
        )

    relationship = Relationship(
        workspace_id=workspace_id,
        source_organization_id=source.id,
        target_organization_id=target.id,
        relationship_type=payload.relationship_type,
        description=payload.description,
        status=RelationshipStatus.PROPOSED,
    )
    for item in payload.evidence:
        relationship.evidence.append(_build_evidence(db, workspace_id, relationship, item))

    db.add(relationship)
    try:
        db.flush()
        record_audit(
            db,
            action="relationship.created",
            entity_type="relationship",
            entity_id=relationship.id,
            summary=(
                f"Proposed relationship created: {source.canonical_name} -> "
                f"{target.canonical_name} ({type_info.label})"
            ),
            details={
                "relationship_id": str(relationship.id),
                "relationship_type": payload.relationship_type.value,
                "status": RelationshipStatus.PROPOSED.value,
                "source_organization_id": str(source.id),
                "target_organization_id": str(target.id),
                "evidence_count": len(payload.evidence),
                "evidence_source_record_ids": [str(item.source_record_id) for item in payload.evidence],
            },
            workspace_id=workspace_id,
            actor_user_id=actor.id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A relationship of this type already exists between these organizations.",
        ) from None

    db.expire_all()
    return _relationship_detail(get_relationship_or_404(db, workspace_id, relationship.id))


def list_relationships(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    page: int,
    page_size: int,
    status_filter: RelationshipStatus | None = None,
    relationship_type: RelationshipType | None = None,
    organization_id: uuid.UUID | None = None,
    order: Literal["asc", "desc"] = "desc",
) -> RelationshipListResponse:
    conditions = _filter_conditions(
        workspace_id=workspace_id,
        status_filter=status_filter,
        relationship_type=relationship_type,
    )
    if organization_id is not None:
        conditions.append(
            or_(
                Relationship.source_organization_id == organization_id,
                Relationship.target_organization_id == organization_id,
            )
        )

    total = db.scalar(select(func.count()).select_from(Relationship).where(*conditions)) or 0
    sort_column = Relationship.created_at
    order_clause = sort_column.desc() if order == "desc" else sort_column.asc()
    tie_breaker = Relationship.id.desc() if order == "desc" else Relationship.id.asc()

    rows = (
        db.execute(
            select(Relationship, _evidence_count_expression().label("evidence_count"))
            .options(
                joinedload(Relationship.source_organization),
                joinedload(Relationship.target_organization),
            )
            .where(*conditions)
            .order_by(order_clause, tie_breaker)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    items = [_to_summary(relationship, evidence_count) for relationship, evidence_count in rows]
    return RelationshipListResponse(items=items, **_page_meta(total, page, page_size))


def get_organization_relationships(
    db: Session,
    workspace_id: uuid.UUID,
    organization_id: uuid.UUID,
    *,
    page: int,
    page_size: int,
    status_filter: RelationshipStatus | None = None,
    relationship_type: RelationshipType | None = None,
    order: Literal["asc", "desc"] = "desc",
) -> RelationshipListResponse:
    if db.scalar(
        select(Organization.id).where(
            Organization.id == organization_id,
            Organization.workspace_id == workspace_id,
        )
    ) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return list_relationships(
        db,
        workspace_id=workspace_id,
        page=page,
        page_size=page_size,
        status_filter=status_filter,
        relationship_type=relationship_type,
        organization_id=organization_id,
        order=order,
    )


def get_relationship_detail(
    db: Session, workspace_id: uuid.UUID, relationship_id: uuid.UUID
) -> RelationshipDetail:
    return _relationship_detail(get_relationship_or_404(db, workspace_id, relationship_id))


def add_relationship_evidence(
    db: Session,
    workspace_id: uuid.UUID,
    relationship_id: uuid.UUID,
    payload: RelationshipEvidenceCreate,
    *,
    actor: User,
) -> RelationshipDetail:
    relationship = db.scalars(
        select(Relationship)
        .where(
            Relationship.id == relationship_id,
            Relationship.workspace_id == workspace_id,
        )
        .with_for_update()
    ).first()
    if relationship is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Relationship not found")
    if relationship.status != RelationshipStatus.PROPOSED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Evidence can only be added while the relationship is proposed.",
        )

    duplicate = db.scalar(
        select(RelationshipEvidence.id)
        .where(
            RelationshipEvidence.workspace_id == workspace_id,
            RelationshipEvidence.relationship_id == relationship_id,
            RelationshipEvidence.source_record_id == payload.source_record_id,
        )
        .limit(1)
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This source record is already attached as evidence.",
        )

    evidence = _build_evidence(db, workspace_id, relationship, payload)
    evidence.relationship_id = relationship.id
    db.add(evidence)
    try:
        db.flush()
        record_audit(
            db,
            action="relationship.evidence_added",
            entity_type="relationship",
            entity_id=relationship.id,
            summary=f"Evidence added to relationship {relationship.id}",
            details={
                "relationship_id": str(relationship.id),
                "evidence_id": str(evidence.id),
                "source_record_id": str(evidence.source_record_id),
                "source_document_id": (
                    str(evidence.source_document_id) if evidence.source_document_id else None
                ),
                "claim_supported": evidence.claim_supported,
                "has_source_url": evidence.source_url is not None,
            },
            workspace_id=workspace_id,
            actor_user_id=actor.id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This source record is already attached as evidence.",
        ) from None

    db.expire_all()
    return get_relationship_detail(db, workspace_id, relationship_id)


def list_relationship_reviews(
    db: Session, workspace_id: uuid.UUID, relationship_id: uuid.UUID
) -> RelationshipReviewListResponse:
    if db.scalar(
        select(Relationship.id).where(
            Relationship.id == relationship_id,
            Relationship.workspace_id == workspace_id,
        )
    ) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Relationship not found")
    reviews = (
        db.scalars(
            select(RelationshipReview)
            .options(joinedload(RelationshipReview.reviewer))
            .where(
                RelationshipReview.relationship_id == relationship_id,
                RelationshipReview.workspace_id == workspace_id,
            )
            .order_by(RelationshipReview.created_at.desc(), RelationshipReview.id.desc())
        )
        .unique()
        .all()
    )
    return RelationshipReviewListResponse(
        items=[_to_review(review) for review in reviews],
        total=len(reviews),
    )


def decide_relationship(
    db: Session,
    workspace_id: uuid.UUID,
    relationship_id: uuid.UUID,
    decision: RelationshipReviewDecision,
    *,
    review_notes: str | None = None,
    reviewer_id: uuid.UUID | None = None,
    actor: User,
) -> RelationshipDetail:
    """Record a review action in one transaction. Final decisions cannot change."""
    relationship = db.scalars(
        select(Relationship)
        .where(
            Relationship.id == relationship_id,
            Relationship.workspace_id == workspace_id,
        )
        .with_for_update()
    ).first()
    if relationship is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Relationship not found")
    if relationship.status in FINAL_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Relationship is already {relationship.status.value}. "
                "A final decision cannot be changed."
            ),
        )

    evidence_count = (
        db.scalar(
            select(func.count())
            .select_from(RelationshipEvidence)
            .where(
                RelationshipEvidence.relationship_id == relationship.id,
                RelationshipEvidence.workspace_id == workspace_id,
            )
        )
        or 0
    )
    if decision == RelationshipReviewDecision.VERIFY and evidence_count == 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A relationship cannot be verified without supporting evidence.",
        )

    reviewer = resolve_reviewer(db, reviewer_id, actor=actor)
    new_status = DECISION_TO_STATUS[decision]
    source = db.scalar(
        select(Organization).where(
            Organization.id == relationship.source_organization_id,
            Organization.workspace_id == workspace_id,
        )
    )
    target = db.scalar(
        select(Organization).where(
            Organization.id == relationship.target_organization_id,
            Organization.workspace_id == workspace_id,
        )
    )

    review = RelationshipReview(
        workspace_id=workspace_id,
        relationship_id=relationship.id,
        reviewer_id=reviewer.id,
        decision=decision,
        review_notes=review_notes,
        # Explicit application time keeps history order deterministic inside one transaction.
        created_at=datetime.now(timezone.utc),
    )
    db.add(review)
    relationship.status = new_status

    summary_verb = {
        RelationshipReviewDecision.SUBMIT_FOR_REVIEW: "submitted for review",
        RelationshipReviewDecision.VERIFY: "verified",
        RelationshipReviewDecision.REJECT: "rejected",
    }[decision]
    source_name = source.canonical_name if source is not None else str(relationship.source_organization_id)
    target_name = target.canonical_name if target is not None else str(relationship.target_organization_id)
    record_audit(
        db,
        action=DECISION_AUDIT_ACTION[decision],
        entity_type="relationship",
        entity_id=relationship.id,
        summary=f"Relationship {summary_verb}: {source_name} -> {target_name}",
        details={
            "decision": decision.value,
            "relationship_id": str(relationship.id),
            "relationship_type": relationship.relationship_type.value,
            "status_from": RelationshipStatus.PROPOSED.value,
            "status_to": new_status.value,
            "source_organization_id": str(relationship.source_organization_id),
            "target_organization_id": str(relationship.target_organization_id),
            "reviewer_id": str(reviewer.id),
            "review_notes": review_notes,
            "evidence_count": evidence_count,
        },
        workspace_id=workspace_id,
        actor_user_id=reviewer.id,
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The review decision could not be saved because of a concurrent change. Reload and try again.",
        ) from None

    db.expire_all()
    return get_relationship_detail(db, workspace_id, relationship_id)


def get_stats(db: Session, workspace_id: uuid.UUID) -> RelationshipStats:
    rows = db.execute(
        select(Relationship.status, func.count())
        .where(Relationship.workspace_id == workspace_id)
        .group_by(Relationship.status)
    ).all()
    counts = {relationship_status: count for relationship_status, count in rows}
    evidence_total = (
        db.scalar(
            select(func.count())
            .select_from(RelationshipEvidence)
            .where(RelationshipEvidence.workspace_id == workspace_id)
        )
        or 0
    )
    return RelationshipStats(
        total=sum(counts.values()),
        proposed=counts.get(RelationshipStatus.PROPOSED, 0),
        verified=counts.get(RelationshipStatus.VERIFIED, 0),
        rejected=counts.get(RelationshipStatus.REJECTED, 0),
        evidence_total=int(evidence_total),
    )


def get_graph(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
    depth: int | None = None,
    status_filter: RelationshipStatus | None = None,
    relationship_type: RelationshipType | None = None,
) -> GraphResponse:
    """Return connected organization nodes and relationships.

    Without a focus organization all matching relationships (and their
    endpoints) are returned. With a focus organization the query walks
    ``depth`` hops from that organization so the frontend can expand a graph.
    Isolated organizations without matching relationships are not returned.
    """
    settings = get_settings()
    max_depth = max(1, int(settings.relationship_graph_max_depth))
    default_depth = max(1, min(int(settings.relationship_graph_default_depth), max_depth))
    resolved_depth = default_depth if depth is None else max(1, min(int(depth), max_depth))

    conditions = _filter_conditions(
        workspace_id=workspace_id,
        status_filter=status_filter,
        relationship_type=relationship_type,
    )

    if organization_id is not None:
        focus = db.scalar(
            select(Organization).where(
                Organization.id == organization_id,
                Organization.workspace_id == workspace_id,
            )
        )
        if focus is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

        all_edges: dict[uuid.UUID, Relationship] = {}
        visited: set[uuid.UUID] = {focus.id}
        expanded: set[uuid.UUID] = set()
        frontier: set[uuid.UUID] = {focus.id}

        for _ in range(resolved_depth):
            if not frontier:
                break
            layer = db.scalars(
                select(Relationship).where(
                    Relationship.workspace_id == workspace_id,
                    or_(
                        Relationship.source_organization_id.in_(frontier),
                        Relationship.target_organization_id.in_(frontier),
                    ),
                    *conditions,
                )
            ).all()
            next_frontier: set[uuid.UUID] = set()
            for edge in layer:
                all_edges[edge.id] = edge
                visited.add(edge.source_organization_id)
                visited.add(edge.target_organization_id)
                next_frontier.add(edge.source_organization_id)
                next_frontier.add(edge.target_organization_id)
            expanded |= frontier
            frontier = next_frontier - expanded

        edges = list(all_edges.values())
        node_ids = visited
    else:
        edges = list(db.scalars(select(Relationship).where(*conditions)).all())
        node_ids = set()
        for edge in edges:
            node_ids.add(edge.source_organization_id)
            node_ids.add(edge.target_organization_id)

    organizations: list[Organization] = []
    if node_ids:
        organizations = list(
            db.scalars(
                select(Organization)
                .where(
                    Organization.id.in_(node_ids),
                    Organization.workspace_id == workspace_id,
                )
                .order_by(func.lower(Organization.canonical_name).asc(), Organization.id.asc())
            ).all()
        )

    edge_ids = [edge.id for edge in edges]
    counts: dict[uuid.UUID, int] = {}
    if edge_ids:
        counts = {
            relationship_id: int(count)
            for relationship_id, count in db.execute(
                select(RelationshipEvidence.relationship_id, func.count())
                .where(
                    RelationshipEvidence.relationship_id.in_(edge_ids),
                    RelationshipEvidence.workspace_id == workspace_id,
                )
                .group_by(RelationshipEvidence.relationship_id)
            ).all()
        }

    edges.sort(key=lambda edge: (edge.created_at, str(edge.id)))
    graph_nodes = [
        GraphNode(
            id=organization.id,
            canonical_name=organization.canonical_name,
            country=organization.country,
            sector=organization.sector,
            status=organization.status,
            registration_identifier=organization.registration_identifier,
            address=organization.address,
        )
        for organization in organizations
    ]
    graph_edges = [
        GraphEdge(
            id=edge.id,
            source_organization_id=edge.source_organization_id,
            target_organization_id=edge.target_organization_id,
            relationship_type=edge.relationship_type,
            directed=is_directed(edge.relationship_type),
            status=edge.status,
            description=edge.description,
            evidence_count=counts.get(edge.id, 0),
            created_at=edge.created_at,
            updated_at=edge.updated_at,
        )
        for edge in edges
    ]
    return GraphResponse(
        nodes=graph_nodes,
        edges=graph_edges,
        node_count=len(graph_nodes),
        edge_count=len(graph_edges),
        focus_organization_id=organization_id,
        depth=resolved_depth if organization_id is not None else 0,
        status_filter=status_filter,
        type_filter=relationship_type,
    )
