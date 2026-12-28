# Acabamento de peças independentes

![Referências, máscaras e comparação das pinturas](images/part-finish/compare.png)

O estudo parte dos [volumes separados](VOLUMES.md). A referência de cor é a exportação texturizada anterior à separação. Os GLBs de diagnóstico da separação usavam cores artificiais. Cada link abaixo mostra os recortes das oito vistas no nível principal.

| Controle | Erro RGB anterior | Erro RGB atual | Trilhas por nível |
|---|---:|---:|---:|
| [Gato](images/part-finish/cat.png) | 50,01 | 49,02 | 6 |
| [Capivara](images/part-finish/capy.png) | 41,19 | 40,39 | 4 |
| [Pescador](images/part-finish/fisher.png) | 30,26 | 29,68 | 3 |
| [Baú](images/part-finish/chest.png) | 18,55 | 18,55 | 0 |

## Componentes e critérios de aceitação

1. **Máscaras multivista.** As peças são projetadas nas oito câmeras. A distância à borda e a cor local da referência ajustam os limites nas regiões visíveis. Os mapas resultantes usam índices de peça descritos em labels.json. O reconhecimento depende da separação inicial e herda suas imprecisões.
2. **Superfícies internas.** Os triângulos de corte recebem cores estimadas a partir da própria peça. Vértices compartilhados recebem o mesmo deslocamento nos dois lados do corte. A borda exterior permanece fixa. O processo estima a continuidade da superfície oculta sem uma referência direta dessa área.
3. **Relevo.** Traços escuros horizontais orientam a criação de pequenos cilindros na superfície dos bigodes. Foram avaliadas três espessuras por lado e por nível. Apenas a mais fina no lado positivo do eixo X do gato principal reduziu o erro frontal sem aumentar o erro das outras vistas nem alterar a silhueta na resolução de seleção. A assimetria e o comportamento em distâncias intermediárias ainda precisam de inspeção.
4. **Pintura.** As coordenadas da superfície original são interpoladas por triângulo. As peças compartilham um atlas com áreas internas separadas. Amostras com proprietários conflitantes são excluídas da correção de cor. A seleção usa imagens de 512 px.
5. **Animação.** Cada peça possui um pivô calculado na interface com o corpo e uma trilha de rotação de dois segundos. O Godot 4.7.1 abriu os arquivos e confirmou 39 rotações, pivôs estáveis e retorno à pose inicial. O teste cobre os instantes 0, 1 e 2 segundos. O movimento local é separado das animações corporais e das rodas. Interpenetrações durante a animação ainda podem ocorrer.

## Comparação dos arquivos exportados

A avaliação reabre os GLBs e compara a pose de repouso em quadros de 800 × 800. O erro absoluto médio dos canais RGB é medido na interseção das silhuetas com erosão de dois pixels. As 72 combinações de vista e nível dos personagens apresentaram redução de erro. As 24 do baú permaneceram iguais, com os três arquivos estáticos copiados integralmente.

As silhuetas dos personagens coincidiram com os volumes da etapa anterior nas 72 comparações. Em relação à malha pintada anterior ao corte, houve quatro pixels divergentes somados nos níveis reduzidos. O resultado médio não garante ganho em cada detalhe. As mesmas pranchas e câmeras foram usadas no ajuste e na avaliação.

## Reprodução

Com os controles de geometria e volumes disponíveis no ambiente local, executar na raiz do repositório.

```powershell
python scripts/study_part_finish.py
python scripts/report_part_finish.py
$d = 'data/experiments/parts-finish-v1'
Copy-Item data/experiments/projection-v2/game/project.godot $d
Copy-Item scripts/check_part_finish.gd $d
godot_console --headless --path $d --script res://check_part_finish.gd --quit-after 350
```

O pacote local results.zip reúne os arquivos static.glb e motion.glb, os mapas de máscaras e os relatórios. O sufixo 0 indica o nível de maior detalhe. O controle sem regiões faciais inclui somente o arquivo estático.
