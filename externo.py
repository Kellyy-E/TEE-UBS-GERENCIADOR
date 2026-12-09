#!/usr/bin/env python3
"""Testes EXTERNOS de carga, estresse e recuperacao. Roda no Windows normal (PowerShell), so Python.

Uso (PowerShell):
  $env:BASE="http://SEU-IP"; $env:LADO="semdocker"; $env:ADMIN_PASS="SENHA"
  python externo.py carga | estresse | recuperacao

Para 'recuperacao' defina tambem ACAO (comando que derruba a maquina), por exemplo:
  $env:ACAO='ssh -i C:\\Users\\anabe\\Downloads\\ubs-key.pem ubuntu@SEU-IP "sudo reboot"'

Resultados em  ~/bench/resultados_<LADO>_externo/
"""
import json, os, shlex, statistics, subprocess, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = os.environ.get("BASE", "").rstrip("/")
LADO = os.environ.get("LADO", "")
if not BASE or not LADO:
    sys.exit("Defina BASE e LADO (veja o topo do arquivo).")
RUNS = int(os.environ.get("RUNS_CARGA", "3"))
OUT = Path.home() / "bench" / f"resultados_{LADO}_externo"
OUT.mkdir(parents=True, exist_ok=True)
CAB = "cenario,concorrencia,requisicoes,req_por_s,media_ms,p50_ms,p95_ms,p99_ms,falhas,nao2xx"


def senha_login():
    senha = os.environ.get("ADMIN_PASS") or input("Senha do admin do sistema: ")
    return json.dumps({"email": os.environ.get("ADMIN_EMAIL", "admin@ufpi.edu.br"), "senha": senha}).encode()


def uma(url, corpo, timeout):
    """1 requisicao com conexao nova (como o ab). Retorna (ms, status|None)."""
    req = urllib.request.Request(url, data=corpo, method="POST" if corpo else "GET")
    if corpo:
        req.add_header("Content-Type", "application/json")
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read(); st = r.status
    except urllib.error.HTTPError as e:
        e.read(); st = e.code
    except Exception:
        return (time.perf_counter() - t0) * 1000, None
    return (time.perf_counter() - t0) * 1000, st


def pct(v, p):
    return v[min(len(v) - 1, int(round(p / 100 * len(v) + 0.5)) - 1)] if v else 0


def medir(url, n, c, corpo=None, timeout=30):
    lat, falhas, non2 = [], 0, 0
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=c) as ex:
        for ms, st in ex.map(lambda _: uma(url, corpo, timeout), range(n)):
            if st is None:
                falhas += 1
            else:
                lat.append(ms)
                if not 200 <= st < 300:
                    non2 += 1
    dur = time.perf_counter() - t0
    lat.sort()
    if not lat:
        return "0,,,,,%d,%d" % (falhas, non2)
    return "%.2f,%.3f,%.0f,%.0f,%.0f,%d,%d" % (n / dur, statistics.mean(lat), pct(lat, 50),
                                              pct(lat, 95), pct(lat, 99), falhas, non2)


def cenarios(arq, nome, url, n, concs, corpo=None):
    for _ in range(20):                       # aquecimento (descartado)
        uma(url, corpo, 30)
    for c in concs:
        nn = 300 if (c == 1 and n > 300) else n
        for _ in range(RUNS):
            linha = f"{nome},{c},{nn},{medir(url, nn, c, corpo)}"
            print(linha); arq.write(linha + "\n"); arq.flush()


def carga():
    corpo = senha_login()
    with open(OUT / "carga.csv", "w") as a:
        a.write(CAB + "\n"); print(CAB)
        cenarios(a, "lista_ubs", f"{BASE}/api/v1/ubs?apenas_ativas=false", 1000, [1, 10, 50])
        cenarios(a, "lista_agendas", f"{BASE}/api/v1/agendas", 1000, [1, 10, 50])
        cenarios(a, "login", f"{BASE}/api/v1/auth/login", 100, [1, 10], corpo)


def estresse():
    with open(OUT / "estresse.csv", "w") as a:
        a.write(CAB + "\n"); print(CAB)
        for nome, url, n, to in [("lista_ubs", f"{BASE}/api/v1/ubs?apenas_ativas=false", 3000, 30),
                                 ("lista_agendas", f"{BASE}/api/v1/agendas", 1000, 60)]:
            for c in (50, 100, 200, 300):
                linha = f"{nome},{c},{n},{medir(url, n, c, None, to)}"
                print(linha); a.write(linha + "\n"); a.flush()
                time.sleep(15)


def codigo():
    return uma(f"{BASE}/api/v1/ubs", None, 3)[1]


def recuperacao():
    acao = os.environ.get("ACAO")
    if not acao:
        sys.exit("Defina ACAO (comando que derruba a maquina).")
    with open(OUT / "recuperacao.csv", "w") as a:
        cab = "rodada,segundos_ate_cair,segundos_ate_voltar_200"
        a.write(cab + "\n"); print(cab)
        for i in (1, 2, 3):
            while codigo() != 200:
                time.sleep(2)
            t0 = time.perf_counter()
            subprocess.run(acao, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            caiu = volta = None
            while time.perf_counter() - t0 < 600:
                agora = time.perf_counter() - t0
                cod = codigo()
                if cod != 200 and caiu is None:
                    caiu = agora
                if caiu is not None and cod == 200:
                    volta = agora; break
                time.sleep(0.5)
            linha = f"{i},{caiu or 0:.1f},{'%.1f' % volta if volta else 'TIMEOUT'}"
            print(linha); a.write(linha + "\n"); a.flush()
            time.sleep(60)


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else ""
    {"carga": carga, "estresse": estresse, "recuperacao": recuperacao}.get(
        modo, lambda: sys.exit("uso: python externo.py carga|estresse|recuperacao"))()
