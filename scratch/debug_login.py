"""Run only the isolated login fixture. Never print credentials or tokens."""
if __name__ == '__main__':
    from pathlib import Path
    import subprocess
    import sys
    raise SystemExit(subprocess.call(
        [sys.executable, '-m', 'unittest', 'test_backend.ECGPlatformTestCase.test_login_invalid_credentials'],
        cwd=Path(__file__).resolve().parents[1]))
