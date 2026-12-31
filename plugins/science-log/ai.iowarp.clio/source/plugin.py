"""The Science log: a study as its agent writes it, a page that shows it, and its report.

An entry is a record of this plugin (``log.py``), so a study is read and written with what every
plugin has. The rules of the log are in ``entries.py``, ``checks.py`` and ``runs.py``. The page
``views/study.html`` is built from ``viewer/`` of this plugin.
"""

from clio import Capability, Plugin, Role, Tab

from .stopping import plan_checks, study_recorded
from .tools import (
    export_measurements,
    link,
    list_studies,
    log_entry,
    query_log,
    set_status,
    write_report,
)
from .view import call, calls, export, study, study_rows


class ScienceLog(Plugin):
    """Record a study as it happens, from the question to the conclusion. The Science log shows
    what was run, which checks held, where results disagree and the evidence behind each claim.
    """

    version = "2.0.0"
    author = "IoWarp Team"
    license = "BSD-3-Clause"
    keywords = ["science", "study", "hypotheses", "provenance"]
    requires = ["delegation", "orchestration"]
    capabilities = [
        Capability.session,
        Capability.records,
        Capability.calls,
        Capability.tasks,
        Capability.artifacts,
        Capability.questions,
        Capability.models,
    ]
    tools = [
        log_entry,
        link,
        set_status,
        query_log,
        list_studies,
        export_measurements,
        write_report,
    ]
    hooks = [study_recorded, plan_checks]
    roles = {"report": Role("Writes the report of a study from its log", title="Study report")}
    data = [study, call, calls, study_rows, export]
    tabs = [
        Tab(
            "study",
            title="Science log",
            titles={
                "es": "Registro científico",
                "el": "Επιστημονικό ημερολόγιο",
                "ja": "サイエンスログ",
            },
            icon="flask-conical",
            page="views/study.html",
            links=["science-entry"],
            sources={"study": study_rows},
        )
    ]
