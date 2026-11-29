<<<<<<< HEAD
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
=======
# CURUPIRA: aprendizado federado para previsão climática e detecção de drift

O CURUPIRA é uma simulação em Python de uma rede de sensores climáticos baseada em
nós IoT que prevê a temperatura, detecta mudanças no ambiente e atualiza seus
modelos por aprendizado federado hierárquico.
>>>>>>> 0969afe35d5fe8189bc7910c572f3d76228c14db

A arquitetura representada pelo projeto é:

```text
estação/ESP32 --LoRa--> gateway da célula --backhaul--> servidor estadual
```
<<<<<<< HEAD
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
=======

Cada estação usa uma pequena rede neural para prever a temperatura três horas à
frente. Quando o erro observado começa a aumentar, o detector local identifica a
possibilidade de desvio de conceito. Neste caso, a estação participa da atualização
federada da sua região e pode contribuir com uma agregação estadual.

> Os dados padrão são sintéticos. Uma série local pode ser usada para calibrar o
> gerador e produzir um cenário mais próximo de uma região real.

## Objetivo da simulação

O experimento compara estratégias que respondem de formas diferentes a um evento
extremo de calor e seca:

- manter um modelo estático;
- treinar cada estação localmente;
- usar FedAvg plano;
- usar FedAvg hierárquico;
- usar detecção de drift, peso por severidade e quantização.

As três operações principais são:

1. **Previsão:** cada estação prevê a temperatura horária.
2. **Detecção:** o Page-Hinkley monitora o erro absoluto e sinaliza drift.
3. **Aprendizado:** os modelos são agregados por célula e depois pelo servidor estadual.

## Cenário padrão: malha calibrada

O cenário padrão (`--cenario tailandia`) usa o arquivo
`dados/Dados_Tailandia.xlsx` para estimar características da série observada.
O arquivo contém 671 registros horários, de 09/04/2026 a 07/05/2026.

O que é extraído da série:

| Característica real | Uso na simulação |
|---|---|
| Perfil médio horário de temperatura | ciclo diário de temperatura |
| Perfil médio horário de umidade | ciclo diário de umidade |
| Persistência temporal da temperatura | ruído AR(1) |
| Intensidade do ruído | variações horárias |
| Relação entre temperatura e umidade | geração conjunta das duas variáveis |
| Valores extremos e saturação | limites dos sensores simulados |

Os seguintes elementos são hipóteses da simulação:

- três células LoRa de aproximadamente 8 km de raio;
- 24 nós distribuídos entre as células;
- perfis urbanos, rurais e de vegetação;
- frente de calor/seca avançando de oeste para leste;
- intensidade máxima de +3 °C e queda de umidade de 5 pontos percentuais.

```text
Célula Oeste (epicentro)
        ↓
Célula Centro (vizinha)
        ↓
Célula Leste (fora do evento)
```

A frente entra pelo Oeste, atinge o Centro mais tarde e não alcança o Leste.

O cenário antigo continua disponível com seis microrregiões sintéticas:
>>>>>>> 0969afe35d5fe8189bc7910c572f3d76228c14db

```bash
python run_experiment.py --cenario microrregioes
```

## Instalação

Requisitos recomendados:

- Python 3.10 ou superior;
- pip;
- ambiente virtual opcional, mas recomendado.

No Linux:

```bash
cd CURUPIRA
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

<<<<<<< HEAD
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
=======
No Windows PowerShell:

```powershell
cd CURUPIRA
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

As principais dependências são NumPy, Pandas, SciPy, Matplotlib e OpenPyXL.

## Executando o experimento

Na pasta `CURUPIRA`, execute:

```bash
python run_experiment.py
```

Essa execução usa os valores padrão: cenário da Tailândia, cinco sementes e
oitenta atualizações quantizadas em int8.

Outros exemplos:

```bash
# Dez sementes independentes
python run_experiment.py --seeds 10

# Quantização em 4 bits
python run_experiment.py --seeds 10 --bits 4

# Agregação estadual a cada 7 dias
python run_experiment.py --seeds 10 --K 7

# Alterar o número de nós por célula
python run_experiment.py --seeds 10 --nos_por_celula 12

# Alterar a velocidade da frente do evento
python run_experiment.py --seeds 10 --velocidade 1.5

# Alterar a anomalia máxima de temperatura
python run_experiment.py --seeds 10 --delta_t 4

# Executar o cenário sintético antigo
python run_experiment.py --cenario microrregioes --seeds 10

# Usar outra planilha de calibração
python run_experiment.py --dados caminho/arquivo.xlsx
```

