from pathlib import Path
import subprocess
import sys


PASTA_PROJETO = Path(__file__).resolve().parent
PYTHONW_VENV = PASTA_PROJETO / ".venv" / "Scripts" / "pythonw.exe"
INTERPRETADOR = PYTHONW_VENV if PYTHONW_VENV.exists() else Path(sys.executable)
SCRIPT = PASTA_PROJETO / "custos_mensais.py"

subprocess.Popen([str(INTERPRETADOR), str(SCRIPT)], cwd=PASTA_PROJETO)