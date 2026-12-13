#!/bin/bash
# Takvimi Mac'te üretir ve değişiklik varsa GitHub'a gönderir.
# Liquipedia GitHub Actions sunucularının IP'sini engellediği için güncelleme Mac'te yapılır.
# launchd her Cumartesi 10:00’da çalıştırır: ~/Library/LaunchAgents/com.anlkurt.aurora-takvim.plist
set -euo pipefail
export PATH=/usr/bin:/bin

cd "$(dirname "$0")"
echo "=== $(date '+%Y-%m-%d %H:%M:%S')"

git pull -q --rebase
python3 aurora_takvim.py

git add docs/
# DTSTAMP her çalıştırmada değişir; sadece maç bilgisi değiştiyse commit at
if git diff --cached -U0 | grep '^[+-][^+-]' | grep -qv '^[+-]DTSTAMP'; then
    git commit -q -m "Maçları güncelle"
    git push -q
    echo "Değişiklik gönderildi."
else
    git reset -q
    git checkout -q -- docs/
    echo "Maçlarda değişiklik yok."
fi
