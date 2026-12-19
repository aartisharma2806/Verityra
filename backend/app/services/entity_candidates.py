"""Candidate generation, listing and reviewer decisions for entity resolution.

Authorization is not implemented yet. The reviewer is passed in as an argument
and resolved to a real user row, so authentication can replace the lookup later.
"""

from __future__ import annotations

import math
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import get_settings
from app.models.entity_resolution import EntityCandidate, EntityReview, ReviewDecision, ReviewStatus
from app.models.organization import Organization
from app.models.user import User, WorkspaceMember, WorkspaceRole
from app.schemas.entity import (
    CandidateAliasRead,
    CandidateDetail,
    CandidateGenerateResponse,
    CandidateListResponse,
    CandidateOrganization,
    CandidateStats,
    CandidateSummary,
    ConflictRead,
    ExplanationResponse,
    OrganizationBrief,
    ReviewListResponse,
    ReviewRead,
    SignalRead,
)
from app.services.audit import record_audit
from app.services.entity_matching import (
    MatchWeights,
    OrganizationSnapshot,
    blocking_keys,
    readable_blocking_reason,
    score_pair,
)
from app.services.name_normalization import normalize_name

FINAL_STATUSES = {ReviewStatus.ACCEPTED, ReviewStatus.REJECTED}
DECISION_TO_STATUS = {
    ReviewDecision.ACCEPT: ReviewStatus.ACCEPTED,
    ReviewDecision.REJECT: ReviewStatus.REJECTED,
    ReviewDecision.DEFER: ReviewStatus.DEFERRED,
}


def _weights_from_settings() -> MatchWeights:
    settings = get_settings()
    return MatchWeights(
        name=settings.match_weight_name,
        identifier=settings.match_weight_identifier,
        country=settings.match_weight_country,
        address=settings.match_weight_address,
        sector=settings.match_weight_sector,
        website=settings.match_weight_website,
        identifier_conflict_penalty=settings.identifier_conflict_penalty,
    )


def _snapshot(organization: Organization) -> OrganizationSnapshot:
    return OrganizationSnapshot(
        id=str(organization.id),
        canonical_name=organization.canonical_name,
        aliases=tuple(alias.alias for alias in organization.aliases),
        registration_identifier=organization.registration_identifier,
        country=organization.country,
        sector=organization.sector,
        address=organization.address,
        website=organization.website,
        normalized_name=normalize_name(organization.canonical_name),
    )


def _pair_order(first: uuid.UUID, second: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    """Store each pair in one fixed order so reversed duplicates are impossible."""
    return (first, second) if str(first) < str(second) else (second, first)


def generate_candidates(db: Session) -> CandidateGenerateResponse:
    """Create candidate pairs from blocking keys. Existing pairs are never changed."""
    settings = get_settings()
    weights = _weights_from_settings()
    threshold = float(settings.match_threshold)
    max_block_size = int(settings.match_max_block_size)

    organizations = db.scalars(
        select(Organization)
        .options(selectinload(Organization.aliases))
        .order_by(Organization.id.asc())
    ).all()

    if len(organizations) < 2:
        return CandidateGenerateResponse(
            organizations_scanned=len(organizations),
            blocks_considered=0,
            blocks_skipped=0,
            pairs_evaluated=0,
            pairs_below_threshold=0,
            candidates_created=0,
            candidates_skipped_existing=0,
            threshold=threshold,
            weights=weights.as_dict(),
        )

    blocks: dict[str, list[int]] = defaultdict(list)
    for index, organization in enumerate(organizations):
        for key in blocking_keys(_snapshot(organization)):
            blocks[key].append(index)

    pairs: dict[tuple[int, int], set[str]] = defaultdict(set)
    blocks_considered = 0
    blocks_skipped = 0
    for key, members in blocks.items():
        if len(members) < 2:
            continue
        if len(members) > max_block_size:
            blocks_skipped += 1
            continue
        blocks_considered += 1
        ordered = sorted(members)
        for position, left in enumerate(ordered):
            for right in ordered[position + 1 :]:
                pairs[(left, right)].add(key)

    existing_pairs: set[tuple[uuid.UUID, uuid.UUID]] = {
        (row[0], row[1])
        for row in db.execute(select(EntityCandidate.organization_a_id, EntityCandidate.organization_b_id)).all()
    }

    pairs_evaluated = 0
    pairs_below_threshold = 0
    candidates_created = 0
    candidates_skipped_existing = 0

    for (left, right), keys in sorted(pairs.items()):
        snapshot_a = _snapshot(organizations[left])
        snapshot_b = _snapshot(organizations[right])
        scored = score_pair(snapshot_a, snapshot_b, weights)
        pairs_evaluated += 1

        name_score = scored["name_comparison"]["score"]
        identifier_agree = any(
            signal["key"] == "identifier" and signal["status"] == "agree" for signal in scored["signals"]
        )
        qualifies = scored["score"] >= threshold or identifier_agree or name_score >= 0.6
        if not qualifies:
            pairs_below_threshold += 1
            continue

        org_a_id, org_b_id = _pair_order(organizations[left].id, organizations[right].id)
        # Keep the snapshot order consistent with the stored pair order.
        if org_a_id != organizations[left].id:
            snapshot_a, snapshot_b = snapshot_b, snapshot_a
            scored = score_pair(snapshot_a, snapshot_b, weights)

        if (org_a_id, org_b_id) in existing_pairs:
            candidates_skipped_existing += 1
            continue

        blocking_reasons = sorted({readable_blocking_reason(key) for key in keys})
        scored["blocking_reasons"] = blocking_reasons

        candidate = EntityCandidate(
            organization_a_id=org_a_id,
            organization_b_id=org_b_id,
            match_score=scored["score"],
            match_explanation=scored["explanation"],
            matching_signals=scored,
            review_status=ReviewStatus.PENDING,
        )
        db.add(candidate)
        existing_pairs.add((org_a_id, org_b_id))
        candidates_created += 1

    if candidates_created > 0:
        record_audit(
            db,
            action="entity_candidates.generated",
            entity_type="entity_candidate",
            entity_id=None,
            summary=f"Generated {candidates_created} entity match candidate(s).",
            details={
                "candidates_created": candidates_created,
                "candidates_skipped_existing": candidates_skipped_existing,
                "pairs_evaluated": pairs_evaluated,
                "threshold": threshold,
            },
        )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Candidate generation conflicted with another request. Try again.",
        ) from None

    return CandidateGenerateResponse(
        organizations_scanned=len(organizations),
        blocks_considered=blocks_considered,
        blocks_skipped=blocks_skipped,
        pairs_evaluated=pairs_evaluated,
        pairs_below_threshold=pairs_below_threshold,
        candidates_created=candidates_created,
        candidates_skipped_existing=candidates_skipped_existing,
        threshold=threshold,
        weights=weights.as_dict(),
    )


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


