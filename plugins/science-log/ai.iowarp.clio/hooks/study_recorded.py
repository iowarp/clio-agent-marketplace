"""A turn does not end on a study the Science log shows in the wrong state.

The check is the log's own (built into CLIO, like its tools): a branch that holds a
conclusion while its question or an experiment is still undecided is held once per
unchanged undecided set, so ``set_status`` can settle them (or defer a method the person
keeps for later); work that ran after the study's last entry holds the turn once, and the
agent records it or ends the turn again.
"""

from clio_agent.gact.science_log.finish_state import stop_decision
from clio_agent.sdk import hook


@hook("stop", id="study-recorded")
def study_recorded(ev):
    held_before = bool((ev.payload or {}).get("stop_hook_active"))
    found = stop_decision(ev.session_id, held_before=held_before)
    if found is None:
        return None
    return {"decision": found["decision"], "reason": found["reason"]}
