# Chaleira reservada para validação

O [protocolo](images/kettle/protocol.json) foi congelado em `390e8f3`. A [prancha](images/kettle/sheet.png) foi renderizada de uma composição procedural inédita, com alça circular, bico inclinado e um disco em apenas um lado. O modelo recebeu as quatro vistas cardinais, com ajuste de enquadramento baseado nas dimensões conhecidas da origem. A avaliação de pintura reservou as quatro diagonais. O mestre nativo de 236.852 triângulos levou 92,44 s de inferência e 2.514 MiB de alocação máxima do PyTorch.

![Referência, mestre sem pintura e candidato com 6.000 faces](images/kettle/mobile.png)

## Ensaios separados

| Nível | Queda do erro de profundidade | Queda do erro de contorno | Ganho de pintura por transferência |
|---|---:|---:|---:|
| 24.000 | 61,20% | 73,92% | 41,28% |
| 12.000 | 53,76% | 67,77% | 40,41% |
| 6.000 | 48,44% | 57,55% | 39,24% |

As duas primeiras colunas comparam os redutores atual e candidato com a mesma pintura de origem, contra o mestre em oito vistas. A alternativa manteve fechamento, componentes, característica de Euler e orçamento nos três níveis. A variação da cor frente à referência por troca de redutor foi pequena, com piora média de 0,16% no primeiro nível e melhoras de 0,97% e 0,84% nos demais. Nenhuma diagonal piorou mais de 2%.

A última coluna compara a transferência do mestre com a projeção direta sobre malhas de redução bruta idênticas por nível. O erro RGB contra a origem caiu nas 12 comparações. A redução bruta deixou uma aresta compartilhada por mais de duas faces no nível intermediário. A transferência ainda exibe pequenos pontos na alça e cor da tampa projetada no corpo. A forma reconstruída tem interseção sobre união de silhuetas de 92,1% a 94,2% nas diagonais. O teste não comprova fidelidade facial nem generalização para desenhos independentes.

**Decisão** — O redutor passou nos critérios de geometria e segue para integração opcional no modo de jogos. A pintura atingiu o critério numérico nesta entrada, mas permanece experimental pelas regressões anteriores e artefatos visíveis. O Godot 4.7.1 importou e instanciou 13 GLBs com materiais e contagem de triângulos verificados em modo sem interface.

[Comparação dos redutores](images/kettle/comparison.jpg) · [Pinturas](images/kettle/paint.jpg) · [Inferência](images/kettle/shape.json) · [Geometria](images/kettle/levels.json) · [Cor](images/kettle/paint.json) · [Godot](images/kettle/godot.json)

Reprodução no commit desta publicação com diretório de ensaio novo e dependências locais. Executar `scripts/benchmark_kettle.py` com os argumentos `freeze`, `infer`, `evaluate` e `compare`, nessa sequência, e depois `scripts/publish_kettle.py`. Os hashes do código são verificados antes de cada etapa.
