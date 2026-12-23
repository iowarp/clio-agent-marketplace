---
name: after-plan-enter
event: tool_result
tool: plan_enter
title: A study's plan names the answers to test and what decides between them
description: When the main conversation enters Plan Mode, note that a study's plan becomes its hypotheses and checks.
active: true
---
{% if not session.delegated and not tool.is_error %}If this plan is for a study, it can name the possible answers to test and the results that would decide between them. Once it's approved, these become the study's hypotheses and checks (`run-a-study`).{% endif %}
