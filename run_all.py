"""P3_Hamza — lancer depuis la racine avec py -3.11 run_all.py. Configuration centralisee dans le .env racine."""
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
P1, P2, P3, UI = [ROOT / d for d in ("deep-learning", "generative-ai", "backend", "frontend")]
LOGS = LOCAL / "classe3d" / "logs" / time.strftime("%Y%m%d-%H%M%S")


# Resolve Python paths before python-dotenv is available.
PATH_KEYS = ("VENV_ROOT", "P1_PYTHON", "P2_PYTHON", "P3_PYTHON")


def paths():
    options = {}
    if CENTRAL.is_file():
        for line in CENTRAL.read_text(encoding="utf-8-sig").splitlines():
            name, sep, value = line.partition("=")
            name = name.strip()
            if sep and name in PATH_KEYS:
                options[name] = value.strip().strip("'").strip('"')
    for k in PATH_KEYS:
        if os.getenv(k):
            options[k] = os.environ[k]
    return options


def location(value):
    return (ROOT / Path(value).expanduser()).absolute()


def selected(key):
    cfg = paths()
    if cfg.get(key + "_PYTHON"):
        return location(cfg[key + "_PYTHON"])
    if cfg.get("VENV_ROOT"):
        return location(cfg["VENV_ROOT"]) / key.lower() / BIN
    return None


CPU_INDEX = "https://download.pytorch.org/whl/cpu"
GPU = re.compile(r"^(?:nvidia(?:-|$)|cuda|cupy|cudnn|tensorrt|triton|pytorch-triton|rocm|onnxruntime-(?:gpu|rocm|directml)|tensorflow-gpu|paddlepaddle-gpu|torch-tensorrt|intel-extension-for-pytorch|flash-attn|xformers)", re.I)


def check_packages(packages):
    for item in packages:
        name = re.sub(r"[-_.]+", "-", item["name"]).lower()
        version = item["version"]
        if GPU.match(name) or (name in {"torch", "torchvision", "torchaudio"}
                               and not version.endswith("+cpu")):
            raise RuntimeError(f"Paquet incompatible CPU: {name} {version}. Utiliser un VENV_ROOT neuf.")


def cpu_install(key, exe, req):
    import tempfile
    pip = [str(exe), "-m", "pip", "--isolated", "--disable-pip-version-check"]
    def audit():
        check_packages(json.loads(sp.check_output(pip + ["list", "--format=json"])))
    audit()
    raw = req.read_bytes()
    content = raw.decode("utf-16" if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else "utf-8-sig")
    pin = re.search(r"(?im)^\s*torch\s*==\s*([0-9.]+)(?:\+cpu)?\s*$", content)
    for line in content.splitlines():
        name = re.split(r"[<>=!~; @\[]", line.strip())[0].replace("_", "-")
        if GPU.match(name):
            raise RuntimeError(f"Dependance GPU interdite dans {req.name}: {name}")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        args = ["install", "--only-binary=:all:", "--index-url", "https://pypi.org/simple",
                "-r", str(req)]
        if key in ("P1", "P2"):
            target = "torch==" + pin[1] + "+cpu" if pin else "torch"
            print(f"[{key}] PyTorch CPU uniquement: {target}", flush=True)
            sp.run(pip + ["download", "--no-deps", "--only-binary=:all:", "--index-url",
                          CPU_INDEX, "--dest", tmp, target], check=True)
            wheel, = work.glob("torch-*.whl")
            if "+cpu-" not in wheel.name:
                raise RuntimeError("Wheel PyTorch sans suffixe +cpu. Installation refusee.")
            args.append(str(wheel))
        report = work / "plan.json"
        sp.run(pip + args + ["--dry-run", "--report", str(report)], cwd=req.parent, check=True)
        plan = json.loads(report.read_text(encoding="utf-8"))["install"]
        check_packages([entry["metadata"] for entry in plan])
        # Install only the wheels in the validated plan. Never resolve a second time.
        if plan:
            locked = work / "approved.txt"
            lines = []
            for entry in plan:
                info = entry["download_info"]
                digest = info.get("archive_info", {}).get("hashes", {}).get("sha256")
                if not digest:
                    raise RuntimeError("Paquet sans empreinte SHA256. Installation interrompue.")
                lines.append(info["url"].split("#")[0] + " --hash=sha256:" + digest)
            locked.write_text("\n".join(lines) + "\n", encoding="utf-8")
            sp.run(pip + ["install", "--no-deps", "--no-index", "--require-hashes",
                          "--only-binary=:all:", "-r", str(locked)], check=True)
    audit()
    sp.run(pip + ["check"], check=True)
    if key in ("P1", "P2"):
        sp.run([str(exe), "-c", "import torch; print('Torch',torch.__version__,'CUDA',torch.version.cuda); raise SystemExit(torch.version.cuda is not None or torch.version.hip is not None)"], check=True)
    print(f"[OK] {key} CPU", flush=True)


