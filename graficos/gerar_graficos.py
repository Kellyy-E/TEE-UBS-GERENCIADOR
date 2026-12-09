from pathlib import Path
import re
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# Configuração visual
plt.rcParams.update({
    "font.sans-serif": "DejaVu Sans",
    "axes.edgecolor": "#333333",
    "axes.linewidth": 0.8,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
})
sns.set_theme(style="whitegrid", context="notebook")

# Caminhos relativos à estrutura do diretório bench/
DIR_GRAFICOS = Path(__file__).resolve().parent
BASE_DIR = DIR_GRAFICOS.parent
PASTA_SAIDA = DIR_GRAFICOS / "saida"
PASTA_SAIDA.mkdir(parents=True, exist_ok=True)

DIR_INTERNO = BASE_DIR / "resultados_semdocker"
DIR_EXTERNO = BASE_DIR / "resultados_semdocker_externo"
DIR_ESTRESSE = BASE_DIR / "resultados_semdocker-estresse2_externo"
DIR_PROPAGACAO = BASE_DIR / "resultados_semdocker-propagacao_externo"

NOMES_CENARIOS = {
    "health_direto": "Health Direto",
    "lista_ubs": "Lista UBS",
    "lista_agendas": "Lista Agendas",
    "login": "Login",
}


def mapear_cenario(serie: pd.Series) -> pd.Series:
    return serie.map(NOMES_CENARIOS).fillna(serie)


# ==============================================================================
# 1. CARGA INTERNA vs. EXTERNA
# ==============================================================================
df_carga_int = pd.read_csv(DIR_INTERNO / "carga.csv")
df_carga_ext = pd.read_csv(DIR_EXTERNO / "carga.csv")

df_carga_int["origem"] = "Interno (EC2)"
df_carga_ext["origem"] = "Externo (Cliente)"

df_carga_int["cenario_label"] = mapear_cenario(df_carga_int["cenario"])
df_carga_ext["cenario_label"] = mapear_cenario(df_carga_ext["cenario"])

# --- Gráfico 1: Vazão Interna (EC2) por Cenário e Concorrência ---
fig, ax = plt.subplots(figsize=(9, 5))
sns.barplot(
    data=df_carga_int,
    x="cenario_label",
    y="req_por_s",
    hue="concorrencia",
    palette="viridis",
    errorbar="sd",
    capsize=0.08,
    ax=ax,
)
ax.set_title("Vazão Interna (EC2) por Cenário e Concorrência", fontsize=13, fontweight="bold", pad=12)
ax.set_xlabel("Cenário de Teste", fontsize=11)
ax.set_ylabel("Requisições por Segundo (req/s)", fontsize=11)
ax.legend(title="Concorrência", frameon=True)
for container in ax.containers:
    ax.bar_label(container, fmt="%.1f", fontsize=8.5, padding=3)
plt.tight_layout()
plt.savefig(PASTA_SAIDA / "01_carga_interna_throughput.png", dpi=300)
plt.close()

# --- Gráfico 2: Comparativo de Vazão (Interno vs. Externo) ---
df_comp = pd.concat([
    df_carga_int[df_carga_int["cenario"].isin(df_carga_ext["cenario"].unique())],
    df_carga_ext,
], ignore_index=True)

g_rps = sns.catplot(
    data=df_comp,
    kind="bar",
    x="concorrencia",
    y="req_por_s",
    hue="origem",
    col="cenario_label",
    palette=["#2b5c8f", "#d95f02"],
    errorbar="sd",
    capsize=0.08,
    height=4.2,
    aspect=1.05,
    sharey=False,
)
g_rps.set_titles("{col_name}", size=11, weight="bold")
g_rps.set_axis_labels("Concorrência", "Vazão (req/s)")
g_rps._legend.set_title("Origem do Teste")
g_rps.fig.suptitle("Comparativo de Vazão: Carga Interna vs. Externa", fontsize=13, fontweight="bold", y=1.04)
for ax in g_rps.axes.flat:
    for container in ax.containers:
        ax.bar_label(container, fmt="%.1f", fontsize=8, padding=2)
