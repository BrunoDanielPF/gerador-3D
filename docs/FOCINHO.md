# Forma do focinho e pintura dos olhos

![Capivara em quatro vistas, referência e duas exportações](images/muzzle/capy.jpg)

A coluna central usa a revisão ca16bc6. As colunas de resultado são renderizações dos GLBs de 12 mil triângulos, com recorte pelo enquadramento da referência. A comparação reutiliza os mesmos mestres Hunyuan e as observações locais para isolar o efeito dos refinamentos.

## Geometria da capivara

O nariz frontal define a faixa vertical. Os dois perfis estimam a correção na extremidade dianteira das seções. O deslocamento em profundidade diminui gradualmente na direção do pescoço e do fundo da cabeça. A aceitação exige ganho nos perfis e na média das diagonais frontais, preservação das normais e manutenção do critério global. As diagonais participam da seleção, portanto não são um conjunto de teste independente.

| Erro normalizado pela largura da silhueta | Anterior | Atual |
| --- | ---: | ---: |
| Extremidade do focinho nos dois perfis | 4,21% | 3,19% |
| Extremidade nas diagonais frontais | 2,59% | 2,14% |
| Largura da cabeça de frente | 1,59% | 1,59% |
| Largura da cabeça no perfil esquerdo | 1,98% | 2,18% |

O ajuste local moveu a superfície em até 3,25 cm no modelo de 2 m. A posição da extremidade melhorou, com regressão na largura total do perfil esquerdo. O ganho de contorno da cabeça nas quatro diagonais em relação ao mestre original passou de 15,91% para 18,17%. Em outro mestre da mesma prancha a redução chegou a 21,67%. Essa repetição avalia variação da malha e não generalização entre personagens.

## Pintura

O deslocamento de toda a faixa ocular distorceu o focinho. A versão selecionada transfere apenas os traços escuros de um par frontal confirmado por ao menos um perfil. Uma máscara suavizada cobre o traço antigo com cor próxima da pele. O deslocamento angular fica limitado a 0,08 radiano. O olho ainda está próximo demais do focinho nos perfis e há pontos claros na boca.

O teste renderiza cada GLB em 512 px. Na faixa ocular fixa desta prancha, mede componentes conexos com vermelho abaixo de 105, alfa acima de 200 e largura mínima de três pixels. Em todos os níveis foram observados dois componentes frontais e um em cada perfil, antes e depois. A largura do traço mostra legibilidade, sem comprovar a posição anatômica ou correção geral de duplicações.

| Triângulos | Olho no perfil esquerdo | Olho no perfil direito |
| --- | ---: | ---: |
| 12.000 | 4 → 8 px | 5 → 10 px |
| 6.000 | 4 → 8 px | 5 → 11 px |
| 3.000 | 4 → 8 px | 5 → 10 px |

## Controles

![Gato com as mesmas opções nas duas exportações](images/muzzle/cat.jpg)

O gato não atingiu o limiar de ganho da cabeça nem teve o par de olhos corroborado. A geometria ficou idêntica nos três níveis. Nas 69 emendas das rodas do nível mais leve, a diferença média de cor permaneceu em 7,62 e o percentil 95 em 29,32 sobre 255. Os bigodes ainda precisam de revisão. Pescador e baú passaram pelos filtros sem receber as alterações faciais. Os quatro modelos tiveram as cenas e os colisores conferidos no Godot em três níveis. Somente a capivara ativou a nova correção.

## Reprodução

Com os dados locais do [estudo regional](RECONSTRUCAO-REGIONAL.md), executar em diretório de saída novo os scripts `export_muzzle.py`, `measure_muzzle.py`, `report_muzzle.py` e `verify_region_delivery.py --muzzle` da pasta `scripts`. Importar `data/experiments/muzzle-v1/game` no Godot, executar a verificação e captura de cenas do estudo regional e finalizar com `report_region_shape.py --muzzle`. Os dados brutos e os pacotes locais ficam fora do Git.
