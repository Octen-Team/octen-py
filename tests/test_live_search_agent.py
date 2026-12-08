"""Live Search Agent flow against the real API. Each run submits two billed low-tier tasks.

Skipped unless OCTEN_LIVE=1, OCTEN_LIVE_SEARCH_AGENT=1 and OCTEN_API_KEY are set.
"""

import json
import os
import time

import pytest

from octen import Octen
from octen.core.exceptions import OctenAPIError

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("OCTEN_LIVE") != "1"
        or os.environ.get("OCTEN_LIVE_SEARCH_AGENT") != "1"
        or not os.environ.get("OCTEN_API_KEY"),
        reason="set OCTEN_LIVE=1, OCTEN_LIVE_SEARCH_AGENT=1 and OCTEN_API_KEY to run live Search Agent tests",
    ),
]

QUESTION = [{"role": "user", "content": "Who won the 2025 Nobel Prize in Physics?"}]


def _wait(client, task_id, seconds=300):
    deadline = time.time() + seconds
    while True:
        task = client.search_agent.get(task_id)
        if task.status not in ("queued", "running") or time.time() > deadline:
            return task
        time.sleep(3)


def test_live_search_agent_text_answer():
    with Octen() as client:
        created = client.search_agent.create(QUESTION, tier="low")
        assert created.status == "queued" and created.task_id
        task = _wait(client, created.task_id)
        assert task.status == "succeeded", task
        assert task.meta.billed_tier == "low"
        message = task.choices[0].message
        assert message.content and message.annotations
        with pytest.raises(OctenAPIError) as info:
            client.search_agent.get("agent-00000000000000000000000000000000")
        assert info.value.status_code == 404


def test_live_search_agent_json_answer():
    schema = {"type": "object", "properties": {"laureates": {"type": "array", "items": {"type": "string"}}},
              "required": ["laureates"]}
    with Octen() as client:
        created = client.search_agent.create(QUESTION, tier="low",
                                             response_format={"type": "json_schema", "schema": schema})
        task = _wait(client, created.task_id)
        assert task.status == "succeeded", task
        assert isinstance(json.loads(task.choices[0].message.content)["laureates"], list)
