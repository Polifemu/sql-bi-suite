#!/usr/bin/env bash
# Remove .env from the whole Git history.
#
# RUN ONLY AFTER rotating the leaked OpenAI key and MSSQL password.
# This rewrites history and force-pushes every ref.

set -euo pipefail

if ! command -v git-filter-repo >/dev/null 2>&1; then
    echo "git-filter-repo non installato. Installa con:"
    echo "  pip install git-filter-repo"
    exit 1
fi

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Esegui lo script dalla root del repository SQL_AI."
    exit 1
fi

read -r -p "Hai già ruotato TUTTE le credenziali esposte? Scrivi ROTATED: " answer
if [[ "${answer}" != "ROTATED" ]]; then
    echo "Operazione annullata: ruota prima le credenziali."
    exit 1
fi

git filter-repo --path .env --invert-paths --force

# filter-repo rimuove il remote origin.
git remote add origin git@github.com:your-org/SQL_AI.git
git push --force --all
git push --force --tags

echo "Storia riscritta. Ricorda: i collaboratori devono ri-clonare il repo."
