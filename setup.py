"""Download and verify everything the lab needs into ./work. Windows x64, Python 3.11+, standard library only.

Every file is pinned by URL and SHA-256, so each machine gets the same Forge, Java, llama.cpp and model.
Downloads are kept in work/downloads and reused. Rerunning is safe: finished steps are skipped.

    python setup.py                     # NVIDIA GPU, CUDA 13 build (recent driver)
    python setup.py --backend cuda12    # older NVIDIA driver
    python setup.py --backend vulkan    # AMD / Intel GPU
    python setup.py --backend cpu       # no GPU (slow)
"""
import argparse, hashlib, shutil, sys, tarfile, time, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
FORGE = WORK / "forge"
LLM = WORK / "llm"
CACHE = WORK / "downloads"

GH = "https://github.com"
RAW = "https://raw.githubusercontent.com/Card-Forge/forge/forge-2.0.16/forge-ai/src/main/java/forge/ai/"
LLAMA = GH + "/ggml-org/llama.cpp/releases/download/b13435/"

FORGE_TAR = ("forge-installer-2.0.16.tar.bz2", GH + "/Card-Forge/forge/releases/download/forge-2.0.16/forge-installer-2.0.16.tar.bz2",
             "feb1338c2f4a8c62e9289b6270caa7fcc38f2441d5ec4d7cff237c2c1a3b15d0")
JRE = ("OpenJDK21U-jre_x64_windows_hotspot_21.0.13.1_2.zip",
       GH + "/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jre_x64_windows_hotspot_21.0.13.1_2.zip",
       "e15ee1e54a5a3b38027a09cedfa87bc3348d7dd3ce50866dd3d9671d7fffc6c1")
ECJ = ("ecj.jar", "https://repo.maven.apache.org/maven2/org/eclipse/jdt/ecj/3.42.0/ecj-3.42.0.jar",
       "29f6d3918ee02db4400c103bc25dd90a22491c3a395867d9393070cb96a7dd29")
# Forge's own AI sources at the release tag. build.py patches copies of these three files.
SOURCES = [
    ("AiController.java", RAW + "AiController.java", "6ca79880f62dbc58a861c168bd442ec847b35855b00c100f0b35e9eb08cf40bd"),
    ("PlayerControllerAi.java", RAW + "PlayerControllerAi.java", "3eec0312ee37b3acbec73d89b6c153590cefe19ba7438fd351540104a9a547ab"),
    ("AiAttackController.java", RAW + "AiAttackController.java", "e3baf60289d3327f018ca753fca8b0f3c9271cdd5d0fa5afc6d3f32dc6ff4a52"),
]
BACKENDS = {
    "cuda13": [("llama-b13435-bin-win-cuda-13.5-x64.zip", "87fbc108d57e6aad439463efa6d1753702eae45fecbca133616247e5b6737dde"),
               ("cudart-llama-bin-win-cuda-13.5-x64.zip", "c2bf4cc202bfbaaa7a0b75f5082457c3811326947bb216059b72839d844e9cba")],
    "cuda12": [("llama-b13435-bin-win-cuda-12.4-x64.zip", "e40bfae9707afcbc0fb2568e51aa475be055bee84f2c80c09da86b1fc11c59a5"),
               ("cudart-llama-bin-win-cuda-12.4-x64.zip", "8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6")],
    "vulkan": [("llama-b13435-bin-win-vulkan-x64.zip", "3944d9c22ea564b768eff65086dd701686912b9d4c4f88306dff6fe9c35fffc4")],
    "cpu":    [("llama-b13435-bin-win-cpu-x64.zip", "370cb8d2d0c1735a5fb83eec6d4a6916f39566b9fbb864baee9f0d409b47189c")],
}
MODEL = ("Qwen3.5-9B-Q4_K_M.gguf",
         "https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/3885219b6810b007914f3a7950a8d1b469d598a5/Qwen3.5-9B-Q4_K_M.gguf",
         "03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(name, url, digest, folder=CACHE):
    """Download with resume, then verify. Returns the verified path."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    if target.is_file() and sha256(target) == digest:
        print("  ok  ", name, flush=True)
        return target
    part = target.with_name(name + ".part")
    for attempt in range(5):
        offset = part.stat().st_size if part.exists() else 0
        req = urllib.request.Request(url, headers={"User-Agent": "zur-lab-setup", **({"Range": f"bytes={offset}-"} if offset else {})})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                resumed = offset and r.status == 206
                total = offset + int(r.headers.get("Content-Length", 0)) if resumed else int(r.headers.get("Content-Length", 0))
                with part.open("ab" if resumed else "wb") as out:
                    done = offset if resumed else 0
                    last = 0
                    while block := r.read(1 << 21):
                        out.write(block)
                        done += len(block)
                        if total and time.monotonic() - last > 5:
                            print(f"  ...  {name} {done / total:.0%}", flush=True)
                            last = time.monotonic()
            break
        except OSError as e:
            print(f"  retry {name}: {e}", flush=True)
            time.sleep(3)
    else:
        raise SystemExit(f"Could not download {name}")
    if sha256(part) != digest:
        part.unlink()
        raise SystemExit(f"Checksum mismatch for {name}. Deleted it; rerun setup.py.")
    part.replace(target)
    print("  got ", name, flush=True)
    return target


def forge():
    print("Forge 2.0.16 and Java 21")
    engine = FORGE / "engine"
    if not (engine / "forge-gui-desktop-2.0.16-jar-with-dependencies.jar").is_file():
        archive = fetch(*FORGE_TAR)
        print("  extracting Forge (a few minutes)", flush=True)
        tmp = FORGE / "engine.tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        with tarfile.open(archive, "r:bz2") as t:
            t.extractall(tmp, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
        shutil.rmtree(engine, ignore_errors=True)
        tmp.rename(engine)
    if not any((FORGE / "jre").glob("*/bin/java.exe")):
        with zipfile.ZipFile(fetch(*JRE)) as z:
            z.extractall(FORGE / "jre")
    (FORGE / "home").mkdir(exist_ok=True)


def compiler():
    print("Compiler and Forge AI sources")
    LLM.mkdir(parents=True, exist_ok=True)
    for item in [ECJ, *SOURCES]:
        fetch(*item, folder=LLM)


def llama(backend):
    print(f"llama.cpp b13435 ({backend})")
    out = LLM / "llama"
    stamp = out / ".backend"
    if stamp.is_file() and stamp.read_text() == backend and (out / "llama-server.exe").is_file():
        print("  ok   llama-server.exe")
        return
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for name, digest in BACKENDS[backend]:
        with zipfile.ZipFile(fetch(name, LLAMA + name, digest)) as z:
            z.extractall(out)
    stamp.write_text(backend)


def model():
    print("Model (5.7 GB)")
    fetch(*MODEL, folder=LLM)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backend", choices=BACKENDS, default="cuda13")
    p.add_argument("--skip-model", action="store_true", help="skip the 5.7 GB model download")
    args = p.parse_args()
    if sys.platform != "win32":
        raise SystemExit("setup.py installs Windows builds of Java and llama.cpp. See README for other systems.")
    if sys.version_info < (3, 11):
        raise SystemExit("Python 3.11 or newer is required.")
    forge()
    compiler()
    llama(args.backend)
    if not args.skip_model:
        model()
    print("\nCompiling the Forge patch")
    sys.path.insert(0, str(ROOT / "lab" / "Local-Pod"))
    import build
    build.build()
    print("\nReady. Try:  python lab/Local-Pod/campaign.py --games 1 --workers 1")


if __name__ == "__main__":
    main()
