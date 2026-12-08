"""Projeto Final MCEQ - Indentacao x compreensao de codigo (dados de Bauer et al., ICPC 2019).

Vai dos dados brutos aos numeros e figuras do artigo.
Uso:
    python baixar_dados.py   # uma vez, baixa dados/brutos/
    python analise.py

Etapas:
    1. limpeza       -> dados/limpos/tarefas.csv e dados/limpos/participantes.csv
    2. descritiva    -> resultados/*.csv e figuras/*.png
    3. teste         -> resultados/teste_hipotese.txt, comparacoes e figura de medias
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

# ---------------- Configuracao (fixada no protocolo) ----------------
RAIZ = Path(__file__).resolve().parent
DIR_BRUTOS = RAIZ / "dados" / "brutos"
DIR_LIMPOS = RAIZ / "dados" / "limpos"
DIR_RES = RAIZ / "resultados"
DIR_FIG = RAIZ / "figuras"

NIVEIS = [0, 2, 4, 8]  # espacos de indentacao (fator, k = 4)
N_ESPERADO = 22  # participantes do conjunto "random" usado no artigo original
ALFA = 0.05  # nivel de significancia fixado no protocolo

# Traducao dos campos de perfil (o arquivo original esta em alemao e perdeu os acentos)
OCUPACAO = {
    "Student": "Estudante",
    "Angestellt in der freien Wirtschaft": "Empregado (industria)",
    "Angestellt an der Universit?t (kein HiWi)": "Empregado (universidade)",
    "Anders": "Outro",
}
GENERO = {"M?nnlich": "Masculino", "Weiblich": "Feminino"}


# ============================== 1. Limpeza ==============================
def limpar() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Le os brutos, confere o desenho e devolve (tarefas, participantes) limpos."""
    bruto = pd.read_csv(DIR_BRUTOS / "Results.csv", sep=";")
    perfil = pd.read_csv(DIR_BRUTOS / "GeneralInfo.csv", sep=";", dtype=str, encoding="latin-1")

    passos = [("linhas brutas (participante x tarefa)", len(bruto))]

    # Ids anonimos curtos e estaveis: P01..P22 na ordem do UUID original
    ids = {uuid: f"P{i:02d}" for i, uuid in enumerate(sorted(bruto["SubjectID"].unique()), start=1)}

    df = pd.DataFrame(
        {
            "participante": bruto["SubjectID"].map(ids),
            "posicao": bruto["Number"] + 1,  # ordem em que a tarefa apareceu (1 a 4)
            "trecho": bruto["Snippet"],
            "indentacao": bruto["Indentation"],
            "tempo_s": bruto["Time"] / 1000,  # original em milissegundos
            "acerto": bruto["RightAnswerGiven"].map({"yes": 1, "no": 0}),
            "timeout": bruto["TimeOut"].astype(str).str.lower() == "true",
            "dificuldade_rank": bruto["Difficulty"],  # ordem de dificuldade percebida (0 a 3)
        }
    )

    # Regras de exclusao definidas antes de olhar os resultados
    df = df[~df["timeout"]]
    passos.append(("sem timeout", len(df)))
    df = df.dropna(subset=["tempo_s", "acerto"])
    df = df[df["tempo_s"] > 0]
    passos.append(("tempo e acerto validos", len(df)))
    df = df[df["indentacao"].isin(NIVEIS)]
    passos.append(("indentacao em {0, 2, 4, 8}", len(df)))

    # Blocos completos: cada participante precisa ter os 4 niveis exatamente uma vez
    por_part = df.groupby("participante")["indentacao"].agg(lambda s: sorted(s.tolist()))
    completos = por_part[por_part.apply(lambda v: v == NIVEIS)].index
    df = df[df["participante"].isin(completos)].copy()
    passos.append(("participantes com bloco completo (x4)", len(df)))

    df["log_tempo"] = np.log(df["tempo_s"])
    # Sinaliza (nao remove) tempos atipicos pela regra de 1,5 x IQR no log do tempo
    q1, q3 = df["log_tempo"].quantile([0.25, 0.75])
    iqr = q3 - q1
    df["atipico"] = (df["log_tempo"] < q1 - 1.5 * iqr) | (df["log_tempo"] > q3 + 1.5 * iqr)
    df = df.drop(columns="timeout").sort_values(["participante", "posicao"]).reset_index(drop=True)

    print("Linhas apos cada passo de limpeza:")
    for nome, n in passos:
        print(f"  {nome:42s} {n:>4d}")
    print(f"  participantes: {df['participante'].nunique()} (esperado {N_ESPERADO})")
    print(f"  tempos atipicos sinalizados (mantidos): {int(df['atipico'].sum())}")

    part = pd.DataFrame(
        {
            "participante": perfil["SubjectID"].map(ids),
            "ano_nascimento": pd.to_numeric(perfil["Age"]),  # o campo 'Age' guarda o ano
            "genero": perfil["Gender"].map(GENERO),
            "ocupacao": perfil["Job"].map(OCUPACAO),
            "semestre": pd.to_numeric(perfil["Semester"]),
            "anos_java": pd.to_numeric(perfil["JavaExperience"]),
            "anos_programacao": pd.to_numeric(perfil["OverallExperienc"]),
        }
    )
    part = part[part["participante"].isin(df["participante"])].sort_values("participante")

    DIR_LIMPOS.mkdir(parents=True, exist_ok=True)
    df.to_csv(DIR_LIMPOS / "tarefas.csv", index=False)
    part.to_csv(DIR_LIMPOS / "participantes.csv", index=False)
    return df, part


