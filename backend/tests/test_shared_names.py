"""Shared addresses are named after the team, not one sender (R242)."""
from app.shared_names import team_name


def test_person_speaking_for_team_is_renamed():
    assert team_name("support@orcanos.com", "Prashant from Orcanos") == "Orcanos Support"
    assert team_name("billing@mail.zapier.com", "Wade at Zapier") == "Zapier Billing"
    assert team_name("hello@x.io", "Cindy at Apollo") == "Apollo Team"


def test_brand_names_and_personal_addresses_stay():
    assert team_name("billing@zoom.us", "Zoom") is None
    assert team_name("support@spothero.com", "SpotHero Support") is None
    assert team_name("prashant@orcanos.com", "Prashant from Orcanos") is None
