"""Kelime Öğren - Tkinter canvas için scoped mousewheel bağlaması."""

import threading
import tkinter as tk

_SCOPED_SCROLL_ACTIVE_COUNT = 0
_scoped_scroll_lock = threading.Lock()


def _make_scoped_scroll(canvas: tk.Canvas) -> tuple:
    """
    Canvas için scoped mousewheel binding oluşturur.
    Pointer canvas üzerindeyken aktif, dışında pasif.
    Birden fazla açık pencerede birikme olmaz.

    Returns:
        (bind_fn, unbind_fn) — manuel çağrı için
    """
    def _scroll(event) -> None:
        try:
            if event.num == 5 or getattr(event, 'delta', 0) < 0:
                canvas.yview_scroll(1, "units")
            elif event.num == 4 or getattr(event, 'delta', 0) > 0:
                canvas.yview_scroll(-1, "units")
        except tk.TclError:
            pass  # Canvas yok edildi, sessizce yoksay

    def _bind(event=None) -> None:
        try:
            with _scoped_scroll_lock:
                global _SCOPED_SCROLL_ACTIVE_COUNT
                if _SCOPED_SCROLL_ACTIVE_COUNT == 0:
                    canvas.bind_all("<MouseWheel>", _scroll)
                    canvas.bind_all("<Button-4>", _scroll)
                    canvas.bind_all("<Button-5>", _scroll)
                _SCOPED_SCROLL_ACTIVE_COUNT += 1
        except tk.TclError:
            pass  # ignore intentionally

    def _unbind(event=None) -> None:
        try:
            with _scoped_scroll_lock:
                global _SCOPED_SCROLL_ACTIVE_COUNT
                _SCOPED_SCROLL_ACTIVE_COUNT = max(0, _SCOPED_SCROLL_ACTIVE_COUNT - 1)
                if _SCOPED_SCROLL_ACTIVE_COUNT == 0:
                    canvas.unbind_all("<MouseWheel>")
                    canvas.unbind_all("<Button-4>")
                    canvas.unbind_all("<Button-5>")
        except tk.TclError:
            pass  # ignore intentionally

    canvas.bind("<Enter>", _bind)
    canvas.bind("<Leave>", _unbind)

    return _bind, _unbind
