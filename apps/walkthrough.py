"""Exercise the packaged dashboard against the live API within Docker Compose."""

from streamlit.testing.v1 import AppTest


def verify() -> None:
    """Fail the release if a rendered study cannot read the published evidence."""
    app = AppTest.from_file("dashboard.py", default_timeout=30).run()
    assert not app.exception and len(app.sidebar.radio[0].options) == 7
    for page in app.sidebar.radio[0].options:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception and not app.error, page
        if page == "Causal Inference Lab":
            for key in ("policy", "dml"):
                app.main.radio[0].set_value(key).run()
                assert not app.exception and not app.error, key
        print("Verified", page)


if __name__ == "__main__":
    verify()
