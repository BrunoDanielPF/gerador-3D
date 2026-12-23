# Reconstrução por regiões faciais

As comparações usam os mestres locais e os mesmos orçamentos de 12.000, 6.000 e 3.000 triângulos. A coluna central mostra a revisão `3703b65`. A direita mostra o novo GLB renderizado na mesma câmera. A análise reutiliza os volumes densos e isola o refinamento posterior à inferência.

## Capivara

![Referência, resultado anterior e atual em quatro vistas](images/face-parts/capy.jpg)

Os traços frontais e as duas laterais delimitam faixas em torno dos olhos e da boca. Cada faixa é candidata a uma alteração local no eixo de profundidade. O deslocamento diminui em direção ao limite da faixa e ao fundo da cabeça. A aprovação verifica a orientação das faces, exige redução relativa de pelo menos 2% nos perfis e impede piora na média das duas diagonais frontais da região. As diagonais participam da seleção. São medidas de contorno em alturas específicas, sem reconstrução anatômica de pálpebras ou lábios.

| Faixa | Perfis, anterior → candidato | Diagonais, anterior → candidato | Resultado |
| --- | ---: | ---: | --- |
| Boca | 3,52% → 3,28% | 2,49% → 2,42% | Aplicado |
| Olhos | 2,44% → 1,82% | 1,13% → 1,16% | Preservado o volume anterior |

Os percentuais são erros em relação à largura da silhueta de cada vista. Na região inteira do focinho, o erro médio dos perfis caiu de 3,19% para 3,01%. O ganho de contorno da cabeça nas quatro diagonais sobre o mestre passou de 18,17% para 18,42%. O erro de largura total na lateral esquerda subiu de 2,18% para 2,27%. Os 209.358 vértices protegidos abaixo do corte permaneceram imóveis no mestre. Persistem pontos de cor no rosto e perda da linha da boca no perfil.

## Gato

![Bigodes e olhos da referência e dos dois modelos exportados](images/face-parts/cat.jpg)

O detector inicial não confirmou olhos no gato. Uma segunda análise de componentes escuros procurou um par simétrico frontal e traços compatíveis nos dois perfis. A confirmação de dois traços adicionais por bochecha permitiu separar a pintura dos bigodes. O mapeamento usa a posição angular na cabeça e a distância à elipse estimada da bochecha. A geometria permaneceu idêntica nos três níveis. Os limiares foram avaliados em ilustrações claras com traços escuros.

A projeção apenas lateral perdeu parte da cor nas saliências vistas de frente. A compensação mais forte criou um fragmento no perfil esquerdo. A redução da compensação fragmentou os traços em todos os níveis. A versão selecionada manteve a compensação mais forte e ainda apresenta um fragmento de cinco pixels no perfil esquerdo com 12 mil triângulos. A medição de traços usa janelas fixas nas renderizações de 512 px do gato, com componentes escuros de pelo menos três pixels. Essa verificação detecta fragmentação e não certifica a posição exata dos bigodes.

| Nível | Perfil esquerdo, largura dos componentes em px | Perfil direito, largura dos componentes em px |
| --- | --- | --- |
| 12.000 | 14 e 5 → 27, 5 e 19 | 14 e 3 → 28 e 24 |
| 6.000 | 14 e 6 → 27 e 23 | 14 e 4 → 28 e 24 |
| 3.000 | 15 e 4 → 26 e 23 | 14 e 3 → 28 e 24 |

Os bigodes se destacam melhor nos perfis, mas ainda aparecem alongados. Há pequenas regiões sem pigmento nas pontas vistas de frente. A diferença média nas 69 emendas das rodas do nível leve permaneceu em 7,62 na escala de 0 a 255. Fora das rodas, o indicador global aumentou de 8,33 para 8,77. O teste inclui as novas linhas de alto contraste e não isola a causa dessa regressão.

## Controles e reprodução

O pescador, o robô e o baú verificam a recusa para objetos sem a combinação de cabeça sobre veículo e rodas confirmadas. O robô passou pelo detector local nas oito vistas. Esses controles verificam preservação, sem demonstrar que o método funciona em rostos humanos ou robóticos. Os dois personagens com correções ainda pertencem à mesma família de pranchas.

Com os dados locais do [estudo anterior](FOCINHO.md), executar os seguintes comandos a partir da raiz em uma pasta de experimento nova.

```powershell
./.venv/Scripts/python.exe scripts/export_muzzle.py --parts
./.venv/Scripts/python.exe scripts/check_face_controls.py
./.venv/Scripts/python.exe scripts/measure_face_parts.py
./.venv/Scripts/python.exe scripts/report_muzzle.py --parts
./.venv/Scripts/python.exe scripts/verify_region_delivery.py --muzzle --parts
```

Importar a pasta `data/experiments/face-parts-v1/game` no Godot e executar a validação e a captura descritas no [estudo regional](RECONSTRUCAO-REGIONAL.md). Finalizar com `scripts/report_region_shape.py --muzzle --parts`. Os testes sintéticos em `tests/test_face_regions.py` independem dos arquivos locais.
