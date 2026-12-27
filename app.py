from flask import Flask, request, send_file, render_template, flash, redirect, url_for
from pathlib import Path
import os
from converter import convert_apk_url_to_ipk

app = Flask(__name__)
app.secret_key = os.urandom(24)

UPLOAD_FOLDER = Path("output")
UPLOAD_FOLDER.mkdir(exist_ok=True)

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        url = request.form.get("apk_url", "").strip()
        if not url:
            flash("Informe uma URL válida do APK.", "error")
            return redirect(url_for("index"))

        try:
            ipk_path = convert_apk_url_to_ipk(url, UPLOAD_FOLDER)
            return send_file(
                ipk_path,
                as_attachment=True,
                download_name=ipk_path.name,
                mimetype="application/octet-stream"
            )
        except Exception as e:
            flash(f"Erro na conversão: {str(e)}", "error")
            return redirect(url_for("index"))

    return render_template("index.html")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
