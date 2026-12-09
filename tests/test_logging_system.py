import contextlib
import asyncio
import io
import json
import logging
import multiprocessing
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from sharedframework.logging_system import LoggingManager, _AsyncFileWriter
from sharedframework import LoggingHooks, ObservableDict, SharedFrameworkAPI
from sharedframework.events import EventBus


def make_manager(root):
    return LoggingManager(
        workspace_root=Path(root),
        event_bus=None,
        config={
            "level": "DEBUG",
            "sinks": {
                "console": {"enabled": False},
                "file": {"enabled": True, "path": "logs/app.log"},
            },
        },
    )


def write_process(root, worker):
    manager = make_manager(root)
    for index in range(100):
        manager.emit(event_name="concurrent", message=f"{worker}:{index}")
    manager.close()


def read_records(root):
    files = list((Path(root) / "logs").glob("*.log"))
    return files, [json.loads(line) for path in files for line in path.read_text().splitlines()]


class LoggingTests(unittest.TestCase):
    def test_direct_decorators_log_calls_and_preserve_classes(self):
        with tempfile.TemporaryDirectory() as root:
            manager = make_manager(root)
            hooks = LoggingHooks(manager)

            @manager.log_call
            def double(value):
                return value * 2

            @hooks.call
            class Service:
                def __init__(self, value):
                    if value < 0:
                        raise ValueError("negative")
                    self.value = value

                @manager.log_call
                def compute(self):
                    return self.value * 2

            @manager.log_call
            async def async_double(value):
                return value * 2

            self.assertEqual(double(3), 6)
            service = Service(4)
            self.assertIsInstance(service, Service)
            self.assertEqual(service.compute(), 8)
            with self.assertRaisesRegex(ValueError, "negative"):
                Service(-1)
            self.assertEqual(asyncio.run(async_double(5)), 10)
            manager.close()
            _, records = read_records(root)
            self.assertEqual(
                [record["event_name"] for record in records],
                ["call.double", "call.Service", "call.compute", "call.Service.error", "call.async_double"],
            )
            self.assertEqual(records[3]["error"]["type"], "ValueError")
            self.assertTrue(all(record["args"] is None for record in records))

    def test_api_supports_direct_and_configured_decorators(self):
        with tempfile.TemporaryDirectory() as root:
            api = SharedFrameworkAPI(root)
            manager = api.framework.logging_manager
            manager.configure(overrides={
                "sinks": {
                    "console": {"enabled": False},
                    "file": {"enabled": True, "path": "logs/app.log"},
                },
            })

            @api.log_call
            def direct():
                return 1

            @api.log_call(event_name="custom")
            def configured():
                return 2

            self.assertEqual((direct(), configured()), (1, 2))
            manager.close()
            _, records = read_records(root)
            self.assertEqual([r["event_name"] for r in records], ["call.direct", "custom"])

    def test_daily_rotation_uses_record_date(self):
        with tempfile.TemporaryDirectory() as root:
            manager = make_manager(root)
            with mock.patch("sharedframework.logging_system.time.strftime", side_effect=[
                "2026-12-09T23:59:59", "2026-12-10T00:00:00",
            ]):
                manager.emit(event_name="before")
                manager.emit(event_name="after")
            manager.close()
            files, records = read_records(root)
            self.assertEqual({p.name for p in files}, {"2026_12_09_app.log", "2026_12_10_app.log"})
            self.assertEqual({r["event_name"] for r in records}, {"before", "after"})

    def test_file_io_is_background_and_flush_waits(self):
        with tempfile.TemporaryDirectory() as root:
            started, release = threading.Event(), threading.Event()
            write = _AsyncFileWriter._write

            def slow_write(*args):
                started.set()
                if not release.wait(5):
                    raise TimeoutError("test writer timed out")
                write(*args)

            with mock.patch.object(_AsyncFileWriter, "_write", side_effect=slow_write):
                manager = make_manager(root)
                manager.emit(event_name="queued")
                self.assertTrue(started.wait(5))
                self.assertEqual(read_records(root)[1], [])
                release.set()
                manager.flush()
                self.assertEqual(read_records(root)[1][0]["event_name"], "queued")
                manager.close()

    def test_concurrent_processes_and_threads_preserve_records(self):
        with tempfile.TemporaryDirectory() as root:
            context = multiprocessing.get_context("spawn")
            processes = [context.Process(target=write_process, args=(root, f"p{i}")) for i in range(3)]
            for process in processes:
                process.start()
            manager = make_manager(root)
            threads = [
                threading.Thread(target=lambda n=i: [
                    manager.emit(event_name="concurrent", message=f"t{n}:{j}") for j in range(100)
                ])
                for i in range(3)
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            manager.close()
            for process in processes:
                process.join(20)
                self.assertEqual(process.exitcode, 0)
            files, records = read_records(root)
            self.assertEqual(len(files), 1)
            self.assertEqual(len(records), 600)
            self.assertEqual(len({record["message"] for record in records}), 600)

    def test_logging_and_stream_capture_are_restored(self):
        with tempfile.TemporaryDirectory() as root:
            manager = make_manager(root)
            logger = logging.getLogger("uvicorn.access")
            old_level, old_propagate, old_handlers = logger.level, logger.propagate, list(logger.handlers)
            output, errors = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                manager.capture_python_logging(("uvicorn.access",), replace_handlers=True)
                manager.capture_standard_streams()
                logger.info("access %s", "record")
                print("stdout message")
                print("exception message", file=sys.stderr)
                manager.close()
                self.assertIs(sys.stdout, output)
                self.assertIs(sys.stderr, errors)
            self.assertEqual((logger.level, logger.propagate, logger.handlers), (old_level, old_propagate, old_handlers))
            _, records = read_records(root)
            self.assertEqual(
                {record["message"] for record in records},
                {"access record", "stdout message", "exception message"},
            )

    def test_write_failures_are_reported_by_flush(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "logs").write_text("not a directory")
            manager = make_manager(root)
            manager.emit(event_name="failed")
            with self.assertRaisesRegex(RuntimeError, "log file writes failed"):
                manager.flush()
            manager.close()

    def test_file_writer_retries_transient_open_failure(self):
        with tempfile.TemporaryDirectory() as root:
            manager = make_manager(root)
            manager.set_file_sink_retry_policy(max_attempts=2, initial_backoff_ms=0)
            original_open = Path.open
            attempts = []

            def open_with_transient_failure(path, mode="r", *args, **kwargs):
                if mode == "a" and path.suffix == ".log":
                    attempts.append(path)
                    if len(attempts) == 1:
                        raise PermissionError("transient failure")
                return original_open(path, mode, *args, **kwargs)

            with mock.patch.object(Path, "open", open_with_transient_failure):
                manager.emit(event_name="retried")
                manager.close()
            self.assertEqual(len(attempts), 2)
            self.assertEqual(read_records(root)[1][0]["event_name"], "retried")

    def test_state_event_and_decorator_hooks_can_be_removed(self):
        with tempfile.TemporaryDirectory() as root:
            manager = make_manager(root)
            bus = EventBus()
            state = ObservableDict()
            hooks = LoggingHooks(manager)
            unwatch_state = hooks.watch_state(state, key="watched")
            hooks.watch_events(bus, "orders")

            @hooks.call(event_name="service.compute")
            def compute(value):
                return value * 2

            state["ignored"] = 1
            state["watched"] = 2
            bus.emit("created", {"password": "do-not-log"}, path="orders")
            self.assertEqual(compute(3), 6)
            unwatch_state()
            hooks.close()
            state["watched"] = 3
            bus.emit("ignored", path="orders")
            manager.close()
            _, records = read_records(root)
            self.assertEqual(
                [record["event_name"] for record in records],
                ["state_change", "event.created", "service.compute"],
            )
            self.assertNotIn("do-not-log", json.dumps(records))

    def test_event_hook_does_not_log_its_own_log_events(self):
        with tempfile.TemporaryDirectory() as root:
            bus = EventBus()
            manager = make_manager(root)
            manager.event_bus = bus
            hooks = LoggingHooks(manager)
            hooks.watch_events(bus, "logs")
            bus.emit("application_event", path="logs")
            hooks.close()
            manager.close()
            _, records = read_records(root)
            self.assertEqual([r["event_name"] for r in records], ["event.application_event"])

    @unittest.skipUnless(hasattr(__import__("os"), "fork"), "requires fork")
    def test_inherited_manager_rejects_use_after_fork(self):
        with tempfile.TemporaryDirectory() as root:
            manager = make_manager(root)
            manager.emit(event_name="parent")
            context = multiprocessing.get_context("fork")
            results = context.Queue()

            def child():
                try:
                    manager.emit(event_name="child")
                except RuntimeError as exc:
                    results.put(str(exc))

            process = context.Process(target=child)
            process.start()
            process.join(10)
            self.assertEqual(process.exitcode, 0)
            self.assertIn("after forking", results.get(timeout=2))
            manager.close()


if __name__ == "__main__":
    unittest.main()
