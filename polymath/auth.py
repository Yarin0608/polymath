"""The signed-in Google user, read in one place so the app's tests can stand in for a real sign-in."""

import streamlit as st


def user():
    """{"email", "name"} of the signed-in user, or None."""
    u = st.user
    if not getattr(u, "is_logged_in", False):
        return None
    email = (u.get("email") or "").strip().lower()
    return {"email": email, "name": u.get("name") or ""} if email else None
