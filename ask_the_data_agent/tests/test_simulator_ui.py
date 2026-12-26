import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))


def select(app, label, value):
    next(w for w in app.selectbox if w.label == label).select(value).run()
    assert not app.exception


def button(app, label):
    next(w for w in app.button if w.label == label).click().run()
    assert not app.exception


def test_planning_workspace_interactions():
    script = f"import sys; sys.path.insert(0, {str(APP)!r}); import simulator; simulator.render()"
    app = AppTest.from_string(script, default_timeout=30).run()
    assert not app.exception
    select(app, "City", "Hyderabad")
    select(app, "Period", "Week")
    select(app, "Planning workspace", "City Simulator")
    select(app, "City", "Hyderabad")
    vol = next(w for w in app.number_input if w.label == "Orders per night")
    vol.set_value(vol.value * 1.1).run()
    assert not app.exception
    button(app, "Save to comparison")
    button(app, "Reset inputs to historical baseline")
    select(app, "Planning workspace", "Store Optimization")
    next(w for w in app.multiselect if w.label == "Stores to stop operating at night").select("SBEN00").run()
    next(w for w in app.slider if w.label == "Fixed costs actually avoidable (%)").set_value(50).run()
    assert not app.exception
    button(app, "Save to comparison")
    select(app, "Planning workspace", "Delivery Fee Optimization")
    next(w for w in app.slider if "Order change" in w.label).set_value(-20).run()
    assert not app.exception
    select(app, "Planning workspace", "Rider Cost Analysis")
    select(app, "Planning workspace", "Demand Simulation")
    select(app, "City", "Hyderabad")
    select(app, "Store", "SHYD00")
    next(w for w in app.slider if w.label == "Demand change (%)").set_value(20).run()
    assert not app.exception
    button(app, "Save to comparison")
    select(app, "Planning workspace", "Break-even Analysis")
    select(app, "Planning workspace", "Scenario Comparison")
    assert any(w.label == "Export comparison CSV" for w in app.get("download_button"))


def test_simulator_in_existing_app(tmp_path, monkeypatch):
    monkeypatch.setenv("ZIPTTO_CHAT_DB", str(tmp_path / "chat.sqlite3"))
    app = AppTest.from_file(str(APP / "app.py"), default_timeout=30).run()
    assert not app.exception
    button(app, "Scenario Simulator")
    assert any(w.label == "Planning workspace" for w in app.selectbox)
