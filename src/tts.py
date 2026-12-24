import shutil
import subprocess


class TTSManager:
    """Sistem TTS komutunu kullanır (espeak Linux, say macOS). Bulunamazsa sessizce döner."""

    def speak(self, text: str) -> bool:
        if not text or not text.strip():
            return False

        candidates = (
            ["espeak", "-v", "tr", "-s", "150"],
            ["say", "-v", "tr-TR"],
        )
        for command in candidates:
            if shutil.which(command[0]):
                try:
                    subprocess.run(command + [text], check=False, capture_output=True, timeout=30)
                    return True
                except Exception:
                    continue
        return False
