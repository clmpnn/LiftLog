"""Where an exercise name leads when you click it.

Links are built while a page is rendered. Nothing is fetched and nothing from
Google is stored.
"""

from urllib.parse import quote_plus


def google_form_url(exercise_name: str) -> str:
    """Return the address of a Google search for how to do an exercise."""
    return "https://www.google.com/search?q=" + quote_plus(f"{exercise_name} form")


def exercise_url(exercise_name: str, reference_url: str | None) -> str:
    """Return the set's own reference if it has one, or the Google search."""
    return reference_url or google_form_url(exercise_name)
