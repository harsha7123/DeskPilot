"""Spoken replies with the voice built into Windows (SAPI): offline, no key, nothing leaves the PC."""
import queue
import threading

_ASYNC, _PURGE = 1, 2


class Speaker:
    def __init__(self):
        self.enabled = True
        self._q: queue.Queue = queue.Queue()
        self._voice = None
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        try:
            import comtypes
            import comtypes.client
            comtypes.CoInitialize()
            self._voice = comtypes.client.CreateObject("SAPI.SpVoice")
            self._voice.Rate = 1
        except Exception:
            self._voice = None
            return
        while True:
            text = self._q.get()
            if text is None:
                self._voice.Speak("", _ASYNC | _PURGE)
                continue
            try:
                self._voice.Speak(text, _ASYNC)
            except Exception:
                pass

    def say(self, text: str):
        if self.enabled and text:
            self._q.put(text[:400])

    def stop(self):
        self._q.put(None)
