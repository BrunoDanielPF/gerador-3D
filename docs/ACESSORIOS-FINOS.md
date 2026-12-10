# Preservação de peças finas nos LODs

Registro de 10 de dezembro de 2026. A opção experimental **Preservar peças
finas** reduz perdas de geometria já reconstruída; não recria peças ausentes
nem corrige suas posições. Permanece desativada por padrão.

## Implementação

`app/thin_parts.py` estima espessura com raios para dentro da malha a partir
dos centros das faces. O menor comprimento incidente fornece um peso por
vértice, limitado entre 1 e 64. Centros de faces evitam a direção ambígua das
normais de vértices em cantos duros. Os pesos orientam a redução PyMeshLab,
com preservação de topologia e orientação das normais. Veja a
[documentação dos parâmetros do redutor](https://pymeshlab.readthedocs.io/en/latest/filter_list.html#meshing-decimation-quadric-edge-collapse).

A origem deve ser fechada e orientada. O resultado passa pelas verificações
de fechamento e orçamento usadas na exportação. No fluxo de rodas regulares,
a proteção atua no corpo recortado, preservando as identidades das rodas.
A medição é geométrica, sem rótulos semânticos, e não garante que cada raio
represente a espessura física correta de regiões côncavas.

Disponível para o motor multivista quando PyMeshLab e Embreex estão
instalados. API: `preserve_thin_parts: true`; refinamento em cache:
`scripts/refine_turnaround_cached.py --preserve-thin-parts --normal-maps`.
Mapas de normais são uma opção separada: preservam iluminação de relevo,
enquanto esta mudança tenta preservar a geometria e o contorno.

## Comparação que isola as mudanças

Mesmo mestre, orçamento de 2.000 faces e duas câmeras opostas por caso.
Cobertura mede pixels de regiões finas do mestre com superfície próxima no
LOD; tolerância espacial de 2% da extensão normalizada. IoU mede sobreposição
das silhuetas. **A referência numérica é a reconstrução densa, não a imagem
original nem uma geometria verdadeira.**

| Caso / redutor | Faces | IoU média | Cobertura fina |
| --- | ---: | ---: | ---: |
| Pescador / anterior | 1.998 | 97,47% | 82,88% |
| Pescador / topologia, sem pesos | 2.000 | 98,60% | 95,78% |
| Pescador / topologia e pesos | 2.000 | 98,58% | 97,78% |
| Baú / anterior | 2.000 | 99,54% | 97,27% |
| Baú / topologia, sem pesos | 2.000 | 99,80% | 99,58% |
| Baú / topologia e pesos | 2.000 | 99,79% | 99,32% |

A troca do redutor explica a maior parte do ganho. Os pesos acrescentaram
cerca de dois pontos percentuais de cobertura fina no pescador, com pequena
perda de IoU. No baú, a variante sem pesos foi ligeiramente melhor. Portanto,
não há evidência para promover a opção ponderada universalmente.

Os três LODs finais do pescador e do baú têm 8.000, 4.000 e 2.000 faces,
permanecem fechados e importaram no Godot com mapas de normais e tangentes.
Essa verificação não mede desempenho em um celular físico.

## Evidências e reprodução

- [Medições do pescador](experimentos/pecas-finas-pescador-2026-12-10.json).
- [Medições do baú](experimentos/pecas-finas-bau-2026-12-10.json).
- `scripts/benchmark_thin_reduction.py`: comparação anterior/sem pesos/com pesos.
- `scripts/compare_lod_refinement.py`: renderização do mestre e dos dois LODs.
- Testes sintéticos: peso maior na haste fina, invariância de escala,
  orçamento/fechamento, rejeição de malha aberta e integração com rodas.

Os comandos exigem dados gerados localmente e uma pasta de saída nova;
consulte `--help`. Imagens e GLBs permanecem fora do Git.

Próximo passo: comparar a decisão ponderada por região em mais objetos,
antes de escolher padrões. A calibração de câmeras e a pintura por elemento
continuam necessárias, mesmo quando o LOD preserva melhor seu mestre.
