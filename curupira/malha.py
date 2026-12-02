"""Gerador de malha microclimática multivariada, calibrado na série real de uma estação em Tailândia-PA.

Simula TODOS os sensores de cada nó:
  DHT22 ........ temp (°C), umid (%)                     <- CALIBRADOS na série real
  barômetro .... pressao (hPa)                           <- modelo físico (hipótese)
  pluviômetro .. chuva_mm (mm/h)                         <- modelo físico (hipótese)
  sensor chuva . sensor_chuva (0/1)                      <- modelo físico (hipótese)
  solo ......... umid_solo (% volumétrica)               <- balanço hídrico (hipótese)
  UV ........... uv (índice UV)                          <- curva solar + nuvens (hipótese)
  ENS160 ....... eco2 (ppm), tvoc (ppb), aqi (1–5)       <- linha de base + plumas (hipótese)

Os 28 dias reais NÃO são usados para treinar o modelo: eles só fornecem os números
(ciclo diário, persistência, ruído, relação temp × umidade, saturação do sensor) que o
gerador usa para criar 420 dias por nó. As demais variáveis seguem relações físicas
com a temperatura, a umidade e a chuva, com valores típicos da literatura e dos datasheets.

A malha tem 3 CÉLULAS LoRa (~8 km de raio). Um evento extremo entra pelo oeste e avança
para o leste (advecção): atinge a célula Oeste (epicentro), depois a Centro (vizinha) e
para antes da Leste (fora do evento). Tipos de evento:
  seca           calor, ar seco, menos chuva, solo secando, mais UV e plumas de queimada (ENS160)
  chuva_extrema  mais chuva e mais forte, queda de pressão e de temperatura, solo saturado, menos UV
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
    phi = float(np.corrcoef(resid[:-1], resid[1:])[0, 1])
    sigma_e = float(np.std(resid[1:] - phi * resid[:-1]))
    b, a = np.polyfit(df["temp"].values, df["umid"].values, 1)
    res_u = df["umid"].values - (a + b * df["temp"].values)
    return {
        "n_horas": len(df), "inicio": str(df["data"].iloc[0]), "fim": str(df["data"].iloc[-1]),
        "perfil_t": perfil_t, "media_t": float(df["temp"].mean()),
        "phi": phi, "sigma_e": sigma_e,
        "umid_a": float(a), "umid_b": float(b), "umid_sigma": float(np.std(res_u)),
        "umid_max": float(df["umid"].max()), "umid_min": float(df["umid"].min()),
        "serie_real": df,
    }


# --------------------------- hipóteses da simulação ---------------------------
# perfil: (Δtemp °C, fator amplitude diária, Δumid p.p., solo inicial %, solo saturado %, Δ eCO2 ppm, Δ TVOC ppb)
PERFIS = {
    "urbano":            (+0.8, 1.15, -3.0, 18, 35, 40, 80),
    "pastagem":          (+0.4, 1.10, -2.0, 25, 38, 10, 15),
    "borda de floresta": (-0.4, 0.85, +2.0, 32, 42, 5, 30),   # árvores emitem compostos orgânicos
    "várzea":            (-0.3, 0.90, +3.0, 38, 46, 5, 10),
}
CELULAS = {"Oeste": (0.0, "epicentro"), "Centro": (25.0, "vizinha"), "Leste": (50.0, "fora")}

# probabilidade relativa de início de chuva por hora (convecção vespertina amazônica)
_DIURNO_CHUVA = np.array([.5, .4, .4, .3, .3, .3, .3, .3, .4, .5, .7, 1.0,
                          1.4, 1.9, 2.3, 2.4, 2.1, 1.7, 1.3, 1.0, .8, .7, .6, .5])
_DIURNO_CHUVA = _DIURNO_CHUVA / _DIURNO_CHUVA.mean()


def _aqi(tvoc):
    """Índice de qualidade do ar do ENS160 (escala 1–5, baseada em TVOC)."""
    return np.select([tvoc < 65, tvoc < 220, tvoc < 660, tvoc < 2200], [1, 2, 3, 4], 5)


def gerar_malha(calib, nos_por_celula=8, raio_km=8.0, dias=420, inicio_teste=300, seed=0,
                dia_evento=40, duracao=45, velocidade_km_dia=2.0, alcance_km=45.0,
                delta_t=3.0, queda_umid=5.0, amplif_amplitude=0.3, amplitude_sazonal=0.8,
                evento="seca", variaveis="todas", chuvas_por_dia=0.9):
    """Gera a malha de nós. Retorna: estacoes, eventos, celula_de, papel, info."""
    rng = np.random.default_rng(seed)
    H = dias * 24
    t = np.arange(H)
    hora = t % 24
    dia = t // 24
    perfil = calib["perfil_t"]
    media = perfil.mean()
    nomes_perfis = list(PERFIS)
    x0 = min(c for c, _ in CELULAS.values()) - raio_km
    noite = ((hora >= 20) | (hora <= 6)).astype(float)
    sazonal_chuva = 1 + 0.4 * np.cos(2 * np.pi * (dia - 60) / 365)  # estação chuvosa × seca (±40%)

    estacoes, eventos, celula_de, info = {}, {}, {}, []
    sid = 0
    for nome_c, (cx, papel) in CELULAS.items():
        # números aleatórios compartilhados pela célula: chuvas e plumas atingem vários nós juntos
        u_chuva_cel = rng.uniform(size=H)
        u_pluma_cel = rng.uniform(size=H)
        dur_chuva_cel = rng.integers(1, 4, H)
        int_chuva_cel = rng.exponential(4.0, H)
        dur_pluma_cel = rng.integers(3, 13, H)
        forca_pluma_cel = rng.uniform(0.4, 1.0, H)
        for i in range(nos_por_celula):
            ang, r = rng.uniform(0, 2 * np.pi), raio_km * np.sqrt(rng.uniform())
            x, y = cx + r * np.cos(ang), r * np.sin(ang)
            tipo = nomes_perfis[i % len(nomes_perfis)]
            off_t, f_amp, off_u, solo0, solo_sat, off_co2, off_tvoc = PERFIS[tipo]

            # ---- intensidade do evento (k = 0 normal ... 1 máximo) ----
            k = np.zeros(H)
            ev = None
            dist = x - x0
            if dist <= alcance_km:
                d0 = inicio_teste + dia_evento + int(round(dist / velocidade_km_dia))
                intens = 1.0 - 0.5 * dist / alcance_km
                h0, h1 = d0 * 24, min((d0 + duracao) * 24, H)
                ramp = 5 * 24
                k[h0:h1] = intens * np.minimum(1, (t[h0:h1] - h0) / ramp)
                a = max(h0, h1 - ramp)
                k[a:h1] = np.minimum(k[a:h1], intens * (h1 - t[a:h1]) / ramp)
                ev = (h0, h1)
            seca = k if evento == "seca" else 0 * k
            umido = k if evento == "chuva_extrema" else 0 * k

            # ---- pluviômetro e sensor de chuva ----
            p_inicio = (chuvas_por_dia / 24) * _DIURNO_CHUVA[hora] * sazonal_chuva \
                * (1 - 0.85 * seca) * (1 + 2.5 * umido)
            inicio = (u_chuva_cel < p_inicio) & (rng.uniform(size=H) < 0.8)
            chuva = np.zeros(H)
            for j in np.flatnonzero(inicio):
                d = dur_chuva_cel[j]
                chuva[j:j + d] += int_chuva_cel[j] * (1 + umido[j]) * rng.uniform(0.6, 1.4)
            chuva = np.round(chuva, 1)
            esfria = np.zeros(H)                       # resfriamento após a chuva (decai em ~3 h)
            for j in range(1, H):
                esfria[j] = 0.7 * esfria[j - 1] + (1.0 if chuva[j] > 0.2 else 0.0)

            # ---- temperatura (calibrada) ----
            e = rng.normal(0, calib["sigma_e"], H)
            ruido = np.zeros(H)
            for j in range(1, H):
                phi = min(0.98, calib["phi"] + 0.08 * k[j])
                ruido[j] = phi * ruido[j - 1] + e[j]
            # sazonalidade: zero no pico chuvoso (época da série real, abr–mai) e até
            # +2×amplitude no auge da estação seca
            sazonal = amplitude_sazonal * (1 - np.cos(2 * np.pi * (dia - 60) / 365))
            # o resfriamento pelas chuvas já está embutido na média real: desconta-se a média dele
            # no mesmo período do ano da série real (dias 46–74)
            esfria_ref = 0.6 * esfria[46 * 24:74 * 24].mean()
            ciclo = (perfil[hora] - media) * f_amp * (1 + amplif_amplitude * seca)
            temp = (media + off_t + rng.normal(0, 0.2) + sazonal + ciclo + delta_t * seca
                    - 0.5 * delta_t * umido - 0.6 * esfria + esfria_ref + ruido)

            # ---- umidade do ar (calibrada) ----
            umid = (calib["umid_a"] + calib["umid_b"] * temp + off_u - queda_umid * seca
                    + 4 * np.minimum(esfria, 1) + rng.normal(0, calib["umid_sigma"], H))
            umid = np.clip(umid, 15, calib["umid_max"])  # saturação do DHT22

            df = {"temp": temp, "umid": umid}
            if variaveis == "todas":
                # ---- pressão: maré semidiurna tropical + variação lenta + eventos ----
                lenta = np.cumsum(rng.normal(0, 0.05, H))
                lenta -= pd.Series(lenta).rolling(24 * 10, min_periods=1, center=True).mean().values
                pressao = (1011 + rng.normal(0, 0.5) + 1.1 * np.cos(2 * np.pi * (hora - 10) / 12)
                           + lenta + 1.5 * seca - 2.0 * umido - 0.8 * np.minimum(esfria, 1)
                           + rng.normal(0, 0.15, H))

                # ---- sensor de chuva: dispara com chuva e, às vezes, com orvalho de madrugada ----
                orvalho = (umid >= 98.5) & (noite > 0) & (rng.uniform(size=H) < 0.10)
                sensor = ((chuva > 0.2) | orvalho).astype(float)

                # ---- UV: curva solar atenuada por nuvens; mais UV na seca ----
                ceu = np.clip(np.sin(np.pi * (hora - 6) / 12), 0, None) ** 1.5
                nuvem = np.clip(0.5 * np.clip((umid - 75) / 25, 0, 1) + 0.4 * (chuva > 0.2)
                                + 0.3 * umido, 0, 0.9)
                uv = np.clip(12 * ceu * (1 - nuvem) * (1 + 0.15 * seca) + rng.normal(0, 0.2, H), 0, None)

                # ---- umidade do solo: chuva molha, evapotranspiração seca, drenagem ----
                solo = np.zeros(H)
                s = solo0
                cc = solo_sat - 6                       # capacidade de campo
                for j in range(H):
                    et = 0.035 * max(temp[j] - 18, 0) * (uv[j] / 12 + 0.1)
                    s = s + 0.8 * chuva[j] - et
                    if s > cc:
                        s -= 0.05 * (s - cc)
                    s = min(max(s, 8.0), solo_sat)
                    solo[j] = s
                solo += rng.normal(0, 0.3, H)

                # ---- ENS160: linha de base + trânsito (urbano) + plumas de queimada na seca ----
                p_pluma = 0.012 * seca * (1 + (hora >= 14) * 1.0)
                inicio_p = (u_pluma_cel < p_pluma) & (rng.uniform(size=H) < 0.8)
                pluma = np.zeros(H)
                for j in np.flatnonzero(inicio_p):
                    pluma[j:j + dur_pluma_cel[j]] = np.maximum(pluma[j:j + dur_pluma_cel[j]], forca_pluma_cel[j])
                transito = (tipo == "urbano") * (np.exp(-((hora - 7.5) ** 2) / 2) + np.exp(-((hora - 18) ** 2) / 2))
                lavagem = 1 - 0.3 * (chuva > 0.2)        # chuva "limpa" o ar
                eco2 = (420 + off_co2 + 35 * noite + 60 * transito + 700 * pluma) * lavagem \
                    + rng.normal(0, 12, H)
                tvoc = (60 + off_tvoc + 25 * noite + 80 * transito + 1400 * pluma) * lavagem \
                    + rng.normal(0, 8, H)
                eco2, tvoc = np.clip(eco2, 400, None), np.clip(tvoc, 0, None)

                df.update({"pressao": pressao, "chuva_mm": chuva, "sensor_chuva": sensor,
                           "umid_solo": solo, "uv": uv, "eco2": eco2, "tvoc": tvoc, "aqi": _aqi(tvoc)})
            df["hora"] = hora
            estacoes[sid] = pd.DataFrame(df)
            eventos[sid] = ev
            celula_de[sid] = nome_c
            info.append({"no": sid, "celula": nome_c, "papel": papel, "perfil": tipo,
                         "x_km": round(x, 2), "y_km": round(y, 2),
                         "chegada_evento_dia": (ev[0] // 24 - inicio_teste) if ev else None})
            sid += 1
    papel = {c: p for c, (_, p) in CELULAS.items()}
    return estacoes, eventos, celula_de, papel, pd.DataFrame(info)
