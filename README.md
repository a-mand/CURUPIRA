# CURUPIRA

**Aprendizado federado hierárquico e detecção de drift para previsão climática local
durante eventos extremos em redes IoT de baixo custo.**

Este repositório contém o simulador usado para avaliar o CURUPIRA.

---

## 1. Objetivo

Estações meteorológicas de baixo custo (microcontrolador ESP32 + rádio LoRa) podem
monitorar o clima local onde não há estações oficiais. Um modelo de IA embarcado em cada
estação consegue prever a temperatura das próximas horas, mas ele é treinado com clima
**normal**. Quando chega um **evento extremo** (uma seca, uma onda de calor, um período de
chuvas extremas), o comportamento do clima muda (**concept drift**) e o modelo passa a errar
justamente quando a previsão é mais necessária.

Além disso, essas estações ficam em locais remotos, com **pouca energia** e um rádio
(LoRa) que transmite **pouquíssimos dados** por mensagem.

O objetivo do CURUPIRA é fazer com que uma rede dessas estações:

1. **perceba sozinha** quando um evento extremo começa;
2. **se adapte** ao novo comportamento do clima;
3. **aprenda em conjunto** com as outras estações, sem enviar os dados brutos;
4. **gaste o mínimo possível de rádio e bateria** nesse processo.

---

## 2. O que a proposta usa

| Componente | O que é | Papel no CURUPIRA |
|---|---|---|
| **ESP32** | microcontrolador barato e de baixo consumo | executa o modelo e o detector em cada nó |
| **LoRa** | rádio de longo alcance (km) e baixa taxa | leva as atualizações do nó até o gateway |
| **TinyML** | modelo de IA pequeno o bastante para um microcontrolador | prevê a temperatura das próximas 3 horas (rede neural de 1 camada oculta, ~3.600 parâmetros) |
| **Detector Page-Hinkley** | teste estatístico de mudança em fluxo de dados | percebe quando o erro sobe e continua alto (drift) |
| **Aprendizado federado (FL)** | treino colaborativo em que só o aprendizado (pesos) viaja, nunca os dados | junta o que cada nó aprendeu num modelo comum |
| **FL hierárquico** | agregação em dois níveis | nível 1: gateway de cada célula LoRa; nível 2: servidor central |
| **Participação por drift** | só treina e envia quem está em alerta | economiza rádio e bateria dos nós em clima normal |
| **Peso por severidade** | quem está mais afetado pesa mais na média | acelera o aprendizado do evento |
| **Quantização int8** | compressão de 32 para 8 bits por número | mensagens 4× menores pelo LoRa |
| **Porta de adoção** | nó fora de alerta só aceita o modelo novo se ele errar menos | protege quem não está no evento |

---

## 3. Como funciona

### 3.1 Visão geral

```mermaid
flowchart TB
    subgraph D["1. Dados"]
        A["Série real<br/>Tailândia-PA, 671 h"] --> B["Calibração<br/>ciclo, ruído, umidade"]
        B --> C["Malha simulada<br/>3 células × 8 nós + evento"]
    end
    subgraph F["2. CURUPIRA"]
        N["Nó ESP32<br/>prevê e detecta drift"] -->|LoRa, int8| G["Gateway da célula<br/>nível 1: média diária"]
        G --> S["Servidor<br/>nível 2: a cada K dias"]
        S -->|modelo atualizado| N
    end
    subgraph AV["3. Avaliação"]
        E["Estratégias<br/>proposta, baselines, ablações"] --> M["Métricas<br/>acerto, erro, rádio, atraso"]
    end
    C --> N
    F --> E
```

### 3.2 O que acontece a cada dia

```mermaid
flowchart TB
    L["Nó lê os sensores<br/>(a cada hora)"] --> P["Prevê a temperatura de 3 h<br/>e compara com o valor real"]
    P --> DT{"Detector:<br/>o erro subiu e<br/>continua alto?"}
    DT -->|não| Q["Fica quieto<br/>(só aceita modelo melhor)"]
    DT -->|sim| T["Entra em alerta<br/>treina com as últimas 72 h"]
    T --> Z["Comprime (int8)<br/>e envia pelo LoRa"]
    Z --> G1["Gateway da célula<br/>média com peso por severidade"]
    G1 --> G2["Servidor<br/>junta as células a cada K dias<br/>ou quando surge alerta novo"]
    G2 --> V["Modelo atualizado<br/>volta aos nós"]
    Q --> V
    V -->|dia seguinte| L
```