# ============================ 2. Descritiva =============================
def resumo(grupo: pd.core.groupby.DataFrameGroupBy) -> pd.DataFrame:
    t = grupo["tempo_s"]
    out = pd.DataFrame(
        {
            "n": t.count(),
            "media_s": t.mean(),
            "dp_s": t.std(),
            "mediana_s": t.median(),
            "q1_s": t.quantile(0.25),
            "q3_s": t.quantile(0.75),
            "min_s": t.min(),
            "max_s": t.max(),
            "media_geom_s": np.exp(grupo["log_tempo"].mean()),
            "dp_log": grupo["log_tempo"].std(),
            "acertos": grupo["acerto"].sum(),
            "taxa_acerto": grupo["acerto"].mean(),
        }
    )
    return out.round(3)


def descrever(df: pd.DataFrame, part: pd.DataFrame) -> None:
    DIR_RES.mkdir(exist_ok=True)

    print("\n=== Amostra ===")
    print(f"  n = {len(part)}; genero: {part['genero'].value_counts().to_dict()}")
    print(f"  ocupacao: {part['ocupacao'].value_counts().to_dict()}")
    for c in ["ano_nascimento", "anos_java", "anos_programacao"]:
        s = part[c]
        print(f"  {c:17s} mediana {s.median():.0f}  (min {s.min():.0f}, max {s.max():.0f})")

    por_ind = resumo(df.groupby("indentacao"))
    por_ind.to_csv(DIR_RES / "descritiva_por_indentacao.csv")
    print("\n=== Tempo de resposta (s) e acerto por nivel de indentacao ===")
    print(por_ind.to_string())

    # Fatores de perturbacao: ordem de apresentacao e trecho de codigo
    por_pos = resumo(df.groupby("posicao"))
    por_trecho = resumo(df.groupby("trecho"))
    por_pos.to_csv(DIR_RES / "descritiva_por_posicao.csv")
    por_trecho.to_csv(DIR_RES / "descritiva_por_trecho.csv")
    print("\n=== Por posicao (efeito de ordem/aprendizado) ===")
    print(por_pos[["n", "media_s", "mediana_s", "taxa_acerto"]].to_string())
    print("\n=== Por trecho de codigo ===")
    print(por_trecho[["n", "media_s", "mediana_s", "taxa_acerto"]].to_string())
    print("\n=== Trecho x indentacao (contagem; o sorteio nao balanceou perfeitamente) ===")
    tab = pd.crosstab(df["trecho"], df["indentacao"])
    tab.to_csv(DIR_RES / "trecho_x_indentacao.csv")
    print(tab.to_string())

    # Resumo so com respostas corretas (o tempo de quem errou tambem e informativo)
    corretas = resumo(df[df["acerto"] == 1].groupby("indentacao"))
    corretas.to_csv(DIR_RES / "descritiva_por_indentacao_so_corretas.csv")
    print("\n=== Tempo (s) por indentacao, so respostas corretas ===")
    print(corretas[["n", "media_s", "mediana_s", "media_geom_s"]].to_string())

    # Forma da distribuicao (para justificar o log no marco 3)
    for col in ["tempo_s", "log_tempo"]:
        print(f"  assimetria de {col:9s}: {df[col].skew():.2f}")

    figuras(df)