def setup_venvs(create_only):
    cfg = paths()
    root = location(cfg.get("VENV_ROOT") or "~/.venvs/classe3d")
    requirements = {"P3": P3/"requirements.txt", "P2": P2/"requirements.txt",
                    "P1": P1/"requirements.txt"}
    for key, req in requirements.items():
        if cfg.get(key + "_PYTHON"):
            print(f"[{key}] Python externe conserve, installation ignoree")
            continue
        folder = root / key.lower()
        exe = folder / BIN
        if not folder.exists():
            print(f"[{key}] Creation de {folder}", flush=True)
            sp.run([sys.executable, "-m", "venv", str(folder)], check=True)
        if not (folder/"pyvenv.cfg").is_file() or not exe.is_file():
            raise RuntimeError(f"Environnement incompatible ou incomplet : {folder}")
        print(f"[{key}] {exe}", flush=True)
        if not create_only:
            cpu_install(key, exe, req)
    print(f"[OK] VENV_ROOT={root}")
    if not cfg.get("VENV_ROOT"):
        print("Ajouter VENV_ROOT=~/.venvs/classe3d au .env existant ou utiliser --init-env.")


def interpreter(key, directory, extras, packages):
    custom = selected(key)
    candidates = [Path(custom)] if custom else [
        Path.home()/".venvs"/"classe3d"/key.lower()/BIN,
        *(directory / n / BIN for n in (".venv", "venv", "env")),
        *(LOCAL / "venvs" / n / BIN for n in extras),
        ROOT / ".venv" / BIN, ROOT / "venv" / BIN, Path(sys.executable)]
    for exe in dict.fromkeys(candidates):
        if not exe.is_file():
            continue
        probe = ("from importlib.util import find_spec as f; "
                 "raise SystemExit(not all(f(p) for p in " + repr(packages.split()) + "))")
        try:
            if sp.run([str(exe.absolute()), "-c", probe], cwd=directory,
                      stdout=sp.DEVNULL, stderr=sp.DEVNULL, timeout=15).returncode == 0:
                print(f"[{key}] {exe}")
                return str(exe.absolute())
        except (OSError, sp.TimeoutExpired):
            continue
    raise RuntimeError(f"{key} : Python introuvable ou incomplet ({packages}). "
                       f"Definir {key}_PYTHON dans .env avec le chemin complet de python.exe.")


SERVICES = {"P1": P1, "P2": P2, "P3": P3, "UI": UI}
CENTRAL = ROOT / ".env"
# Local routes are derived from the processes started by this launcher.
FIXED = {"P3": {"P1_BASE_URL", "P2_MODE", "P2_BASE_URL", "P2_WORKFLOW_PATH", "P2_REQUEST_WRAP"},
         "P2": {"OLLAMA_HOST", "OLLAMA_BASE_URL"}}
PRIVATE = re.compile(r"SECRET|PASSWORD|TOKEN$|API_KEY|CREDENTIAL|DATABASE_URL|PRIVATE_KEY", re.I)