Resumo em texto:

```
nó (ESP32) --LoRa, int8--> gateway da célula (nível 1) --backhaul--> servidor (nível 2)
     ^                                                                     |
     +------------------------- modelo atualizado -------------------------+
```

---

## 4. Os dados

### 4.1 Por que simular

A série real disponível (`dados/Dados_Tailandia.xlsx`) tem **28 dias** (671 leituras
horárias, de 09/04 a 07/05/2026) de **temperatura e umidade** de **uma** estação em
Tailândia-PA. Isso não basta para:

- treinar o modelo (são necessários ~300 dias de clima normal);
- testar o drift (a série não tem nenhum evento extremo);
- testar aprendizado federado (são necessários vários nós);
- usar todos os sensores do nó (a série tem só 2 das 9 variáveis).

Por isso a série real **não é usada para treinar nem para testar o modelo**. Ela é usada
para **calibrar** o gerador: o código mede o "jeito" do clima real e gera 420 dias para
cada um dos 24 nós com esse mesmo jeito.

### 4.2 O que sai da série real (calibração)

| Medida na série real | Valor | Para que serve |
|---|---|---|
| ciclo diário médio da temperatura | mín. ~23,5 °C às 6h, máx. ~29 °C às 13h | formato do dia |
| persistência hora a hora (AR(1), φ) | 0,89 | quanto uma hora "lembra" a anterior |
| ruído novo a cada hora (σ) | 0,35 °C | tamanho das oscilações aleatórias |
| relação temperatura × umidade | umidade ≈ 211,8 − 4,73 × temperatura (r = −0,97) | umidade coerente com a temperatura |
| umidade máxima | 99,6% | saturação do sensor de umidade |

O script `figuras_calibracao.py` gera `calibracao.png` e `calibracao.csv`, que comparam a
série real com a simulada (média, desvio, ciclo diário, autocorrelação).

### 4.3 As 9 variáveis de cada nó

| Sensor | Coluna | Unidade | Origem |
|---|---|---|---|
| Temperatura e umidade (DHT22) | `temp` | °C | **calibrada na série real** |
| Temperatura e umidade (DHT22) | `umid` | % | **calibrada na série real** (a partir da temperatura) |
| Barômetro | `pressao` | hPa | hipótese: ciclo de 12 h típico dos trópicos (~1010–1013), deriva lenta, efeito de chuva e de eventos |
| Pluviômetro | `chuva_mm` | mm/h | hipótese: pancadas mais frequentes à tarde, estação chuvosa × seca |
| Sensor de chuva | `sensor_chuva` | 0/1 | hipótese: dispara com chuva e, às vezes, com orvalho de madrugada |
| Umidade do solo | `umid_solo` | % | hipótese: balanço hídrico (chuva molha, evapotranspiração seca, drenagem) |
| UV | `uv` | índice UV | hipótese: curva solar atenuada por nuvens |
| Qualidade do ar (ENS160) | `eco2` | ppm | hipótese: linha de base, maior à noite e no trânsito urbano; plumas de queimada na seca |
| Qualidade do ar (ENS160) | `tvoc` | ppb | idem; a chuva "lava" o ar |

O gerador também calcula `aqi` (índice 1–5 de qualidade do ar, derivado do TVOC), que fica
nos dados mas não entra no modelo.

As variáveis estão ligadas por relações físicas simples: quando chove, a temperatura cai,
a umidade sobe, o solo molha, o UV cai e o ar fica mais limpo; quando esquenta, a umidade
cai e o solo seca mais rápido.

### 4.4 A malha e o evento (hipóteses)

- **24 nós em 3 células LoRa** (~8 km de raio, 8 nós cada):
  - **Oeste** = epicentro do evento;
  - **Centro** = vizinha (o evento chega depois e mais fraco);
  - **Leste** = fora do evento.
- Cada nó tem um **perfil de microclima**: urbano, pastagem, borda de floresta ou várzea,
  com pequenas diferenças de temperatura, umidade, solo e qualidade do ar.
- **Evento extremo** (`--evento`):
  - `seca`: até +3 °C, ar mais seco, ~85% menos chuva, solo secando, mais UV e plumas de queimada;
  - `chuva_extrema`: chuva mais frequente e mais forte, queda de pressão e de temperatura, solo saturado, menos UV.
