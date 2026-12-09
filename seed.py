#!/usr/bin/env python3
"""Popula o sistema com um conjunto FIXO de dados, igual em qualquer maquina.

  3 UBS  x  5 profissionais (1 de cada especialidade)  =  15 profissionais
  1 agenda aberta por profissional (8 semanas, SEG-SEX, 08h-12h)  =  15 agendas, 600 turnos

Uso (na EC2):  python3 seed.py          (pede a senha do admin do sistema)
"""
import getpass
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("API_BASE", "http://127.0.0.1")
DIRETO = os.environ.get("SEED_DIRETO") == "1"   # so para teste local: fala direto com as portas
EMAIL = os.environ.get("ADMIN_EMAIL", "admin@ufpi.edu.br")
PORTAS = [("/api/v1/auth", 8001), ("/api/v1/gestao", 8001), ("/api/v1/ubs", 8002),
          ("/api/v1/saude", 8003), ("/api/v1/agendas", 8004)]

ESPECIALIDADES = [("MEDICINA", "CRM-PI"), ("ENFERMAGEM", "COREN-PI"), ("ODONTOLOGIA", "CRO-PI"),
                  ("PSICOLOGIA", "CRP-21"), ("NUTRICAO", "CRN-6")]
CLASSIFICACOES = ["LIVRE", "GESTANTE", "DOENCA_CRONICA", "CRIANCA", "PUERPERA"]


def url(path):
    if DIRETO:
        for prefixo, porta in PORTAS:
            if path.startswith(prefixo):
                return f"http://127.0.0.1:{porta}{path}"
    return BASE + path


def chamar(metodo, path, corpo=None, token=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(url(path), data=dados, method=metodo)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read() or "null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def exigir(esperado, resp, o_que):
    status, corpo = resp
    if status != esperado:
        sys.exit(f"ERRO ao {o_que}: HTTP {status} -> {corpo}")
    return corpo


def main():
    senha = os.environ.get("ADMIN_PASS") or getpass.getpass("Senha do admin do sistema: ")
    token = exigir(200, chamar("POST", "/api/v1/auth/login", {"email": EMAIL, "senha": senha}),
                   "fazer login")["access_token"]

    existentes = exigir(200, chamar("GET", "/api/v1/ubs?apenas_ativas=false"), "listar UBS")
    if any(u["cnes"].startswith("9000") for u in existentes):
        sys.exit("Os dados de teste ja existem (CNES 9000xxx). Nada foi feito.")

    ubs_ids = []
    for i in range(1, 4):
        corpo = {"cnes": f"900000{i}", "nome": f"UBS Teste {i}", "endereco": f"Rua dos Testes, {100 * i}",
                 "bairro": f"Bairro {i}", "cidade": "Picos", "uf": "PI",
                 "telefone": f"(89) 3422-000{i}", "horario_funcionamento": "Seg-Sex 07:00 as 17:00"}
        ubs_ids.append(exigir(201, chamar("POST", "/api/v1/ubs", corpo, token), f"criar UBS {i}")["id"])
    print(f"{len(ubs_ids)} UBS criadas")

    profissionais, n = [], 0
    for ubs_id in ubs_ids:
        for esp, conselho in ESPECIALIDADES:
            n += 1
            corpo = {"nome": f"Profissional Teste {n:02d}", "cpf": f"9000{n:07d}",
                     "registro_conselho": f"{conselho} {10000 + n}", "especialidade": esp, "ubs_id": ubs_id}
            prof = exigir(201, chamar("POST", "/api/v1/saude/profissionais", corpo, token),
                          f"cadastrar profissional {n}")
            profissionais.append((prof["id"], ubs_id))
    print(f"{len(profissionais)} profissionais cadastrados")

    for k, (prof_id, ubs_id) in enumerate(profissionais):
        corpo = {"profissional_saude_id": prof_id, "ubs_id": ubs_id,
                 "classificacao": CLASSIFICACOES[k % len(CLASSIFICACOES)],
                 "data_inicio": "2027-01-04", "data_fim": "2027-02-26",
                 "dias_atendimento": ["SEG", "TER", "QUA", "QUI", "SEX"],
                 "horario_inicio": "08:00:00", "horario_fim": "12:00:00",
                 "duracao_agenda_minutos": 30, "duracao": "SEMANAL",
                 "quantidade_vagas": 8, "abrir_imediatamente": True}
        exigir(201, chamar("POST", "/api/v1/agendas", corpo, token), f"criar agenda {k + 1}")
    print(f"{len(profissionais)} agendas criadas")
    print("Dados de teste prontos.")


if __name__ == "__main__":
    main()
