from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType

from foxboo_signal.collectors.providers import provider_connection_rows
from foxboo_signal.dashboard import _filter_content_items, _filter_insights, _render_provider_adapters, main
from foxboo_signal.ingest.manual import import_csv
from foxboo_signal.pipeline import open_repository, run_analysis, run_niche_report

ROOT = Path(__file__).resolve().parents[1]


class FakeContext:
    def form_submit_button(self, label):
        return False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class SubmitContext(FakeContext):
    def __init__(self, submitted: bool) -> None:
        self.submitted = submitted

    def form_submit_button(self, label):
        return self.submitted


class FakeStreamlit(ModuleType):
    def __init__(self) -> None:
        super().__init__("streamlit")
        self.calls: list[tuple[str, object]] = []

    def set_page_config(self, **kwargs):
        self.calls.append(("set_page_config", kwargs))

    def title(self, value):
        self.calls.append(("title", value))

    def caption(self, value):
        self.calls.append(("caption", value))

    def info(self, value):
        self.calls.append(("info", value))

    def success(self, value):
        self.calls.append(("success", value))

    def warning(self, value):
        self.calls.append(("warning", value))

    def error(self, value):
        self.calls.append(("error", value))

    def columns(self, count):
        self.calls.append(("columns", count))
        return [self for _ in range(count)]

    def metric(self, label, value):
        self.calls.append(("metric", (label, value)))

    def selectbox(self, label, options, format_func=None):
        self.calls.append(("selectbox", label))
        return options[0]

    def text_input(self, label, value="", **kwargs):
        self.calls.append(("text_input", label))
        return value

    def number_input(self, label, min_value=None, max_value=None, value=0, **kwargs):
        self.calls.append(("number_input", label))
        return value

    def checkbox(self, label, value=False, **kwargs):
        self.calls.append(("checkbox", label))
        return value

    def button(self, label):
        self.calls.append(("button", label))
        return False

    def form(self, key):
        self.calls.append(("form", key))
        return FakeContext()

    def subheader(self, value):
        self.calls.append(("subheader", value))

    def json(self, value):
        self.calls.append(("json", value))

    def tabs(self, names):
        self.calls.append(("tabs", names))
        return [FakeContext() for _ in names]

    def expander(self, label):
        self.calls.append(("expander", label))
        return FakeContext()

    def write(self, value):
        self.calls.append(("write", value))

    def download_button(self, label, data, file_name):
        self.calls.append(("download_button", file_name))

    def markdown(self, value, **kwargs):
        self.calls.append(("markdown", value[:40]))

    def dataframe(self, value):
        self.calls.append(("dataframe", len(value)))


def test_dashboard_empty_db_shows_no_projects_message(tmp_path: Path, monkeypatch) -> None:
    fake = FakeStreamlit()
    monkeypatch.setitem(sys.modules, "streamlit", fake)

    main(tmp_path / "empty.sqlite3")

    assert ("info", "No projects yet. Create one with the CLI or MCP.") in fake.calls
    assert ("expander", "Create Project") in fake.calls


def test_dashboard_project_create_form_writes_project(tmp_path: Path, monkeypatch) -> None:
    class CreateProjectStreamlit(FakeStreamlit):
        def text_input(self, label, value="", **kwargs):
            self.calls.append(("text_input", label))
            return {
                "New project name": "Created in dashboard",
                "New project category": "coffee",
                "New project country": "US",
                "New target audience": "travelers",
            }.get(label, value)

        def button(self, label):
            self.calls.append(("button", label))
            return label == "Create Project"

    fake = CreateProjectStreamlit()
    monkeypatch.setitem(sys.modules, "streamlit", fake)
    db_path = tmp_path / "create.sqlite3"

    main(db_path)

    projects = open_repository(db_path).list_projects()
    assert projects[0].name == "Created in dashboard"
    assert projects[0].category == "coffee"
    assert any(call[0] == "success" for call in fake.calls)


