import os
import subprocess
import tempfile
import shutil
import tarfile
import json
import re
import requests
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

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
        "-f"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(f"apktool falhou: {result.stderr}")
    return output_dir

def extract_metadata(decoded_dir: Path) -> Dict[str, Any]:
    """Extrai metadados básicos do AndroidManifest.xml."""
    manifest = decoded_dir / "AndroidManifest.xml"
    meta = {
        "package": "com.unknown.app",
        "version": "1.0.0",
        "version_code": "1",
        "name": "Converted App",
        "description": "App convertido de APK para webOS IPK",
    }
    if manifest.exists():
        content = manifest.read_text(errors="ignore")
        pkg = re.search(r'package="([^"]+)"', content)
        if pkg:
            meta["package"] = pkg.group(1)
        ver = re.search(r'android:versionName="([^"]+)"', content)
        if ver:
            v = ver.group(1)
            parts = re.findall(r'\d+', v)
            if len(parts) >= 3:
                meta["version"] = f"{parts[0]}.{parts[1]}.{parts[2]}"
            elif len(parts) == 2:
                meta["version"] = f"{parts[0]}.{parts[1]}.0"
            elif len(parts) == 1:
                meta["version"] = f"{parts[0]}.0.0"
        code = re.search(r'android:versionCode="([^"]+)"', content)
        if code:
            meta["version_code"] = code.group(1)
        label = re.search(r'android:label="([^"]+)"', content)
        if label and not label.group(1).startswith("@"):
            meta["name"] = label.group(1)[:50]
    return meta

def create_webos_app_structure(decoded_dir: Path, meta: Dict[str, Any], app_dir: Path) -> None:
    """Cria estrutura de app webOS compatível (webOS 4.5 ~ 26)."""
    app_dir.mkdir(parents=True, exist_ok=True)

    app_id = meta["package"].replace(".", "_")[:40]
    appinfo = {
        "id": app_id,
        "version": meta["version"],
        "vendor": "APK2IPK Converter",
        "type": "web",
        "main": "index.html",
        "title": meta["name"],
        "icon": "icon.png",
        "largeIcon": "icon.png",
        "appDescription": meta["description"],
        "resolution": "1920x1080",
        "visible": True,
        "trustLevel": "default"
    }
    (app_dir / "appinfo.json").write_text(json.dumps(appinfo, indent=2, ensure_ascii=False))

    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{meta['name']}</title>
    <style>
        body {{ margin: 0; background: #000; color: #fff; font-family: sans-serif; text-align: center; padding: 40px; }}
        h1 {{ font-size: 48px; }}
        p {{ font-size: 24px; }}
    </style>
</head>
<body>
    <h1>{meta['name']}</h1>
    <p>Pacote gerado a partir de APK Android.</p>
    <p>ID: {app_id}</p>
    <p>Versão: {meta['version']}</p>
    <p style="margin-top: 40px; font-size: 18px; color: #aaa;">
        Este é um app webOS básico. O conteúdo original do APK foi extraído para análise.<br>
        Para funcionalidade completa, é necessário portar a lógica para HTML/JS.
    </p>
</body>
</html>
"""
    (app_dir / "index.html").write_text(html)

    icon_bytes = bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
        "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
    )
    (app_dir / "icon.png").write_bytes(icon_bytes)

    assets = decoded_dir / "assets"
    if assets.exists():
        dest_assets = app_dir / "assets"
        shutil.copytree(assets, dest_assets, dirs_exist_ok=True)

def validate_webos_package(app_dir: Path) -> None:
    """Valida a estrutura do app antes de empacotar para evitar problemas no dispositivo."""
    errors = []

    appinfo_path = app_dir / "appinfo.json"
    if not appinfo_path.exists():
        errors.append("appinfo.json ausente")
    else:
        try:
            info = json.loads(appinfo_path.read_text())
            required = ["id", "version", "type", "main", "title", "icon"]
            for field in required:
                if field not in info:
                    errors.append(f"appinfo.json sem campo obrigatório: {field}")
            if info.get("type") != "web":
                errors.append("type deve ser 'web' para compatibilidade")
            if not re.match(r"^\d+\.\d+\.\d+$", info.get("version", "")):
                errors.append("version deve estar no formato X.Y.Z")
        except json.JSONDecodeError:
            errors.append("appinfo.json inválido (JSON malformado)")

    if not (app_dir / "index.html").exists():
        errors.append("index.html ausente")
    if not (app_dir / "icon.png").exists():
        errors.append("icon.png ausente")

    total_size = sum(f.stat().st_size for f in app_dir.rglob("*") if f.is_file())
    if total_size > 100 * 1024 * 1024:
        errors.append(f"Pacote muito grande ({total_size // (1024*1024)} MB). Risco de problemas na instalação.")

    for f in app_dir.rglob("*"):
        if f.is_file() and f.suffix.lower() in {".so", ".bin", ".exe", ".sh"} and os.access(f, os.X_OK):
            errors.append(f"Arquivo executável detectado (pode ser arriscado): {f.name}")

    if errors:
        raise ValueError("Validação falhou (risco para o dispositivo webOS):\n- " + "\n- ".join(errors))

    print("Validação OK: estrutura segura e compatível com webOS 4.5+ (2019–2026).")

def create_ipk(app_dir: Path, meta: Dict[str, Any], output_ipk: Path) -> Path:
    """Cria pacote .ipk webOS válido."""
    print("Criando pacote IPK webOS...")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        control_dir = tmp / "control"
        data_dir = tmp / "data"
        control_dir.mkdir()
        data_dir.mkdir()

        app_id = meta["package"].replace(".", "_")[:40]
        palm_app = data_dir / "usr" / "palm" / "applications" / app_id
        shutil.copytree(app_dir, palm_app)

        control_content = f"""Package: {app_id}
Version: {meta['version']}
Description: {meta['description']}
Architecture: all
Maintainer: APK2IPK Converter
Section: misc
Priority: optional
"""
        (control_dir / "control").write_text(control_content)

        control_tar = tmp / "control.tar.gz"
        with tarfile.open(control_tar, "w:gz") as tar:
            tar.add(control_dir, arcname=".")

        data_tar = tmp / "data.tar.gz"
        with tarfile.open(data_tar, "w:gz") as tar:
            tar.add(data_dir, arcname=".")

        (tmp / "debian-binary").write_text("2.0\n")

        subprocess.run([
            "ar", "rcs", str(output_ipk),
            str(tmp / "debian-binary"),
            str(control_tar),
            str(data_tar)
        ], check=True)

    print(f"IPK webOS criado: {output_ipk}")
    return output_ipk

def convert_apk_url_to_ipk(url: str, output_dir: Path) -> Path:
    """Pipeline completo: URL -> IPK webOS validado e compatível."""
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        apk_path = tmp / "app.apk"
        decoded = tmp / "decoded"
        webos_app = tmp / "webos_app"

        download_apk(url, apk_path)
        decompile_apk(apk_path, decoded)
        meta = extract_metadata(decoded)

        create_webos_app_structure(decoded, meta, webos_app)
        validate_webos_package(webos_app)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = meta["package"].replace(".", "_")[:40]
        ipk_name = f"{safe_name}_{meta['version']}_{timestamp}.ipk"
        ipk_path = output_dir / ipk_name

        create_ipk(webos_app, meta, ipk_path)
        return ipk_path
