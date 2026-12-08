"""The authenticated principal and its department-scoped roles.

Authorization decisions are always made from data loaded server-side for the current
request; nothing here trusts client-supplied roles or departments.
"""

import uuid
from dataclasses import dataclass

from app.models.enums import RoleName
from app.models.user import User

MANAGEMENT_ROLES = frozenset({RoleName.CONVENIENCE_OFFICER, RoleName.CHAIRMAN})
REPORTER_ROLES = frozenset({RoleName.TEACHER, *MANAGEMENT_ROLES})


@dataclass(frozen=True)
class RoleGrant:
    role: RoleName
    department_id: uuid.UUID | None


@dataclass(frozen=True)
class Principal:
    user: User
    grants: tuple[RoleGrant, ...]
    # The session (refresh-token family) the request's access token belongs to.
    session_id: uuid.UUID | None = None

    @property
    def id(self) -> uuid.UUID:
        return self.user.id

    @property
    def is_admin(self) -> bool:
        return any(g.role == RoleName.SYSTEM_ADMIN for g in self.grants)

    def departments_with(self, *roles: RoleName) -> frozenset[uuid.UUID]:
        wanted = set(roles)
        return frozenset(
            g.department_id for g in self.grants if g.role in wanted and g.department_id is not None
        )

    def has_role_in(self, department_id: uuid.UUID, *roles: RoleName) -> bool:
        return department_id in self.departments_with(*roles)

    def managed_departments(self) -> frozenset[uuid.UUID]:
        return self.departments_with(*MANAGEMENT_ROLES)

    def is_manager_of(self, department_id: uuid.UUID) -> bool:
        return department_id in self.managed_departments()

    def is_chairman_of(self, department_id: uuid.UUID) -> bool:
        return self.has_role_in(department_id, RoleName.CHAIRMAN)

    @property
    def role_names(self) -> frozenset[RoleName]:
        return frozenset(g.role for g in self.grants)