- O evento é uma **frente que entra pelo oeste e avança ~2 km/dia**: chega à célula Centro
  uns 12 dias depois da Oeste e para antes da Leste.
- Linha do tempo de cada nó: **420 dias** = 300 de treino (clima normal) + 120 de teste,
  com o evento começando no dia 40 do teste e durando 45 dias.

> Os resultados deste simulador são de **simulação calibrada em dados reais**. Só
> temperatura e umidade vêm de medição real; as outras 7 variáveis seguem hipóteses físicas.

### 4.5 O que o modelo recebe e prevê

- **Entrada:** as últimas **12 horas** das 9 variáveis + a hora do dia (seno e cosseno) = **110 números**.
- **Saída:** a **temperatura daqui a 3 horas** (pode ser trocada com `--alvo`).
- **Tamanho:** ~3.600 parâmetros (~14 kB em float32; ~3,6 kB em int8).

---

## 5. Como o código está organizado

### 5.1 Fluxo de execução

```mermaid
flowchart TB
    R["run_experiment.py"] --> P1["preparar()<br/>calibra (malha.calibrar)<br/>gera a malha (malha.gerar_malha)<br/>normaliza e monta janelas (data.janelas)"]
    P1 --> P2["pre_treino()<br/>FedAvg nos 300 dias normais<br/>+ erro normal de cada nó"]
    P2 --> P3["simular()<br/>120 dias de teste, para cada estratégia"]
    P3 --> P4["metricas()<br/>acerto, erro, kB, atraso de detecção"]
    P4 --> P5["main()<br/>repete para cada semente,<br/>faz a estatística e salva"]
```

Dentro de `simular()`, para cada dia:

1. **por hora:** cada nó prevê, observa o valor real e passa o erro ao detector (`drift.PageHinkley`);
2. **fim do dia:** os nós em alerta treinam (`fl.treino_local`) e comprimem (`fl.quantizar`);
3. **nível 1:** o gateway da célula agrega (`fl.agregar` + `fl.peso_severidade`);
4. **nível 2:** o servidor agrega as células a cada K dias ou quando uma célula nova entra em alerta;
5. os nós recebem o modelo atualizado (os que estão fora de alerta só o adotam se ele errar menos).

### 5.2 Arquivos

| Arquivo | Papel |
|---|---|
| `curupira/malha.py` | calibração na série real e geração da malha com os 9 sensores |
| `curupira/data.py` | lista de variáveis, normalização e janelas; leitor de CSV do INMET; cenário antigo |
| `curupira/model.py` | rede neural pequena (NumPy) |
| `curupira/drift.py` | detector Page-Hinkley |
| `curupira/fl.py` | treino local, compressão int8, agregação e peso por severidade |
| `run_experiment.py` | experimento completo e estatística |
| `figuras_calibracao.py` | figuras: real × simulado, mapa da malha, todos os sensores |
| `comparar.py` | compara pastas de resultados de experimentos diferentes |
| `dados/Dados_Tailandia.xlsx` | série real usada na calibração |

### 5.3 Estratégias comparadas

| Estratégia | O que faz | Para quê |
|---|---|---|
| `B1_estatico` | nunca atualiza o modelo | mostra o efeito do drift |
| `B2_local` | cada nó retreina sozinho | mostra o valor de aprender em grupo |
| `B3_fedavg` | FedAvg clássico: todos os nós, todo dia, float32 | método de referência |
| `B4_hier` | FedAvg hierárquico: células → servidor, float32 | referência hierárquica |
| `P_plano` | proposta sem hierarquia | ablação: efeito da hierarquia |
| `P_uniforme` | proposta sem peso por severidade | ablação: efeito do peso |
| `P_float32` | proposta sem compressão | ablação: efeito da quantização |
| `Proposta` | CURUPIRA completo | — |

---

## 6. Como rodar

### 6.1 Instalação

Requer Python 3.10 ou mais recente.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 6.2 Comandos

```bash
# experimento padrão: seca, todos os sensores, 10 repetições
python run_experiment.py --seeds 10

# evento de chuva extrema
python run_experiment.py --seeds 10 --evento chuva_extrema --saida r_chuva

# só temperatura e umidade (as variáveis medidas na série real)
python run_experiment.py --seeds 10 --variaveis basicas --saida r_basicas

# figuras de calibração, mapa da malha e sensores
python figuras_calibracao.py

# comparar experimentos
python comparar.py resultados r_chuva r_basicas
```