plt.savefig(PASTA_SAIDA / "02_comparativo_throughput_int_ext.png", dpi=300, bbox_inches="tight")
plt.close()

# --- Gráfico 3: Comparativo de Latência P95 (Interno vs. Externo) ---
g_lat = sns.catplot(
    data=df_comp,
    kind="bar",
    x="concorrencia",
    y="p95_ms",
    hue="origem",
    col="cenario_label",
    palette=["#1b9e77", "#7570b3"],
    errorbar="sd",
    capsize=0.08,
    height=4.2,
    aspect=1.05,
    sharey=False,
)
g_lat.set_titles("{col_name}", size=11, weight="bold")
g_lat.set_axis_labels("Concorrência", "Latência P95 (ms)")
g_lat._legend.set_title("Origem do Teste")
g_lat.fig.suptitle("Comparativo de Latência P95: Carga Interna vs. Externa", fontsize=13, fontweight="bold", y=1.04)
for ax in g_lat.axes.flat:
    for container in ax.containers:
        ax.bar_label(container, fmt="%.0f", fontsize=8, padding=2)
plt.savefig(PASTA_SAIDA / "03_comparativo_latencia_p95_int_ext.png", dpi=300, bbox_inches="tight")
plt.close()

# --- Gráfico 4: Uso Médio de CPU (%) na EC2 ---
df_cpu = df_carga_int.dropna(subset=["cpu_media_pct"])
fig, ax = plt.subplots(figsize=(8, 4.8))
sns.barplot(
    data=df_cpu,
    x="cenario_label",
    y="cpu_media_pct",
    hue="concorrencia",
    palette="crest",
    errorbar="sd",
    capsize=0.08,
    ax=ax,
)
ax.set_title("Uso Médio de CPU (%) na EC2 por Cenário e Concorrência", fontsize=13, fontweight="bold", pad=12)
ax.set_xlabel("Cenário de Teste", fontsize=11)
ax.set_ylabel("CPU Média (%)", fontsize=11)
ax.set_ylim(0, 85)
ax.legend(title="Concorrência", frameon=True)
for container in ax.containers:
    ax.bar_label(container, fmt="%.1f%%", fontsize=8.5, padding=3)
plt.tight_layout()
plt.savefig(PASTA_SAIDA / "04_carga_cpu_interna.png", dpi=300)
plt.close()

# ==============================================================================
# 2. ESTRESSE EXTERNO (50 a 300 threads)
# ==============================================================================
df_estresse = pd.read_csv(DIR_ESTRESSE / "estresse.csv")
df_estresse["cenario_label"] = mapear_cenario(df_estresse["cenario"])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))

sns.lineplot(
    data=df_estresse,
    x="concorrencia",
    y="req_por_s",
    hue="cenario_label",
    marker="o",
    linewidth=2.2,
    markersize=8,
    palette="Set1",
    ax=ax1,
)
ax1.set_title("Vazão sob Estresse (50 a 300 conexões)", fontsize=12, fontweight="bold")
ax1.set_xlabel("Concorrência (threads)", fontsize=10.5)
ax1.set_ylabel("Requisições por Segundo (req/s)", fontsize=10.5)
ax1.set_xticks(sorted(df_estresse["concorrencia"].unique()))
ax1.legend(title="Cenário")

sns.lineplot(
    data=df_estresse,
    x="concorrencia",
    y="p95_ms",
    hue="cenario_label",
    marker="s",
    linewidth=2.2,
    markersize=8,
    palette="Set1",
    ax=ax2,
)
ax2.set_title("Latência P95 sob Estresse (50 a 300 conexões)", fontsize=12, fontweight="bold")
ax2.set_xlabel("Concorrência (threads)", fontsize=10.5)
ax2.set_ylabel("Latência P95 (ms)", fontsize=10.5)
ax2.set_xticks(sorted(df_estresse["concorrencia"].unique()))
ax2.legend(title="Cenário")

