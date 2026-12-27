
"""P3_Hamza — lancer depuis la racine avec py -3.11 run_all.py.
Configuration LLM dans generative-ai/.env.
"""
import argparse
import threading
import logging
import uuid
import io
import wave
import re
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess as sp
import sys
import time
import urllib.request as http
import webbrowser

ROOT = Path(__file__).resolve().parent
LOCAL = Path(os.getenv("LOCALAPPDATA", Path.home()))
WIN = os.name == "nt"
BIN = Path("Scripts/python.exe" if WIN else "bin/python")
HOST = "127.0.0.1"
URL = "http://127.0.0.1:"
HTTP = http.build_opener(http.ProxyHandler({}))
CHILDREN = []
P1, P2, P3, UI = [
    ROOT / d for d in
    ("deep-learning", "generative-ai", "backend", "frontend")
]
LOGS = LOCAL / "classe3d" / "logs" / time.strftime("%Y%m%d-%H%M%S")


def interpreter(key, directory, extras, packages):
    custom = os.getenv(key + "_PYTHON")

    candidates = [Path(custom)] if custom else [
        *(directory / n / BIN for n in (".venv", "venv", "env")),
        *(LOCAL / "venvs" / n / BIN for n in extras),
        ROOT / ".venv" / BIN,
        ROOT / "venv" / BIN,
        Path(sys.executable)
    ]

    for exe in dict.fromkeys(candidates):
        if not exe.is_file():
            continue

        probe = (
            "from importlib.util import find_spec as f; "
            "raise SystemExit(not all(f(p) for p in "
            + repr(packages.split()) + "))"
        )

        try:
            result = sp.run(
                [str(exe.absolute()), "-c", probe],
                cwd=directory,
                stdout=sp.DEVNULL,
                stderr=sp.DEVNULL,
                timeout=15
            )

            if result.returncode == 0:
                print(f"[{key}] {exe}")
                return str(exe.absolute())

            # Installation automatique de Faster-Whisper pour le STT
            if key == "P1" and "faster_whisper" in packages.split():
                print(
                    "[INSTALL] faster-whisper absent ou dependances P1 incompletes."
                )
                print("[INSTALL] Installation de faster-whisper...")

                sp.run(
                    [
                        str(exe.absolute()),
                        "-m",
                        "pip",
                        "install",
                        "--upgrade",
                        "faster-whisper"
                    ],
                    cwd=directory,
                    check=True
                )

                print("[CHECK] Verification des dependances P1...")

                verify = sp.run(
                    [str(exe.absolute()), "-c", probe],
                    cwd=directory,
                    stdout=sp.DEVNULL,
                    stderr=sp.DEVNULL
                )

                if verify.returncode == 0:
                    print("[OK] Faster-Whisper et dependances P1 disponibles.")
                    print(f"[{key}] {exe}")
                    return str(exe.absolute())

                print(
                    "[!] Faster-Whisper installe, mais certaines "
                    "dependances P1 restent absentes."
                )

        except sp.CalledProcessError as exc:
            raise RuntimeError(
                "Installation de faster-whisper echouee. "
                "Verifier Internet et pip dans l'environnement P1."
            ) from exc

        except (OSError, sp.TimeoutExpired):
            continue

    raise RuntimeError(
        f"{key} : Python introuvable ou incomplet ({packages}). "
        f"Definir $env:{key}_PYTHON avec le chemin complet de python.exe."
    )


def environment(folder, python):
    env = dict(os.environ)
    env.update(
        PYTHONUTF8="1",
        PYTHONUNBUFFERED="1"
    )

    if (folder / ".env").is_file():
        code = (
            "import json; from dotenv import dotenv_values; "
            "print(json.dumps(dotenv_values('.env', encoding='utf-8-sig')))"
        )

        proc = sp.run(
            [python, "-c", code],
            cwd=folder,
            env=env,
            capture_output=True
        )

        if proc.returncode or proc.stderr.strip():
            raise RuntimeError(
                f"Verifier {folder.name}/.env et python-dotenv dans P3."
            )

        for k, v in json.loads(proc.stdout).items():
            if v is not None:
                env[k.upper() if WIN else k] = v

        print(f"[env] {folder.name}/.env")

    return env


