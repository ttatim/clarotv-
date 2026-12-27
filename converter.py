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
from typing import Dict, Any, List

TOOLS_DIR = Path(__file__).parent / "tools"
APKTOOL_JAR = TOOLS_DIR / "apktool.jar"

def download_apk(url: str, dest: Path) -> Path:
    print(f"Baixando APK de {url}...")
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    with requests.get(url, headers=headers, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)
    return dest

def decompile_apk(apk_path: Path, output_dir: Path) -> Path:
    if not APKTOOL_JAR.exists():
        raise FileNotFoundError("apktool.jar não encontrado. Rode scripts/install_deps.sh primeiro.")
    print("Decompilando APK com apktool...")
    cmd = ["java", "-jar", str(APKTOOL_JAR), "d", str(apk_path), "-o", str(output_dir), "-f"]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(f"apktool falhou: {result.stderr}")
    return output_dir

def extract_metadata(decoded_dir: Path) -> Dict[str, Any]:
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
        if pkg: meta["package"] = pkg.group(1)
        ver = re.search(r'android:versionName="([^"]+)"', content)
        if ver:
            parts = re.findall(r'\d+', ver.group(1))
            if len(parts) >= 3: meta["version"] = f"{parts[0]}.{parts[1]}.{parts[2]}"
            elif len(parts) == 2: meta["version"] = f"{parts[0]}.{parts[1]}.0"
            elif len(parts) == 1: meta["version"] = f"{parts[0]}.0.0"
        code = re.search(r'android:versionCode="([^"]+)"', content)
        if code: meta["version_code"] = code.group(1)
        label = re.search(r'android:label="([^"]+)"', content)
        if label and not label.group(1).startswith("@"):
            meta["name"] = label.group(1)[:50]
    return meta

def collect_images(decoded_dir: Path) -> List[str]:
    images = []
    for ext in ("*.png", "*.jpg", "*.jpeg", "*.webp", "*.gif"):
        for img in decoded_dir.rglob(ext):
            rel = img.relative_to(decoded_dir)
            images.append(str(rel).replace("\\", "/"))
    return images[:200]

def create_webos_app_structure(decoded_dir: Path, meta: Dict[str, Any], app_dir: Path) -> None:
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
    for folder in ("assets", "res"):
        src = decoded_dir / folder
        if src.exists():
            shutil.copytree(src, app_dir / folder, dirs_exist_ok=True)
    images = collect_images(decoded_dir)
    images_json = json.dumps(images)
    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>{meta['name']}</title>
<style>
body {{ margin:0; background:#111; color:#eee; font-family:sans-serif; overflow:hidden; }}
#header {{ padding:20px 40px; background:#222; font-size:28px; }}
#info {{ padding:10px 40px; font-size:18px; color:#aaa; }}
#gallery {{ display:flex; flex-wrap:wrap; padding:20px; gap:16px; height:calc(100vh - 140px); overflow-y:auto; }}
.thumb {{ width:200px; height:200px; object-fit:contain; background:#222; border:2px solid #444; cursor:pointer; }}
.thumb:focus {{ border-color:#ff3b30; outline:none; }}
#viewer {{ position:fixed; inset:0; background:rgba(0,0,0,0.9); display:none; align-items:center; justify-content:center; }}
#viewer img {{ max-width:90vw; max-height:90vh; }}
</style>
</head>
<body>
<div id="header">{meta['name']}</div>
<div id="info">v{meta['version']} &nbsp;|&nbsp; {app_id} &nbsp;|&nbsp; {len(images)} imagens extraídas</div>
<div id="gallery"></div>
<div id="viewer" onclick="this.style.display='none'"><img id="full"></div>
<script>
const images = {images_json};
const gallery = document.getElementById('gallery');
images.forEach(src => {{
  const img = document.createElement('img');
  img.src = src;
  img.className = 'thumb';
  img.tabIndex = 0;
  img.onclick = img.onkeypress = () => {{
    document.getElementById('full').src = src;
    document.getElementById('viewer').style.display = 'flex';
  }};
  gallery.appendChild(img);
}});
document.addEventListener('keydown', e => {{
  if (e.key === 'Backspace' || e.key === 'Escape') {{
    document.getElementById('viewer').style.display = 'none';
  }}
}});
</script>
</body>
</html>
"""
    (app_dir / "index.html").write_text(html)
    icon_bytes = bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
        "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
    )
    (app_dir / "icon.png").write_bytes(icon_bytes)

def validate_webos_package(app_dir: Path) -> None:
    errors = []
    appinfo_path = app_dir / "appinfo.json"
    if not appinfo_path.exists():
        errors.append("appinfo.json ausente")
    else:
        try:
            info = json.loads(appinfo_path.read_text())
            for field in ["id", "version", "type", "main", "title", "icon"]:
                if field not in info:
                    errors.append(f"campo obrigatório ausente: {field}")
            if info.get("type") != "web":
                errors.append("type deve ser 'web'")
            if not re.match(r"^\d+\.\d+\.\d+$", info.get("version", "")):
                errors.append("version deve ser X.Y.Z")
        except json.JSONDecodeError:
            errors.append("appinfo.json inválido")
    if not (app_dir / "index.html").exists():
        errors.append("index.html ausente")
    if not (app_dir / "icon.png").exists():
        errors.append("icon.png ausente")
    total = sum(f.stat().st_size for f in app_dir.rglob("*") if f.is_file())
    if total > 100 * 1024 * 1024:
        errors.append(f"pacote muito grande ({total // (1024*1024)} MB)")
    if errors:
        raise ValueError("Validação falhou:\n- " + "\n- ".join(errors))
    print("Validação OK.")

def create_ipk(app_dir: Path, meta: Dict[str, Any], output_ipk: Path) -> Path:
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
        control = f"""Package: {app_id}
Version: {meta['version']}
Description: {meta['description']}
Architecture: all
Maintainer: APK2IPK Converter
Section: misc
Priority: optional
"""
        (control_dir / "control").write_text(control)
        with tarfile.open(tmp / "control.tar.gz", "w:gz") as tar:
            tar.add(control_dir, arcname=".")
        with tarfile.open(tmp / "data.tar.gz", "w:gz") as tar:
            tar.add(data_dir, arcname=".")
        (tmp / "debian-binary").write_text("2.0\n")
        subprocess.run(["ar", "rcs", str(output_ipk),
                        str(tmp / "debian-binary"),
                        str(tmp / "control.tar.gz"),
                        str(tmp / "data.tar.gz")], check=True)
    print(f"IPK criado: {output_ipk}")
    return output_ipk

def convert_apk_url_to_ipk(url: str, output_dir: Path) -> Path:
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
        ipk_path = output_dir / f"{safe_name}_{meta['version']}_{timestamp}.ipk"
        create_ipk(webos_app, meta, ipk_path)
        return ipk_path
