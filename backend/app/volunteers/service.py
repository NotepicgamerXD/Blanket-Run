"""Volunteer service - profile management, eligibility, and activation."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.volunteers.models import (
    Volunteer,
    VolunteerStatus,
    VolunteerStatusHistory,
    is_valid_volunteer_transition,
)
from app.optimization.interfaces import OptimizationError
from app.shared.contracts import (
    MembershipRepository,
    OrganizationRepository,
)


class VolunteerError(OptimizationError):
    """Base volunteer error."""

    def __init__(self, message: str, code: str = "VOLUNTEER_ERROR", details: dict | None = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message, code, details)


class VolunteerNotFoundError(VolunteerError):
    """Volunteer not found."""

    def __init__(self, volunteer_id: UUID):
        super().__init__(
            f"Volunteer {volunteer_id} not found",
            "VOLUNTEER_NOT_FOUND",
            {"volunteer_id": str(volunteer_id)},
        )


class VolunteerUserNotFoundError(VolunteerError):
    """Volunteer not found for user."""

    def __init__(self, user_id: UUID):
        super().__init__(
            f"Volunteer profile for user {user_id} not found",
            "VOLUNTEER_USER_NOT_FOUND",
            {"user_id": str(user_id)},
        )


class InvalidVolunteerTransitionError(VolunteerError):
    """Invalid state transition attempted."""

    def __init__(self, from_status: str, to_status: str):
        super().__init__(
            f"Invalid transition from {from_status} to {to_status}",
            "INVALID_VOLUNTEER_TRANSITION",
            {"from_status": from_status, "to_status": to_status},
        )


class VolunteerEligibilityError(VolunteerError):
    """Volunteer eligibility check failed."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, "VOLUNTEER_NOT_ELIGIBLE", details)


class IdempotencyConflictError(VolunteerError):
    """Idempotency key conflict - same key, different request."""

    def __init__(self, key: str):
        super().__init__(
            f"Idempotency key {key} already used with different request",
            "IDEMPOTENCY_CONFLICT",
            {"idempotency_key": key},
        )


