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

Reprodução no commit `92559d3` com diretório de ensaio novo e dependências locais. Executar `scripts/benchmark_kettle.py` com os argumentos `freeze`, `infer`, `evaluate` e `compare`, nessa sequência, e depois `scripts/publish_kettle.py`. Os hashes do código são verificados antes de cada etapa.

## Integração no exportador de jogos

Após o ensaio, a opção **Preservar topologia nos níveis de jogo** foi integrada à exportação multivista com redução explícita. O exportador verifica a malha novamente ao reabrir os GLBs após pintura, transformação de coordenadas e gravação em precisão de 32 bits. O modo fiel permanece padrão. A opção requer PyMeshLab e malha fechada orientada, sem substituição de rodas ou proteção simultânea de acessórios finos.

O ensaio integrado utilizou o mestre da chaleira, as quatro referências cardinais, ajuste de câmera do produto, refinamento de peças desligado e pintura direta existente. Os níveis de 20.000, 10.000 e 5.000 triângulos foram extraídos do ZIP e passaram na [verificação de materiais e geometria no Godot](images/kettle/integrated.json). Persistem faixas marrons na base e na alça e perda de cor da tampa. A diferença em relação ao ensaio reservado inclui mudanças na pintura e nas câmeras.

![Arquivos extraídos do pacote de jogos](images/kettle/export.png)

Reprodução sobre a pasta do estudo com `scripts/smoke_topology_export.py` e `scripts/render_kettle_export.py`. A verificação da interface cobre a lógica de habilitação e envio em ambiente JavaScript simulado. A imagem mostra renderizações dos GLBs pelo renderizador do projeto.

## Repetição com sementes fixadas

Os protocolos de repetição foram registrados em 597993b com as mesmas oito imagens. Cada linha compara o erro RGB nas diagonais reservadas, em geometria fixa por nível, entre pintura direta e transferência do mestre. As reduções de erro de profundidade pertencem ao ensaio separado de simplificação contra o próprio mestre. A ordem dos níveis é 24 mil, 12 mil e 6 mil triângulos.

| Semente | Faces | Redução RGB (%) | Redução de erro de profundidade (%) | Godot |
| --- | ---: | --- | --- | --- |
| [12345](images/kettle/paint.jpg) | 236.852 | 41,28 / 40,41 / 39,24 | 61,20 / 53,76 / 48,44 | [13 arquivos](images/kettle/godot.json) |
| [23456](images/kettle/23456/paint.jpg) | 234.680 | 36,96 / 36,20 / 34,66 | Recusa original | Sem aprovação inicial |
| [23456 em cópia](images/kettle/23456/recovery/comparison.jpg) | 234.676 | Pintura anterior reutilizada | 61,75 / 56,25 / 46,38 | [13 arquivos](images/kettle/23456/recovery/godot.json) |
| [34567](images/kettle/34567/paint.jpg) | 243.456 | 40,22 / 39,99 / 39,68 | 65,28 / 60,54 / 48,91 | [13 arquivos](images/kettle/34567/godot.json) |

A segunda geração já continha quatro arestas com mais de duas faces antes da redução. O [ensaio posterior](images/kettle/23456/recovery/protocol.json) excluiu apenas quatro triângulos de área zero com índices repetidos. A cópia manteve os vértices e a ordem das demais faces. A recuperação não conta como uma quarta geração. As sementes medem estabilidade em um único objeto.

![Comparação real da terceira geração](images/kettle/34567/comparison.jpg)

Reprodução dos ensaios com o código de 0dae27d e finais de linha originais. Executar scripts/repeat_kettle.py com a semente e, em sequência, infer, evaluate e compare sobre o diretório preparado no congelamento. A recuperação usa scripts/recover_kettle.py 23456. [Métricas da cópia](images/kettle/23456/recovery/levels.json) · [Métricas da terceira geração](images/kettle/34567/levels.json).

### Verificação da recuperação no produto

Com a opção de preservação de topologia ativa, o exportador descarta na cópia de redução somente faces de área zero com índices repetidos. A operação exige que a cópia fique fechada e com orientação consistente. Aberturas persistentes interrompem a exportação. Cada nível registra a contagem removida.

Na repetição com `scripts/smoke_topology_export.py 23456`, o mestre conservou as 234.680 faces e o arquivo de entrada manteve o mesmo SHA-256. Os três [GLBs extraídos do ZIP](images/kettle/23456/integrated.json) passaram no Godot 4.7.1 com 20.000, 10.000 e 5.000 triângulos, uma componente e característica de Euler zero. O teste sem interface verifica estrutura e materiais. Desempenho móvel e aparência em jogo permanecem sem validação.
