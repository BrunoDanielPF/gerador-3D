# Reconstrução regional, pintura e movimento

## Proporções da cabeça

![Volume da capivara antes e depois do ajuste em três vistas](images/regional/forma.jpg)

A comparação usa o mesmo mestre sem textura em ambas as colunas. O detector local precisa confirmar uma cabeça na frente e nos dois perfis, além de duas rodas em cada lateral. O método mede a interseção da malha com 27 planos horizontais e calcula a largura projetada em cada câmera. Frente e traseira orientam o eixo X. Os perfis orientam a profundidade Z. A escala local é suavizada e limitada ao intervalo de 0,80 a 1,10. A transição termina acima da carroceria.

O erro de contorno é a média das distâncias absolutas entre as extremidades esquerda e direita da seção e da referência, normalizadas pela largura total da silhueta. As diagonais ficam fora do ajuste de escala e determinam a aceitação. Exige-se redução média de pelo menos 10% nesse conjunto, aumento máximo de 0,005 em qualquer vista e verificação das normais com posições em precisão simples. As diagonais pertencem à mesma prancha e participam da seleção. A avaliação não estima desempenho em imagens inéditas.

| Mestre | Resultado nas diagonais | Decisão |
| --- | ---: | --- |
| Capivara | 15,91% de redução | Ajuste aceito |
| Gato | 3,80% de redução | Original mantido nos três níveis |
| Pescador | Sem veículo confirmado | Original mantido |
| Baú | Sem veículo confirmado | Original mantido |

Na capivara, o erro médio de largura frontal passou de 5,87% para 1,59% da largura total. No perfil esquerdo passou de 6,20% para 1,98%. Os 209.358 vértices abaixo do limite regional conservaram as coordenadas no mestre. O deslocamento máximo foi de 8,36 cm em um modelo de 2 m. A região inclui orelhas e acessórios próximos ao topo. A medida não avalia a identidade de olhos ou focinho.

### Verificação da intensidade

Em nova inferência da prancha da capivara, uma face estreita atingiu cosseno de 0,283 entre as normais original e ajustada, abaixo do mínimo de 0,30. O primeiro pacote manteve a forma original. A correção agora testa intensidades de 100%, 85%, 65% e 50%, nessa ordem, até encontrar uma transformação geometricamente válida. Só então as diagonais avaliam a proposta. Se todas as intensidades falharem, o mestre é preservado.

Ao reaplicar o ajuste no mestre exportado dessa inferência, a intensidade de 85% elevou o cosseno mínimo para 0,485 e reduziu o erro médio de contorno nas diagonais em 18,68%. A variação entre inferências exige registrar o mestre usado em cada comparação.

Uma execução completa de 156,3 segundos na GPU local, com Hunyuan3D-2mv Turbo em resolução 256, confirmou o ganho de 18,68% com intensidade de 85%. No ZIP final, 209.162 vértices protegidos permaneceram idênticos, o cosseno mínimo medido nos GLBs foi 0,486 e os três níveis apresentaram cenas animadas. A comparação inicial de 15,91% usa o mestre congelado da série de quatro modelos.

## Continuidade nas rodas

![Gato em ambos os perfis antes e depois da projeção lateral](images/regional/rodas.jpg)

O teste do gato mantém triângulos idênticos em cada par. Cada roda recebe a pintura do respectivo perfil, com transição suave no perímetro e redução do emblema na face interna. A medição usa a diferença RGB absoluta média entre os dois lados do mesmo ponto físico no meio de cada aresta cortada no mapa UV, com interpolação bilinear. A escala vai de 0 a 255. Valores menores indicam maior continuidade.

| Nível | Emendas medidas | Média anterior → atual | Percentil 95 anterior → atual |
| --- | ---: | ---: | ---: |
| 0 | 70 | 5,96 → 5,65 | 18,66 → 15,58 |
| 1 | 50 | 5,42 → 4,75 | 21,44 → 14,03 |
| 2 | 69 | 7,56 → 7,62 | 28,41 → 29,32 |

A diferença média fora das rodas variou menos de 0,002 por nível. O nível 2 apresentou regressão nas emendas. A referência lateral continua opcional. O teste mede continuidade de cor, sem certificar posição exata da calota ou alinhamento dos para-lamas.

## Acessórios do pescador

O ajuste de pesos usa as caixas frontais corroboradas por outras câmeras, a profundidade e a posição em relação ao corpo. A vara acompanha o antebraço e a bolsa recebe influência do tronco. A separação é de movimento, sem criar objetos removíveis. As regiões são aproximações geométricas e podem incluir a mão ou o cinto.

O indicador é o máximo, entre nove quadros-chave do GLB, do percentil 99 da variação relativa de comprimento das arestas. As duas colunas regionais usam as mesmas máscaras nos dois arquivos, com influência acima de 90% nas duas pontas. Nenhuma inversão foi observada nos triângulos do corpo amostrados.

| Nível | Região da vara | Região da bolsa | Corpo completo |
| --- | ---: | ---: | ---: |
| 0 | 6,62% → 0,92% | 18,59% → 3,07% | 12,45% → 12,31% |
| 1 | 6,43% → 0,24% | 20,11% → 1,46% | 11,47% → 11,58% |
| 2 | 5,41% → 0,19% | 12,85% → 0,84% | 12,02% → 10,70% |

Há pequena regressão no corpo completo do nível 1. Um único personagem com vara e bolsa limita a generalização. Os testes de cena verificam importação, movimento e colisores no Godot 4.7.1 para desktop.

## Reprodução local

A comparação utiliza os mestres e observações congelados de `study_articulation.py`, além da base `paint-detail-v1`. Esses dados locais ficam fora do Git. Em uma pasta de experimento nova, executar em ordem com o Python do projeto.

1. `scripts/study_region_shape.py` mede os quatro mestres.
2. `scripts/export_region_shape.py` exporta os veículos e confere as malhas do gato.
3. `scripts/verify_region_delivery.py` monta as doze cenas e verifica a integridade dos pacotes.
4. `scripts/measure_region_shape.py` compara emendas e deformação.
5. Importar a pasta `data/experiments/region-shape-v1/game` no Godot e executar `scripts/check_component_scenes.gd` e `scripts/render_components.gd` na raiz desse projeto.
6. `scripts/report_region_shape.py` reúne os arquivos de jogo e gera as pranchas.

Para validar o ZIP de uma geração de veículo com ajuste de cabeça, pintura lateral e peças animadas nos três níveis, executar `python scripts/check_region_package.py caminho/godot-asset.zip`. O verificador compara as malhas descompactadas, confere os vértices protegidos e recalcula a orientação das faces.

O teste sintético em `tests/test_region_shape.py` independe dos mestres locais.
