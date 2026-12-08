"""Baixa os dados brutos de Bauer et al. (ICPC 2019) para dados/brutos/.

O repositorio original (https://github.com/brains-on-code/indentation) nao declara
licenca, entao NAO redistribuimos os arquivos: este script baixa sempre a mesma
versao (commit fixo) e confere o SHA-256 de cada arquivo.

Uso:
    python baixar_dados.py                      # baixa do GitHub
    python baixar_dados.py --origem-local PASTA # copia de um clone local do repositorio
"""
import argparse
import hashlib
import shutil
import sys
import urllib.parse
import urllib.request
from pathlib import Path

COMMIT = "b07a7c7eefbb597c425a36b6a3d05ee5d985dfe0"  # ultimo commit, 11/03/2019
PASTA_REMOTA = "Data and Analysis Scripts/22 Participants/Analysis"
URL_BASE = f"https://raw.githubusercontent.com/brains-on-code/indentation/{COMMIT}/"

# Arquivo -> SHA-256 esperado (calculado em 02/11/2026 sobre o commit acima)
ARQUIVOS = {
    "Results.csv": "ca673bdc797f73fc8793568be84e1b82c568e4da6078dca82ad1f232ae9b69ed",
    "GeneralInfo.csv": "197f9a052b9184b7477afb8e48609f3b70c02d515e6bd33c35ba1e186edf47c6",
}

DESTINO = Path(__file__).resolve().parent / "dados" / "brutos"


def sha256(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--origem-local", type=Path, help="raiz de um clone local de brains-on-code/indentation")
    args = ap.parse_args()

    DESTINO.mkdir(parents=True, exist_ok=True)
    ok = True
    for nome, esperado in ARQUIVOS.items():
        alvo = DESTINO / nome
        if args.origem_local:
            shutil.copyfile(args.origem_local / PASTA_REMOTA / nome, alvo)
        else:
            url = URL_BASE + urllib.parse.quote(f"{PASTA_REMOTA}/{nome}")
            print(f"Baixando {url}")
            urllib.request.urlretrieve(url, alvo)
        obtido = sha256(alvo)
        estado = "OK" if obtido == esperado else "DIFERENTE"
        ok &= obtido == esperado
        print(f"  {nome:16s} sha256 {obtido[:12]}...  {estado}")

    if not ok:
        print("ERRO: algum arquivo nao bate com o checksum esperado.", file=sys.stderr)
        return 1
    print(f"Dados brutos em {DESTINO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
