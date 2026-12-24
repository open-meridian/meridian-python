"""A plugin's process: its role classes registered on one connection and run
(SDK 0.35; spec/each-role-is-one-generated-class, rulings 1005 and 1009 to
1015).

    meridian.run(
        declaration=DECLARATION,
        roles=[Lake(state), Trading(state)],
        pages=pages,
        port=PORT,
        on_settings=state.configure,
        figures=state.figures,
    )

`run` handles SIGTERM and SIGINT, connects (`meridian.connect`, the
declaration registered and the classes whose roles the instance holds
registered on it), waiting for its sidecar for as long as it takes, and
then:

1. delivers the settings to `on_settings`, now and on every change, each an
   instance of the declaration's `@meridian.settings` class where it has
   one, its `.values` every setting delivered, the SDK's own beside the
   class's fields (SDK 0.35.2) -- the first delivery applied before any
   class starts (SDK 0.35.1;
   spec/each-role-is-one-generated-class, its lifecycle), and the watch
   kept as a `run()` is, opened again after a backoff when its stream
   breaks or ends;
2. calls each class's `on_start()`, in the order given;
3. opens the one stream for the union of the rows the classes hear --
   each role's required events and the optional ones a class overrides --
   seeding a row for the classes whose `seed` is true, naming the union of
   their `subjects()`, and handing each delivery to every class hearing
   its row, in order; a class's `hear_again()` opens it again;
4. starts each class's `run()`, restarted after a backoff
   (`meridian.helpers.sessions.Backoff`) when it raises, the failure logged
   and said on the plugin's health;
5. serves `pages` on `port`, sets the figures `figures()` answers on every
   heartbeat, and reports the plugin healthy, "started";

and, when it is stopped, cancels the `run()`s and the stream, calls each
class's `on_stop()` and leaves. `run_async` is the same as a coroutine.

A standby pod (step 3d; the resilience spec's section 7) is the same plugin
beside a sidecar that holds no Lease yet, and that sidecar serves its plugin
only once it takes the instance's. So nothing of the plugin starts before
its sidecar answers -- no settings, no `on_start()`, no stream, no `run()`,
no page -- and a standby opens no session with its vendor while another pod
holds the instance. A sidecar not answering is waited for without limit,
said once a minute, where `connect` alone gives up (`NoSidecar`).

A holder that loses the Lease stops its work and stays as a standby: its
sidecar stops serving it, and once the sidecar has left two heartbeats in a
row unanswered the classes are stopped as for any stop -- the `run()`s, the
stream and the settings watch cancelled, the pages no longer served, each
`on_stop()` called -- and the plugin, in the same process, waits for its
sidecar again as a standby does, without limit. Admitted again, it starts
again from the first settings. So a pod that lost its shard keeps its
plugin's process, and takes the next one with no restart to wait out. What
stops a deposed holder's writes is its sidecar; this stops its work.

An instance whose archive is a bucket (`MERIDIAN_ARCHIVE_BUCKET`) asks it,
before each Register, for at most one key under its own prefix: a cloud's
workload identity trusts an account by its name, and the deployment's
administrator must trust this instance's for the bucket. Refused on auth --
a 401 or 403, or no credential at all -- the plugin does not register (its
pod not Ready), says "the archive's bucket refuses this instance's account
<namespace>/<account>: its workload identity must trust that account
(pluginArchive in values.yaml)" -- the account from MERIDIAN_POD_NAMESPACE
and MERIDIAN_POD_SERVICE_ACCOUNT, or "this instance's account" alone without
both -- and asks again once a minute without limit, so a trust added
later is found without a restart; it never exits for it. A network fault, a
5xx or an ask unanswered in 30 s says nothing of the account: it is said,
and the plugin goes on to register.

The process leaves only when it is stopped, or on a fault of its own: a
refusal (`Refused`), or an exception from a class's `on_start()` or from
serving the pages, raised as it is.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import signal
from collections.abc import Awaitable, Callable, Sequence
from typing import TYPE_CHECKING, Any

import grpc

from .errors import NoSidecar
from .helpers.sessions import Backoff

if TYPE_CHECKING:
    from .client import Plugin
    from .declaration import Declaration
    from .figures import Figure
    from .pages import Pages
    from .receive import Heard
    from .roles._role import RoleBase

__all__ = ["run", "run_async"]

log = logging.getLogger("meridian.run")

#: How often the figures `figures()` answers are set: each heartbeat's.
FIGURES_SECONDS = 10.0

#: How long one attempt to reach the sidecar waits for it, and so how often
#: the wait is said; and the pause before the next, for a sidecar that
#: answered at once that it is not serving.
_ATTEMPT_SECONDS = 60.0
_ATTEMPT_PAUSE_SECONDS = 1.0

#: How often an archive's bucket that refused the pod's account is asked
#: again: a minute, as the wait for a sidecar is said. Fixed, not backed
#: off, so a trust an administrator adds is found within a minute; at one
#: list a minute, its cost is nothing.
_ARCHIVE_CHECK_SECONDS = 60.0

#: How long one ask of the archive's bucket may take before the plugin
#: goes on as for any fault but a refusal: under boto3's own connect and
#: read timeouts and their retries.
_ARCHIVE_ASK_SECONDS = 30.0

#: What a call answers when its sidecar went while it was asked.
_GONE = frozenset(
    {
        grpc.StatusCode.UNAVAILABLE,
        grpc.StatusCode.CANCELLED,
        grpc.StatusCode.FAILED_PRECONDITION,
    }
)


def run(
    declaration: Declaration,
    roles: Sequence[RoleBase],
    *,
    pages: Pages | None = None,
    port: int | None = None,
    on_settings: Callable[[Any], Awaitable[None] | None] | None = None,
    figures: Callable[[], Sequence[Figure]] | None = None,
) -> None:
    """The plugin's process, until it is stopped (see the module)."""
    asyncio.run(
        run_async(
            declaration,
            roles,
            pages=pages,
            port=port,
            on_settings=on_settings,
            figures=figures,
        )
    )


