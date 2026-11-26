"""Gera as figuras que mostram que o gerador está calibrado na série real (para o artigo/REO).

Uso:  python figuras_calibracao.py
Saídas em resultados/: calibracao.png, malha.png, calibracao.csv, malha_nos.csv
"""
import argparse, os
import numpy as np
import pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from curupira.malha import calibrar, gerar_malha, CELULAS

ap = argparse.ArgumentParser()
ap.add_argument("--dados", default="dados/Dados_Tailandia.xlsx")
ap.add_argument("--saida", default="resultados")
args = ap.parse_args()
os.makedirs(args.saida, exist_ok=True)

c = calibrar(args.dados)
real = c["serie_real"]
est, ev, cel, papel, info = gerar_malha(c, seed=0)
h_teste = 300 * 24

# comparação real × sintético: 28 dias "normais" dos 8 nós da célula Leste
# (os 4 perfis de microclima se compensam na média, como uma estação "típica")
nos_leste = info[info.celula == "Leste"].no.tolist()
ini = h_teste - 28 * 24
sint = pd.concat([est[n].iloc[ini:h_teste].reset_index(drop=True) for n in nos_leste], ignore_index=True)
uma = est[nos_leste[2]].iloc[ini:h_teste].reset_index(drop=True)   # 1 nó, para estatísticas de série
rh, sh = real["data"].dt.hour, sint["hora"]

ac = lambda x, k: float(np.corrcoef(x[:-k], x[k:])[0, 1])
tab = pd.DataFrame({
    "real (Tailândia)": [real.temp.mean(), real.temp.std(), real.temp.max() - real.temp.min(),
                         real.umid.mean(), real.umid.max(), real.temp.corr(real.umid), ac(real.temp.values, 1), ac(real.temp.values, 24)],
    "sintético (célula Leste)": [sint.temp.mean(), sint.temp.std(), uma.temp.max() - uma.temp.min(),
                         sint.umid.mean(), sint.umid.max(), sint.temp.corr(sint.umid), ac(uma.temp.values, 1), ac(uma.temp.values, 24)],
}, index=["temp. média (°C)", "desvio-padrão temp. (°C)", "faixa temp. (°C)", "umidade média (%)",
          "umidade máx. (%)", "correlação temp×umid", "autocorrelação 1 h", "autocorrelação 24 h"]).round(3)
tab.to_csv(f"{args.saida}/calibracao.csv")
print(tab.to_string())

fig, axs = plt.subplots(1, 3, figsize=(14, 4))
axs[0].plot(real.groupby(rh).temp.mean(), "o-", label="real (Tailândia)", color="#185FA5")
axs[0].plot(sint.groupby(sh).temp.mean(), "s--", label="sintético (média da célula)", color="#D85A30")
axs[0].set_title("Ciclo diário da temperatura"); axs[0].set_xlabel("hora"); axs[0].set_ylabel("°C")
axs[1].plot(real.groupby(rh).umid.mean(), "o-", label="real (Tailândia)", color="#185FA5")
axs[1].plot(sint.groupby(sh).umid.mean(), "s--", label="sintético (média da célula)", color="#D85A30")
axs[1].set_title("Ciclo diário da umidade"); axs[1].set_xlabel("hora"); axs[1].set_ylabel("%")
axs[2].scatter(real.temp, real.umid, s=6, alpha=.5, label="real", color="#185FA5")
axs[2].scatter(uma.temp, uma.umid, s=6, alpha=.3, label="sintético (1 nó)", color="#D85A30")
axs[2].set_title("Temperatura × umidade"); axs[2].set_xlabel("°C"); axs[2].set_ylabel("%")
for a in axs: a.grid(alpha=.3); a.legend(fontsize=8)
fig.tight_layout(); fig.savefig(f"{args.saida}/calibracao.png", dpi=140)

# mapa da malha
info.to_csv(f"{args.saida}/malha_nos.csv", index=False)
fig, ax = plt.subplots(figsize=(10, 4.8))
marc = {"urbano": "s", "pastagem": "^", "borda de floresta": "o", "várzea": "D"}
cores = info["chegada_evento_dia"].fillna(-1)
for tipo, m in marc.items():
    d = info[info.perfil == tipo]
    sc = ax.scatter(d.x_km, d.y_km, marker=m, s=70, c=cores[d.index], cmap="autumn_r", vmin=38, vmax=60,
                    edgecolors="k", linewidths=.5, label=tipo)
nao = info[info.chegada_evento_dia.isna()]
ax.scatter(nao.x_km, nao.y_km, s=70, facecolors="#DDE6EA", edgecolors="k", linewidths=.5, zorder=3,
           marker="o", alpha=.0)
for nome, (cx, p) in CELULAS.items():
    ax.add_patch(plt.Circle((cx, 0), 8, fill=False, ls="--", color="#0D6979"))
    ax.text(cx, 9.5, f"Célula {nome} ({p})", ha="center", fontsize=9, color="#0D6979")
ax.annotate("", xy=(38, -11), xytext=(-8, -11), arrowprops=dict(arrowstyle="->", color="#BA7517", lw=2))
ax.text(15, -13.5, "frente de calor/seca avança ~2 km/dia", ha="center", fontsize=9, color="#854F0B")
cb = plt.colorbar(sc, ax=ax, shrink=0.75); cb.set_label("dia de chegada do evento")
ax.set_xlim(-14, 64); ax.set_ylim(-15, 12); ax.set_aspect("equal")
ax.set_xlabel("km"); ax.set_ylabel("km"); ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=4, frameon=False)
ax.set_title("Malha simulada: 3 células LoRa × 8 nós (nós cinza-claro: evento não chega)")
for _, r in nao.iterrows():
    ax.scatter(r.x_km, r.y_km, marker=marc[r.perfil], s=70, color="#DDE6EA", edgecolors="k", linewidths=.5, zorder=4)
fig.tight_layout(); fig.savefig(f"{args.saida}/malha.png", dpi=140)
print(f"Figuras salvas em {args.saida}/")
