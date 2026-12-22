# Preservação dos detalhes nos níveis de jogo

Os cinco mestres de desenvolvimento foram reduzidos com o redutor atual e com a redução quadrática do PyMeshLab configurada para preservar topologia e orientação. Os limites foram 24.000, 12.000 e 6.000 triângulos. As duas variantes receberam a mesma pintura de origem, com atlas de destino em 1.024, 512 e 256 px, e projeção das quatro vistas cardinais do mestre como reserva. Cada malha recebeu UVs próprias. Os GLBs foram reabertos e avaliados em oito câmeras por nível.

![Mestre, redutor atual e candidato no LOD2](images/paired-levels/details.png)

As ampliações mostram as regiões de 64 × 64 px com maior diferença média entre os redutores no LOD2. A vara do pescador mantém melhor a separação entre elementos finos. Ainda há perda de definição no gato, na placa da capivara e no botão da lanterna. Os recortes destacam diferenças e não representam a imagem média.

## Fidelidade ao mestre

Redução relativa do erro médio em 24 pares de vistas por objeto. A profundidade mede a distância entre os primeiros pontos visíveis, normalizada pela maior dimensão. O erro de contorno usa a distância bidirecional entre bordas. A máscara comum aos três modelos exclui os dois pixels externos para as medidas de cor e profundidade.

| Objeto | Profundidade | Contorno | Cor RGB | Amostras estreitas ausentes antes e depois |
|---|---:|---:|---:|---:|
| Pescador | 49,59% | 59,86% | 2,43% | 222 → 12 de 1.065 |
| Gato | 35,83% | 38,38% | 7,01% | 5 → 2 de 276 |
| Capivara | 38,54% | 37,88% | 7,20% | 0 → 0 de 141 |
| Baú | 69,84% | 80,06% | 20,74% | Sem amostras |
| Lanterna | 59,71% | 78,70% | 13,19% | Sem amostras |

A distância à superfície caiu de 0,0630% para 0,0349% da maior dimensão. O erro médio de contorno caiu de 0,1664 para 0,0744 px. Ambos diminuíram nos 120 pares. O erro de cor caiu em 109 e aumentou em 11. A contagem de amostras estreitas usa máximos locais da distância à borda até 3,5 px de raio, sem dilatação. A mesma posição pode ser contada em níveis diferentes. O indicador não mede a identidade de peças.

## Fidelidade às referências e decisão

A segunda comparação usou as câmeras das pranchas originais e as da lanterna procedural. Nas 60 diagonais, o erro de cor diminuiu em 28. A média melhorou no pescador (0,128%), na capivara (0,057%) e na lanterna (0,829%), com regressão no gato (0,100%) e no baú (0,262%). A pintura de origem limita o ganho em relação ao desenho.

Todos os 30 GLBs passaram na verificação de instância, materiais e triângulos do Godot 4.7.1 sem interface. Os dois redutores entregaram os 15 níveis fechados. A contagem de componentes coincidiu com a do mestre em 10 níveis atuais e 15 candidatos. A característica de Euler coincidiu nos 15 candidatos após reunir vértices de mesma posição. Essas verificações não excluem autointerseções.

**Decisão** — Manter o redutor como candidato geométrico para exportação de jogos. A geração densa padrão permanece intacta. A comparação usa os cinco objetos já conhecidos, inclusive a lanterna. Uma avaliação independente e a validação da pintura final ainda são necessárias.

## Reprodução e dados

Executar `scripts/compare_painted_levels.py`, `scripts/summarize_painted_levels.py` e `scripts/paired_level_references.py` com o Python do ambiente local e os artefatos E03 e da lanterna. A primeira execução exige uma pasta de verificação Godot nova. A alternativa acrescentou verificações de orçamento, orientação, fechamento, componentes e característica de Euler após o ensaio.

[Resumo](images/paired-levels/summary.json) · [Métricas por vista](images/paired-levels/metrics.json) · [Referências externas ao mestre](images/paired-levels/references.json) · [Godot e hashes](images/paired-levels/godot.json)
