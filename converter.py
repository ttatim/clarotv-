import os
import subprocess
import tempfile
import shutil
import tarfile
import requests
from pathlib import Path
from datetime import datetime

TOOLS_DIR = Path(__file__).parent / "tools"
APKTOOL_JAR = TOOLS_DIR / "apktool.jar"

def download_apk(url: str, dest: Path) -> Path:
    """Baixa o APK da URL fornecida."""
    print(f"Baixando APK de {url}...")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    with requests.get(url, headers=headers, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)
    return dest

def decompile_apk(apk_path: Path, output_dir: Path) -> Path:
    """Faz engenharia reversa do APK com apktool."""
    if not APKTOOL_JAR.exists():
        raise FileNotFoundError("apktool.jar não encontrado. Rode scripts/install_deps.sh primeiro.")

    print("Decompilando APK com apktool...")
    cmd = [
        "java", "-jar", str(APKTOOL_JAR),
        "d", str(apk_path),
        "-o", str(output_dir),
        "-f"  # force overwrite
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(f"apktool falhou: {result.stderr}")
    return output_dir

def extract_metadata(decoded_dir: Path) -> dict:
    """Extrai metadados básicos do AndroidManifest.xml (via aapt ou parsing simples)."""
    manifest = decoded_dir / "AndroidManifest.xml"
    meta = {
        "package": "com.unknown.app",
        "version": "1.0",
        "version_code": "1",
        "name": "Converted App",
        "description": "App convertido de APK para IPK via reverse engineering",
        "architecture": "all",
        "depends": "",
    }
    if manifest.exists():
        content = manifest.read_text(errors="ignore")
        # Parsing simples (apktool gera XML legível)
        import re
        pkg = re.search(r'package="([^"]+)"', content)
        if pkg:
            meta["package"] = pkg.group(1)
        ver = re.search(r'android:versionName="([^"]+)"', content)
        if ver:
            meta["version"] = ver.group(1)
        code = re.search(r'android:versionCode="([^"]+)"', content)
        if code:
            meta["version_code"] = code.group(1)
        # Tenta pegar o label do app
        label = re.search(r'android:label="([^"]+)"', content)
        if label and not label.group(1).startswith("@"):
            meta["name"] = label.group(1)
    return meta

def create_ipk(decoded_dir: Path, meta: dict, output_ipk: Path) -> Path:
    """Cria um pacote .ipk válido a partir dos arquivos decompilados."""
    print("Criando pacote IPK...")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        control_dir = tmp / "control"
        data_dir = tmp / "data"
        control_dir.mkdir()
        data_dir.mkdir()

        # Copia conteúdo decompilado para data/ (ex: /opt/appname/)
        app_install_path = data_dir / "opt" / meta["package"].replace(".", "_")
        shutil.copytree(decoded_dir, app_install_path, dirs_exist_ok=True)

        # Control file
        control_content = f"""Package: {meta['package'].replace('.', '-')}
Version: {meta['version']}-{meta['version_code']}
Description: {meta['description']}
Source: converted-from-apk
Architecture: {meta['architecture']}
Maintainer: APK2IPK Converter
Section: utils
Priority: optional
Depends: {meta['depends'] or 'none'}
"""
        (control_dir / "control").write_text(control_content)

        # Scripts opcionais (vazios por padrão)
        (control_dir / "postinst").write_text("#!/bin/sh\necho 'App extraído com sucesso.'\n")
        os.chmod(control_dir / "postinst", 0o755)

        # Empacota control.tar.gz
        control_tar = tmp / "control.tar.gz"
        with tarfile.open(control_tar, "w:gz") as tar:
            tar.add(control_dir, arcname=".")

        # Empacota data.tar.gz
        data_tar = tmp / "data.tar.gz"
        with tarfile.open(data_tar, "w:gz") as tar:
            tar.add(data_dir, arcname=".")

        # debian-binary
        (tmp / "debian-binary").write_text("2.0\n")

        # Cria o ar archive (IPK)
        # Ordem: debian-binary, control.tar.gz, data.tar.gz
        subprocess.run([
            "ar", "rcs", str(output_ipk),
            str(tmp / "debian-binary"),
            str(control_tar),
            str(data_tar)
        ], check=True)

    print(f"IPK criado: {output_ipk}")
    return output_ipk

def convert_apk_url_to_ipk(url: str, output_dir: Path) -> Path:
    """Pipeline completo: URL -> IPK."""
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        apk_path = tmp / "app.apk"
        decoded = tmp / "decoded"

        download_apk(url, apk_path)
        decompile_apk(apk_path, decoded)
        meta = extract_metadata(decoded)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = meta["package"].replace(".", "_")[:40]
        ipk_name = f"{safe_name}_{meta['version']}_{timestamp}.ipk"
        ipk_path = output_dir / ipk_name

        create_ipk(decoded, meta, ipk_path)
        return ipk_path
