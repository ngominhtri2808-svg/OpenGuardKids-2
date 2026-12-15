"""Minimal Microsoft Edge WebView2 host inside a Tk window, using only ctypes.

Windows 11 ships the WebView2 runtime; ``webview2/WebView2Loader.dll`` is Microsoft's loader
(SDK 1.0.4402.50, licence beside it). The view shows one local HTML string: it cannot navigate,
open windows or use developer tools.

Windows may deliver WebView2 callbacks while Tk is inside its own loop, where a tkinter call
aborts the process. Callbacks therefore only queue plain data; ``pump`` handles it from Tk.
"""

from __future__ import annotations

import ctypes
import json
import os
import queue
from ctypes import POINTER, c_int, c_ubyte, c_ulong, c_void_p, c_wchar_p
from pathlib import Path
from uuid import UUID

LOADER = Path(__file__).with_name("webview2") / "WebView2Loader.dll"
_SETTINGS4 = "cb56846c-4168-4d53-b04f-03b6d6796ff2"
_SETTINGS8 = "9e6b0e8f-86ad-4e81-8147-a9b5edb68650"
_CONTROLLER2 = "c979903e-d4ca-4228-92eb-47ee3fa96eab"
# The page is local, so the view needs no background traffic or reputation lookups.
_BROWSER_ARGUMENTS = (
    "--disable-background-networking --disable-component-update --disable-features=msSmartScreenProtection"
)


class _Rect(ctypes.Structure):
    _fields_ = [(name, ctypes.c_long) for name in ("left", "top", "right", "bottom")]


class _Color(ctypes.Structure):
    _fields_ = [(name, c_ubyte) for name in ("a", "r", "g", "b")]


def _call(pointer: int, slot: int, *typed_arguments: tuple[object, object]) -> None:
    """Call a COM method by its vtable slot; raises OSError for a failing HRESULT."""
    table = ctypes.cast(pointer, POINTER(POINTER(c_void_p)))[0]
    prototype = ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *(kind for kind, _ in typed_arguments))
    prototype(table[slot])(pointer, *(value for _, value in typed_arguments))


def _get(pointer: int, slot: int) -> int:
    result = c_void_p()
    _call(pointer, slot, (POINTER(c_void_p), ctypes.byref(result)))
    if not result.value:
        raise OSError("WebView2 returned no object")
    return result.value


def _add_ref(pointer: int) -> None:
    table = ctypes.cast(pointer, POINTER(POINTER(c_void_p)))[0]
    ctypes.WINFUNCTYPE(c_ulong, c_void_p)(table[1])(pointer)


def _release(pointer: int | None) -> None:
    if pointer:
        table = ctypes.cast(pointer, POINTER(POINTER(c_void_p)))[0]
        ctypes.WINFUNCTYPE(c_ulong, c_void_p)(table[2])(pointer)


def _query(pointer: int, interface: str) -> int | None:
    identifier = (c_ubyte * 16).from_buffer_copy(UUID(interface).bytes_le)
    result = c_void_p()
    try:
        _call(pointer, 0, (c_void_p, ctypes.addressof(identifier)), (POINTER(c_void_p), ctypes.byref(result)))
    except OSError:
        return None
    return result.value


class _Handler:
    """A COM callback object. It lives as long as Python keeps it, so reference counts are nominal."""

    _QUERY = ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, c_void_p, POINTER(c_void_p))
    _COUNT = ctypes.WINFUNCTYPE(c_ulong, c_void_p)
    _INVOKE = ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, c_void_p, c_void_p)

    def __init__(self, invoke) -> None:
        def query(this, _interface, result):
            result[0] = this
            return 0

        def run(_this, first, second):
            try:
                invoke(first, second)
            except Exception:  # Never let an exception cross the COM boundary.
                pass
            return 0

        self._functions = (self._QUERY(query), self._COUNT(lambda _this: 2), self._COUNT(lambda _this: 1),
                           self._INVOKE(run))
        self._table = (c_void_p * 4)(*(ctypes.cast(function, c_void_p).value for function in self._functions))
        self._object = c_void_p(ctypes.addressof(self._table))
        self.pointer = ctypes.addressof(self._object)


def runtime_version() -> str | None:
    """Installed WebView2 runtime version, or None when the window cannot use it."""
    try:
        loader = ctypes.WinDLL(str(LOADER))
        version = c_wchar_p()
        if loader.GetAvailableCoreWebView2BrowserVersionString(None, ctypes.byref(version)) != 0 or not version.value:
            return None
        text = version.value
        ctypes.windll.ole32.CoTaskMemFree(version)
        return text
    except (AttributeError, OSError):
        return None


