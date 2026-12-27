#!/bin/bash
set -e

echo "Instalando dependências do sistema e apktool..."

# Detecta sistema
if command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update
    sudo apt-get install -y openjdk-17-jre-headless wget tar binutils
elif command -v apk >/dev/null 2>&1; then
    sudo apk add openjdk17-jre wget tar binutils
elif command -v yum >/dev/null 2>&1; then
    sudo yum install -y java-17-openjdk wget tar binutils
else
    echo "Gerenciador de pacotes não detectado. Instale manualmente: Java 17+, wget, tar, binutils (ar)."
fi

mkdir -p tools
cd tools

if [ ! -f apktool.jar ]; then
    echo "Baixando apktool.jar..."
    wget -q https://github.com/iBotPeaches/Apktool/releases/download/v2.10.0/apktool_2.10.0.jar -O apktool.jar || \
    wget -q https://bitbucket.org/iBotPeaches/apktool/downloads/apktool_2.10.0.jar -O apktool.jar
    echo "apktool.jar baixado."
else
    echo "apktool.jar já existe."
fi

cd ..
echo "Dependências instaladas. Pronto para usar."
