# APK to webOS IPK Converter

Ferramenta em Python para download, engenharia reversa de apps Android (.apk) e geração de pacotes `.ipk` **compatíveis com webOS** (LG Smart TVs).

## Compatibilidade

Gerado para dispositivos **webOS 4.5 (final de 2019) até webOS 26 (2026)**.

- Usa `appinfo.json` conservador (campos estáveis desde webOS 4.x).
- Tipo `web` (HTML/JS), sem serviços Node.js ou binários nativos.
- Resolução padrão 1920x1080 (funciona também em 720p).
- Sem APIs modernas que quebram em TVs antigas.

## Validação de Segurança

Antes de gerar o `.ipk`, a ferramenta valida:

- Presença de `appinfo.json`, `index.html` e `icon.png`.
- Formato correto da versão (`X.Y.Z`).
- Ausência de binários executáveis perigosos.
- Tamanho do pacote (limite de 100 MB).
- Estrutura de diretórios webOS (`/usr/palm/applications/<id>/`).

Se a validação falhar, o processo é abortado com mensagem clara — o arquivo não é gerado.

## Aviso Importante

**Conversão direta e funcional de APK Android para app webOS não é possível.**

O que a ferramenta faz:
1. Baixa o APK.
2. Faz engenharia reversa completa com **apktool**.
3. Extrai metadados e recursos úteis (imagens, etc.).
4. Gera um **app webOS básico** (`index.html` + `appinfo.json`) com os metadados.
5. Valida a segurança.
6. Empacota como `.ipk` pronto para instalação via Developer Mode ou Homebrew Channel.

O app resultante é um shell webOS que mostra informações do APK original. Para funcionalidade completa, é necessário portar a lógica para HTML/JavaScript.

## Instalação e Uso

```bash
git clone git@github.com:ttatim/clarotv-.git
cd clarotv-
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
bash scripts/install_deps.sh
python app.py
```

Acesse `http://localhost:5000`, informe a URL do APK e baixe o `.ipk` validado.

## Estrutura

- `app.py` — Interface web Flask
- `converter.py` — Pipeline completo (download → reverse → estrutura webOS → validação → IPK)
- `templates/index.html` — UI
- `scripts/install_deps.sh` — Baixa apktool.jar

## Licença

MIT