plt.suptitle("Comportamento do Sistema sob Teste de Estresse Externo", fontsize=13.5, fontweight="bold", y=1.02)
plt.tight_layout()
plt.savefig(PASTA_SAIDA / "05_estresse_externo.png", dpi=300, bbox_inches="tight")
plt.close()

# ==============================================================================
# 3. PROPAGAÇÃO ASSÍNCRONA VIA RABBITMQ
# ==============================================================================
df_prop = pd.read_csv(DIR_PROPAGACAO / "propagacao.csv")
df_prop_melt = df_prop.melt(
    id_vars=["ubs"],
    value_vars=["patch_ms_resposta_s", "profissionais_desativados_s", "agendas_canceladas_s"],
    var_name="Etapa",
    value_name="Tempo_s",
)
df_prop_melt["Etapa"] = df_prop_melt["Etapa"].map({
    "patch_ms_resposta_s": "1. Resposta HTTP PATCH (ms-ubs)",
    "profissionais_desativados_s": "2. Profissionais Desativados (ms-saude)",
    "agendas_canceladas_s": "3. Agendas Canceladas (ms-agenda)",
})

fig, ax = plt.subplots(figsize=(9, 5))
sns.barplot(
    data=df_prop_melt,
    x="ubs",
    y="Tempo_s",
    hue="Etapa",
    palette="mako",
    ax=ax,
)
ax.set_title("Latência de Propagação Assíncrona via RabbitMQ (Ponta a Ponta)", fontsize=12.5, fontweight="bold", pad=12)
ax.set_xlabel("Unidade Básica de Saúde (Rodada)", fontsize=11)
ax.set_ylabel("Tempo Acumulado (segundos)", fontsize=11)
ax.set_ylim(0, max(df_prop_melt["Tempo_s"]) * 1.22)
ax.legend(title="Marco do Evento", frameon=True)
for container in ax.containers:
    ax.bar_label(container, fmt="%.3f s", fontsize=8.5, padding=3)
plt.tight_layout()
plt.savefig(PASTA_SAIDA / "06_propagacao_rabbitmq.png", dpi=300)
plt.close()

# ==============================================================================
# 4. RESILIÊNCIA POR MICROSSERVIÇO (FALHA vs. REINÍCIO)
# ==============================================================================
def expandir_rodadas(df: pd.DataFrame, col_mediana: str, tipo_evento: str) -> pd.DataFrame:
    registros = []
    for _, row in df.iterrows():
        for v in str(row["rodadas_s"]).split(";"):
            registros.append({
                "servico": row["servico"],
                "tempo_s": float(v),
                "mediana_s": row[col_mediana],
                "tipo": tipo_evento,
            })
    return pd.DataFrame(registros)


df_falha = pd.read_csv(DIR_INTERNO / "falha.csv")
df_reinicio = pd.read_csv(DIR_INTERNO / "reinicio.csv")
df_res = pd.concat([
    expandir_rodadas(df_falha, "mediana_recuperacao_s", "Recuperação após Falha"),
    expandir_rodadas(df_reinicio, "mediana_s", "Reinício Controlado"),
], ignore_index=True)

fig, ax = plt.subplots(figsize=(9, 5))
sns.boxplot(
    data=df_res,
    x="servico",
    y="tempo_s",
    hue="tipo",
    palette=["#d95f02", "#1b9e77"],
    width=0.5,
    ax=ax,
)
sns.stripplot(
    data=df_res,
    x="servico",
    y="tempo_s",
    hue="tipo",
    palette=["#222222", "#222222"],
    dodge=True,
    jitter=0.08,
    size=6,
    legend=False,
    ax=ax,
)
ax.set_title("Tempo de Recuperação por Microsserviço: Falha vs. Reinício (5 rodadas)", fontsize=12.5, fontweight="bold", pad=12)
ax.set_xlabel("Microsserviço", fontsize=11)
ax.set_ylabel("Tempo (segundos)", fontsize=11)
ax.legend(title="Cenário", frameon=True)
plt.tight_layout()
plt.savefig(PASTA_SAIDA / "07_resiliencia_servicos.png", dpi=300)
plt.close()