def figuras(df: pd.DataFrame) -> None:
    DIR_FIG.mkdir(exist_ok=True)
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    x = {n: i for i, n in enumerate(NIVEIS)}
    tinta, cinza = "#1f3a5f", "#b8bec6"

    # Figura 1: cada participante como uma linha (desenho em blocos) + caixa por nivel
    fig, ax = plt.subplots(figsize=(4.2, 3.2))
    for _, g in df.sort_values("indentacao").groupby("participante"):
        ax.plot(g["indentacao"].map(x), g["tempo_s"], color=cinza, lw=0.8, alpha=0.8, zorder=1)
    dados = [df.loc[df["indentacao"] == n, "tempo_s"] for n in NIVEIS]
    ax.boxplot(
        dados,
        positions=range(len(NIVEIS)),
        widths=0.35,
        showfliers=False,
        medianprops={"color": tinta, "lw": 2},
        boxprops={"color": tinta},
        whiskerprops={"color": tinta},
        capprops={"color": tinta},
        zorder=2,
    )
    gm = [np.exp(df.loc[df["indentacao"] == n, "log_tempo"].mean()) for n in NIVEIS]
    ax.plot(range(len(NIVEIS)), gm, "D", color=tinta, ms=5, zorder=3, label="média geométrica")
    ax.set_yscale("log")
    ax.set_ylim(35, 300)
    ax.set_yticks([40, 60, 100, 150, 250])
    ax.yaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xticks(range(len(NIVEIS)), [f"{n} esp." for n in NIVEIS])
    ax.set_xlabel("Nível de indentação")
    ax.set_ylabel("Tempo de resposta (s, escala log)")
    ax.legend(frameon=False, loc="upper right", fontsize=8)
    ax.set_title("Linhas cinzas: cada participante (n = 22)", fontsize=8, color="#555")
    fig.tight_layout()
    fig.savefig(DIR_FIG / "tempo_por_indentacao.png", dpi=300)
    plt.close(fig)

    # Figura 2: taxa de acerto por nivel
    taxa = df.groupby("indentacao")["acerto"].agg(["mean", "sum", "count"])
    fig, ax = plt.subplots(figsize=(4.2, 2.6))
    ax.bar(range(len(NIVEIS)), taxa["mean"] * 100, width=0.55, color=tinta)
    for i, (_, r) in enumerate(taxa.iterrows()):
        ax.text(i, r["mean"] * 100 + 2, f"{int(r['sum'])}/{int(r['count'])}", ha="center", fontsize=8)
    ax.set_xticks(range(len(NIVEIS)), [f"{n} esp." for n in NIVEIS])
    ax.set_ylim(0, 100)
    ax.set_xlabel("Nível de indentação")
    ax.set_ylabel("Respostas corretas (%)")
    fig.tight_layout()
    fig.savefig(DIR_FIG / "acerto_por_indentacao.png", dpi=300)
    plt.close(fig)
    print(f"\nFiguras salvas em {DIR_FIG.relative_to(RAIZ)}/")


