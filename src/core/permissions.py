"""Permission model for sensitive actions."""
from enum import Enum

class PermissionLevel(Enum):
    NONE = 0
    REVIEW = 1
    ALLOW = 2

class Permissions:
    def __init__(self, defaults=None):
        self.defaults = defaults or {}

    def check(self, action: str) -> PermissionLevel:
        return self.defaults.get(action, PermissionLevel.REVIEW)