# ==============================================================================
# 5. RECUPERAÇÃO TOTAL DO AMBIENTE
# ==============================================================================
df_rec = pd.read_csv(DIR_INTERNO / "recuperacao_total.csv")
df_rec_melt = df_rec.melt(
    id_vars=["rodada"],
    value_vars=["todos_health_s", "api_nginx_s"],
    var_name="Indicador",
    value_name="Tempo_s",
)
df_rec_melt["Indicador"] = df_rec_melt["Indicador"].map({
    "todos_health_s": "Todos os Serviços Saudáveis (Health)",
    "api_nginx_s": "API Disponível via Nginx",
})

fig, ax = plt.subplots(figsize=(8, 4.8))
sns.barplot(
    data=df_rec_melt,
    x="rodada",
    y="Tempo_s",
    hue="Indicador",
    palette="Set2",
    ax=ax,
)
ax.set_title("Tempo de Recuperação Total do Ambiente por Rodada", fontsize=13, fontweight="bold", pad=12)
ax.set_xlabel("Rodada", fontsize=11)
ax.set_ylabel("Tempo (segundos)", fontsize=11)
ax.set_ylim(0, max(df_rec_melt["Tempo_s"]) * 1.2)
ax.legend(title="Marco de Disponibilidade", frameon=True)
for container in ax.containers:
    ax.bar_label(container, fmt="%.2f s", fontsize=9, padding=3)
plt.tight_layout()
plt.savefig(PASTA_SAIDA / "08_recuperacao_total.png", dpi=300)
plt.close()

# ==============================================================================
# 6. CONSUMO DE MEMÓRIA RSS POR PROCESSO (recursos.txt)
# ==============================================================================
conteudo_rec = (DIR_INTERNO / "recursos.txt").read_text(encoding="utf-8")
blocos = conteudo_rec.strip().split("== ")[1:]
dados_rss = []

for idx, bloco in enumerate(blocos, start=1):
    linhas = bloco.splitlines()
    hora = linhas[0].split()[0].split("T")[1].replace("+00:00", "")
    rotulo = f"Coleta {idx}\n({hora})"
    for linha in linhas[1:]:
        m = re.match(r"^(ms-\w+|beam\.smp|nginx)\s+([\d.]+)\s+MB", linha.strip())
        if m:
            dados_rss.append({
                "coleta": rotulo,
                "processo": m.group(1),
                "rss_mb": float(m.group(2)),
            })

df_rss = pd.DataFrame(dados_rss)

fig, ax = plt.subplots(figsize=(9.5, 5))
sns.barplot(
    data=df_rss,
    x="processo",
    y="rss_mb",
    hue="coleta",
    palette="Blues_d",
    ax=ax,
)
ax.set_title("Consumo de Memória RAM (RSS) por Serviço e Processo de Apoio", fontsize=13, fontweight="bold", pad=12)
ax.set_xlabel("Processo / Microsserviço", fontsize=11)
ax.set_ylabel("Memória RSS (MB)", fontsize=11)
ax.set_ylim(0, max(df_rss["rss_mb"]) * 1.18)
ax.legend(title="Momento da Coleta", frameon=True)
for container in ax.containers:
    ax.bar_label(container, fmt="%.1f", fontsize=8, padding=2)
plt.tight_layout()
plt.savefig(PASTA_SAIDA / "09_recursos_memoria_rss.png", dpi=300)
plt.close()

print(f"Gráficos gerados com sucesso em: {PASTA_SAIDA}")
