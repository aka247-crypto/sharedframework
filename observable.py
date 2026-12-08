import asyncio
import contextlib
import contextvars
import inspect
import itertools
import threading
import uuid
import weakref
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, List, Optional


_current_txn_var = contextvars.ContextVar("shared_framework_current_txn", default=None)


@dataclass
class StateEvent:
    type: str
    key: Any = None
    value: Any = None
    old_value: Any = None
    path: List[Any] = field(default_factory=list)
    source: Any = None
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    txn_id: Any = field(default_factory=lambda: _current_txn_var.get())


class Transaction:
    def __init__(self, txn_id: Optional[str] = None):
        self.txn_id = txn_id or uuid.uuid4().hex
        self._token = None

    def __enter__(self):
        self._token = _current_txn_var.set(self.txn_id)
        return self.txn_id

    def __exit__(self, exc_type, exc_val, exc_tb):
        _current_txn_var.reset(self._token)
        return False


class ObservableStateMixin:
    """Mixin for nested state and listener notification.

    This intentionally parallels the patterns observed in the workspace's pyEye/observable
    implementations, but makes them easier to share across projects.
    """

    def __init__(self, *args, **kwargs):
        object.__setattr__(self, "_listeners", [])
        object.__setattr__(self, "_lock", threading.RLock())
        object.__setattr__(self, "_child_observers", {})
        object.__setattr__(self, "_events_paused", 0)
        object.__setattr__(self, "_event_batch", [])
        super().__init__(*args, **kwargs)

    def add_listener(self, callback, event_type=None, key=None, condition=None, bubbles=True):
        if inspect.ismethod(callback):
            callback_ref = weakref.WeakMethod(callback)
            is_weak = True
        else:
            callback_ref = callback
            is_weak = False

        listener = {
            "callback_ref": callback_ref,
            "is_weak": is_weak,
            "event_type": event_type,
            "key": key,
            "condition": condition,
            "bubbles": bubbles,
        }
        self._listeners.append(listener)
        return listener

    def remove_listener(self, listener):
        if listener in self._listeners:
            self._listeners.remove(listener)

    def remove_listener_by_callback(self, callback_func):
        to_remove = []
        for listener in self._listeners:
            cb = listener["callback_ref"]() if listener["is_weak"] else listener["callback_ref"]
            if cb == callback_func:
                to_remove.append(listener)
        for listener in to_remove:
            self.remove_listener(listener)

    def on(self, event_type=None, key=None, condition=None, bubbles=True):
        def wrapper(func):
            self.add_listener(func, event_type, key, condition, bubbles=bubbles)
            return func
        return wrapper

    @contextlib.contextmanager
    def pause_events(self, batch=True):
        self._events_paused += 1
        try:
            yield
        finally:
            self._events_paused -= 1
            if self._events_paused == 0:
                batch_events = list(getattr(self, "_event_batch", []))
                object.__setattr__(self, "_event_batch", [])
                if batch and batch_events:
                    self._notify("batch", key=None, value=batch_events)
                else:
                    for historical_event in batch_events:
                        self._notify(
                            event_type=historical_event.type,
                            key=historical_event.key,
                            value=historical_event.value,
                            old_value=historical_event.old_value,
                            path=historical_event.path,
                            source=historical_event.source,
                        )

    def _notify(self, event_type, key, value=None, old_value=None, path=None, source=None):
        paused = int(getattr(self, "_events_paused", 0) or 0)
        if path is None:
            path = [key]

        if paused > 0:
            if hasattr(self, "_event_batch"):
                self._event_batch.append(StateEvent(
                    type=event_type,
                    key=key,
                    value=value,
                    old_value=old_value,
                    path=path,
                    source=source or self,
                ))
            return

        event = StateEvent(
            type=event_type,
            key=key,
            value=value,
            old_value=old_value,
            path=path,
            source=source or self,
        )

        with self._lock:
            listeners_to_process = list(self._listeners)

        for listener in listeners_to_process:
            try:
                is_bubbled = len(path) > 1
                if is_bubbled and not listener.get("bubbles", True):
                    continue
                if listener["event_type"] and listener["event_type"] != event_type:
                    continue
                if listener["key"] is not None and listener["key"] != key:
                    continue
                if listener["condition"] and not listener["condition"](key, value, old_value):
                    continue

                if listener["is_weak"]:
                    callback = listener["callback_ref"]()
                    if callback is None:
                        with self._lock:
                            if listener in self._listeners:
                                self._listeners.remove(listener)
                        continue
                else:
                    callback = listener["callback_ref"]
            except Exception:
                continue

            if inspect.iscoroutinefunction(callback):
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(callback(event))
                except RuntimeError:
                    asyncio.run(callback(event))
            else:
                callback(event)

    def _make_observable(self, value):
        if isinstance(value, dict) and not isinstance(value, ObservableDict):
            return ObservableDict(value)
        if isinstance(value, list) and not isinstance(value, ObservableList):
            return ObservableList(value)
        return value

    def _attach_child(self, key, value):
        if isinstance(value, ObservableStateMixin):
            self._detach_child(key)

            def bubble_callback(event):
                child_path = list(event.path)
                new_path = [key] + child_path
                self._notify(event.type, event.key, value=event.value, old_value=event.old_value, path=new_path, source=event.source)

            listener_handle = value.add_listener(bubble_callback)
            self._child_observers[key] = (value, listener_handle)

    def _detach_child(self, key):
        if key in self._child_observers:
            child, listener_handle = self._child_observers.pop(key)
            child.remove_listener(listener_handle)

    def to_plain(self):
        if isinstance(self, dict):
            return {k: (v.to_plain() if isinstance(v, ObservableStateMixin) else v) for k, v in self.items()}
        if isinstance(self, list):
            return [item.to_plain() if isinstance(item, ObservableStateMixin) else item for item in self]
        if isinstance(self, set):
            return {item.to_plain() if isinstance(item, ObservableStateMixin) else item for item in self}
        return self