def _brief(organization: Organization) -> OrganizationBrief:
    return OrganizationBrief(
        id=organization.id,
        canonical_name=organization.canonical_name,
        normalized_name=normalize_name(organization.canonical_name),
        registration_identifier=organization.registration_identifier,
        country=organization.country,
        sector=organization.sector,
        address=organization.address,
        status=organization.status,
    )


def _signal_reads(signals: list[dict]) -> list[SignalRead]:
    return [
        SignalRead(
            key=signal["key"],
            label=signal["label"],
            weight=float(signal["weight"]),
            status=signal["status"],
            value=None if signal.get("value") is None else float(signal["value"]),
            contribution=float(signal.get("contribution", 0.0)),
            detail=signal["detail"],
            conflict=bool(signal.get("conflict", False)),
        )
        for signal in signals
    ]


def _to_summary(candidate: EntityCandidate) -> CandidateSummary:
    payload = candidate.matching_signals or {}
    signals = _signal_reads(payload.get("signals", []))
    available = [signal for signal in signals if signal.status != "missing"]
    top_signals = sorted(available, key=lambda signal: (-signal.contribution, signal.key))[:3]
    return CandidateSummary(
        id=candidate.id,
        organization_a=_brief(candidate.organization_a),
        organization_b=_brief(candidate.organization_b),
        match_score=float(candidate.match_score),
        review_status=candidate.review_status,
        identifier_conflict=bool(payload.get("identifier_conflict", False)),
        top_signals=top_signals,
        match_explanation=candidate.match_explanation,
        created_at=candidate.created_at,
        updated_at=candidate.updated_at,
    )


def _review_read(review: EntityReview) -> ReviewRead:
    reviewer_name = review.reviewer.full_name if review.reviewer is not None else None
    return ReviewRead(
        id=review.id,
        candidate_id=review.candidate_id,
        reviewer_id=review.reviewer_id,
        reviewer_name=reviewer_name,
        decision=review.decision,
        review_notes=review.review_notes,
        created_at=review.created_at,
    )


def _allowed_actions(review_status: ReviewStatus) -> list[ReviewDecision]:
    if review_status == ReviewStatus.PENDING:
        return [ReviewDecision.ACCEPT, ReviewDecision.REJECT, ReviewDecision.DEFER]
    if review_status == ReviewStatus.DEFERRED:
        return [ReviewDecision.ACCEPT, ReviewDecision.REJECT]
    return []


def _candidate_query():
    return select(EntityCandidate).options(
        joinedload(EntityCandidate.organization_a).selectinload(Organization.aliases),
        joinedload(EntityCandidate.organization_b).selectinload(Organization.aliases),
    )


