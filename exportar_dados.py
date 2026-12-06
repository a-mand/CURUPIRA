"""Exporta para CSV os dados gerados pelo simulador (os mesmos usados no experimento).

Com a mesma semente e os mesmos parâmetros, o gerador produz exatamente os mesmos dados
que o run_experiment.py usa.

Uso:
  python exportar_dados.py                       # semente 0, cenário padrão (seca)
  python exportar_dados.py --seeds 0 1 2         # várias sementes (um arquivo por semente)
  python exportar_dados.py --evento chuva_extrema --delta_t 5

Saídas em dados_gerados/:
  malha_seed{N}.csv   uma linha por nó e por hora (24 nós × 420 dias × 24 h ≈ 242 mil linhas)
  nos_seed{N}.csv     uma linha por nó: célula, papel no evento, perfil, posição, chegada do evento
"""
import argparse, json, os
import numpy as np
import pandas as pd
from curupira.malha import calibrar, gerar_malha

ap = argparse.ArgumentParser()
ap.add_argument("--seeds", type=int, nargs="+", default=[0])
ap.add_argument("--dados", default="dados/Dados_Tailandia.xlsx")
ap.add_argument("--evento", choices=["seca", "chuva_extrema"], default="seca")
ap.add_argument("--nos_por_celula", type=int, default=8)
ap.add_argument("--dias", type=int, default=420)
ap.add_argument("--inicio_teste", type=int, default=300)
ap.add_argument("--velocidade", type=float, default=2.0)
ap.add_argument("--delta_t", type=float, default=3.0)
ap.add_argument("--saida", default="dados_gerados")
args = ap.parse_args()
os.makedirs(args.saida, exist_ok=True)
with open(f"{args.saida}/config.json", "w", encoding="utf8") as f:
    json.dump(vars(args), f, ensure_ascii=False, indent=2)

calib = calibrar(args.dados)
for seed in args.seeds:
    est, eventos, celula_de, papel, info = gerar_malha(
        calib, nos_por_celula=args.nos_por_celula, dias=args.dias, inicio_teste=args.inicio_teste,
        seed=seed, velocidade_km_dia=args.velocidade, delta_t=args.delta_t, evento=args.evento)
    partes = []
    for no, df in est.items():
        d = df.copy()
        d.insert(0, "no", no)
        d.insert(1, "celula", celula_de[no])
        d.insert(2, "papel", papel[celula_de[no]])
        d.insert(3, "hora_idx", np.arange(len(d)))
        d.insert(4, "dia", d["hora_idx"] // 24)
        d.insert(5, "periodo", np.where(d["dia"] < args.inicio_teste, "treino", "teste"))
        ev = eventos[no]
        d["evento_ativo"] = 0 if ev is None else ((d["hora_idx"] >= ev[0]) & (d["hora_idx"] < ev[1])).astype(int)
        partes.append(d)
    tab = pd.concat(partes, ignore_index=True)
    tab.round(3).to_csv(f"{args.saida}/malha_seed{seed}.csv", index=False)
    info.to_csv(f"{args.saida}/nos_seed{seed}.csv", index=False)
    print(f"semente {seed}: {len(tab):,} linhas, {tab.shape[1]} colunas -> {args.saida}/malha_seed{seed}.csv")
print("Colunas:", ", ".join(tab.columns))
