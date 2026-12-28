# Reconstrução volumétrica por componente

O estudo usa como ponto de partida os 11 arquivos da [avaliação de profundidade](PROFUNDIDADE-COMPONENTES.md). Das 83 propostas de volumes fechados, 11 foram incorporadas a cinco GLBs. Os outros seis GLBs permaneceram idênticos byte a byte. O procedimento é experimental e executado fora da interface.

## Comparação nas oito vistas

As porcentagens representam reduções do erro médio em 640 × 640. A silhueta mede pixels divergentes. A cor mede a diferença absoluta RGB na região interna da referência. O reposicionamento de uma superfície também altera essa métrica de cor.

| Modelo | Volumes | Triângulos adicionais | Silhueta | Cor |
|---|---:|---:|---:|---:|
| Coruja sintética | 2 | 2.720 | 13,35% | 21,24% |
| Triciclo | 4 | 10.660 | 3,82% | 1,90% |
| Robô | 1 | 11.864 | 6,15% | 3,59% |
| Gato | 2 | 1.816 | 1,14% | 0,26% |
| Pescador | 2 | 1.016 | 0,42% | 0,35% |

Cada linha mostra a vista com maior redução absoluta do erro de silhueta. Verde indica pixels antes vazios ocupados pelo novo volume. Os valores resumem as oito vistas.

![Peças adicionadas](images/volume-parts/ganhos.png)

A foca, o rádio, a capivara, o baú, o coelho e o urso mantiveram a versão anterior.

![Controles preservados](images/volume-parts/controles.png)

## Reconstrução e validação

1. A projeção dos identificadores visíveis transfere os rótulos de peças existentes para regiões próximas na referência. A associação é limitada a 12% da largura da imagem. Malhas únicas retêm um rótulo genérico. Nesse caso a separação ocorre por conectividade espacial, sem reconhecimento da categoria.
2. Duas grades de 104 e 144 amostras no maior eixo delimitam a interseção das oito silhuetas. Uma adição exige lacunas observadas por pelo menos duas direções não paralelas com o mesmo identificador. Marching Cubes extrai uma superfície fechada ligada à peça. Caixas que se sobrepõem a adições já aceitas são descartadas.
3. A cor por vértice usa a mediana das amostras correspondentes da própria região. A textura original permanece intacta. A validação exige redução de erro de silhueta nas vistas principais e diagonais, sem piora por vista em silhueta ou RGB, a 384 e 640 pixels. No sintético, a profundidade conhecida também atua como veto.
4. A conferência após exportação usa o modelo inicial e os volumes reabertos, compostos por distância à câmera. O bloco binário original, a estrutura de animação e a pele foram conferidos. A auditoria geométrica encontrou ao menos um vértice da peça de origem dentro de cada volume adicionado. As superfícies continuam separadas e podem se interpenetrar.
5. O Godot 4.7.1 importou os 11 GLBs. Nas poses de 0, 1 e 2 segundos, os acréscimos do gato e do pescador acompanharam os respectivos ossos, incluindo o chapéu móvel e as bases estáticas.

## Generalização e limites

Oito ângulos adicionais da coruja, deslocados em 22,5° e excluídos da seleção, apresentaram redução de 16,18% no erro de silhueta e 0,62% na profundidade. As ilustrações não possuem profundidade verdadeira conhecida. Nas oito vistas fornecidas, a avaliação mede ajuste às referências e não garante ausência de artefatos locais.

O resultado recupera partes do contorno. Permanecem falhas de pintura nas rodas do triciclo e na lateral do robô. Os ganhos do gato e do pescador são pequenos. A reconstrução de peças completas sem vestígios visíveis e a classificação semântica automática em objetos sem rótulos seguem em aberto. O custo em triângulos exige avaliação antes do uso móvel.

## Reprodução

Com as referências e os resultados locais da etapa anterior, executar na raiz do projeto em PowerShell.

```powershell
.venv\Scripts\python.exe scripts/study_volumes_v2.py
.venv\Scripts\python.exe scripts/audit_volumes_v2.py
.venv\Scripts\python.exe scripts/report_volumes_v2.py
godot_console --headless --path data/experiments/parts-finish-v1 --script (Resolve-Path scripts/check_volumes_v2.gd).Path -- (Resolve-Path data/experiments/volume-parts-verified).Path
```

O pacote local `data/experiments/volume-parts-verified/modelos.zip` contém os 11 modelos e suas métricas. A ordem de silhueta e cor é frente, traseira, esquerda, direita, frente esquerda, traseira esquerda, traseira direita e frente direita.
