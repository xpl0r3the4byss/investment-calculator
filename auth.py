import hashlib
import hmac
import os
import streamlit as st
import streamlit.components.v1 as components

from mobile import apply_mobile_styles, inject_pwa_tags

_COOKIE_NAME = "acorns_auth"
_COOKIE_DAYS = 30


def _auth_token(password: str) -> str:
    return hmac.new(password.encode(), b"acorns-auth-v1", hashlib.sha256).hexdigest()


def _read_cookie() -> str | None:
    """Read our auth cookie from the WebSocket upgrade request headers."""
    try:
        header = st.context.headers.get("cookie", "")
        for part in header.split(";"):
            k, _, v = part.strip().partition("=")
            if k.strip() == _COOKIE_NAME:
                return v.strip()
    except Exception:
        pass
    return None


def _write_cookie(value: str) -> None:
    """Inject JS that sets a persistent auth cookie in the browser."""
    components.html(
        f"""<script>
        (function() {{
            var d = new Date();
            d.setTime(d.getTime() + {_COOKIE_DAYS} * 86400000);
            var c = '{_COOKIE_NAME}={value}; expires=' + d.toUTCString() + '; path=/; SameSite=Strict';
            try {{ window.parent.document.cookie = c; }} catch(e) {{}}
            document.cookie = c;
        }})();
        </script>""",
        height=0,
    )


def require_auth() -> None:
    apply_mobile_styles()
    inject_pwa_tags()

    password = os.environ.get("APP_PASSWORD", "")
    if not password:
        return

    if st.session_state.get("authenticated"):
        return

    # Auto-authenticate from persistent cookie (survives pull-to-refresh)
    expected = _auth_token(password)
    if _read_cookie() == expected:
        st.session_state["authenticated"] = True
        return

    # Login form
    _, col, _ = st.columns([1, 2, 1])
    with col:
        st.markdown("## Acorns Early")
        # autocomplete="current-password" (Streamlit defaults password inputs to
        # "new-password") lets desktop password managers offer to fill the login.
        with st.form("_auth_form"):
            entered = st.text_input(
                "Password", type="password", key="_auth_pw",
                autocomplete="current-password",
            )
            signed_in = st.form_submit_button(
                "Sign in", type="primary", use_container_width=True
            )
        if signed_in:
            if entered == password:
                st.session_state["authenticated"] = True
                _write_cookie(expected)
                st.rerun()
            else:
                st.error("Incorrect password")
    st.stop()
