# Substituição automática das rodas do triciclo

O experimento parte dos [volumes individuais](PECAS-COMPLETAS.md). O GLB selecionado reúne três rodas substituídas, garfo, apoios dos eixos, travessa e superfícies inferiores fechadas. O arquivo inclui o clipe de rotação `Roll`, com dois segundos de duração e o veículo parado.

![Rotação com marcadores verdes](images/wheel-swap/giro.gif)

A prévia usa os 33 quadros-chave do GLB. Os pontos verdes são marcadores exclusivos da inspeção. A repetição do GIF reinicia o clipe. As rodas de raios diferentes completam frações de volta distintas.

## Comparação com o controle anterior

Médias por vista nas oito câmeras usadas no ajuste. A silhueta mede pixels divergentes entre as máscaras. A cor mede a diferença absoluta média dos canais RGB no interior da referência, em escala de 0 a 255. Os valores menores indicam maior proximidade.

| Resolução | Silhueta anterior | Silhueta atual | Cor anterior | Cor atual |
|---|---:|---:|---:|---:|
| 384 × 384 | 5.735,4 | 5.560,5 | 47,11 | 37,97 |
| 640 × 640 | 15.841,6 | 15.326,5 | 47,27 | 38,07 |

A redução relativa foi de 3,25% em silhueta e 19,45% em cor a 640 pixels. As duas métricas diminuíram em todas as vistas e nas duas resoluções. Os resultados combinam a nova geometria, a pintura dos pneus e o chassi. Persistem falhas na pintura da caixa, do banco e do guidão.

![Triciclo antes e depois em quatro vistas](images/wheel-swap/comparacao.png)

![Outras quatro vistas](images/wheel-swap/outras-vistas.png)

## Recorte, fechamento e movimento

![Montagem por etapas](images/wheel-swap/montagem.png)

1. A rotina procura uma roda dianteira e um par traseiro alinhado entre as peças detectadas. O perfil experimental pressupõe altura em Y, frente em Z positivo e eixos paralelos a X.
2. A operação booleana recorta duas regiões inferiores da malha e fecha as faces expostas. A malha superior conserva as coordenadas da textura. A cor de fechamento vem de uma amostra escura do atlas. Os volumes ocultos são estimativas geométricas.
3. A posição e as dimensões dos pneus, os apoios e as travessas são ajustados contra as oito silhuetas. A reconstrução usa perfis de revolução com furos centrais. A mediana por anel nas máscaras laterais preserva as cores do cubo sem fazer o garfo girar. Uma conexão fecha a folga existente entre guidão e coluna.
4. Após a exportação, a validação exige um conjunto fixo conectado, apoio no mesmo plano, ausência de interseções com o chassi em 13 ângulos por roda e melhora por grupo de vistas sem aumento de erro em qualquer vista. Duas das três configurações passaram. A seleção priorizou o menor erro de silhueta a 640 pixels.
5. O Godot 4.7.1 importou os 11 conjuntos. Cada uma das três rodas passou por 33 verificações de posição e orientação, enquanto o chassi permaneceu fixo. O ângulo de cada roda corresponde à mesma distância percorrida dividida pelo raio. A verificação cobre a animação e o encaixe geométrico. Não há simulação de direção ou suspensão.

## Controles e limites

O triciclo foi o único modelo elegível. Gato e capivara forneceram uma roda cada. Rádio, robô, baú, pescador, coruja, foca, coelho e urso não forneceram rodas aprovadas. Os dez arquivos preservados foram comparados byte a byte com os anteriores. A bateria testa a recusa de substituições indevidas. Ainda faltam outras pranchas elegíveis para medir generalização.

## Execução local

A avaliação utiliza os arquivos locais das etapas anteriores e o ambiente 3D com OpenGL. O fluxo é independente do navegador.

```powershell
.venv\Scripts\python.exe scripts/study_wheel_swap.py
.venv\Scripts\python.exe scripts/report_wheel_swap.py
.venv\Scripts\python.exe scripts/show_wheel_motion.py
godot_console --headless --path data/experiments/parts-finish-v1 --script (Resolve-Path scripts/check_wheel_swap.gd).Path -- (Resolve-Path data/experiments/wheel-swap-v1).Path
```

O diretório `data/experiments/wheel-swap-v1` contém o pacote local `modelos.zip` e o resultado animado em `tricycle/result.glb`.