class WebViewHost:
    """Show one HTML document in a native window handle. Every method runs on the Tk thread."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        self._events: queue.SimpleQueue[tuple[str, object]] = queue.SimpleQueue()
        self._environment: int | None = None
        self._controller: int | None = None
        self._view: int | None = None
        self._session = 0
        self._handlers: list[_Handler] = []
        self._loader = ctypes.WinDLL(str(LOADER))
        result = ctypes.windll.ole32.CoInitializeEx(None, 2)  # single-threaded apartment
        if result & 0x80000000:
            raise OSError(f"COM initialisation failed ({result & 0xFFFFFFFF:#x})")

    @property
    def ready(self) -> bool:
        return self._view is not None

    def open(self, hwnd: int, size: tuple[int, int], html: str, background: tuple[int, int, int]) -> None:
        self.close()
        self._target = (hwnd, size, html, background)
        if self._environment is not None:
            self._create_controller()
            return
        os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = _BROWSER_ARGUMENTS
        self._data_dir.mkdir(parents=True, exist_ok=True)

        def created(error, environment) -> None:
            if environment:
                _add_ref(environment)
            self._events.put(("environment", environment or f"{(error or 0) & 0xFFFFFFFF:#x}"))

        handler = self._keep(created)
        result = self._loader.CreateCoreWebView2EnvironmentWithOptions(
            None, c_wchar_p(str(self._data_dir)), None, c_void_p(handler.pointer))
        if result != 0:
            raise OSError(f"WebView2 did not start ({result & 0xFFFFFFFF:#x})")

    def _keep(self, invoke) -> _Handler:
        handler = _Handler(invoke)
        self._handlers.append(handler)
        return handler

    def _create_controller(self) -> None:
        session = self._session

        def created(error, controller) -> None:
            if controller:
                _add_ref(controller)
            self._events.put(("controller", (session, controller or f"{(error or 0) & 0xFFFFFFFF:#x}")))

        _call(self._environment, 3, (c_void_p, self._target[0]), (c_void_p, self._keep(created).pointer))

    def _configure(self, controller: int) -> None:
        _, size, html, background = self._target
        self._controller = controller
        second = _query(controller, _CONTROLLER2)
        if second:
            _call(second, 27, (_Color, _Color(255, *background)))
            _release(second)
        self.resize(size)
        view = _get(controller, 25)
        settings = _get(view, 3)
        for slot in (8, 10, 12, 14, 18, 20):  # dialogs, status bar, dev tools, menus, zoom, error page
            _call(settings, slot, (c_int, 0))
        for interface, slots in ((_SETTINGS4, (24, 26, 28)), (_SETTINGS8, (30, 32, 36))):
            extra = _query(settings, interface)
            if extra:
                for slot in slots:  # shortcuts, saved passwords, autofill; pinch, swipe, reputation check
                    _call(extra, slot, (c_int, 0))
                _release(extra)
        _release(settings)
        allowed = [True]

        def navigating(_view, arguments) -> None:
            if allowed[0]:
                allowed[0] = False
            else:
                _call(arguments, 8, (c_int, 1))

        def message(_view, arguments) -> None:
            text = c_wchar_p()
            _call(arguments, 5, (POINTER(c_wchar_p), ctypes.byref(text)))
            value = text.value
            ctypes.windll.ole32.CoTaskMemFree(text)
            self._events.put(("message", value))

        token = ctypes.c_longlong()
        for slot, invoke in (
            (7, navigating), (34, message), (44, lambda _view, arguments: _call(arguments, 6, (c_int, 1))),
            (25, lambda _view, _arguments: self._events.put(("failed", "process"))),
        ):
            _call(view, slot, (c_void_p, self._keep(invoke).pointer), (c_void_p, ctypes.addressof(token)))
        self._view = view
        _call(view, 6, (c_wchar_p, html))

    def resize(self, size: tuple[int, int]) -> None:
        if self._controller is not None:
            _call(self._controller, 6, (_Rect, _Rect(0, 0, *size)))

    def focus(self) -> None:
        if self._controller is not None:
            _call(self._controller, 12, (c_int, 0))

    def send(self, data: object) -> None:
        if self._view is not None:
            _call(self._view, 32, (c_wchar_p, json.dumps(data)))

    def pump(self) -> list[dict[str, object]]:
        """Finish pending start-up steps and return the page's messages. Raises OSError on failure."""
        messages: list[dict[str, object]] = []
        while True:
            try:
                kind, value = self._events.get_nowait()
            except queue.Empty:
                return messages
            if kind == "environment":
                if isinstance(value, str):
                    raise OSError(f"WebView2 environment failed ({value})")
                self._environment = value
                self._create_controller()
            elif kind == "controller":
                session, controller = value
                if isinstance(controller, str):
                    if session == self._session:
                        raise OSError(f"WebView2 window failed ({controller})")
                elif session != self._session:  # Closed again before it was ready.
                    _call(controller, 24)
                    _release(controller)
                else:
                    self._configure(controller)
            elif kind == "failed":
                raise OSError("WebView2 stopped")
            elif isinstance(value, str) and len(value) <= 2000:
                try:
                    message = json.loads(value)
                except ValueError:
                    continue
                if isinstance(message, dict):
                    messages.append(message)

    def close(self) -> None:
        """Free the browser processes; ``open`` can show the page again."""
        self._session += 1
        view, controller, self._view, self._controller = self._view, self._controller, None, None
        _release(view)
        if controller:
            try:
                _call(controller, 24)
            except OSError:
                pass
            _release(controller)