class ObservableDict(dict, ObservableStateMixin):
    def __init__(self, initial=None):
        ObservableStateMixin.__init__(self)
        super().__init__()
        if initial is not None:
            for key, value in dict(initial).items():
                self[key] = value

    def __setitem__(self, key, value):
        old = self.get(key)
        value = self._make_observable(value)
        if isinstance(value, ObservableStateMixin):
            self._attach_child(key, value)
        super().__setitem__(key, value)
        self._notify("set", key, value=value, old_value=old, path=[key], source=self)

    def __delitem__(self, key):
        old = self.get(key)
        super().__delitem__(key)
        self._detach_child(key)
        self._notify("delete", key, value=None, old_value=old, path=[key], source=self)


class ObservableList(list, ObservableStateMixin):
    def __init__(self, iterable=None):
        ObservableStateMixin.__init__(self)
        super().__init__()
        if iterable:
            self.extend(iterable)

    def append(self, item):
        item = self._make_observable(item)
        old = list(self)
        super().append(item)
        if isinstance(item, ObservableStateMixin):
            self._attach_child(len(self) - 1, item)
        self._notify("append", len(self) - 1, value=item, old_value=None, path=[len(self) - 1], source=self)
        return None

    def __setitem__(self, index, value):
        old = self[index]
        value = self._make_observable(value)
        super().__setitem__(index, value)
        if isinstance(value, ObservableStateMixin):
            self._attach_child(index, value)
        self._notify("set", index, value=value, old_value=old, path=[index], source=self)

    def __delitem__(self, index):
        old = self[index]
        super().__delitem__(index)
        self._detach_child(index)
        self._notify("delete", index, value=None, old_value=old, path=[index], source=self)


__all__ = [
    "ObservableStateMixin",
    "ObservableDict",
    "ObservableList",
    "Transaction",
    "StateEvent",
]
