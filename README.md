# CURUPIRA: aprendizado federado para previsão climática e detecção de drift

O CURUPIRA é uma simulação em Python de uma rede de sensores climáticos baseada em
nós IoT que prevê a temperatura, detecta mudanças no ambiente e atualiza seus
modelos por aprendizado federado hierárquico.

A arquitetura representada pelo projeto é:

```text
estação/ESP32 --LoRa--> gateway da célula --backhaul--> servidor estadual
```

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