def fetch(port, path, timeout=3):
    with HTTP.open(URL + str(port) + path, timeout=timeout) as res:
        return res.read()


def alive():
    for name, proc in CHILDREN:
        if proc.poll() is not None:
            raise RuntimeError(
                f"{name} arrete (code {proc.returncode}). "
                f"Voir {LOGS / (name + '.log')}"
            )


def redact(line, env):
    for key, value in env.items():
        if (
            value
            and len(value) >= 6
            and any(
                x in key.upper()
                for x in ("KEY", "TOKEN", "PASSWORD", "SECRET", "DATABASE_URL")
            )
        ):
            line = line.replace(value, "[REDACTED]")

    return re.sub(
        r"gsk_[A-Za-z0-9_-]+",
        "[REDACTED]",
        line
    )


def stream_logs(name, proc, env):
    with (LOGS / (name + ".log")).open("a", encoding="utf-8") as log:
        for raw in proc.stdout:
            line = redact(raw.rstrip(), env)
            entry = f"{time.strftime('%H:%M:%S')} [{name}] {line}"

            print(entry, flush=True)
            log.write(entry + "\n")
            log.flush()


def warmup():
    def request(path, payload, content_type):
        req = http.Request(
            URL + "8001" + path,
            data=payload,
            headers={"Content-Type": content_type}
        )

        with HTTP.open(req, timeout=300) as response:
            return response.read()

    def upload(path, sample, mime):
        boundary = uuid.uuid4().hex

        body = (
            f'--{boundary}\r\n'
            f'Content-Disposition: form-data; name="file"; '
            f'filename="{sample.name}"\r\n'
            f'Content-Type: {mime}\r\n\r\n'
        ).encode() + sample.read_bytes() + (
            f"\r\n--{boundary}--\r\n"
        ).encode()

        return json.loads(
            request(
                path,
                body,
                "multipart/form-data; boundary=" + boundary
            )
        )

    def ocr():
        result = upload(
            "/api/perception/ocr",
            P1 / "poc/samples/equation_01.png",
            "image/png"
        )

        if not result.get("latex", "").strip():
            raise ValueError("OCR vide")

        return result["latex"]

    def stt():
        result = upload(
            "/api/speech/stt",
            P1 / "poc/audio_samples/question_01.m4a",
            "audio/mp4"
        )

        if not result.get("text", "").strip():
            raise ValueError("Transcription vide")

        return "transcription non vide"

    def tts():
        data = request(
            "/api/speech/tts",
            json.dumps({
                "text": "Bonjour, bienvenue en classe."
            }).encode(),
            "application/json"
        )

        with wave.open(io.BytesIO(data), "rb") as audio:
            if not audio.getnframes():
                raise ValueError("Audio vide")

            return f"WAV {audio.getframerate()} Hz"

    failures = []

    for name, test in (
        ("OCR", ocr),
        ("Faster-Whisper", stt)
        
    ):
        start = time.monotonic()
        print(f"[WARMUP] {name} ...", flush=True)

        try:
            detail = test()
            print(
                f"[OK] {name}: {detail} "
                f"({time.monotonic() - start:.2f}s)",
                flush=True
            )

        except Exception as exc:
            failures.append(name)
            print(
                f"[ECHEC] {name}: {type(exc).__name__}: {exc}",
                flush=True
            )

        alive()

    if failures:
        raise RuntimeError(
            "Warm-up incomplet: "
            + ", ".join(failures)
            + ". Voir P1.log; --skip-warmup pour diagnostic."
        )


