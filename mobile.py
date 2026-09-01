import re
import streamlit as st
import streamlit.components.v1 as components


def is_mobile() -> bool:
    try:
        ua = st.context.headers.get("User-Agent", "")
        return bool(re.search(r"Mobi|Android|iPhone|iPad|iPod|BlackBerry|Windows Phone", ua, re.I))
    except Exception:
        return False


def apply_mobile_styles() -> None:
    st.markdown(
        """
        <style>
        @media (max-width: 768px) {
            .block-container {
                padding-top: 0.75rem !important;
                padding-left: 0.75rem !important;
                padding-right: 0.75rem !important;
                max-width: 100% !important;
            }
            h1 { font-size: 1.6rem !important; margin-bottom: 0.5rem !important; }
            h2 { font-size: 1.2rem !important; }
            h3 { font-size: 1.1rem !important; }
            .stButton > button {
                min-height: 48px !important;
                font-size: 1rem !important;
            }
            [data-testid="metric-container"] {
                border: 1px solid rgba(49,51,63,0.15);
                border-radius: 8px;
                padding: 0.6rem 0.75rem !important;
            }
            [data-testid="stDataEditor"] { overflow-x: auto; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def inject_pwa_tags() -> None:
    """Inject PWA manifest and Apple home-screen meta tags into the parent document."""
    components.html(
        """
        <script>
        (function () {
            try {
                var doc = window.parent.document;
                function ensure(sel, fn) {
                    if (!doc.querySelector(sel)) fn();
                }
                ensure('link[rel="manifest"]', function () {
                    var l = doc.createElement('link');
                    l.rel = 'manifest';
                    l.href = '/app/static/manifest.json';
                    doc.head.appendChild(l);
                });
                ensure('link[rel="apple-touch-icon"]', function () {
                    var l = doc.createElement('link');
                    l.rel = 'apple-touch-icon';
                    l.href = '/app/static/icon-192.png';
                    doc.head.appendChild(l);
                });
                ensure('meta[name="apple-mobile-web-app-capable"]', function () {
                    var m = doc.createElement('meta');
                    m.name = 'apple-mobile-web-app-capable';
                    m.content = 'yes';
                    doc.head.appendChild(m);
                });
                ensure('meta[name="apple-mobile-web-app-status-bar-style"]', function () {
                    var m = doc.createElement('meta');
                    m.name = 'apple-mobile-web-app-status-bar-style';
                    m.content = 'black-translucent';
                    doc.head.appendChild(m);
                });
                ensure('meta[name="apple-mobile-web-app-title"]', function () {
                    var m = doc.createElement('meta');
                    m.name = 'apple-mobile-web-app-title';
                    m.content = 'Acorns Early';
                    doc.head.appendChild(m);
                });
                ensure('meta[name="theme-color"]', function () {
                    var m = doc.createElement('meta');
                    m.name = 'theme-color';
                    m.content = '#2E7D32';
                    doc.head.appendChild(m);
                });
            } catch (e) {
                // Cross-origin or sandboxed — silent fail
            }
        })();
        </script>
        """,
        height=0,
    )
