# Projeção facial, nitidez e componentes físicos

## Hipóteses e comparação visual

A sobreposição do focinho na capivara e dos olhos no gato já aparece na pintura do mestre. A redução de resolução do atlas introduz uma perda adicional. Os dois efeitos foram isolados em ensaios distintos.

![Comparação da projeção nos dois lados e na frente](images/paint-detail/faces.jpg)

Cada par utiliza a mesma geometria e resolução de textura. A opção **Projeção facial única** exige duas rodas em cada lateral e detecção de cabeça nas vistas frontal e laterais. O gerador estima a seção da cabeça na malha, converte a posição horizontal em ângulo e usa a frente como origem dos detalhes internos. A cor de transição vem de uma faixa da própria referência. O primeiro ensaio esticava linhas dos bigodes e contornos. A revisão limita a amostragem próxima à borda e reduz a contribuição de pixels transparentes.

Nas diagonais da capivara, o segundo focinho deixa de aparecer. No gato, desaparece a segunda cópia do olho na bochecha. A inspeção é visual. Persistem pequenas marcas, variações nos bigodes e perda de relevo aparente nas laterais. A forma alongada da cabeça e as falhas de pintura nas rodas do gato permanecem. A opção ficou desativada por padrão.

Foram exportados pares de controle e candidato para quatro modelos, nos níveis de 12.000, 6.000 e 3.000 triângulos. O ensaio usa quatro referências de pintura, textura integral de 1.024 px, preservação de topologia e refinamento de cabeça anterior desligado. O teste conferiu igualdade exata dos triângulos. Pescador e baú não satisfizeram as condições faciais e conservaram os pixels originais nos três níveis.

## Perda de nitidez por nível

![Mestre, textura reduzida e textura integral](images/paint-detail/detail.jpg)

As 80 comparações usam cinco mestres, oito câmeras e dois níveis. A referência de pintura é o mestre, inclusive quando ele contém defeitos. Cada candidato recompõe a textura com a resolução integral na mesma geometria reduzida. O empacotamento das ilhas UV pode mudar. As medições utilizam o interior visível comum, com erosão de dois pixels. O erro de bordas é a diferença absoluta dos gradientes Sobel da intensidade média.

| Nível | Resolução anterior e nova | Queda no erro RGB | Queda no erro de bordas | GLB médio anterior e novo |
| --- | --- | ---: | ---: | ---: |
| LOD 1 | 512 → 1.024 | 45,70% | 43,71% | 540 → 1.048 KB |
| LOD 2 | 256 → 1.024 | 71,58% | 68,30% | 223 → 884 KB |

As duas métricas melhoraram nos 80 pares. A opção **Manter resolução da textura nos níveis leves** utiliza a resolução selecionada pelo usuário. Um atlas RGBA de 1.024 px ocupa 16 vezes mais memória bruta que um de 256 px, antes de mipmaps e compressão. O modo econômico continua disponível.

## Articulações, interiores e colisão

![Capturas do Godot nas cenas finais](images/paint-detail/godot.jpg)

O pescador recebeu oito ossos adicionais para braços, cotovelos, coxas e joelhos. A hipótese exige indícios de braços, mãos e pernas em pelo menos duas vistas por classe e duas seções de perna separadas. Pesos graduais combinam até quatro ossos por vértice. A ampliação da transição entre ossos reduziu o pior percentil 99 de variação relativa do comprimento de arestas de 14,35% para 12,45%. Os três níveis mantiveram os mesmos ângulos e deslocamentos máximos. Nenhum triângulo do corpo inverteu a normal em relação ao repouso nas nove chaves medidas de cada nível. A validação cobre um personagem em pé com gesto curto. A vara e a bolsa ainda compartilham a deformação do corpo.

O baú usa pinos traseiros, lingueta, revestimento das paredes e cinco tábuas internas. Um protótipo sobrepunha outra fechadura à original. A versão final preserva a fechadura pintada e adiciona a lingueta à tampa. O fecho ainda depende do alinhamento da pintura de origem.

As cenas Godot criam caixas e cilindros ligados aos ossos com BoneAttachment3D e AnimatableBody3D. O baú usa cinco caixas no corpo para conservar a abertura. Os 12 arquivos de cena dos quatro modelos totalizaram 66 corpos de colisão. O teste no Godot 4.7.1 verificou as formas e o acompanhamento das transformações dos ossos em repouso e a 0,5 s. São aproximações para jogos. Contatos, penetração, atrito e resposta dinâmica ainda precisam de testes em cenas de jogo.

## Uso e validação móvel

Em multivista para jogos, as opções de pintura podem ser habilitadas separadamente. Para exportar o esqueleto e os colisores, ativar **Preparar peças animadas**. A projeção única é incompatível com o ciclo anterior de correção de cabeça. Abrir motion-0.tscn junto de motion-0.glb e motion_body.gd no Godot. O GLB isolado inclui animação e textura. As ferragens e os colisores são criados pelo script de cena. No pacote de comparação, os nomes das cenas identificam o modelo e o nível, como fisher0.tscn.

O teste usou Android 15 emulado, WebView e GPU do computador. Cada medição registrou 60 intervalos em 720 × 800 px, com câmera fixa. Abertura inclui leitura do arquivo local e dois quadros. As séries estáticas comparam a resolução no LOD 2 da rodada de nitidez. A terceira série usou a primeira versão da articulação, antes do ajuste final dos pesos.

| Modelo | Abertura 256 / 1.024 px | FPS 256 / 1.024 px |
| --- | ---: | ---: |
| Pescador | 419 / 1.845 ms | 35,3 / 37,1 |
| Gato | 307 / 432 ms | 56,2 / 58,1 |
| Capivara | 165 / 448 ms | 58,1 / 53,7 |
| Baú | 158 / 93 ms | 60,0 / 60,0 |

A série começou durante outra exportação. Os tempos são observações de uma execução e não isolam o efeito da textura sobre o desempenho. A validação em celular físico foi adiada.

## Evidências e reprodução

[Relatório com métricas por vista, hashes de arquivos, poses e intervalos de quadro](images/paint-detail/results.json).

As entradas locais são os mestres, níveis e observações dos estudos anteriores. A partir da raiz, executar com Python os scripts study_paint_detail.py e production_paint_detail.py da pasta scripts em um diretório de ensaio novo. O primeiro usa a pintura do mestre e o segundo chama o exportador com as referências originais. A etapa de entrega usa verify_detail_delivery.py. O script check_component_scenes.gd verifica as cenas no Godot e render_components.gd captura as poses em ambiente gráfico. measure_biped.py recebe o diretório das cenas para avaliar o skinning. Para o teste Android, preparar os ativos com test_component_scenes.py e usar scripts/mobile/serve.py detail-v1 --detail no ambiente do [estudo de articulação](ARTICULACAO.md). report_paint_detail.py consolida os artefatos locais. O histórico de pesos anterior é incluído quando disponível.