def launch(name, command, folder, env, port, path, check):
    print(f"[...] {name} : {port}", flush=True)

    proc = sp.Popen(
        command,
        cwd=folder,
        env=env,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        stdin=sp.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=not WIN,
        creationflags=sp.CREATE_NEW_PROCESS_GROUP if WIN else 0
    )

    CHILDREN.append((name, proc))

    threading.Thread(
        target=stream_logs,
        args=(name, proc, env),
        daemon=True
    ).start()

    deadline = time.monotonic() + 300
    reason = "pas de reponse"

    while time.monotonic() < deadline:
        alive()

        try:
            if check(fetch(port, path)):
                print(f"[OK] {name} : {port}", flush=True)
                return

            reason = "reponse inattendue"

        except (OSError, ValueError) as exc:
            reason = str(exc)

        time.sleep(1)

    raise RuntimeError(
        f"{name} indisponible ({reason}). "
        f"Voir {LOGS / (name + '.log')}"
    )


def stop():
    for name, proc in reversed(CHILDREN):
        if proc.poll() is not None:
            continue

        print("[STOP]", name)

        try:
            if WIN:
                sp.run(
                    ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                    stdout=sp.DEVNULL,
                    stderr=sp.DEVNULL,
                    timeout=12
                )
            else:
                os.killpg(proc.pid, signal.SIGTERM)

            proc.wait(timeout=6)

        except (OSError, sp.TimeoutExpired):
            if proc.poll() is None:
                proc.kill()