def _to_detail(candidate: EntityCandidate) -> CandidateDetail:
    payload = candidate.matching_signals or {}
    org_a = candidate.organization_a
    org_b = candidate.organization_b
    reviews = sorted(candidate.reviews, key=lambda review: (review.created_at, str(review.id)), reverse=True)
    return CandidateDetail(
        id=candidate.id,
        organization_a=CandidateOrganization(
            id=org_a.id,
            canonical_name=org_a.canonical_name,
            normalized_name=normalize_name(org_a.canonical_name),
            normalized_aliases=[normalize_name(alias.alias) for alias in org_a.aliases],
            aliases=[
                CandidateAliasRead(id=alias.id, alias=alias.alias, alias_type=alias.alias_type.value)
                for alias in org_a.aliases
            ],
            registration_identifier=org_a.registration_identifier,
            identifier_type=org_a.identifier_type,
            country=org_a.country,
            sector=org_a.sector,
            address=org_a.address,
            website=org_a.website,
            description=org_a.description,
            status=org_a.status,
            created_at=org_a.created_at,
            updated_at=org_a.updated_at,
        ),
        organization_b=CandidateOrganization(
            id=org_b.id,
            canonical_name=org_b.canonical_name,
            normalized_name=normalize_name(org_b.canonical_name),
            normalized_aliases=[normalize_name(alias.alias) for alias in org_b.aliases],
            aliases=[
                CandidateAliasRead(id=alias.id, alias=alias.alias, alias_type=alias.alias_type.value)
                for alias in org_b.aliases
            ],
            registration_identifier=org_b.registration_identifier,
            identifier_type=org_b.identifier_type,
            country=org_b.country,
            sector=org_b.sector,
            address=org_b.address,
            website=org_b.website,
            description=org_b.description,
            status=org_b.status,
            created_at=org_b.created_at,
            updated_at=org_b.updated_at,
        ),
        match_score=float(candidate.match_score),
        review_status=candidate.review_status,
        match_explanation=candidate.match_explanation,
        identifier_conflict=bool(payload.get("identifier_conflict", False)),
        signals=_signal_reads(payload.get("signals", [])),
        conflicts=[ConflictRead(**item) for item in payload.get("conflicts", [])],
        missing=list(payload.get("missing", [])),
        generated_by=list(payload.get("generated_by", [])),
        blocking_reasons=list(payload.get("blocking_reasons", [])),
        name_comparison=payload.get("name_comparison", {}),
        weights=payload.get("weights", {}),
        identifier_conflict_penalty=float(payload.get("identifier_conflict_penalty", 0.0)),
        method=payload.get("method", "weighted_rule_score_v1"),
        score_scale=payload.get("score_scale", "0-100 heuristic match score. Not a calibrated probability."),
        allowed_actions=_allowed_actions(candidate.review_status),
        review_history=[_review_read(review) for review in reviews],
        created_at=candidate.created_at,
        updated_at=candidate.updated_at,
    )


def get_candidate_or_404(db: Session, candidate_id: uuid.UUID) -> EntityCandidate:
    candidate = db.scalars(
        _candidate_query()
        .options(selectinload(EntityCandidate.reviews).joinedload(EntityReview.reviewer))
        .where(EntityCandidate.id == candidate_id)
    ).unique().first()
    if candidate is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found")
    return candidate