def read_env(path, python):
    if not path.is_file():
        return {}
    code = ("from dotenv import dotenv_values; import json,sys; "
            "print(json.dumps(dotenv_values(sys.argv[1], encoding='utf-8-sig', interpolate=False)))")
    result = sp.run([python, "-c", code, str(path)], cwd=ROOT, capture_output=True, timeout=20)
    if result.returncode or result.stderr.strip():
        raise RuntimeError(f"Verifier la syntaxe de {path} et python-dotenv dans P3.")
    values = json.loads(result.stdout)
    for key, value in values.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) or value is None or "${" in value:
            raise RuntimeError(f"{path}: utiliser NOM=valeur avec des valeurs explicites sans interpolation.")
    return values


def validate_config(data):
    groups = {name: {} for name in SERVICES}
    for key, value in data.items():
        if key in PATH_KEYS:
            continue
        prefix, _, name = key.partition("__")
        if prefix not in groups or not name:
            raise RuntimeError(f"Prefixe invalide pour {key}. Utiliser P1__, P2__, P3__ ou UI__.")
        if name in FIXED.get(prefix, set()):
            raise RuntimeError(f"{key} est deja defini par le lanceur local.")
        if prefix == "UI" and PRIVATE.search(name):
            raise RuntimeError(f"Variable confidentielle interdite dans Angular: {key}")
        if name in ("DATABASE_URL", "GOOGLE_APPLICATION_CREDENTIALS") and prefix != "P3":
            raise RuntimeError(f"{name} doit rester dans P3.")
        if name == "GROQ_API_KEY" and prefix != "P2":
            raise RuntimeError("Utiliser uniquement P2__GROQ_API_KEY.")
        groups[prefix][name] = value
    return groups