def model_name(tags, preferred, explicit):
    names = [
        m.get("name", "")
        for m in tags.get("models", [])
    ]

    llama = [
        n for n in names
        if "llama" in n.lower().split(":")[0]
    ]

    for candidate in (preferred, preferred + ":latest"):
        if candidate in llama:
            return candidate

    if not explicit and len(llama) == 1:
        return llama[0]

    if not llama:
        raise RuntimeError(
            "Aucun Llama disponible. "
            "Lancer : ollama pull llama3.2:latest"
        )

    raise RuntimeError(
        "Choisir avec --model parmi : " + ", ".join(llama)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--skip-warmup",
        action="store_true",
        help="Ne pas precharger P1"
    )

    parser.add_argument(
        "--sqlite",
        action="store_true",
        help="Base de demonstration, sans Neon"
    )

    parser.add_argument(
        "--model",
        help="Modele Groq ou Ollama selon LLM_PROVIDER"
    )

    parser.add_argument(
        "--index",
        action="store_true",
        help="Indexer les cours avant P2"
    )

    parser.add_argument("--no-browser", action="store_true")

    parser.add_argument(
        "--check",
        action="store_true",
        help="Preverification sans demarrer"
    )

    args = parser.parse_args()
    os.chdir(ROOT)

    # Verification des fichiers indispensables
    for p in [
        P1 / "p1_api/main.py",
        P2 / "app/main.py",
        P3 / "app/main.py",
        UI / "angular.json"
    ]:
        if not p.is_file():
            raise RuntimeError(
                f"Fichier absent : {p}. Placer run_all.py a la racine."
            )

    if (
        not (P3 / "app/services/lesson_memory.py").is_file()
        or not (P2 / "app/agents/conversation_agent.py").is_file()
    ):
        print("[!] Patch conversation V2 incomplet.")

    # Detection de Python P3
    backend = interpreter(
        "P3",
        P3,
        ["classe3d_p3"],
        "dotenv fastapi uvicorn sqlalchemy sympy edge_tts"
    )

    e1, e2, e3, front = [
        environment(d, backend)
        for d in (P1, P2, P3, UI)
    ]

    e1.setdefault("OCR_ENGINE", "screen2tex")
    e1.setdefault("OCR_MAX_TOKENS", "64")

    # Configuration du fournisseur LLM
    provider = e2.get("LLM_PROVIDER", "groq").strip().lower()

    if provider not in ("groq", "ollama"):
        raise RuntimeError(
            "LLM_PROVIDER doit etre groq ou ollama."
        )

    e2["LLM_PROVIDER"] = provider

    for env in (e1, e3, front):
        env.pop("GROQ_API_KEY", None)

    if provider == "groq":
        if not e2.get("GROQ_API_KEY", "").strip():
            raise RuntimeError(
                "Ajouter GROQ_API_KEY dans generative-ai/.env."
            )

        e2["GROQ_MODEL"] = (
            args.model
            or e2.get("GROQ_MODEL")
            or "openai/gpt-oss-20b"
        )

        print("[P2] Groq :", e2["GROQ_MODEL"])

    # P1 : OCR + Speech-to-Text
    py1 = interpreter(
        "P1",
        P1,
        ["ai_teacher_ocr_alt", "classe3d_p1"],
        "fastapi uvicorn faster_whisper onnxruntime PIL huggingface_hub"
    )

    # P2 : Agents IA et RAG
    py2 = interpreter(
        "P2",
        P2,
        ["classe3d_p2", "ai_teacher_p2"],
        "uvicorn fastapi langgraph qdrant_client sentence_transformers "
        + provider
    )

    print("OCR :", e1["OCR_ENGINE"])

    # if not (
    #     P1 / "models/piper/fr_FR-siwis-medium.onnx"
    # ).is_file():
    #     print(
    #         "[!] Voix Piper absente. "
    #         "La voix de l'avatar utilise Edge TTS sur P3."
    #     )

    if not (
        UI / "public/avatars/avaturn.glb"
    ).is_file():
        print(
            "[!] Avatar de secours prof.glb utilise si disponible."
        )

    # Verification Node et Angular
    node = shutil.which("node")
    cli = UI / "node_modules/@angular/cli/bin/ng.js"

    if not node or not cli.is_file():
        raise RuntimeError(
            "Installer Node puis executer npm ci dans frontend."
        )

    # Verification base de donnees
    if args.sqlite:
        if not (P3 / "run_local.py").is_file():
            raise RuntimeError("backend/run_local.py absent.")

    elif not e3.get("DATABASE_URL"):
        raise RuntimeError(
            "Configurer DATABASE_URL dans backend/.env "
            "ou utiliser --sqlite."
        )

    # Configuration communication P1 / P2 / P3
    e3.update(
        P1_BASE_URL=URL + "8001",
        P2_MODE="http",
        P2_BASE_URL=URL + "8002",
        P2_WORKFLOW_PATH="/workflow/run",
        P2_REQUEST_WRAP="",
        P2_FALLBACK="false"
    )

    e3.setdefault("P2_TIMEOUT_S", "180")

    print(
        "Base :",
        "SQLite demo" if args.sqlite else "DATABASE_URL configuree"
    )

    # Verification des ports
    for port in (8001, 8002, 8000, 4200):
        with socket.socket() as sock:
            try:
                sock.bind((HOST, port))
            except OSError:
                raise RuntimeError(
                    f"Port {port} occupe. "
                    "Arreter le service correspondant puis relancer."
                )

    # Verification LLM Groq
    if provider == "groq":
        probe = (
            "from app.llm import client, model_name; "
            "assert model_name() in "
            "{m.id for m in client().models.list().data}; "
            "print('[OK] Groq : modele accessible')"
        )

        result = sp.run(
            [py2, "-c", probe],
            cwd=P2,
            env=e2,
            stderr=sp.DEVNULL
        )

        if result.returncode:
            raise RuntimeError(
                "Groq inaccessible. Verifier Internet, GROQ_API_KEY, "
                "GROQ_MODEL et le SDK groq."
            )

    # Verification LLM Ollama
    else:
        e2.update(
            OLLAMA_HOST=URL + "11434",
            OLLAMA_BASE_URL=URL + "11434"
        )

        preferred = args.model or e2.get("OLLAMA_MODEL", "")

        if not args.model and "llama" not in preferred.lower():
            preferred = "llama3.2:latest"

        ollama = (
            shutil.which("ollama")
            or str(LOCAL / "Programs/Ollama/ollama.exe")
        )

        try:
            tags = json.loads(fetch(11434, "/api/tags"))
            print("[OK] Ollama deja actif, il restera ouvert.")

        except OSError:
            if not Path(ollama).is_file():
                raise RuntimeError(
                    "Ollama introuvable. "
                    "Installer Ollama ou ouvrir son application."
                )

            if args.check:
                print(
                    "Ollama arrete. Modeles a verifier au lancement."
                )
                return

            LOGS.mkdir(parents=True, exist_ok=True)

            launch(
                "Ollama",
                [ollama, "serve"],
                ROOT,
                dict(os.environ, OLLAMA_HOST=URL + "11434"),
                11434,
                "/api/tags",
                lambda b: "models" in json.loads(b)
            )

            tags = json.loads(fetch(11434, "/api/tags"))

        e2["OLLAMA_MODEL"] = model_name(
            tags,
            preferred,
            bool(args.model)
        )

        print("[OK] Modele P2 :", e2["OLLAMA_MODEL"])

    if args.check:
        print("[OK] Verification terminee.")
        return

    LOGS.mkdir(parents=True, exist_ok=True)
    print("Journaux :", LOGS)

    # Indexation facultative des cours
    if args.index:
        sp.run(
            [py2, "-m", "app.knowledge.ingestion"],
            cwd=P2,
            env=e2,
            check=True
        )

    def api(exe, module, port):
        return [
            exe,
            "-m",
            "uvicorn",
            module,
            "--host",
            HOST,
            "--port",
            str(port)
        ]

    # Demarrage P1
    launch(
        "P1",
        api(py1, "p1_api.main:app", 8001)
        + ["--app-dir", "deep-learning"],
        ROOT,
        e1,
        8001,
        "/health",
        lambda b: json.loads(b).get("status") == "online"
    )

    # Warm-up OCR, Speech-to-Text et Text-to-Speech
    if not args.skip_warmup:
        warmup()

    # Demarrage P2
    launch(
        "P2",
        api(py2, "app.main:app", 8002),
        P2,
        e2,
        8002,
        "/openapi.json",
        lambda b: "/workflow/run" in json.loads(b)["paths"]
    )

    # Demarrage P3
    launch(
        "P3",
        [backend, "run_local.py"]
        if args.sqlite
        else api(backend, "app.main:app", 8000),
        P3,
        e3,
        8000,
        "/health",
        lambda b: bool(json.loads(b).get("status"))
    )

    # Verification de la base
    try:
        fetch(8000, "/health/db", 20)

    except OSError as exc:
        raise RuntimeError(
            "Base inaccessible. "
            "Verifier Neon ou relancer avec --sqlite."
        ) from exc

    # Demarrage Angular
    front["NG_CLI_ANALYTICS"] = "false"

    launch(
        "Angular",
        [
            node,
            str(cli),
            "serve",
            "--host",
            HOST,
            "--port",
            "4200"
        ],
        UI,
        front,
        4200,
        "/",
        lambda b: b"<app-root" in b
    )

    print(
        "Pret : http://127.0.0.1:4200 | Ctrl+C pour arreter",
        flush=True
    )

    if not args.no_browser:
        webbrowser.open(URL + "4200")

    while True:
        alive()
        time.sleep(2)


class Tee:
    def __init__(self, stream, log):
        self.stream = stream
        self.log = log

    def write(self, text):
        self.stream.write(text)
        self.log.write(text)
        self.log.flush()
        return len(text)

    def flush(self):
        self.stream.flush()
        self.log.flush()


if __name__ == "__main__":
    LOGS.mkdir(parents=True, exist_ok=True)

    journal = (
        LOGS / "launcher.log"
    ).open("a", encoding="utf-8")

    sys.stdout = Tee(sys.stdout, journal)
    sys.stderr = Tee(sys.stderr, journal)

    print("Journaux :", LOGS)

    try:
        main()

    except KeyboardInterrupt:
        print("\nArret de la demo.")

    except (
        RuntimeError,
        OSError,
        ValueError,
        sp.SubprocessError
    ) as error:
        print("[ERREUR]", error, file=sys.stderr)
        sys.exit(1)

    finally:
        stop()