async def run_async(
    declaration: Declaration,
    roles: Sequence[RoleBase],
    *,
    pages: Pages | None = None,
    port: int | None = None,
    on_settings: Callable[[Any], Awaitable[None] | None] | None = None,
    figures: Callable[[], Sequence[Figure]] | None = None,
) -> None:
    """`run`, as a coroutine: until it is cancelled, or the process is sent
    SIGTERM or SIGINT. A sidecar lost stops the classes, and the plugin
    waits for it again (see the module)."""

    # Before anything else: a stop that arrives while connecting is still a
    # stop, and without these the default handler kills the process before
    # it has left its sidecar cleanly.
    stopped = asyncio.Event()
    loop = asyncio.get_running_loop()
    handled: list[signal.Signals] = []
    for stop in (signal.SIGTERM, signal.SIGINT):
        with contextlib.suppress(NotImplementedError, RuntimeError, ValueError):
            loop.add_signal_handler(stop, stopped.set)
            handled.append(stop)
    try:
        while True:
            if not await _archive_trusted(stopped):
                return
            connected = await _connected(declaration, roles, stopped)
            if connected is None:
                return
            async with connected as plugin:
                log.info(
                    "registered as %s, roles %s",
                    plugin.identity.instance_id,
                    ", ".join(plugin.identity.roles) or "none",
                )
                await _Running(
                    plugin,
                    declaration,
                    pages=pages,
                    port=port,
                    on_settings=on_settings,
                    figures=figures,
                ).until(stopped)
            if stopped.is_set() or not plugin._sidecar_lost.is_set():
                return
    finally:
        for stop in handled:
            with contextlib.suppress(Exception):
                loop.remove_signal_handler(stop)


async def _archive_trusted(stopped: asyncio.Event) -> bool:
    """True once the plugin may register as far as its archive goes: it has
    no bucket, its bucket answers, or the ask failed other than on auth or
    took longer than `_ARCHIVE_ASK_SECONDS`, as before there was an ask.
    While the bucket refuses the pod's account, the refusal is said and the
    bucket asked again every `_ARCHIVE_CHECK_SECONDS`, without limit. False
    where the process was stopped first."""
    from . import edge

    if not edge._archive_is_bucket():
        return True
    while True:
        asking = asyncio.ensure_future(asyncio.to_thread(edge._archive_refused))
        stopping = asyncio.ensure_future(stopped.wait())
        try:
            await asyncio.wait(
                {asking, stopping},
                timeout=_ARCHIVE_ASK_SECONDS,
                return_when=asyncio.FIRST_COMPLETED,
            )
        finally:
            stopping.cancel()
        if stopped.is_set():
            return False
        if not asking.done():
            # Its thread ends on boto3's own timeouts; nothing waits for it.
            log.warning(
                "the archive's bucket did not answer within %.0f s at start; going on",
                _ARCHIVE_ASK_SECONDS,
            )
            return True
        answer = asking.result()
        if answer is None:
            return True
        log.error(edge._refused_text())
        log.info(
            "the archive's bucket answered %s; asking it again in %.0f s",
            answer,
            _ARCHIVE_CHECK_SECONDS,
        )
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(stopped.wait(), _ARCHIVE_CHECK_SECONDS)
        if stopped.is_set():
            return False