def init_env(python):
    if CENTRAL.exists():
        raise RuntimeError(".env existe deja. Aucun fichier modifie.")
    template = ROOT / ".env.example"
    if not template.exists():
        raise RuntimeError("Extraire aussi .env.example a la racine.")
    config = read_env(template, python)
    for prefix, folder in SERVICES.items():
        old = read_env(folder / ".env", python)
        for name, value in old.items():
            if name in FIXED.get(prefix, set()):
                print(f"[env] {prefix} {name} gere par le lanceur local")
                continue
            config[prefix + "__" + name] = value
        print(f"[env] {prefix}: {len(old)} variables locales lues")
    validate_config(config)
    lines = ["# Configuration locale privee. Ne pas partager ni committer."]
    for key in PATH_KEYS:
        if key in config:
            lines.append(f"{key}={config[key]}")
    for prefix, folder in SERVICES.items():
        lines += ["", "# " + folder.name]
        for key, value in config.items():
            if key.startswith(prefix + "__"):
                escaped = value.replace("\\", "\\\\").replace("'", "\\'")
                lines.append(f"{key}='{escaped}'")
    with os.fdopen(os.open(CENTRAL, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    if read_env(CENTRAL, python) != config:
        raise RuntimeError("Verifier la conversion de .env avant lancement.")
    print("[OK] .env cree. Completer les valeurs manquantes puis lancer --check.")


def environments(python):
    if not CENTRAL.is_file():
        raise RuntimeError("Lancer run_all.py --init-env pour creer .env.")
    data = read_env(CENTRAL, python)
    data.update({k: v for k, v in os.environ.items() if k.startswith(tuple(s+"__" for s in SERVICES))})
    groups = validate_config(data)
    managed = {k.upper() for group in groups.values() for k in group}
    base = {k: v for k, v in os.environ.items() if k.upper() not in managed
            and not k.upper().startswith(("P1__", "P2__", "P3__", "UI__", "GROQ_", "FIREBASE_"))
            and not PRIVATE.search(k)}
    base.update(PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    for name, values in groups.items():
        print(f"[env] {name} : {len(values)} variables centralisees")
        if (SERVICES[name] / ".env").exists():
            print(f"[!] {name}: ancien .env present. L'archiver hors du depot apres verification.")
    return [dict(base, **g) for g in groups.values()]


def fetch(port, path, timeout=3):
    with HTTP.open(URL + str(port) + path, timeout=timeout) as res:
        return res.read()


def alive():
    for name, proc in CHILDREN:
        if proc.poll() is not None:
            raise RuntimeError(f"{name} arrete (code {proc.returncode}). Voir {LOGS / (name+'.log')}")


def redact(line, env):
    for key, value in env.items():
        if value and len(value) >= 6 and any(x in key.upper() for x in ("KEY", "TOKEN", "PASSWORD", "SECRET", "DATABASE_URL")):
            line = line.replace(value, "[REDACTED]")
    return re.sub(r"gsk_[A-Za-z0-9_-]+", "[REDACTED]", line)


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
        req = http.Request(URL + "8001" + path, data=payload,
                           headers={"Content-Type": content_type})
        with HTTP.open(req, timeout=300) as response:
            return response.read()

    def upload(path, sample, mime):
        boundary = uuid.uuid4().hex
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{sample.name}"\r\nContent-Type: {mime}\r\n\r\n'.encode()
                + sample.read_bytes() + f"\r\n--{boundary}--\r\n".encode())
        return json.loads(request(path, body, "multipart/form-data; boundary=" + boundary))

    def ocr():
        result = upload("/api/perception/ocr", P1 / "poc/samples/equation_01.png", "image/png")
        if not result.get("latex", "").strip():
            raise ValueError("OCR vide")
        return result["latex"]

    def stt():
        result = upload("/api/speech/stt", P1 / "poc/audio_samples/question_01.m4a", "audio/mp4")
        if not result.get("text", "").strip():
            raise ValueError("Transcription vide")
        return "transcription non vide"

    def tts():
        data = request("/api/speech/tts", json.dumps({"text": "Bonjour, bienvenue en classe."}).encode(), "application/json")
        with wave.open(io.BytesIO(data), "rb") as audio:
            if not audio.getnframes():
                raise ValueError("Audio vide")
            return f"WAV {audio.getframerate()} Hz"

    failures = []
    for name, test in (("OCR", ocr), ("Faster-Whisper", stt), ("Piper", tts)):
        start = time.monotonic()
        print(f"[WARMUP] {name} ...", flush=True)
        try:
            detail = test()
            print(f"[OK] {name}: {detail} ({time.monotonic()-start:.2f}s)", flush=True)
        except Exception as exc:
            failures.append(name)
            print(f"[ECHEC] {name}: {type(exc).__name__}: {exc}", flush=True)
        alive()
    if failures:
        raise RuntimeError("Warm-up incomplet: " + ", ".join(failures) + ". Voir P1.log; --skip-warmup pour diagnostic.")


def launch(name, command, folder, env, port, path, check):
    print(f"[...] {name} : {port}", flush=True)
    proc = sp.Popen(command, cwd=folder, env=env, stdout=sp.PIPE, stderr=sp.STDOUT,
                    stdin=sp.DEVNULL, text=True, encoding="utf-8", errors="replace",
                    start_new_session=not WIN,
                    creationflags=sp.CREATE_NEW_PROCESS_GROUP if WIN else 0)
    CHILDREN.append((name, proc))
    threading.Thread(target=stream_logs, args=(name, proc, env), daemon=True).start()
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
    raise RuntimeError(f"{name} indisponible ({reason}). Voir {LOGS / (name+'.log')}")


def stop():
    for name, proc in reversed(CHILDREN):
        if proc.poll() is not None:
            continue
        print("[STOP]", name)
        try:
            if WIN:
                sp.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                       stdout=sp.DEVNULL, stderr=sp.DEVNULL, timeout=12)
            else:
                os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=6)
        except (OSError, sp.TimeoutExpired):
            if proc.poll() is None:
                proc.kill()


