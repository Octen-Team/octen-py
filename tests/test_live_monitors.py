"""Live Monitor API flow against the real API. Creates billed, persistent monitors.

Skipped unless OCTEN_LIVE=1, OCTEN_LIVE_MONITOR=1 and OCTEN_API_KEY are set. Monitors are
named "[sdk-live] python <UTC timestamp>", at most two exist at a time, and only the ids
created here are deleted (in finally). The account may be shared: never touch other monitors.
"""

import os
import time
import uuid

import pytest

from octen import AsyncOcten, Octen
from octen.core.exceptions import OctenAPIError

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("OCTEN_LIVE") != "1"
        or os.environ.get("OCTEN_LIVE_MONITOR") != "1"
        or not os.environ.get("OCTEN_API_KEY"),
        reason="set OCTEN_LIVE=1, OCTEN_LIVE_MONITOR=1 and OCTEN_API_KEY to run live Monitor tests",
    ),
]

# Unique per run, so a concurrent run on the same account can't match this run's name filter.
STAMP = time.strftime("%Y%m%d%H%M%S", time.gmtime()) + "-" + uuid.uuid4().hex[:8]
WEBHOOK = "https://example.com/octen-sdk-live"


def _total(client):
    n, cursor = 0, None
    while True:
        page = client.monitors.list(limit=100, cursor=cursor)
        n += len(page.data.monitors)
        cursor = page.data.next_cursor or None
        if not cursor:
            return n


def _delete_by_name(client, name):
    """Delete monitors named exactly `name`: covers a create that ran but lost its response."""
    for monitor in client.monitors.list(name=name, limit=100).data.monitors:
        if monitor.name == name:
            client.monitors.delete(monitor.monitor_id)


def _wait_for_run(client, monitor_id, run_id, seconds=300):
    deadline = time.time() + seconds
    while True:
        run = client.monitors.get_run(monitor_id, run_id)
        if run.data.status in ("completed", "skipped", "failed") or time.time() > deadline:
            return run
        time.sleep(5)


def test_live_monitor_flow():
    client = Octen()
    created = []
    log = []
    try:
        assert _total(client) < 28, "too many monitors on the account; run cleanup.py first"

        m = client.monitors.create(
            type="topic",
            name=f"[sdk-live] python {STAMP}",
            topic={"query": "solid-state battery breakthroughs"},
            schedule={"interval": "30d"},
            metadata={"suite": "sdk-live"},
        )
        mid = m.data.monitor_id
        created.append(mid)
        log.append(("create", mid, m.request_id))

        got = client.monitors.get(mid)
        assert got.data.name == f"[sdk-live] python {STAMP}" and got.data.status == "active"

        found = client.monitors.list(name=STAMP, limit=5)
        assert [x.monitor_id for x in found.data.monitors] == [mid]

        run = _wait_for_run(client, mid, m.data.first_run_id)
        assert run.data.status in ("completed", "skipped", "failed"), run.data.status
        log.append(("first run", run.data.status, run.request_id))
        assert len(client.monitors.list_runs(mid, limit=5).data.runs) >= 1
        client.monitors.list_events(mid, limit=5)

        upd = client.monitors.update(mid, condition="major new results", metadata={"suite": "sdk-live", "step": "update"})
        assert upd.data.condition == "major new results"
        assert client.monitors.update(mid, status="paused").data.status == "paused"
        assert client.monitors.update(mid, status="active").data.status == "active"

        added = client.monitors.update(mid, webhook={"url": WEBHOOK})
        # Compare into booleans: a failed assert must not print a real signing secret.
        first = added.data.webhook.secret
        secret_ok = bool(first) and first.startswith("octen_whsec_")
        assert secret_ok, "adding a webhook did not return an octen_whsec_ secret"
        rotated = client.monitors.update(mid, webhook={"rotate_secret": True}).data.webhook.secret
        rotated_ok = bool(rotated) and rotated != first
        assert rotated_ok, "rotate_secret did not return a new secret"
        removed = client.monitors.update(mid, webhook=None, condition=None)
        assert removed.data.webhook is None and removed.data.condition is None

        manual_run = None
        try:
            trig = client.monitors.trigger(mid)
            assert trig.data.run_id
            manual_run = trig.data.run_id
            log.append(("trigger", trig.data.run_id, trig.request_id))
        except OctenAPIError as e:
            assert e.code == 409101, e  # a run can still be in progress
            log.append(("trigger", "409101", e.request_id))

        # A second trigger within 3 seconds is refused with 429101; a client without retries sees it.
        no_retry = Octen(max_retries=0)
        if manual_run:
            with pytest.raises(OctenAPIError) as again:
                no_retry.monitors.trigger(mid)
            assert again.value.status_code == 429 and again.value.code == 429101, again.value
            log.append(("trigger again", "429101"))
            until = time.time() + 120
            while time.time() < until:
                if client.monitors.get_run(mid, manual_run).data.status in ("completed", "skipped", "failed"):
                    break
                time.sleep(3)
        else:
            log.append(("trigger again", "skipped: the first trigger found a run in progress"))
        # A paused monitor can't be triggered: 409103.
        assert client.monitors.update(mid, status="paused").data.status == "paused"
        with pytest.raises(OctenAPIError) as paused:
            no_retry.monitors.trigger(mid)
        assert paused.value.status_code == 409 and paused.value.code == 409103, paused.value
        log.append(("trigger paused", "409103"))

        page = client.monitors.create(
            type="page", name=f"[sdk-live] python page {STAMP}",
            page={"urls": ["https://example.com/"]}, schedule={"interval": "30d"},
        )
        pid = page.data.monitor_id
        created.append(pid)
        assert client.monitors.get(pid).data.type == "page"
        assert client.monitors.delete(pid).data.status == "deleted"
        created.remove(pid)

        assert client.monitors.delete(mid).data.status == "deleted"
        created.remove(mid)
        with pytest.raises(OctenAPIError) as gone:
            client.monitors.get(mid)
        assert gone.value.status_code == 404 and gone.value.code == 404101
    finally:
        # Try every id on its own: one failed delete must not leave another monitor running.
        failed = []
        for leftover in created:
            try:
                client.monitors.delete(leftover)
            except Exception as e:  # noqa: BLE001
                failed.append((leftover, type(e).__name__))
        for name in (f"[sdk-live] python {STAMP}", f"[sdk-live] python page {STAMP}"):
            try:
                _delete_by_name(client, name)
            except Exception as e:  # noqa: BLE001
                failed.append((name, type(e).__name__))
        try:
            print("live monitor log:", log, "| monitors after:", _total(client), "| cleanup failures:", failed)
        finally:
            client.close()
        assert not failed, f"could not delete {failed}; run cleanup.py"


@pytest.mark.asyncio
async def test_live_async_create_get_delete():
    client = AsyncOcten()
    mid = None
    try:
        m = await client.monitors.create(
            type="topic", name=f"[sdk-live] python async {STAMP}",
            topic={"query": "solid-state battery breakthroughs"}, schedule={"interval": "30d"},
        )
        mid = m.data.monitor_id
        assert (await client.monitors.get(mid)).data.monitor_id == mid
        assert (await client.monitors.delete(mid)).data.status == "deleted"
        mid = None
    finally:
        try:
            try:
                if mid:
                    await client.monitors.delete(mid)
            finally:
                # Runs even if the delete by id failed: a monitor left here keeps billing.
                name = f"[sdk-live] python async {STAMP}"
                for monitor in (await client.monitors.list(name=name, limit=100)).data.monitors:
                    if monitor.name == name:
                        await client.monitors.delete(monitor.monitor_id)
        finally:
            await client.close()