Use uma pasta diferente (`--saida`) para cada experimento, para não sobrescrever resultados.

### 6.3 Parâmetros

| Parâmetro | O que faz | Padrão |
|---|---|---|
| `--seeds` | quantas vezes repetir com sorteios diferentes (≥ 5 para o teste estatístico) | 5 |
| `--evento` | `seca` ou `chuva_extrema` | seca |
| `--variaveis` | `todas` (9 sensores) ou `basicas` (temperatura e umidade) | todas |
| `--alvo` | variável que o modelo prevê | temp |
| `--delta_t` | anomalia máxima de temperatura do evento (°C) | 3 |
| `--velocidade` | velocidade da frente do evento (km/dia) | 2 |
| `--nos_por_celula` | nós em cada célula | 8 |
| `--dias` / `--inicio_teste` | total de dias / dias de treino (teste = diferença, mín. ~100) | 420 / 300 |
| `--rodadas_pre` | rodadas do pré-treino federado | 15 |
| `--ep` | épocas de treino local por rodada | 3 |
| `--K` | dias entre rodadas do nível 2 | 3 |
| `--bits` | bits da compressão | 8 |
| `--tolerancia` | erro máximo (°C) para contar como acerto | 1,0 |
| `--saida` | pasta dos resultados | resultados |
| `--cenario microrregioes` | cenário antigo (6 microrregiões, 100% sintético) | — |

### 6.4 Saídas

| Arquivo | Conteúdo |
|---|---|
| `resumo.csv` | média ± IC 95% por estratégia, redução do erro e p-valor (Wilcoxon) |
| `resultados.csv` | todas as métricas, semente por semente |
| `por_microrregiao.csv` | erro médio por célula |
| `curva_rmse.png` | erro diário no epicentro e na célula vizinha |
| `calibracao.png` / `calibracao.csv` | série real × simulada |
| `malha.png` / `malha_nos.csv` | mapa dos nós e dia de chegada do evento |
| `sensores_seca.png` / `sensores_chuva_extrema.png` | os 9 sensores de um nó antes e durante o evento |

Principais colunas do `resumo.csv`:

| Coluna | Significado |
|---|---|
| `acerto_evento_%` / `acerto_fora_%` | % das previsões com erro ≤ 1 °C, durante o evento / fora dele |
| `rmse_epicentro_C`, `rmse_vizinhas_C`, `rmse_fora_C` | erro médio (°C) por grupo de nós |
| `rmse_vizinhas_inicio_C` | erro na célula vizinha no início do evento |
| `kB_lora_up` / `kB_backhaul` | tráfego pelo LoRa / entre gateways e servidor |
| `atraso_deteccao_h` | horas até o detector disparar |
| `eventos_detectados_%` | % dos nós atingidos em que o alarme disparou |
| `falsos_alarmes` | alarmes fora do evento |
| `p_wilcoxon_evento` | se a diferença para a Proposta é real (< 0,05) |

### 6.5 Como avaliar os resultados

1. **O drift existe?** `acerto_evento_%` do `B1_estatico` deve ser bem menor que o `acerto_fora_%`.
2. **A proposta é melhor que o FedAvg?** Compare `Proposta` × `B3_fedavg` em `acerto_evento_%` e `rmse_evento_C`, e veja o `p_wilcoxon_evento` (< 0,05 = diferença real).
3. **Economiza rádio?** Compare `kB_lora_up`.
4. **Prejudica quem está fora?** Compare `rmse_fora_C` com o do `B1_estatico`.
5. **Qual peça faz diferença?** Compare a `Proposta` com `P_plano`, `P_uniforme` e `P_float32`.

---

## 7. Limitações e próximos passos

- Só temperatura e umidade são calibradas em dados reais; as outras 7 variáveis seguem
  hipóteses físicas e podem ser substituídas por calibrações reais em `curupira/malha.py`
  quando houver séries mais longas de todos os sensores.
- A intensidade do evento (+3 °C) deve ser calibrada com uma seca real (por exemplo, 2023,
  com dados do INMET).
- Uma série real cobrindo a transição do período chuvoso para o seco permitiria testar o
  método com um drift observado, e não simulado.
- Reprodutibilidade: as sementes são fixas; guarde o `resultados.csv` de cada experimento.