def list_candidates(
    db: Session,
    *,
    page: int,
    page_size: int,
    status_filter: ReviewStatus | None = None,
    min_score: float | None = None,
    sort: Literal["score", "created_at"] = "score",
    order: Literal["asc", "desc"] = "desc",
) -> CandidateListResponse:
    conditions = []
    if status_filter is not None:
        conditions.append(EntityCandidate.review_status == status_filter)
    if min_score is not None:
        conditions.append(EntityCandidate.match_score >= min_score)

    total = db.scalar(select(func.count()).select_from(EntityCandidate).where(*conditions)) or 0

    if sort == "score":
        sort_column = EntityCandidate.match_score
    else:
        sort_column = EntityCandidate.created_at
    order_clause = sort_column.desc() if order == "desc" else sort_column.asc()
    tie_breaker = EntityCandidate.id.desc() if order == "desc" else EntityCandidate.id.asc()

    rows = (
        db.scalars(
            _candidate_query()
            .where(*conditions)
            .order_by(order_clause, tie_breaker)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    return CandidateListResponse(
        items=[_to_summary(candidate) for candidate in rows],
        **_page_meta(total, page, page_size),
    )


def get_stats(db: Session) -> CandidateStats:
    rows = db.execute(
        select(EntityCandidate.review_status, func.count()).group_by(EntityCandidate.review_status)
    ).all()
    counts = {review_status: count for review_status, count in rows}
    total = sum(counts.values())
    return CandidateStats(
        total=total,
        pending=counts.get(ReviewStatus.PENDING, 0),
        accepted=counts.get(ReviewStatus.ACCEPTED, 0),
        rejected=counts.get(ReviewStatus.REJECTED, 0),
        deferred=counts.get(ReviewStatus.DEFERRED, 0),
    )


def get_candidate_detail(db: Session, candidate_id: uuid.UUID) -> CandidateDetail:
    return _to_detail(get_candidate_or_404(db, candidate_id))


def get_candidate_explanation(db: Session, candidate_id: uuid.UUID) -> ExplanationResponse:
    detail = get_candidate_detail(db, candidate_id)
    return ExplanationResponse(
        candidate_id=detail.id,
        match_score=detail.match_score,
        identifier_conflict=detail.identifier_conflict,
        explanation=detail.match_explanation,
        signals=detail.signals,
        conflicts=detail.conflicts,
        missing=detail.missing,
        generated_by=detail.generated_by,
        blocking_reasons=detail.blocking_reasons,
        name_comparison=detail.name_comparison,
        weights=detail.weights,
        identifier_conflict_penalty=detail.identifier_conflict_penalty,
        method=detail.method,
        score_scale=detail.score_scale,
    )


def list_reviews(db: Session, candidate_id: uuid.UUID) -> ReviewListResponse:
    candidate = db.get(EntityCandidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found")
    reviews = db.scalars(
        select(EntityReview)
        .options(joinedload(EntityReview.reviewer))
        .where(EntityReview.candidate_id == candidate_id)
        .order_by(EntityReview.created_at.desc(), EntityReview.id.desc())
    ).all()
    return ReviewListResponse(items=[_review_read(review) for review in reviews], total=len(reviews))


def _resolve_reviewer(db: Session, reviewer_id: uuid.UUID | None) -> User:
    """Resolve the acting reviewer.

    Authentication is not built yet. An explicit reviewer_id is validated, and
    otherwise the first seeded user with the reviewer role is used.
    """
    if reviewer_id is not None:
        reviewer = db.get(User, reviewer_id)
        if reviewer is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reviewer not found")
        if not reviewer.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Reviewer account is not active.",
            )
        return reviewer

    reviewer = db.scalar(
        select(User)
        .join(WorkspaceMember, WorkspaceMember.user_id == User.id)
        .where(WorkspaceMember.role == WorkspaceRole.REVIEWER, User.is_active.is_(True))
        .order_by(User.created_at.asc(), User.id.asc())
        .limit(1)
    )
    if reviewer is None:
        reviewer = db.scalar(
            select(User).where(User.is_active.is_(True)).order_by(User.created_at.asc(), User.id.asc()).limit(1)
        )
    if reviewer is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No reviewer is available. Pass reviewer_id or create a user first.",
        )
    return reviewer


def decide_candidate(
    db: Session,
    candidate_id: uuid.UUID,
    decision: ReviewDecision,
    *,
    review_notes: str | None = None,
    reviewer_id: uuid.UUID | None = None,
) -> CandidateDetail:
    """Record a reviewer decision in one transaction. Organizations are never changed."""
    candidate = db.scalars(
        select(EntityCandidate).where(EntityCandidate.id == candidate_id).with_for_update()
    ).first()
    if candidate is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found")

    if candidate.review_status in FINAL_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Candidate is already {candidate.review_status.value}. "
                "A final decision cannot be changed."
            ),
        )
    if decision == ReviewDecision.DEFER and candidate.review_status == ReviewStatus.DEFERRED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Candidate is already deferred.",
        )

    reviewer = _resolve_reviewer(db, reviewer_id)
    new_status = DECISION_TO_STATUS[decision]

    review = EntityReview(
        candidate_id=candidate.id,
        reviewer_id=reviewer.id,
        decision=decision,
        review_notes=review_notes,
        # Explicit application time keeps history order deterministic inside one transaction.
        created_at=datetime.now(timezone.utc),
    )
    db.add(review)
    candidate.review_status = new_status

    record_audit(
        db,
        action=f"entity_candidate.{decision.value}",
        entity_type="entity_candidate",
        entity_id=candidate.id,
        summary=(
            f"Candidate {decision.value}ed" if decision != ReviewDecision.DEFER else "Candidate deferred"
        )
        + f": {candidate.organization_a.canonical_name} / {candidate.organization_b.canonical_name}",
        details={
            "decision": decision.value,
            "candidate_id": str(candidate.id),
            "organization_a_id": str(candidate.organization_a_id),
            "organization_b_id": str(candidate.organization_b_id),
            "reviewer_id": str(reviewer.id),
            "review_notes": review_notes,
        },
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
    return get_candidate_detail(db, candidate_id)