class VolunteerService:
    """Service for managing volunteer profiles and eligibility."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        membership_repo: MembershipRepository | None = None,
        organization_repo: OrganizationRepository | None = None,
    ):
        self.session = session
        self._membership_repo = membership_repo
        self._organization_repo = organization_repo

    # ════════════════════════════════════════════════════════════════════════
    # Helpers
    # ═══════════════════════════════════════════════════════════════════════

    def _validate_transition(self, volunteer: Volunteer, new_status: VolunteerStatus) -> None:
        """Validate that a status transition is legal."""
        if not is_valid_volunteer_transition(volunteer.status, new_status):
            raise InvalidVolunteerTransitionError(volunteer.status.value, new_status.value)

    async def _record_status_change(
        self,
        volunteer: Volunteer,
        new_status: VolunteerStatus,
        actor_id: UUID,
        reason: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Record a status change in history."""
        history = VolunteerStatusHistory(
            volunteer_id=volunteer.id,
            from_status=volunteer.status,
            to_status=new_status,
            actor_id=actor_id,
            reason=reason,
            meta=metadata or {},
        )
        self.session.add(history)
        volunteer.status = new_status
        volunteer.updated_at = datetime.utcnow()

    async def _check_idempotency(
        self,
        idempotency_key: str,
        operation_type: str,
        expected_payload_hash: str,
    ) -> VolunteerStatusHistory | None:
        """Check if idempotency key exists and matches the request."""
        if not idempotency_key:
            return None

        stmt = select(VolunteerStatusHistory).where(
            VolunteerStatusHistory.meta.contains({"idempotency_key": idempotency_key})
        ).order_by(VolunteerStatusHistory.created_at.desc()).limit(1)

        result = await self.session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            stored_hash = existing.meta.get("payload_hash")
            if stored_hash and stored_hash != expected_payload_hash:
                raise IdempotencyConflictError(idempotency_key)
            return existing

        return None

    # ═══════════════════════════════════════════════════════════════════════
    # Volunteer Profile Management
    # ═══════════════════════════════════════════════════════════════════════

    async def create_volunteer(
        self,
        organization_id: UUID,
        actor_id: UUID,
        user_id: UUID,
        full_name: str,
        phone: str | None = None,
        email: str | None = None,
        service_area: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        max_distance_km: float | None = None,
        skills: list[str] | None = None,
        certifications: list[str] | None = None,
        languages: list[str] | None = None,
        availability_windows: list[dict[str, Any]] | None = None,
        has_vehicle: bool = False,
        vehicle_type: str | None = None,
        vehicle_capacity_kg: float | None = None,
        emergency_contact_name: str | None = None,
        emergency_contact_phone: str | None = None,
        meta: dict[str, Any] | None = None,
    ) -> Volunteer:
        """Create a new volunteer profile."""
        # Check if volunteer already exists for this user
        stmt = select(Volunteer).where(Volunteer.user_id == user_id)
        result = await self.session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            raise VolunteerError(
                f"Volunteer profile already exists for user {user_id}",
                "VOLUNTEER_ALREADY_EXISTS",
                {"user_id": str(user_id), "existing_volunteer_id": str(existing.id)},
            )

        # Verify organization membership and volunteer role
        if self._membership_repo:
            membership = await self._membership_repo.get_by_user_and_org(user_id, organization_id)
            if not membership:
                raise VolunteerError(
                    f"User {user_id} is not a member of organization {organization_id}",
                    "NOT_ORG_MEMBER",
                    {"user_id": str(user_id), "organization_id": str(organization_id)},
                )
            if membership.role != "volunteer":
                raise VolunteerError(
                    f"User {user_id} does not have volunteer role in organization {organization_id}",
                    "INVALID_ROLE",
                    {"user_id": str(user_id), "role": membership.role},
                )

        # Create volunteer profile
        volunteer = Volunteer(
            id=UUID(bytes=__import__("uuid").uuid4().bytes),
            user_id=user_id,
            organization_id=organization_id,
            full_name=full_name,
            phone=phone,
            email=email,
            service_area=service_area,
            latitude=latitude,
            longitude=longitude,
            max_distance_km=max_distance_km,
            skills=skills or [],
            certifications=certifications or [],
            languages=languages or [],
            availability_windows=availability_windows or [],
            has_vehicle=has_vehicle,
            vehicle_type=vehicle_type,
            vehicle_capacity_kg=vehicle_capacity_kg,
            emergency_contact_name=emergency_contact_name,
            emergency_contact_phone=emergency_contact_phone,
            status=VolunteerStatus.PENDING,
            meta=meta or {},
        )

        self.session.add(volunteer)

        # Record initial status
        history = VolunteerStatusHistory(
            volunteer_id=volunteer.id,
            from_status=None,
            to_status=VolunteerStatus.PENDING,
            actor_id=actor_id,
            reason="Volunteer profile created",
            meta={},
        )
        self.session.add(history)

        await self.session.flush()
        return volunteer

    async def get_volunteer(self, volunteer_id: UUID) -> Volunteer | None:
        """Get volunteer by ID."""
        stmt = select(Volunteer).where(Volunteer.id == volunteer_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_volunteer_by_user(self, user_id: UUID, organization_id: UUID) -> Volunteer | None:
        """Get volunteer by user ID and organization."""
        stmt = select(Volunteer).where(
            Volunteer.user_id == user_id,
            Volunteer.organization_id == organization_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_volunteer(
        self,
        volunteer_id: UUID,
        actor_id: UUID,
        full_name: str | None = None,
        phone: str | None = None,
        email: str | None = None,
        is_available: bool | None = None,
        availability_notes: str | None = None,
        service_area: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        max_distance_km: float | None = None,
        skills: list[str] | None = None,
        certifications: list[str] | None = None,
        languages: list[str] | None = None,
        availability_windows: list[dict[str, Any]] | None = None,
        has_vehicle: bool | None = None,
        vehicle_type: str | None = None,
        vehicle_capacity_kg: float | None = None,
        emergency_contact_name: str | None = None,
        emergency_contact_phone: str | None = None,
        meta: dict[str, Any] | None = None,
    ) -> Volunteer:
        """Update volunteer profile."""
        stmt = select(Volunteer).where(Volunteer.id == volunteer_id).with_for_update()
        result = await self.session.execute(stmt)
        volunteer = result.scalar_one_or_none()

        if not volunteer:
            raise VolunteerNotFoundError(volunteer_id)

        if full_name is not None:
            volunteer.full_name = full_name
        if phone is not None:
            volunteer.phone = phone
        if email is not None:
            volunteer.email = email
        if is_available is not None:
            volunteer.is_available = is_available
        if availability_notes is not None:
            volunteer.availability_notes = availability_notes
        if service_area is not None:
            volunteer.service_area = service_area
        if latitude is not None:
            volunteer.latitude = latitude
        if longitude is not None:
            volunteer.longitude = longitude
        if max_distance_km is not None:
            volunteer.max_distance_km = max_distance_km
        if skills is not None:
            volunteer.skills = skills
        if certifications is not None:
            volunteer.certifications = certifications
        if languages is not None:
            volunteer.languages = languages
        if availability_windows is not None:
            volunteer.availability_windows = availability_windows
        if has_vehicle is not None:
            volunteer.has_vehicle = has_vehicle
        if vehicle_type is not None:
            volunteer.vehicle_type = vehicle_type
        if vehicle_capacity_kg is not None:
            volunteer.vehicle_capacity_kg = vehicle_capacity_kg
        if emergency_contact_name is not None:
            volunteer.emergency_contact_name = emergency_contact_name
        if emergency_contact_phone is not None:
            volunteer.emergency_contact_phone = emergency_contact_phone
        if meta is not None:
            volunteer.meta = meta

        volunteer.updated_at = datetime.utcnow()
        await self.session.commit()
        return volunteer

    async def list_volunteers(
        self,
        organization_id: UUID,
        *,
        status: VolunteerStatus | None = None,
        is_available: bool | None = None,
        service_area: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Volunteer], int]:
        """List volunteers with pagination."""
        from sqlalchemy import func as sql_func

        stmt = select(Volunteer).where(Volunteer.organization_id == organization_id)
        count_stmt = select(sql_func.count()).where(Volunteer.organization_id == organization_id)

        if status:
            stmt = stmt.where(Volunteer.status == status)
            count_stmt = count_stmt.where(Volunteer.status == status)

        if is_available is not None:
            stmt = stmt.where(Volunteer.is_available == is_available)
            count_stmt = count_stmt.where(Volunteer.is_available == is_available)

        if service_area:
            stmt = stmt.where(Volunteer.service_area == service_area)
            count_stmt = count_stmt.where(Volunteer.service_area == service_area)

        stmt = stmt.order_by(Volunteer.created_at.desc()).limit(limit).offset(offset)

        result = await self.session.execute(stmt)
        volunteers = list(result.scalars().all())

        count_result = await self.session.execute(count_stmt)
        total = count_result.scalar_one()

        return volunteers, total

    async def get_volunteer_history(self, volunteer_id: UUID) -> list[VolunteerStatusHistory]:
        """Get status history for a volunteer."""
        stmt = select(VolunteerStatusHistory).where(
            VolunteerStatusHistory.volunteer_id == volunteer_id
        ).order_by(VolunteerStatusHistory.created_at)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    # ════════════════════════════════════════════════════════════════════════
    # Volunteer Activation/Deactivation
    # ═══════════════════════════════════════════════════════════════════════

    async def activate_volunteer(
        self,
        volunteer_id: UUID,
        actor_id: UUID,
        idempotency_key: str | None = None,
    ) -> Volunteer:
        """Activate a volunteer (PENDING -> ACTIVE)."""
        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({"volunteer_id": str(volunteer_id), "actor_id": str(actor_id)}, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "activate", payload_hash)
        if existing:
            stmt = select(Volunteer).where(Volunteer.id == volunteer_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(Volunteer).where(Volunteer.id == volunteer_id).with_for_update()
        result = await self.session.execute(stmt)
        volunteer = result.scalar_one_or_none()

        if not volunteer:
            raise VolunteerNotFoundError(volunteer_id)

        if volunteer.status != VolunteerStatus.PENDING:
            raise VolunteerError(
                f"Volunteer must be PENDING for activation, current: {volunteer.status.value}",
                "INVALID_STATE_FOR_ACTIVATION",
                {"status": volunteer.status.value},
            )

        # Idempotency: if already ACTIVE, return
        if volunteer.status == VolunteerStatus.ACTIVE:
            return volunteer

        await self._record_status_change(
            volunteer,
            VolunteerStatus.ACTIVE,
            actor_id,
            reason="Volunteer activated",
            metadata={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
        )

        volunteer.activated_at = datetime.utcnow()
        volunteer.activated_by = actor_id
        volunteer.is_available = True

        await self.session.commit()
        return volunteer

    async def deactivate_volunteer(
        self,
        volunteer_id: UUID,
        actor_id: UUID,
        reason: str,
        idempotency_key: str | None = None,
    ) -> Volunteer:
        """Deactivate a volunteer (ACTIVE/INACTIVE/SUSPENDED -> DEACTIVATED)."""
        if not reason or not reason.strip():
            raise VolunteerError(
                "Deactivation reason is required",
                "DEACTIVATION_REASON_REQUIRED",
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({"volunteer_id": str(volunteer_id), "actor_id": str(actor_id), "reason": reason}, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "deactivate", payload_hash)
        if existing:
            stmt = select(Volunteer).where(Volunteer.id == volunteer_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(Volunteer).where(Volunteer.id == volunteer_id).with_for_update()
        result = await self.session.execute(stmt)
        volunteer = result.scalar_one_or_none()

        if not volunteer:
            raise VolunteerNotFoundError(volunteer_id)

        if volunteer.status not in (VolunteerStatus.ACTIVE, VolunteerStatus.INACTIVE, VolunteerStatus.SUSPENDED):
            raise VolunteerError(
                f"Volunteer must be ACTIVE, INACTIVE, or SUSPENDED for deactivation, current: {volunteer.status.value}",
                "INVALID_STATE_FOR_DEACTIVATION",
                {"status": volunteer.status.value},
            )

        # Idempotency
        if volunteer.status == VolunteerStatus.DEACTIVATED:
            return volunteer

        await self._record_status_change(
            volunteer,
            VolunteerStatus.DEACTIVATED,
            actor_id,
            reason=reason,
            metadata={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
        )

        volunteer.deactivated_at = datetime.utcnow()
        volunteer.deactivated_by = actor_id
        volunteer.deactivation_reason = reason
        volunteer.is_available = False

        await self.session.commit()
        return volunteer

    async def suspend_volunteer(
        self,
        volunteer_id: UUID,
        actor_id: UUID,
        reason: str,
        idempotency_key: str | None = None,
    ) -> Volunteer:
        """Suspend a volunteer (ACTIVE -> SUSPENDED)."""
        if not reason or not reason.strip():
            raise VolunteerError(
                "Suspension reason is required",
                "SUSPENSION_REASON_REQUIRED",
            )

        import hashlib
        import json
        payload_hash = hashlib.sha256(json.dumps({"volunteer_id": str(volunteer_id), "actor_id": str(actor_id), "reason": reason}, sort_keys=True).encode()).hexdigest()[:16]

        existing = await self._check_idempotency(idempotency_key, "suspend", payload_hash)
        if existing:
            stmt = select(Volunteer).where(Volunteer.id == volunteer_id)
            result = await self.session.execute(stmt)
            return result.scalar_one()

        stmt = select(Volunteer).where(Volunteer.id == volunteer_id).with_for_update()
        result = await self.session.execute(stmt)
        volunteer = result.scalar_one_or_none()

        if not volunteer:
            raise VolunteerNotFoundError(volunteer_id)

        if volunteer.status != VolunteerStatus.ACTIVE:
            raise VolunteerError(
                f"Volunteer must be ACTIVE for suspension, current: {volunteer.status.value}",
                "INVALID_STATE_FOR_SUSPENSION",
                {"status": volunteer.status.value},
            )

        # Idempotency
        if volunteer.status == VolunteerStatus.SUSPENDED:
            return volunteer

        await self._record_status_change(
            volunteer,
            VolunteerStatus.SUSPENDED,
            actor_id,
            reason=reason,
            metadata={"idempotency_key": idempotency_key, "payload_hash": payload_hash} if idempotency_key else {},
        )

        volunteer.is_available = False

        await self.session.commit()
        return volunteer

    async def set_availability(
        self,
        volunteer_id: UUID,
        actor_id: UUID,
        is_available: bool,
        notes: str | None = None,
    ) -> Volunteer:
        """Set volunteer availability (ACTIVE volunteers only)."""
        stmt = select(Volunteer).where(Volunteer.id == volunteer_id).with_for_update()
        result = await self.session.execute(stmt)
        volunteer = result.scalar_one_or_none()

        if not volunteer:
            raise VolunteerNotFoundError(volunteer_id)

        if volunteer.status != VolunteerStatus.ACTIVE:
            raise VolunteerError(
                f"Volunteer must be ACTIVE to change availability, current: {volunteer.status.value}",
                "INVALID_STATE_FOR_AVAILABILITY",
                {"status": volunteer.status.value},
            )

        volunteer.is_available = is_available
        if notes is not None:
            volunteer.availability_notes = notes
        volunteer.updated_at = datetime.utcnow()

        await self.session.commit()
        return volunteer

    # ════════════════════════════════════════════════════════════════════════
    # Eligibility Checks
    # ═══════════════════════════════════════════════════════════════════════

    async def check_eligibility(
        self,
        volunteer_id: UUID,
        task_quantity: int = 0,
        required_skills: list[str] | None = None,
        required_certifications: list[str] | None = None,
        delivery_distance_km: float | None = None,
    ) -> dict[str, Any]:
        """Check if a volunteer is eligible for a delivery task."""
        stmt = select(Volunteer).where(Volunteer.id == volunteer_id)
        result = await self.session.execute(stmt)
        volunteer = result.scalar_one_or_none()

        if not volunteer:
            raise VolunteerNotFoundError(volunteer_id)

        issues: list[str] = []

        # Check organization membership
        if self._membership_repo:
            membership = await self._membership_repo.get_by_user_and_org(
                volunteer.user_id, volunteer.organization_id
            )
            if not membership:
                issues.append("Volunteer is not a member of the organization")
            elif membership.role != "volunteer":
                issues.append(f"Volunteer does not have volunteer role (has: {membership.role})")

        # Check volunteer status
        if volunteer.status != VolunteerStatus.ACTIVE:
            issues.append(f"Volunteer is not active (status: {volunteer.status.value})")

        # Check availability
        if not volunteer.is_available:
            issues.append("Volunteer is not available")

        # Check skills
        if required_skills:
            missing_skills = [s for s in required_skills if s not in volunteer.skills]
            if missing_skills:
                issues.append(f"Missing required skills: {', '.join(missing_skills)}")

        # Check certifications
        if required_certifications:
            missing_certs = [c for c in required_certifications if c not in volunteer.certifications]
            if missing_certs:
                issues.append(f"Missing required certifications: {', '.join(missing_certs)}")

        # Check distance
        if delivery_distance_km is not None and volunteer.max_distance_km is not None:
            if delivery_distance_km > volunteer.max_distance_km:
                issues.append(
                    f"Delivery distance ({delivery_distance_km} km) exceeds volunteer's max distance ({volunteer.max_distance_km} km)"
                )

        # Check vehicle requirement for large quantities
        if task_quantity > 50 and not volunteer.has_vehicle:
            issues.append("Task requires vehicle for quantity > 50, volunteer has no vehicle")

        return {
            "eligible": len(issues) == 0,
            "volunteer_id": str(volunteer_id),
            "issues": issues,
            "volunteer": {
                "id": str(volunteer.id),
                "full_name": volunteer.full_name,
                "status": volunteer.status.value,
                "is_available": volunteer.is_available,
                "skills": volunteer.skills,
                "certifications": volunteer.certifications,
                "has_vehicle": volunteer.has_vehicle,
                "vehicle_type": volunteer.vehicle_type,
                "vehicle_capacity_kg": volunteer.vehicle_capacity_kg,
                "max_distance_km": volunteer.max_distance_km,
                "service_area": volunteer.service_area,
            },
        }

    async def find_eligible_volunteers(
        self,
        organization_id: UUID,
        task_quantity: int = 0,
        required_skills: list[str] | None = None,
        required_certifications: list[str] | None = None,
        delivery_distance_km: float | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Find eligible volunteers for a delivery task."""
        volunteers, _ = await self.list_volunteers(
            organization_id,
            status=VolunteerStatus.ACTIVE,
            is_available=True,
            limit=limit * 3,  # Get more to filter
        )

        eligible = []
        for volunteer in volunteers:
            if len(eligible) >= limit:
                break

            result = await self.check_eligibility(
                volunteer.id,
                task_quantity=task_quantity,
                required_skills=required_skills,
                required_certifications=required_certifications,
                delivery_distance_km=delivery_distance_km,
            )

            if result["eligible"]:
                eligible.append(result)

        return eligible