def test_dashboard_reads_seeded_db_with_fake_streamlit(tmp_path: Path, monkeypatch) -> None:
    fake = FakeStreamlit()
    monkeypatch.setitem(sys.modules, "streamlit", fake)
    db_path = tmp_path / "dashboard.sqlite3"
    repo = open_repository(db_path)
    project = repo.create_project("Dashboard")
    import_csv(repo, project.id, ROOT / "tests" / "fixtures" / "sample_reviews.csv")
    run_analysis(repo, project.id)
    run_niche_report(repo, project.id)

    main(db_path)

    call_names = [name for name, _ in fake.calls]
    assert "selectbox" in call_names
    assert "json" in call_names
    assert "expander" in call_names
    assert "download_button" in call_names
    assert (
        "tabs",
        [
            "Connections",
            "Pull Data",
            "Overview",
            "Viral Radar",
            "Sources",
            "Content",
            "Insights",
            "Topics",
            "Scores",
            "Reports",
            "Graph",
        ],
    ) in fake.calls
    assert ("subheader", "Source Connections") in fake.calls
    assert ("subheader", "Paid Provider Adapters") in fake.calls
    assert ("subheader", "Pull Data") in fake.calls
    assert ("subheader", "Filters") in fake.calls
    assert ("selectbox", "Insight type filter") in fake.calls
    assert ("selectbox", "Claim risk filter") in fake.calls
    assert ("text_input", "Since") in fake.calls
    assert ("text_input", "Until") in fake.calls
    assert ("text_input", "Provider resume cursor") in fake.calls


def test_dashboard_filter_helpers_apply_content_and_insight_filters(tmp_path: Path) -> None:
    repo = open_repository(tmp_path / "filters.sqlite3")
    project = repo.create_project("Filters")
    source_a = repo.get_or_create_source(project.id, "instagram")
    source_b = repo.get_or_create_source(project.id, "reddit")
    raw_a = repo.insert_raw_item(project_id=project.id, source_id=source_a.id, raw_text="raw a")
    raw_b = repo.insert_raw_item(project_id=project.id, source_id=source_b.id, raw_text="raw b")
    item_a = repo.insert_content_item(
        project_id=project.id,
        source_id=source_a.id,
        raw_item_id=raw_a.id,
        body_text="Viral coffee clip",
        platform="instagram",
        content_type="reel",
    )
    item_b = repo.insert_content_item(
        project_id=project.id,
        source_id=source_b.id,
        raw_item_id=raw_b.id,
        body_text="Long complaint thread",
        platform="reddit",
        content_type="post",
    )
    insight_a = repo.insert_insight(
        project_id=project.id,
        insight_type="trend",
        text="Clip is rising.",
        evidence_item_ids=[item_a.id],
        claim_risk="low",
    )
    repo.insert_insight(
        project_id=project.id,
        insight_type="risk",
        text="Complaint is risky.",
        evidence_item_ids=[item_b.id],
        claim_risk="high",
    )
    filters = {
        "source_id": source_a.id,
        "platform": "instagram",
        "content_type": "reel",
        "insight_type": "trend",
        "claim_risk": "low",
        "query": "coffee",
    }

    filtered_items = _filter_content_items(repo.list_content_items(project.id), filters)
    filtered_insights = _filter_insights(repo.list_insights(project.id), filtered_items, filters)

    assert filtered_items == [item_a]
    assert filtered_insights == [insight_a]


def test_dashboard_provider_settings_form_uses_allowlisted_keys(monkeypatch) -> None:
    class ProviderFormStreamlit(FakeStreamlit):
        def __init__(self) -> None:
            super().__init__()
            self._submitted = False

        def form(self, key):
            self.calls.append(("form", key))
            submit = key == "provider-brandwatch" and not self._submitted
            if submit:
                self._submitted = True
            return SubmitContext(submit)

        def text_input(self, label, value="", **kwargs):
            self.calls.append(("text_input", (label, kwargs.get("type"))))
            return f"value-for-{label}"

        def checkbox(self, label, value=False, **kwargs):
            self.calls.append(("checkbox", label))
            return label == "FOXBOO_SIGNAL_ENABLE_PROVIDER_BRANDWATCH"

    fake = ProviderFormStreamlit()
    saved_calls = []

    def fake_save_provider_settings(provider, values):
        saved_calls.append((provider, values))
        return type(
            "Saved",
            (),
            {"written_keys": sorted(values), "warnings": []},
        )()

    monkeypatch.setattr("foxboo_signal.dashboard.save_provider_settings", fake_save_provider_settings)
    rows = provider_connection_rows({})

    _render_provider_adapters(fake, rows)

    provider, values = saved_calls[0]
    assert provider == "brandwatch"
    assert values["FOXBOO_SIGNAL_ENABLE_PROVIDER_BRANDWATCH"] == "true"
    assert "BRANDWATCH_ACCESS_TOKEN" in values
    assert "BRANDWATCH_PROJECT_ID" in values
    assert "UNRELATED_SECRET" not in values
    assert ("text_input", ("BRANDWATCH_ACCESS_TOKEN", "password")) in fake.calls
    assert any(call[0] == "success" for call in fake.calls)
