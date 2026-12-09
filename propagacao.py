#!/usr/bin/env python3
"""Latencia de propagacao assincrona (RabbitMQ ponta a ponta).

Inativa uma UBS do seed (PATCH ativa=false) e cronometra ate:
  - ms-saude desativar os 5 profissionais dessa UBS
  - ms-agenda cancelar as 5 agendas dessa UBS
Cada UBS so pode ser testada UMA vez (reativar a UBS nao reativa profissionais/agendas),
entao o seed permite no maximo 3 rodadas (UBS Teste 1, 2 e 3).

Uso:  BASE=http://SEU-ENDERECO LADO=fargate ADMIN_PASS=... python3 propagacao.py
"""
import csv, json, os, sys, time, urllib.request, urllib.error
from pathlib import Path

BASE = os.environ["BASE"].rstrip("/")
LADO = os.environ["LADO"]
EMAIL = os.environ.get("ADMIN_EMAIL", "admin@ufpi.edu.br")
SENHA = os.environ["ADMIN_PASS"]
TIMEOUT = 60.0
INTERVALO = 0.05


def chamar(metodo, path, corpo=None, token=None):
    req = urllib.request.Request(BASE + path, method=metodo,
                                 data=json.dumps(corpo).encode() if corpo is not None else None)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or "null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def main():
    st, r = chamar("POST", "/api/v1/auth/login", {"email": EMAIL, "senha": SENHA})
    if st != 200:
        sys.exit(f"login falhou: {st} {r}")
    tok = r["access_token"]
    st, ubs = chamar("GET", "/api/v1/ubs?apenas_ativas=false")
    alvo = sorted([u for u in ubs if u["cnes"].startswith("9000")], key=lambda u: u["cnes"])
    if not alvo:
        sys.exit("Nao achei as UBS do seed (CNES 9000xxx). Rode o seed.py antes.")

    out = Path.home() / "bench" / f"resultados_{LADO}_externo"
    out.mkdir(parents=True, exist_ok=True)
    linhas = []
    for u in alvo:
        uid = u["id"]
        _, profs = chamar("GET", f"/api/v1/saude/profissionais?ubs_id={uid}&apenas_ativos=true", token=tok)
        _, ags = chamar("GET", f"/api/v1/agendas?ubs_id={uid}")
        if not u["ativa"] or len(profs) == 0 or len(ags) == 0:
            print(f"{u['nome']}: ja usada/inativa (profs ativos={len(profs)}, agendas abertas={len(ags)}). Pulando.")
            continue
        n_p0, n_a0 = len(profs), len(ags)
        t0 = time.perf_counter()
        st, _ = chamar("PATCH", f"/api/v1/ubs/{uid}", {"ativa": False}, tok)
        t_patch = time.perf_counter() - t0
        if st != 200:
            sys.exit(f"PATCH falhou: {st}")
        t_prof = t_ag = None
        while time.perf_counter() - t0 < TIMEOUT and (t_prof is None or t_ag is None):
            if t_prof is None:
                _, p = chamar("GET", f"/api/v1/saude/profissionais?ubs_id={uid}&apenas_ativos=true", token=tok)
                if len(p) == 0:
                    t_prof = time.perf_counter() - t0
            if t_ag is None:
                _, a = chamar("GET", f"/api/v1/agendas?ubs_id={uid}")
                if len(a) == 0:
                    t_ag = time.perf_counter() - t0
            time.sleep(INTERVALO)
        f = lambda x: f"{x:.3f}" if x is not None else "TIMEOUT"
        linha = [u["nome"], n_p0, n_a0, f"{t_patch:.3f}", f(t_prof), f(t_ag)]
        linhas.append(linha)
        print(",".join(map(str, linha)))
        time.sleep(5)
    with open(out / "propagacao.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ubs", "profissionais_ativos_antes", "agendas_abertas_antes",
                    "patch_ms_resposta_s", "profissionais_desativados_s", "agendas_canceladas_s"])
        w.writerows(linhas)
    print(f"salvo em {out / 'propagacao.csv'}")


main()