async def _connected(
    declaration: Declaration, roles: Sequence[RoleBase], stopped: asyncio.Event
) -> Plugin | None:
    """The plugin registered with its sidecar, however long the sidecar
    takes to answer: a standby pod's answers once it takes the instance's
    Lease (see the module). None where the process was stopped first. A
    refusal is raised as `connect` raises it: asking again changes nothing."""
    from .client import connect

    while True:
        attempt = asyncio.ensure_future(
            connect(declaration=declaration, roles=roles, wait=_ATTEMPT_SECONDS)
        )
        stopping = asyncio.ensure_future(stopped.wait())
        try:
            await asyncio.wait({attempt, stopping}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            stopping.cancel()
            if not attempt.done():
                attempt.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await attempt
        if attempt.cancelled():
            return None
        waited = attempt.exception()
        if waited is None:
            if stopped.is_set():
                await attempt.result().leave("stopping")
                return None
            return attempt.result()
        if not isinstance(waited, NoSidecar):
            raise waited
        log.info(
            "waiting for the sidecar at %s; a standby pod waits here for its lease",
            waited.address,
        )
        # One that answered at once that it is not serving is not asked in
        # a tight loop.
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(stopped.wait(), _ATTEMPT_PAUSE_SECONDS)
        if stopped.is_set():
            return None


class _Hearing:
    """The one stream the registered classes hear through (requirement 7)."""

    def __init__(self, plugin: Plugin, roles: Sequence[RoleBase]) -> None:
        self.plugin = plugin
        self.roles = roles
        self.reopen = asyncio.Event()
        self.hearers: dict[str, list[tuple[RoleBase, str]]] = {}
        for role in roles:
            for row in type(role).heard_rows():
                self.hearers.setdefault(row, []).append((role, role.EVENTS[row]))
            role._bind(plugin, self.reopen.set)

    @property
    def seeded(self) -> set[str]:
        """The rows at least one class hearing it seeds."""
        return {row for row, hearing in self.hearers.items() if any(r.seed for r, _ in hearing)}

    def subjects(self) -> tuple[str, ...]:
        """The union of what each class's `subjects()` answers now."""
        return tuple(dict.fromkeys(s for role in self.roles for s in role.subjects()))

    def handler(self, row: str) -> Callable[[Heard[Any]], Awaitable[None]]:
        from .receive import seeding

        hearing = self.hearers[row]

        async def handed(heard: Heard[Any]) -> None:
            for role, method in hearing:
                if seeding.get() and not role.seed:
                    continue
                await getattr(role, method)(heard)

        return handed

    async def follow(self) -> None:
        from .receive import follow

        await follow(
            self.plugin,
            {row: self.handler(row) for row in self.hearers},
            seed=self.seeded,
            subjects=self.subjects,
            reopen=self.reopen,
            _opened=self.opened,
        )

    def opened(self) -> None:
        """The stream is open, or open again: what changes now is heard."""
        for role in self.roles:
            role._stream_opened()


class _Running:
    """The lifecycle, once connected (see the module)."""

    def __init__(
        self,
        plugin: Plugin,
        declaration: Declaration,
        *,
        pages: Pages | None,
        port: int | None,
        on_settings: Callable[[Any], Awaitable[None] | None] | None,
        figures: Callable[[], Sequence[Figure]] | None,
    ) -> None:
        self.plugin = plugin
        self.declaration = declaration
        self.pages = pages
        self.port = port
        self.on_settings = on_settings
        self.figures = figures
        self.failing: dict[str, str] = {}

    async def until(self, stopped: asyncio.Event) -> None:
        plugin = self.plugin
        roles = plugin._roles
        tasks: list[asyncio.Task[None]] = []
        served: Any = None
        started: list[RoleBase] = []
        try:
            if self.on_settings is not None:
                apply, first = self.on_settings, asyncio.Event()
                tasks.append(
                    asyncio.create_task(
                        self._keep("settings", lambda: self._settings(apply, first))
                    )
                )
                # The first settings applied before any class starts.
                if not await _either(first, stopped, plugin._sidecar_lost):
                    return
            for role in roles:
                await role.on_start()
                started.append(role)
            hearing = _Hearing(plugin, roles)
            if hearing.hearers:
                tasks.append(asyncio.create_task(self._keep("hearing", hearing.follow)))
            for role in roles:
                tasks.append(asyncio.create_task(self._keep(_named(role), role.run)))
            if self.figures is not None:
                tasks.append(asyncio.create_task(self._figures(self.figures)))
            if self.pages is not None:
                port = self.port
                if port is None and self.declaration.interface is not None:
                    port = self.declaration.interface.port
                if port is None:
                    raise ValueError("pages are given and no port: name the port they serve on")
                served = self.pages.serve(plugin, port)
                log.info("serving its pages on 127.0.0.1:%d", port)
            # Said on every heartbeat from here on. A sidecar gone while this
            # one was asked (not there, its call cancelled as it stopped, or
            # serving anew without this registration) is not a fault of the
            # plugin's: the heartbeats find it lost, or the next carries the
            # report. Any other refusal is raised.
            try:
                await plugin.report(healthy=True, detail="started")
            except grpc.aio.AioRpcError as failed:
                if failed.code() not in _GONE:
                    raise
            await _either(stopped, plugin._sidecar_lost)
        finally:
            if stopped.is_set():
                log.info("stopping")
            elif plugin._sidecar_lost.is_set():
                log.error(
                    "the sidecar stopped answering: it is gone, or it lost the "
                    "instance's lease; stopping the plugin's classes and waiting "
                    "for it to serve the plugin again"
                )
            for task in tasks:
                task.cancel()
            for task in tasks:
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task
            if served is not None:
                # Its port free for the next serving.
                served.shutdown()
                served.server_close()
            for role in reversed(started):
                try:
                    await role.on_stop()
                except Exception:
                    log.exception("%s's on_stop failed", _named(role))

    async def _settings(
        self, apply: Callable[[Any], Awaitable[None] | None], first: asyncio.Event
    ) -> None:
        """Every delivery of the settings applied, `first` set once one is;
        a stream that ends is raised, so the watch is opened again."""
        typed = getattr(self.declaration, "_typed", None)
        stream = self.plugin.settings(typed)
        async for now in stream:
            done = apply(now)
            if done is not None:
                await done
            first.set()
        raise ConnectionError("the settings stream ended")

    async def _figures(self, figures: Callable[[], Sequence[Figure]]) -> None:
        while True:
            try:
                self.plugin.figures = figures()
            except Exception:
                log.exception("the plugin's figures could not be set")
            await asyncio.sleep(FIGURES_SECONDS)

    async def _keep(self, name: str, work: Callable[[], Awaitable[None]]) -> None:
        """`work` run, and run again after a backoff each time it raises
        (ruling 1012); returning ends it. Once a restarted `work` has run
        steadily for the backoff's `steady_s`, the plugin is healthy again."""
        backoff = Backoff()
        while True:
            running = asyncio.ensure_future(work())
            try:
                if name in self.failing:
                    done, _ = await asyncio.wait({running}, timeout=backoff.steady_s)
                    if not done:
                        backoff.steady()
                        await self._recovered(name)
                await running
                if name in self.failing:
                    await self._recovered(name)
                return
            except asyncio.CancelledError:
                raise
            except Exception as failed:
                wait = backoff.failed()
                log.exception("%s failed; starting it again in %.1f s", name, wait)
                self.failing[name] = f"{name} failed ({type(failed).__name__}: {failed})"
                with contextlib.suppress(Exception):
                    await self.plugin.report(
                        healthy=False, detail="; ".join(self.failing.values())[:200]
                    )
                await asyncio.sleep(wait)
            finally:
                if not running.done():
                    running.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await running

    async def _recovered(self, name: str) -> None:
        self.failing.pop(name, None)
        with contextlib.suppress(Exception):
            if self.failing:
                await self.plugin.report(
                    healthy=False, detail="; ".join(self.failing.values())[:200]
                )
            else:
                await self.plugin.report(healthy=True, detail="started")


async def _either(wanted: asyncio.Event, *ending: asyncio.Event) -> bool:
    """Whether `wanted` was set before any of `ending`."""
    waiting = {asyncio.ensure_future(each.wait()) for each in (wanted, *ending)}
    try:
        await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for each in waiting:
            each.cancel()
    return wanted.is_set()


def _named(role: RoleBase) -> str:
    return f"{type(role).__name__} ({role.role})"
