from app.domains.brainstorm.domain.persona.planning_personas import (
    PLANNING_ROLES,
    get_role,
    participating_roles,
    synthesizer_role,
)
from app.domains.brainstorm.domain.value_object.stage import ModelProvider


def test_planning_roles_has_six_personas() -> None:
    assert len(PLANNING_ROLES) == 6
    ids = {r.id for r in PLANNING_ROLES}
    assert ids == {
        "proposer",
        "user_advocate",
        "business_critic",
        "engineering_realist",
        "risk_analyst",
        "synthesizer",
    }


def test_default_selection_includes_three_commercial_roles_plus_synthesizer() -> None:
    defaults = {r.id for r in PLANNING_ROLES if r.is_default_selected}
    assert defaults == {"proposer", "user_advocate", "business_critic", "synthesizer"}


def test_each_provider_is_used_at_least_once() -> None:
    providers = {r.provider for r in PLANNING_ROLES}
    assert ModelProvider.ANTHROPIC in providers
    assert ModelProvider.OPENAI in providers
    assert ModelProvider.GOOGLE in providers


def test_get_role_returns_role_or_none() -> None:
    assert get_role("proposer") is not None
    assert get_role("nonexistent") is None


def test_participating_roles_excludes_synthesizer() -> None:
    selected = ["proposer", "user_advocate", "synthesizer"]
    roles = participating_roles(selected)
    assert {r.id for r in roles} == {"proposer", "user_advocate"}


def test_participating_roles_ignores_unselected() -> None:
    selected = ["proposer", "synthesizer"]
    roles = participating_roles(selected)
    assert {r.id for r in roles} == {"proposer"}


def test_synthesizer_role_is_marked() -> None:
    role = synthesizer_role()
    assert role.id == "synthesizer"
    assert role.is_synthesizer is True