Os principais parâmetros estão em:

| Parâmetro | Descrição | Padrão |
|---|---|---:|
| `--cenario` | cenário `tailandia` ou `microrregioes` | `tailandia` |
| `--dados` | planilha usada para calibrar o cenário | `dados/Dados_Tailandia.xlsx` |
| `--nos_por_celula` | número de nós em cada célula | `8` |
| `--dias` | duração total da simulação | `420` |
| `--inicio_teste` | dia em que começa o período de teste | `300` |
| `--velocidade` | velocidade da frente em km/dia | `2` |
| `--delta_t` | aumento máximo de temperatura | `3` |
| `--W` | tamanho da janela histórica em horas | `12` |
| `--H` | horizonte da previsão em horas | `3` |
| `--bits` | quantização das atualizações | `8` |
| `--K` | intervalo da agregação estadual | `3` |
| `--seeds` | quantidade de sementes | `5` |
| `--tolerancia` | erro máximo considerado acerto em °C | `1` |
| `--saida` | pasta dos resultados | `resultados` |

## Executando a validação da calibração

Para comparar o gerador com a série usada na calibração:

```bash
python figuras_calibracao.py
```

Essa rotina gera na pasta `resultados/`:

- `calibracao.png`: ciclos reais e sintéticos;
- `malha.png`: posição dos nós e chegada do evento;
- `calibracao.csv`: comparação estatística;
- `malha_nos.csv`: posição e perfil de cada nó.

Para usar outra planilha:

```bash
python figuras_calibracao.py --dados caminho/arquivo.xlsx --saida resultados
```

## Estrutura dos arquivos

| Caminho | Responsabilidade |
|---|---|
| `run_experiment.py` | executa o experimento e calcula os resultados |
| `comparar.py` | compara diferentes execuções experimentais |
| `figuras_calibracao.py` | valida e desenha a calibração da malha |
| `curupira/data.py` | gera dados sintéticos, lê INMET e cria janelas |
| `curupira/malha.py` | calibra a série e cria os nós da malha |
| `curupira/model.py` | implementa a MLP em NumPy |
| `curupira/drift.py` | implementa o detector Page-Hinkley |
| `curupira/fl.py` | implementa agregação, severidade e quantização |
| `dados/` | contém os dados de calibração |
| `resultados/` | recebe os arquivos gerados pelo experimento |

## Como a simulação funciona

### 1. Preparação dos dados

O período até `--inicio_teste` é usado para calcular a normalização e realizar o
pré-treino. Cada série é transformada em amostras com:

```text
12 horas de temperatura e umidade
+seno e cosseno da hora
= previsão da temperatura 3 horas depois
```

### 2. Pré-treino

O modelo inicial é treinado sobre os dados normais anteriores ao período de teste.
O erro normal de cada estação é registrado para estabelecer sua linha de base.

### 3. Previsão e detecção

A cada hora:

1. a estação realiza uma previsão;
2. o valor observado é conhecido;
3. o erro é registrado;
4. o Page-Hinkley recebe o erro absoluto;
5. um alerta pode ser produzido.

A avaliação é prequencial: o modelo é usado antes de observar o novo valor real.

### 4. Atualização federada

A cada dia, as atualizações locais podem ser enviadas ao gateway da célula.
O gateway agrega os deltas das participantes e envia uma atualização difusa aos nós.

A cada `K` dias, ou antecipadamente após uma nova região entrar em alerta, os
modelos das células podem ser enviados ao servidor estadual.

Na proposta completa:

- somente estações em alerta participam;
- células têm agregação ponderada pela severidade;
- o servidor usa pesos regionais pela severidade;
- os parâmetros são quantizados;
- regiões ainda normais podem receber o modelo aprendido pelo epicentro.

### 5. Severidade e peso

A severidade de uma estação é:

```text
severidade = erro médio das últimas 24 horas / erro normal da estação
```

