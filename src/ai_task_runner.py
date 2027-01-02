"""AI görev çalıştırıcı: iptal, zaman aşımı, doğrulama ve yeniden deneme mantığı."""

import queue
import threading
import time
import tkinter as tk

from .ai_errors import is_credit_or_quota_error, sanitize_ai_error
from .common import logger
from .offline_fallback import is_ai_error_response, with_offline_notice

def _set_button_state(button, state):
    if button is None:
        return
    try:
        button.config(state=state)
    except tk.TclError:
        pass



def _run_ai_task(window, button, error_prefix, action, on_success, on_error, offline_fallback=None,
                 provider_getter=None, validator=None, cancel_button=None,
                 timeout_seconds=60, prepare_retry=None):
    """AI görevini arka planda çalıştırır ve sonucu ana iş parçacığında iletir.

    Hata, geçersiz çıktı veya iptal/zaman aşımı durumunda offline_fallback varsa
    yerel çıktı kullanılır. Geçersiz AI çıktısında bir kez yeniden denenir.
    """
    _set_button_state(button, "disabled")
    _set_button_state(cancel_button, "normal")

    request_id = getattr(window, "_ai_request_seq", 0) + 1
    try:
        window._ai_request_seq = request_id
    except (AttributeError, tk.TclError):
        request_id = 0

    results = queue.Queue()
    cancelled = threading.Event()
    started = time.monotonic()
    done = False

    def _is_current():
        return getattr(window, "_ai_request_seq", 0) == request_id

    def _provider():
        return provider_getter() if callable(provider_getter) else ""

    def _offline_result(error_text=None):
        offline_text = with_offline_notice(offline_fallback())
        if not error_text:
            return offline_text
        if is_credit_or_quota_error(text=str(error_text)):
            message = sanitize_ai_error(error_text, _provider())
        else:
            message = str(error_text)
        return f"{message}\n\n{offline_text}"

    def _is_invalid(value):
        return is_ai_error_response(value) or (validator is not None and not validator(value))

    def _finish(ok, value):
        nonlocal done
        if done:
            return
        done = True
        try:
            if ok:
                on_success(value)
            else:
                on_error(value)
        finally:
            _set_button_state(button, "normal")
            _set_button_state(cancel_button, "disabled")

    def _cancelled_result(reason="İsteği siz iptal ettiniz."):
        if offline_fallback is not None:
            try:
                return True, _offline_result(reason)
            except Exception as e:
                logger.error(f"{error_prefix} çevrimdışı yedek başarısız: {e}", exc_info=True)
        return False, reason

    if cancel_button is not None:
        try:
            cancel_button.config(command=cancelled.set)
        except tk.TclError:
            pass

    def worker():
        assistant = getattr(window, "ai_assistant", None)
        if assistant is not None:
            assistant._cancel_event = cancelled
        try:
            value = action()
            if not cancelled.is_set() and _is_invalid(value):
                logger.warning(f"{error_prefix}: AI yanıtı geçersiz, bir kez yeniden deneniyor")
                if callable(prepare_retry):
                    prepare_retry()
                if not cancelled.is_set():
                    value = action()
            if cancelled.is_set() or not _is_current():
                return
            if _is_invalid(value):
                if offline_fallback is not None:
                    logger.warning(f"{error_prefix}: AI yanıtı geçersiz, çevrimdışı moda geçildi")
                    value = _offline_result(value)
                else:
                    logger.warning(f"{error_prefix}: AI yanıtı geçersiz, çevrimdışı yedek yok")
            results.put((True, value))
        except Exception as e:
            if cancelled.is_set():
                return
            logger.error(f"{error_prefix}: {e}", exc_info=True)
            if not _is_current():
                return
            if offline_fallback is not None:
                try:
                    results.put((True, _offline_result()))
                    return
                except Exception as fallback_error:
                    logger.error(f"{error_prefix} çevrimdışı yedek de başarısız: {fallback_error}", exc_info=True)
            if not _is_current():
                return
            results.put((False, sanitize_ai_error(e, _provider())))

    def poll():
        try:
            if not window.winfo_exists() or done:
                return
        except tk.TclError:
            return
        timed_out = (time.monotonic() - started) > timeout_seconds and not cancelled.is_set()
        if not _is_current():
            return
        if cancelled.is_set() or timed_out:
            cancelled.set()
            reason = "İstek zaman aşımına uğradı." if timed_out else "İsteği siz iptal ettiniz."
            ok, value = _cancelled_result(reason)
            _finish(ok, value)
            return
        try:
            ok, value = results.get_nowait()
        except queue.Empty:
            if _is_current():
                window.after(100, poll)
            return
        if not _is_current():
            return
        if cancelled.is_set():
            ok, value = _cancelled_result("İsteği siz iptal ettiniz.")
        _finish(ok, value)

    threading.Thread(target=worker, daemon=True).start()
    window.after(100, poll)
