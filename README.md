# APK to IPK Converter

Ferramenta em Python para download, engenharia reversa (decompile) de apps Android (.apk) e empacotamento como pacote .ipk (formato opkg / OpenWrt / webOS / embedded Linux).

## Aviso Importante

**Conversão direta e funcional de APK para IPK não é possível** de forma automática. APKs são para Android (Dalvik/ART, Java/Kotlin + recursos Android). IPKs são pacotes para sistemas Linux embarcados com opkg (OpenWrt, Yocto, webOS, etc.).

Esta ferramenta:
1. Baixa o APK de uma URL.
2. Faz engenharia reversa completa com **apktool** (manifest, smali, recursos, assets).
3. Extrai metadados (package name, version, permissions, etc.).
4. Cria um pacote .ipk válido contendo os arquivos extraídos + metadados no formato control.
5. O .ipk pode ser instalado via `opkg install` em dispositivos compatíveis, extraindo os arquivos para o filesystem. **Não executa o app Android** — para isso seria necessário portar o código ou usar um runtime Android (como Anbox, Waydroid, ou similar) no sistema alvo.

Ideal para análise, extração de recursos, ou criação de pacotes base para porting manual.

## Requisitos

- Python 3.10+
- Java (JRE/JDK 8+) — para apktool
- `ar` e `tar` (geralmente presentes no Linux)
- `wget` ou `curl` (para download do apktool)

## Instalação

```bash
git clone git@github.com:ttatim/clarotv-.git
cd clarotv-
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
bash scripts/install_deps.sh
python app.py
```

Acesse: http://localhost:5000

## Uso da Interface Web

1. Informe a URL do APK (ex: link direto de APKMirror, APKPure, etc.).
2. Clique em "Converter".
3. Aguarde o processamento (download + decompile + package).
4. Baixe o arquivo .ipk gerado.

## Estrutura do Projeto

- `app.py` — Servidor Flask + rotas web
- `converter.py` — Lógica de download, reverse engineering e criação do IPK
- `templates/index.html` — Interface web
- `scripts/install_deps.sh` — Baixa apktool.jar e configura
- `tools/` — apktool.jar (baixado pelo script)
- `requirements.txt`

## Limitações

- Não assina o IPK (opcional em muitos sistemas).
- Não recompila smali para binário nativo.
- Tamanho do APK limitado pela memória/tempo de processamento.
- Algumas APKs protegidas (obfuscated, split APKs) podem falhar parcialmente.

## Contribuindo

Pull requests bem-vindos. Foque em melhorias no parsing de metadados ou suporte a mais formatos de target.

## Licença

MIT