O peso usado na agregação é:

```text
peso = min(w_max, 1 + alpha × max(0, severidade - 1))
```

Com os valores padrão, o peso máximo é limitado a 4.

## Estratégias comparadas

| Estratégia | Descrição |
|---|---|
| `B1_estatico` | modelo treinado uma vez, sem atualizações |
| `B2_local` | cada estação retreina isoladamente |
| `B3_fedavg` | FedAvg plano, float32 |
| `B4_hier` | FedAvg hierárquico clássico, pesos iguais |
| `P_plano` | proposta sem hierarquia |
| `P_uniforme` | hierarquia sem peso por severidade |
| `P_float32` | hierarquia sem quantização |
| `Proposta` | drift local + hierarquia + severidade + int8 |

## Arquivos de saída

Por padrão, a execução grava em `resultados/`:

| Arquivo | Conteúdo |
|---|---|
| `resultados.csv` | todas as métricas por semente e estratégia |
| `resumo.csv` | média ± IC 95%, redução de RMSE e Wilcoxon |
| `por_microrregiao.csv` | RMSE médio por região e estratégia |
| `curva_rmse.png` | erro diário no epicentro e nas vizinhas |

Principais métricas:

- `acerto_evento_%`: previsões com erro dentro da tolerância durante o evento;
- `rmse_epicentro_C`: RMSE na região inicial do evento;
- `rmse_vizinhas_C`: RMSE nas regiões vizinhas;
- `rmse_vizinhas_inicio_C`: RMSE nas primeiras horas de chegada do evento;
- `rmse_fora_C`: RMSE nas regiões fora do evento;
- `eventos_detectados_%`: percentual de nós detectados durante o evento;
- `atraso_deteccao_h`: atraso mediano da detecção;
- `kB_lora_up`: dados enviados por LoRa;
- `kB_backhaul`: dados enviados ao servidor estadual.

## Modelo

A implementação em `curupira/model.py` é uma MLP pequena em NumPy:

- uma camada oculta ReLU;
- 32 neurônios por padrão;
- uma saída linear;
- treino com Adam e MSE;
- aproximadamente 1.300 parâmetros;
- aproximadamente 5 kB em float32.

Todos os parâmetros ficam em um único vetor. Isso simplifica cópia, agregação,
quantização e transferência entre níveis da arquitetura.

## Usando dados reais do INMET

É possível substituir o gerador sintético por observações históricas do INMET:

1. Baixe os dados anuais das estações automáticas.
2. Use `ler_inmet_csv()` em `curupira/data.py`.
3. Concatene os anos em ordem cronológica.
4. Mapeie cada estação à microrregião correspondente.
5. Defina objetivamente as horas de início e fim dos eventos.
6. Separe treino e teste pelo tempo.

O leitor utiliza o formato típico dos arquivos INMET: separador `;`, decimal `,`,
codificação `latin-1` e oito linhas de metadados.

Exemplo conceitual:

```python
estacoes = {
    1: ler_inmet_csv("dados/estacao_1.csv"),
    2: ler_inmet_csv("dados/estacao_2.csv"),
}

mr_de = {
    1: "Santarém",
    2: "Óbidos",
}

eventos = {
    1: (inicio_horario, fim_horario),
    2: (inicio_horario, fim_horario),
}
```

Use uma divisão temporal, como treino em 2015–2022 e teste em 2023–2024. Não
embaralhe registros futuros no conjunto de treino.

## Comparação entre experimentos

Para comparar várias execuções:

```bash
python comparar.py resultados_padrao resultados_longo resultados_mais_treino
```

O script calcula a redução de RMSE da proposta sobre o FedAvg, realiza o teste de
Wilcoxon pareado quando existem pelo menos cinco sementes e grava:

```text
comparacao.csv
```

## Reprodutibilidade

- cada semente é definida por `--seeds`;
- as sementes usadas são `0, 1, ..., N-1`;
- os resultados devem ser armazenados por experimento;
- recomenda-se pelo menos cinco sementes para o teste de Wilcoxon;
- mantenha os parâmetros usados em uma tabela ou arquivo de configuração.
>>>>>>> 0969afe35d5fe8189bc7910c572f3d76228c14db
