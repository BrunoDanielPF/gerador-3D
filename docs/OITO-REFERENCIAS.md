## Quatro ou oito referências

O ensaio utilizou oito renders de cada uma das quatro malhas conhecidas. O controle Hunyuan 2mv Turbo recebeu as quatro cardinais. Uma variante experimental recebeu os oito renders, com o vetor de posição de cada diagonal calculado pela média dos vetores cardinais vizinhos. Essa interpolação é uma hipótese sem treinamento adicional. Outra variante manteve a malha de quatro entradas e ajustou somente escala e translação pelas oito silhuetas.

A avaliação usou oito câmeras adicionais por objeto, deslocadas em 22,5° em torno do eixo vertical. As dimensões da origem são conhecidas, a orientação é fixa e o ajuste não utiliza esses novos ângulos. A tabela mostra erro médio de contorno em pixels a 512 px. Valores menores são melhores.

| Controle | Quatro entradas | Oito entradas | Quatro entradas e oito silhuetas | Ângulos com piora no último ajuste |
| --- | ---: | ---: | ---: | ---: |
| Pescador | 2,437 | 2,627 | 2,370 | 0/8 |
| Gato | 2,530 | 2,427 | 2,551 | 4/8 |
| Capivara | 2,120 | 2,779 | 2,099 | 2/8 |
| Baú | 4,975 | 5,779 | 4,123 | 2/8 |

![Origem e reconstruções com quatro e oito entradas](images/eight-input/comparison.jpg)

O erro de posição mede a distância entre os pontos visíveis e a origem, dividida pela maior dimensão da malha de referência. Cada par usa o interior comum às três projeções, com erosão de dois pixels. A cobertura muda entre os dois ensaios. Os valores abaixo são percentuais dessa dimensão.

| Controle | Quatro → oito entradas | Quatro → oito silhuetas |
| --- | ---: | ---: |
| Pescador | 1,507 → 1,734 | 1,504 → 1,489 |
| Gato | 1,640 → 1,730 | 1,655 → 1,671 |
| Capivara | 1,350 → 2,274 | 1,357 → 1,346 |
| Baú | 5,568 → 6,155 | 5,610 → 5,894 |

![Posicionamento da mesma geometria pelas quatro ou oito silhuetas](images/eight-input/placement.jpg)

A interpolação piorou a posição nos quatro controles. O ajuste da malha preservada reduziu o erro de contorno do baú em 17,1%, acompanhado de aumento de 5,1% no erro de posição. No pescador, a redução de 0,066 px ficou abaixo do mínimo de 0,2 px. Nenhuma estratégia foi promovida.

As quatro inferências levaram de 114 a 117 segundos cada. A suíte Python passou em 340 testes. As medidas são de geometria em controles sintéticos derivados de ativos existentes. Não validam pintura, correspondências faciais ou fidelidade aos desenhos. A próxima hipótese usa diagonais para identificar regiões incompatíveis e limitar ajustes locais com evidência de visibilidade.

Os scripts benchmark_eight_inputs.py, evaluate_eight_inputs.py e eight_view_placement.py executam a sequência em scripts/. Os nomes de vistas nos relatórios indicam o ângulo de partida antes do deslocamento. [Métricas de geração](images/eight-input/metrics.json) e [métricas de posicionamento](images/eight-input/placement.json).