# ============================ 3. Teste de hipotese ===========================
def anova_blocos(y: np.ndarray) -> dict:
    """ANOVA de medidas repetidas (participante = bloco) sobre a matriz n x k."""
    n, k = y.shape
    media = y.mean()
    ss_trat = n * ((y.mean(axis=0) - media) ** 2).sum()
    ss_bloco = k * ((y.mean(axis=1) - media) ** 2).sum()
    ss_total = ((y - media) ** 2).sum()
    ss_erro = ss_total - ss_trat - ss_bloco
    gl_trat, gl_erro = k - 1, (n - 1) * (k - 1)
    f = (ss_trat / gl_trat) / (ss_erro / gl_erro)
    residuos = y - y.mean(axis=1, keepdims=True) - y.mean(axis=0, keepdims=True) + media
    return {
        "ss_trat": ss_trat, "ss_bloco": ss_bloco, "ss_erro": ss_erro,
        "gl_trat": gl_trat, "gl_bloco": n - 1, "gl_erro": gl_erro,
        "F": f, "p": stats.f.sf(f, gl_trat, gl_erro),
        "eta2_parcial": ss_trat / (ss_trat + ss_erro),
        "eta2_generalizado": ss_trat / (ss_trat + ss_bloco + ss_erro),
        "residuos": residuos.ravel(),
    }


def esfericidade(y: np.ndarray) -> dict:
    """Teste de Mauchly e epsilon de Greenhouse-Geisser (contrastes ortonormais)."""
    n, k = y.shape
    p = k - 1
    # Contrastes de Helmert ortonormalizados (k x p)
    c = np.linalg.qr(np.vstack([np.ones(k), np.eye(k)[:-1]]).T)[0][:, 1:]
    s = np.cov(y @ c, rowvar=False)
    w = np.linalg.det(s) / (np.trace(s) / p) ** p
    fator = (n - 1) - (2 * p**2 + p + 2) / (6 * p)
    chi2 = -fator * np.log(w)
    gl = p * (p + 1) / 2 - 1
    eps_gg = np.trace(s) ** 2 / (p * np.trace(s @ s))
    return {"W": w, "chi2": chi2, "gl": gl, "p": stats.chi2.sf(chi2, gl), "eps_gg": eps_gg}


def cochran_q(x: np.ndarray) -> tuple[float, int, float]:
    """Q de Cochran para respostas binarias n x k (medidas repetidas)."""
    n, k = x.shape
    col, lin, total = x.sum(axis=0), x.sum(axis=1), x.sum()
    q = (k - 1) * (k * (col**2).sum() - total**2) / (k * total - (lin**2).sum())
    return q, k - 1, stats.chi2.sf(q, k - 1)


def ic_dentro(y: np.ndarray, conf: float = 0.95) -> np.ndarray:
    """Meia-largura do IC por nivel, com correcao de Cousineau-Morey (dentro de sujeitos)."""
    n, k = y.shape
    norm = y - y.mean(axis=1, keepdims=True) + y.mean()
    ep = norm.std(axis=0, ddof=1) / np.sqrt(n) * np.sqrt(k / (k - 1))
    return stats.t.ppf(0.5 + conf / 2, n - 1) * ep


