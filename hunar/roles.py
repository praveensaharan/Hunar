"""Role permissions, enforced in code (the RoleSpace idea: each role gets a different level of power).

trainee     asks and follows steps; no lock-out on A-critical equipment; every work order needs a supervisor
technician  full floor actions; high-priority orders on A-critical equipment need a supervisor
senior      technician rights, plus approves know-how and records their own voice
supervisor  approves routed work orders and acknowledges alerts
"""

from __future__ import annotations

ROLES = ("trainee", "technician", "senior", "supervisor")
FLOOR_ROLES = ("trainee", "technician", "senior")

LABELS = {
    "trainee": "Trainee",
    "technician": "Technician",
    "senior": "Senior technician",
    "supervisor": "Shift supervisor",
}


def can_isolate(role: str, asset: dict) -> tuple[bool, str]:
    if role == "trainee" and asset.get("criticality") == "A":
        return False, (
            f"{asset['tag']} is A-critical: a trainee may not carry out or confirm lock-out on it. "
            "Tell them to call a certified technician, and offer escalate_to_senior."
        )
    if role not in FLOOR_ROLES:
        return False, f"role {role} does not work on equipment"
    return True, "ok"


def order_route(role: str, asset: dict, priority: str) -> tuple[str, str]:
    """'raise' straight away, or 'supervisor' for approval first, with the reason."""
    if role == "trainee":
        return "supervisor", "work orders from trainees are approved by the shift supervisor"
    if priority == "high" and asset.get("criticality") == "A":
        return "supervisor", f"high-priority work on A-critical {asset['tag']} needs the shift supervisor's approval"
    return "raise", ""


def can_approve(role: str, what: str) -> bool:
    return {"know_how": role == "senior", "work_order": role == "supervisor", "alert": role in ("senior", "supervisor")}[what]


def brief(person: dict) -> str:
    """One line for the system instruction."""
    role = person.get("role", "technician")
    rules = {
        "trainee": "Trainee: may ask and follow steps, may not confirm lock-out on A-critical equipment; all work orders go to the supervisor.",
        "technician": "Technician: full floor actions; high-priority orders on A-critical equipment go to the supervisor.",
        "senior": "Senior technician: full floor actions.",
        "supervisor": "Shift supervisor.",
    }[role]
    return f"You are talking to {person.get('name', 'the technician')} ({rules}) The code enforces these limits."
