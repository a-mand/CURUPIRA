"""Compara vários experimentos do CURUPIRA (pastas de resultados diferentes).

Uso:
    python comparar.py resultados_padrao resultados_longo resultados_mais_treino

Para cada pasta, lê resultados.csv e mostra, lado a lado:
  - acerto na seca (Proposta e FedAvg)
  - erro na seca (Proposta e FedAvg) e a redução
  - se a diferença é real (Wilcoxon pareado)
  - dados enviados pelo rádio
  - se as conclusões principais se mantiveram
Salva a tabela em comparacao.csv.
"""
import sys
import numpy as np
import pandas as pd
from scipy import stats


def resumir(pasta):
    r = pd.read_csv(f"{pasta}/resultados.csv")
    prop = r[r.estrategia == "Proposta"].sort_values("seed")
    fed = r[r.estrategia == "B3_fedavg"].sort_values("seed")
    est = r[r.estrategia == "B1_estatico"].sort_values("seed")
    a, b = prop["rmse_evento_C"].values, fed["rmse_evento_C"].values
    p = stats.wilcoxon(a, b).pvalue if len(a) >= 5 else np.nan
    vitorias = int(np.sum(a < b))
    return {
        "experimento": pasta,
        "sementes": len(a),
        "acerto_seca_Proposta_%": round(prop["acerto_evento_%"].mean(), 1),
        "acerto_seca_FedAvg_%": round(fed["acerto_evento_%"].mean(), 1),
        "acerto_seca_Estatico_%": round(est["acerto_evento_%"].mean(), 1),
        "erro_seca_Proposta_C": round(a.mean(), 3),
        "erro_seca_FedAvg_C": round(b.mean(), 3),
        "reducao_vs_FedAvg_%": round(100 * (b.mean() - a.mean()) / b.mean(), 1),
        "Proposta_venceu_em": f"{vitorias}/{len(a)}",
        "p_valor": round(p, 4) if not np.isnan(p) else "precisa ≥5 sementes",
        "diferenca_real": ("sim" if p < 0.05 else "não") if not np.isnan(p) else "?",
        "acerto_fora_Proposta_%": round(prop["acerto_fora_%"].mean(), 1),
        "kB_subida_Proposta": round(prop["kB_lora_up"].mean()),
        "kB_subida_FedAvg": round(fed["kB_lora_up"].mean()),
        "economia_subida_x": round(fed["kB_lora_up"].mean() / max(prop["kB_lora_up"].mean(), 1e-9), 1),
        **({"economia_total_x": round((fed["kB_lora_up"] + fed["kB_lora_down"]).mean()
                                      / max((prop["kB_lora_up"] + prop["kB_lora_down"]).mean(), 1e-9), 1)}
           if "kB_lora_down" in prop else {}),
        "atraso_alarme_dias": round(prop["atraso_deteccao_h"].mean() / 24, 1),
    }


def main():
    pastas = sys.argv[1:]
    if not pastas:
        print(__doc__)
        return
    tab = pd.DataFrame([resumir(p) for p in pastas])
    tab.to_csv("comparacao.csv", index=False)
    pd.set_option("display.width", 200)
    print("\n=== COMPARAÇÃO ENTRE EXPERIMENTOS ===\n")
    print(tab.set_index("experimento").T.to_string())
    # "se manteve" = Proposta não erra mais que 2% acima do FedAvg e gasta menos rádio
    ok = (tab["reducao_vs_FedAvg_%"] > -2).all() and (tab["economia_subida_x"] > 1).all()
    print("\nConclusão:", "os resultados SE MANTIVERAM em todos os experimentos "
          "(Proposta com erro equivalente ou menor que o FedAvg e gastando menos rádio)." if ok else
          "os resultados MUDARAM em pelo menos um experimento — veja a tabela.")
    print("Tabela salva em comparacao.csv")


if __name__ == "__main__":
    main()
