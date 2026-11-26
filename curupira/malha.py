"""Gerador de malha microclimática calibrado na série real do DTPro em Tailândia-PA.

O que é REAL e o que é SIMULADO:
  REAL (vem da planilha):   ciclo diário médio de temperatura e umidade, ruído e
                            persistência (autocorrelação) da temperatura, relação
                            temperatura x umidade e saturação do sensor de umidade.
  SIMULADO (hipóteses):     posição dos nós, perfis de microclima (urbano, pastagem,
                            borda de floresta, várzea), variação sazonal lenta e o
                            evento extremo (onda de calor/seca) que se desloca pela malha.

A malha tem várias CÉLULAS (cada uma do tamanho do alcance de um gateway LoRa,
~5–10 km de raio). Uma frente de calor/seca entra pelo oeste e avança para o leste
com velocidade fixa (advecção): atinge primeiro a célula oeste (epicentro), depois a
do centro (vizinha) e para antes de chegar à célula leste (fora do evento).
"""
import numpy as np
import pandas as pd


# ------------------------------- calibração ---------------------------------
def calibrar(caminho_xlsx):
    """Extrai da série real os parâmetros usados pelo gerador."""
    df = pd.read_excel(caminho_xlsx)
    df.columns = [c.strip() for c in df.columns]
    df = df.rename(columns={"Data": "data", "Temp": "temp", "Umidade": "umid"})
    df["data"] = pd.to_datetime(df["data"])
    df = df.sort_values("data").reset_index(drop=True)
    hora = df["data"].dt.hour.values

    perfil_t = df.groupby(hora)["temp"].mean().reindex(range(24)).interpolate().values
    resid = df["temp"].values - perfil_t[hora]
    phi = float(np.corrcoef(resid[:-1], resid[1:])[0, 1])          # persistência hora a hora
    sigma_e = float(np.std(resid[1:] - phi * resid[:-1]))           # ruído "novo" a cada hora

    b, a = np.polyfit(df["temp"].values, df["umid"].values, 1)      # umid ≈ a + b·temp
    res_u = df["umid"].values - (a + b * df["temp"].values)
    return {
        "n_horas": len(df), "inicio": str(df["data"].iloc[0]), "fim": str(df["data"].iloc[-1]),
        "perfil_t": perfil_t, "media_t": float(df["temp"].mean()),
        "phi": phi, "sigma_e": sigma_e,
        "umid_a": float(a), "umid_b": float(b), "umid_sigma": float(np.std(res_u)),
        "umid_max": float(df["umid"].max()), "umid_min": float(df["umid"].min()),
        "serie_real": df,
    }


# ------------------------- perfis de microclima (hipótese) ---------------------
# deslocamento de temperatura (°C), fator da amplitude diária, ajuste de umidade (p.p.)
PERFIS = {
    "urbano":           (+0.8, 1.15, -3.0),
    "pastagem":         (+0.4, 1.10, -2.0),
    "borda de floresta": (-0.4, 0.85, +2.0),
    "várzea":           (-0.3, 0.90, +3.0),
}

CELULAS = {  # nome: (centro x em km, papel no evento)
    "Oeste": (0.0, "epicentro"),
    "Centro": (25.0, "vizinha"),
    "Leste": (50.0, "fora"),
}


def gerar_malha(calib, nos_por_celula=8, raio_km=8.0, dias=420, inicio_teste=300, seed=0,
                dia_evento=40, duracao=45, velocidade_km_dia=2.0, alcance_km=45.0,
                delta_t=3.0, queda_umid=5.0, amplif_amplitude=0.3, amplitude_sazonal=0.8):
    """Gera a malha de nós com a mesma interface de gerar_microrregioes().

    delta_t / queda_umid: anomalia máxima do evento (°C / p.p.). Valores padrão na ordem
    de grandeza das anomalias da seca de 2023 na Amazônia — a calibrar com dados do INMET.
    Retorna: estacoes, eventos, celula_de, papel, info (posições e perfis dos nós)
    """
    rng = np.random.default_rng(seed)
    H = dias * 24
    t = np.arange(H)
    hora = t % 24
    dia = t // 24
    perfil = calib["perfil_t"]
    media = perfil.mean()
    nomes_perfis = list(PERFIS)
    x_inicio_frente = min(c for c, _ in CELULAS.values()) - raio_km

    estacoes, eventos, celula_de, info = {}, {}, {}, []
    sid = 0
    for nome_c, (cx, papel) in CELULAS.items():
        for i in range(nos_por_celula):
            ang, r = rng.uniform(0, 2 * np.pi), raio_km * np.sqrt(rng.uniform())
            x, y = cx + r * np.cos(ang), r * np.sin(ang)
            tipo = nomes_perfis[i % len(nomes_perfis)]
            off_t, f_amp, off_u = PERFIS[tipo]

            # evento: a frente chega ao nó quando percorre a distância até ele
            k = np.zeros(H)
            ev = None
            dist = x - x_inicio_frente
            if dist <= alcance_km:
                d0 = inicio_teste + dia_evento + int(round(dist / velocidade_km_dia))
                intens = 1.0 - 0.5 * dist / alcance_km              # enfraquece ao avançar
                h0, h1 = d0 * 24, min((d0 + duracao) * 24, H)
                ramp = 5 * 24
                k[h0:h1] = intens * np.minimum(1, (t[h0:h1] - h0) / ramp)
                k[max(h0, h1 - ramp):h1] = np.minimum(k[max(h0, h1 - ramp):h1],
                                                     intens * (h1 - t[max(h0, h1 - ramp):h1]) / ramp)
                ev = (h0, h1)

            # ruído AR(1) com persistência e intensidade calibradas; mais persistente no evento
            e = rng.normal(0, calib["sigma_e"], H)
            ruido = np.zeros(H)
            for j in range(1, H):
                phi = min(0.98, calib["phi"] + 0.08 * k[j])
                ruido[j] = phi * ruido[j - 1] + e[j]

            sazonal = amplitude_sazonal * np.sin(2 * np.pi * dia / 365 + rng.uniform(0, 2 * np.pi))
            ciclo = (perfil[hora] - media) * f_amp * (1 + amplif_amplitude * k)
            temp = media + off_t + rng.normal(0, 0.2) + sazonal + ciclo + delta_t * k + ruido
            umid = (calib["umid_a"] + calib["umid_b"] * temp + off_u - queda_umid * k
                    + rng.normal(0, calib["umid_sigma"], H))
            umid = np.clip(umid, 15, calib["umid_max"])               # saturação do sensor (DHT22)

            estacoes[sid] = pd.DataFrame({"temp": temp, "umid": umid, "hora": hora})
            eventos[sid] = ev
            celula_de[sid] = nome_c
            info.append({"no": sid, "celula": nome_c, "papel": papel, "perfil": tipo,
                         "x_km": round(x, 2), "y_km": round(y, 2),
                         "chegada_evento_dia": (ev[0] // 24 - inicio_teste) if ev else None})
            sid += 1
    papel = {c: p for c, (_, p) in CELULAS.items()}
    return estacoes, eventos, celula_de, papel, pd.DataFrame(info)
