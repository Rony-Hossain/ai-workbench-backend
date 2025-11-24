import pytest
from workbench.backend.src.core.permissions import Permissions, PermissionLevel


def test_default_permission():
    p = Permissions({'delete': PermissionLevel.NONE})
    assert p.check('delete') == PermissionLevel.NONE
