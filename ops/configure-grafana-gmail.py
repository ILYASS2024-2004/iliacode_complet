"""Configure local Gmail SMTP for the Grafana Compose service."""
import getpass
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

OPS = Path(__file__).resolve().parent
ADDRESS = "ayoubameur.tech@gmail.com"


def configure():
    if not sys.stdin.isatty():
        sys.exit("Ouvre un terminal interactif pour saisir le mot de passe en privé.")
    password = getpass.getpass(f"Mot de passe d’application Google pour {ADDRESS} : ")
    password = password.replace(" ", "")
    if not re.fullmatch(r"[A-Za-z0-9]{16}", password):
        sys.exit("Format attendu : 16 caractères, espaces facultatifs. Configuration inchangée.")
    settings = {
        "GF_SMTP_ENABLED": "true",
        "GF_SMTP_HOST": "smtp.gmail.com:587",
        "GF_SMTP_USER": ADDRESS,
        "GF_SMTP_FROM_ADDRESS": ADDRESS,
        "GF_SMTP_PASSWORD": password,
    }
    path = OPS / ".env"
    previous = path.read_text().splitlines() if path.exists() else []
    kept = [line for line in previous if line.partition("=")[0].strip() not in settings]
    with tempfile.NamedTemporaryFile(mode="w", dir=OPS, delete=False) as temp:
        temp.write("\n".join(kept + [f"{k}={v}" for k, v in settings.items()]) + "\n")
    os.replace(temp.name, path)
    # Existing shell settings cannot silently disable SMTP during recreation.
    subprocess.run(
        ["docker", "compose", "--env-file", str(path), "-f", "docker-compose.yml",
         "--profile", "monitoring", "up", "-d", "--no-deps", "--force-recreate", "grafana"],
        cwd=OPS, env=os.environ | settings, check=True,
    )
    print("Grafana reconfiguré. Dans Contact points → ayoub-email → Test, envoie un test.")


if __name__ == "__main__":
    configure()