def model_name(tags, preferred, explicit):
    names = [m.get("name", "") for m in tags.get("models", [])]
    llama = [n for n in names if "llama" in n.lower().split(":")[0]]
    for candidate in (preferred, preferred + ":latest"):
        if candidate in llama:
            return candidate
    if not explicit and len(llama) == 1:
        return llama[0]
    if not llama:
        raise RuntimeError("Aucun Llama disponible. Lancer : ollama pull llama3.2:latest")
    raise RuntimeError("Choisir avec --model parmi : " + ", ".join(llama))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-warmup", action="store_true", help="Ne pas precharger P1")
    parser.add_argument("--init-env", action="store_true", help="Importer les anciens .env sans les supprimer")
    setup = parser.add_mutually_exclusive_group()
    setup.add_argument("--setup-venvs", action="store_true", help="Creer les venv et installer les dependances CPU")
    setup.add_argument("--create-venvs", action="store_true", help="Creer les venv sans installer les dependances")
    parser.add_argument("--sqlite", action="store_true", help="Base de demonstration, sans Neon")
    parser.add_argument("--model", help="Modele Groq ou Ollama selon LLM_PROVIDER")
    parser.add_argument("--index", action="store_true", help="Indexer les cours avant P2")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--check", action="store_true", help="Preverification sans demarrer")
    args = parser.parse_args()
    os.chdir(ROOT)
    for p in [P1/"p1_api/main.py", P2/"app/main.py", P3/"app/main.py", UI/"angular.json"]:
        if not p.is_file():
            raise RuntimeError(f"Fichier absent : {p}. Placer run_all.py a la racine.")
    if not (P3/"app/services/lesson_memory.py").is_file() or not (P2/"app/agents/conversation_agent.py").is_file():
        print("[!] Patch conversation V2 incomplet.")
    if args.setup_venvs or args.create_venvs:
        setup_venvs(args.create_venvs)
        return
    backend = interpreter("P3", P3, ["classe3d_p3"], "dotenv fastapi uvicorn sqlalchemy sympy edge_tts")
    if args.init_env:
        return init_env(backend)
    e1, e2, e3, front = environments(backend)
    e1.setdefault("OCR_ENGINE", "screen2tex")
    e1.setdefault("OCR_MAX_TOKENS", "64")
    provider = e2.get("LLM_PROVIDER", "groq").strip().lower()
    if provider not in ("groq", "ollama"):
        raise RuntimeError("LLM_PROVIDER doit etre groq ou ollama.")
    e2["LLM_PROVIDER"] = provider
    for env in (e1, e3, front):
        env.pop("GROQ_API_KEY", None)
    if provider == "groq":
        if not e2.get("GROQ_API_KEY", "").strip():
            raise RuntimeError("Ajouter P2__GROQ_API_KEY dans .env.")
        e2["GROQ_MODEL"] = args.model or e2.get("GROQ_MODEL") or "openai/gpt-oss-20b"
        print("[P2] Groq :", e2["GROQ_MODEL"])
    py1 = interpreter("P1", P1, ["ai_teacher_ocr_alt", "classe3d_p1"],
                      "fastapi uvicorn faster_whisper onnxruntime PIL huggingface_hub")
    py2 = interpreter("P2", P2, ["classe3d_p2", "ai_teacher_p2"],
                      "uvicorn fastapi langgraph qdrant_client sentence_transformers " + provider)
    print("OCR :", e1["OCR_ENGINE"])
    if not (P1/"models/piper/fr_FR-siwis-medium.onnx").is_file():
        print("[!] Voix Piper absente. La voix de l'avatar utilise Edge TTS sur P3.")
    if not (UI/"public/avatars/avaturn.glb").is_file():
        print("[!] Avatar de secours prof.glb utilise si disponible.")
    node = shutil.which("node")
    cli = UI / "node_modules/@angular/cli/bin/ng.js"
    if not node or not cli.is_file():
        raise RuntimeError("Installer Node puis executer npm ci dans frontend.")
    if args.sqlite:
        if not (P3/"run_local.py").is_file():
            raise RuntimeError("backend/run_local.py absent.")
    elif not e3.get("DATABASE_URL"):
        raise RuntimeError("Configurer P3__DATABASE_URL dans .env ou utiliser --sqlite.")
    e3.update(P1_BASE_URL=URL+"8001", P2_MODE="http", P2_BASE_URL=URL+"8002",
              P2_WORKFLOW_PATH="/workflow/run", P2_REQUEST_WRAP="")
    e3.setdefault("P2_FALLBACK", "false")
    e3.setdefault("P2_TIMEOUT_S", "180")
    print("Base :", "SQLite demo" if args.sqlite else "DATABASE_URL configuree")
    for port in (8001, 8002, 8000, 4200):
        with socket.socket() as sock:
            try:
                sock.bind((HOST, port))
            except OSError:
                raise RuntimeError(f"Port {port} occupe. Arreter le service correspondant puis relancer.")
    if provider == "groq":
        probe = ("from app.llm import client, model_name; "
                 "assert model_name() in {m.id for m in client().models.list().data}; print('[OK] Groq : modele accessible')")
        result = sp.run([py2, "-c", probe], cwd=P2, env=e2, stderr=sp.DEVNULL)
        if result.returncode:
            raise RuntimeError("Groq inaccessible. Verifier Internet, GROQ_API_KEY, GROQ_MODEL et le SDK groq.")
    else:
        e2.update(OLLAMA_HOST=URL+"11434", OLLAMA_BASE_URL=URL+"11434")
        preferred = args.model or e2.get("OLLAMA_MODEL", "")
        if not args.model and "llama" not in preferred.lower():
            preferred = "llama3.2:latest"
        ollama = shutil.which("ollama") or str(LOCAL/"Programs/Ollama/ollama.exe")
        try:
            tags = json.loads(fetch(11434, "/api/tags"))
            print("[OK] Ollama deja actif, il restera ouvert.")
        except OSError:
            if not Path(ollama).is_file():
                raise RuntimeError("Ollama introuvable. Installer Ollama ou ouvrir son application.")
            if args.check:
                print("Ollama arrete. Modeles a verifier au lancement.")
                return
            LOGS.mkdir(parents=True, exist_ok=True)
            launch("Ollama", [ollama, "serve"], ROOT, dict(front, OLLAMA_HOST=URL+"11434"),
                   11434, "/api/tags", lambda b: "models" in json.loads(b))
            tags = json.loads(fetch(11434, "/api/tags"))
        e2["OLLAMA_MODEL"] = model_name(tags, preferred, bool(args.model))
        print("[OK] Modele P2 :", e2["OLLAMA_MODEL"])
    if args.check:
        return
    LOGS.mkdir(parents=True, exist_ok=True)
    print("Journaux :", LOGS)
    if args.index:
        sp.run([py2, "-m", "app.knowledge.ingestion"], cwd=P2, env=e2, check=True)

    def api(exe, module, port):
        return [exe, "-m", "uvicorn", module, "--host", HOST, "--port", str(port)]

    launch("P1", api(py1, "p1_api.main:app", 8001) + ["--app-dir", "deep-learning"],
           ROOT, e1, 8001, "/health", lambda b: json.loads(b).get("status") == "online")
    if not args.skip_warmup:
        warmup()
    launch("P2", api(py2, "app.main:app", 8002), P2, e2, 8002, "/openapi.json",
           lambda b: "/workflow/run" in json.loads(b)["paths"])
    launch("P3", [backend, "run_local.py"] if args.sqlite else api(backend, "app.main:app", 8000),
           P3, e3, 8000, "/health", lambda b: bool(json.loads(b).get("status")))
    try:
        fetch(8000, "/health/db", 20)
    except OSError as exc:
        raise RuntimeError("Base inaccessible. Verifier Neon ou relancer avec --sqlite.") from exc
    front.setdefault("NG_CLI_ANALYTICS", "false")
    launch("Angular", [node, str(cli), "serve", "--host", HOST, "--port", "4200"],
           UI, front, 4200, "/", lambda b: b"<app-root" in b)
    print("Pret : http://127.0.0.1:4200  |  Ctrl+C pour arreter", flush=True)
    if not args.no_browser:
        webbrowser.open(URL+"4200")
    while True:
        alive()
        time.sleep(2)


class Tee:
    def __init__(self, stream, log):
        self.stream, self.log = stream, log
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
    journal = (LOGS / "launcher.log").open("a", encoding="utf-8")
    sys.stdout = Tee(sys.stdout, journal)
    sys.stderr = Tee(sys.stderr, journal)
    print("Journaux :", LOGS)
    try:
        main()
    except KeyboardInterrupt:
        print("\nArret de la demo.")
    except (RuntimeError, OSError, ValueError, sp.SubprocessError) as error:
        print("[ERREUR]", error, file=sys.stderr)
        sys.exit(1)
    finally:
        stop()