def testar(df: pd.DataFrame) -> None:
    linhas: list[str] = []

    def out(s: str = "") -> None:
        print(s)
        linhas.append(s)

    larga = df.pivot(index="participante", columns="indentacao", values="log_tempo")[NIVEIS]
    y = larga.to_numpy()
    n, k = y.shape

    out("\n" + "=" * 72)
    out("TESTE DE HIPOTESE (alfa = %.2f, fixado no protocolo)" % ALFA)
    out("H0: mu0 = mu2 = mu4 = mu8 (media do log do tempo igual nos 4 niveis)")
    out("H1: pelo menos uma media difere")
    out(f"n = {n} participantes (blocos), k = {k} niveis, {n * k} observacoes")

    # --- Pressupostos ---
    a = anova_blocos(y)
    sw = stats.shapiro(a["residuos"])
    m = esfericidade(y)
    out("\n--- Pressupostos (ANOVA em blocos sobre log_tempo) ---")
    out(f"Shapiro-Wilk nos residuos: W = {sw.statistic:.3f}, p = {sw.pvalue:.3f}")
    out(f"Mauchly (esfericidade): W = {m['W']:.3f}, chi2({m['gl']:.0f}) = {m['chi2']:.2f}, p = {m['p']:.3f}")
    out(f"epsilon de Greenhouse-Geisser = {m['eps_gg']:.3f}")

    # --- Teste principal ---
    p_gg = stats.f.sf(a["F"], a["gl_trat"] * m["eps_gg"], a["gl_erro"] * m["eps_gg"])
    out("\n--- ANOVA em blocos (teste principal) ---")
    out(f"{'fonte':14s}{'SQ':>9s}{'gl':>5s}{'QM':>9s}{'F':>8s}{'p':>8s}")
    out(f"{'indentacao':14s}{a['ss_trat']:9.4f}{a['gl_trat']:5d}{a['ss_trat'] / a['gl_trat']:9.4f}"
        f"{a['F']:8.3f}{a['p']:8.3f}")
    out(f"{'participante':14s}{a['ss_bloco']:9.4f}{a['gl_bloco']:5d}{a['ss_bloco'] / a['gl_bloco']:9.4f}")
    out(f"{'residuo':14s}{a['ss_erro']:9.4f}{a['gl_erro']:5d}{a['ss_erro'] / a['gl_erro']:9.4f}")
    out(f"F({a['gl_trat']}, {a['gl_erro']}) = {a['F']:.3f}, p = {a['p']:.3f}; "
        f"com correcao GG: p = {p_gg:.3f}")
    out(f"eta2 parcial = {a['eta2_parcial']:.3f}; eta2 generalizado = {a['eta2_generalizado']:.3f}")

    # Medias geometricas com IC 95% dentro de sujeitos
    med = y.mean(axis=0)
    hw = ic_dentro(y)
    tab = pd.DataFrame(
        {"media_geom_s": np.exp(med), "ic95_inf_s": np.exp(med - hw), "ic95_sup_s": np.exp(med + hw)},
        index=pd.Index(NIVEIS, name="indentacao"),
    ).round(2)
    tab.to_csv(DIR_RES / "medias_ic95_por_indentacao.csv")
    out("\nMedia geometrica do tempo (s) com IC 95% dentro de sujeitos (Cousineau-Morey):")
    out(tab.to_string())

    # --- Alternativo nao parametrico ---
    fr = stats.friedmanchisquare(*[larga[c] for c in NIVEIS])
    w_kendall = fr.statistic / (n * (k - 1))
    postos = larga.rank(axis=1).mean()
    out("\n--- Friedman (alternativo nao parametrico, tempo) ---")
    out(f"chi2({k - 1}) = {fr.statistic:.3f}, p = {fr.pvalue:.3f}; W de Kendall = {w_kendall:.3f}")
    out("posto medio por nivel: " + ", ".join(f"{c} esp. = {postos[c]:.2f}" for c in NIVEIS))

    # --- Comparacoes par a par (exploratorio; Holm) ---
    pares = []
    for i in range(k):
        for j in range(i + 1, k):
            d = y[:, j] - y[:, i]
            t = stats.ttest_rel(y[:, j], y[:, i])
            ic = t.confidence_interval()
            pares.append({
                "par": f"{NIVEIS[j]} vs {NIVEIS[i]}",
                "razao_tempo": np.exp(d.mean()),
                "ic95_inf": np.exp(ic.low), "ic95_sup": np.exp(ic.high),
                "t": t.statistic, "p": t.pvalue, "dz_cohen": d.mean() / d.std(ddof=1),
            })
    pares = pd.DataFrame(pares)
    ordem = pares["p"].argsort().to_numpy()
    holm = np.empty(len(pares))
    acum = 0.0
    for r, idx in enumerate(ordem):
        acum = max(acum, min(1.0, (len(pares) - r) * pares.loc[idx, "p"]))
        holm[idx] = acum
    pares["p_holm"] = holm
    pares = pares.round(3)
    pares.to_csv(DIR_RES / "comparacoes_par_a_par.csv", index=False)
    out("\n--- Comparacoes par a par (t pareado no log; exploratorio, Holm) ---")
    out("razao_tempo = media geometrica do 1o nivel / do 2o (1,10 = 10% mais lento)")
    out(pares.to_string(index=False))

    # --- Sensibilidade: controlando trecho e posicao ---
    mod = smf.ols("log_tempo ~ C(participante) + C(indentacao) + C(trecho) + C(posicao)", data=df).fit()
    an = sm.stats.anova_lm(mod, typ=2)
    out("\n--- Sensibilidade 1: log_tempo ~ participante + indentacao + trecho + posicao (tipo II) ---")
    out(an.round(4).to_string())
    corretas = df[df["acerto"] == 1]
    mod_c = smf.ols("log_tempo ~ C(participante) + C(indentacao)", data=corretas).fit()
    an_c = sm.stats.anova_lm(mod_c, typ=2)
    out(f"\n--- Sensibilidade 2: so respostas corretas ({len(corretas)} obs., blocos incompletos) ---")
    out(an_c.round(4).to_string())
    sem_atip = df[~df["atipico"]]
    mod_a = smf.ols("log_tempo ~ C(participante) + C(indentacao)", data=sem_atip).fit()
    an_a = sm.stats.anova_lm(mod_a, typ=2)
    linha = an_a.loc["C(indentacao)"]
    out(f"\n--- Sensibilidade 3: sem os {int(df['atipico'].sum())} tempos atipicos ---")
    out(f"F({linha['df']:.0f}, {an_a.loc['Residual', 'df']:.0f}) = {linha['F']:.3f}, p = {linha['PR(>F)']:.3f}")

    # --- Acerto (VD secundaria) ---
    xa = df.pivot(index="participante", columns="indentacao", values="acerto")[NIVEIS].to_numpy()
    q, gl, pq = cochran_q(xa)
    out("\n--- Acerto (VD secundaria): Q de Cochran ---")
    out("acertos por nivel: " + ", ".join(f"{c} esp. = {int(s)}/{n}" for c, s in zip(NIVEIS, xa.sum(axis=0))))
    out(f"Q({gl}) = {q:.3f}, p = {pq:.3f}")

    # --- Conclusao ---
    decisao = "rejeita-se H0" if a["p"] < ALFA else "nao se rejeita H0"
    out("\n--- Conclusao ---")
    out(f"ANOVA em blocos: p = {a['p']:.3f} {'<' if a['p'] < ALFA else '>='} {ALFA}: {decisao}.")
    out(f"Friedman (alternativo): p = {fr.pvalue:.3f}. Acerto (Cochran): p = {pq:.3f}.")

    (DIR_RES / "teste_hipotese.txt").write_text("\n".join(linhas).lstrip() + "\n", encoding="utf-8")
    figura_medias(tab)


def figura_medias(tab: pd.DataFrame) -> None:
    tinta = "#1f3a5f"
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    xs = range(len(NIVEIS))
    ax.errorbar(
        xs, tab["media_geom_s"],
        yerr=[tab["media_geom_s"] - tab["ic95_inf_s"], tab["ic95_sup_s"] - tab["media_geom_s"]],
        fmt="o", color=tinta, ms=6, capsize=4, lw=1.4,
    )
    for i, v in enumerate(tab["media_geom_s"]):
        ax.text(i + 0.12, v, f"{v:.0f} s", va="center", fontsize=8, color="#333")
    ax.set_xticks(list(xs), [f"{n} esp." for n in NIVEIS])
    ax.set_xlim(-0.5, len(NIVEIS) - 0.5)
    ax.set_xlabel("Nível de indentação")
    ax.set_ylabel("Tempo (s), média geométrica")
    ax.set_title("Barras: IC 95% dentro de sujeitos (n = 22)", fontsize=8, color="#555")
    fig.tight_layout()
    fig.savefig(DIR_FIG / "medias_ic95_por_indentacao.png", dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    tarefas, participantes = limpar()
    descrever(tarefas, participantes)
    testar(tarefas)
