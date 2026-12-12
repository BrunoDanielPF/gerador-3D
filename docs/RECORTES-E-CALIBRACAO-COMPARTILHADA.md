# Recortes e calibração compartilhada

Estudo de 12/12/2026. A hipótese investigada é que centralizar cada vista separadamente altera as relações entre seus pixels. O estudo distingue restauração da preparação, calibração em geometria conhecida e diagnóstico dos desenhos originais. **Não houve alteração das malhas ou da pintura.**

## Restauração verificável das coordenadas

O preparador recorta o primeiro plano, utiliza `thumbnail(435,435)` e centraliza a imagem em 512 × 512 px. `thumbnail` reduz imagens grandes, mas não amplia imagens menores. Nos quatro casos atuais, nenhum recorte havia sido redimensionado: havia apenas deslocamentos diferentes por vista.

A metadata preservada registra caixa na prancha e limites do primeiro plano. Ela permitiu recuperar o quadro local da célula e colocar as oito vistas em um canvas comum. A reprodução da preparação voltou aos mesmos valores RGBA em **32/32 imagens**, com a mesma contagem de pixels de primeiro plano. As imagens e modelos originais foram preservados por hash.

Novos uploads passam a registrar `prepared_crop_size` e `source_cell_to_prepared`. Esses campos descrevem a transformação realmente usada; não alteram o processamento ou os pixels. Referências legadas utilizam as dimensões inferidas do contrato antigo, com conferência dos limites do alfa. Quando houve redução de resolução, a geometria da transformação pode ser recuperada, mas os pixels perdidos não: o inverso é explicitamente marcado como fotometricamente inexato.

![Oito referências do pescador no canvas comum restaurado](images/camera-frames/fisher-restored.webp)

[Gato](images/camera-frames/cat-restored.webp) · [Capivara](images/camera-frames/capy-restored.webp) · [Baú](images/camera-frames/chest-restored.webp).

Conjugar a câmera pela mesma transformação dos pixels preservou as projeções numéricas. Isso impede interpretar uma simples mudança de coordenadas como melhoria da reconstrução.

## Correspondências: restauração não garante coerência do desenho

Com a mesma hipótese paralela canônica não calibrada, a previsão mediana de olhos/nariz nas oblíquas mudou:

| Caso | Coordenadas preparadas → restauradas |
| --- | ---: |
| Pescador | 6,363 → 6,071 px |
| Gato | 8,702 → 6,589 px |
| Capivara | 9,678 → 15,003 px |

O gato melhorou e a capivara piorou. As marcações continuam sendo identidades assistidas, sem confirmação anatômica independente. O resultado é condicional à família de câmera, pose desenhada e identificação dos pontos. A transformação inversa corrige o efeito conhecido da preparação; não corrige proporções, movimentos da cabeça ou perspectiva inconsistentes na prancha.

As câmeras perspectiva anteriores, quando conjugadas corretamente, conservaram os erros medianos anteriores: 7,215/9,409/17,670 px. Não há ganho geométrico apenas por restaurar coordenadas.

## Validação com malhas e câmeras conhecidas

Quatro malhas conhecidas, incluindo seus defeitos existentes, foram renderizadas em oito ângulos. Cada malha recebeu dois protocolos de câmera: perspectiva com FOV fixo de 40° e paralela. Os parâmetros verdadeiros foram congelados antes da avaliação: elevação de 11°, deslocamento principal de (11, −7) px, distância relativa de 2,35 para perspectiva e meia extensão de 0,72 para paralela.

As imagens passaram pela mesma centralização independente do preparador. A calibração foi comparada antes e depois de restaurar o canvas. Cada variante ajusta uma órbita comum com quatro parâmetros: distância ou extensão, elevação e dois deslocamentos principais. Os eixos e centro da malha são fornecidos, sem rotação individual por vista. Quatro silhuetas cardinais ajustam os parâmetros; quatro oblíquas avaliam as previsões. Foram executados **32 ajustes**: quatro malhas × duas famílias verdadeiras × dois tratamentos dos recortes × duas famílias ajustadas.

O erro de câmera utiliza pontos 3D conhecidos da superfície visível, até 2.000 por vista, projetados nas oblíquas. Não depende de escolher visualmente qual marca é um olho.

| Malha | Câmera verdadeira | Erro de posição com recortes independentes → restaurados, mesma família |
| --- | --- | ---: |
| Pescador | Perspectiva | 9,323 → 0,707 px |
| Pescador | Paralela | 11,141 → 0,731 px |
| Gato | Perspectiva | 7,953 → 0,725 px |
| Gato | Paralela | 3,182 → 0,722 px |
| Capivara | Perspectiva | 10,266 → 0,690 px |
| Capivara | Paralela | 3,085 → 0,721 px |
| Baú | Perspectiva | 13,619 → 1,718 px |
| Baú | Paralela | 6,523 → 0,636 px |

O protocolo recuperou câmeras próximas das conhecidas nas oito combinações, com erro médio reservado abaixo de dois pixels. As famílias incorretas apresentaram erros maiores nas referências restauradas. Isso valida o procedimento nesse controle de geometria fornecida, sem comprovar calibração automática de desenhos ou melhoria de um motor neural. Há aliasing e otimização em 128 px; a inspeção final ocorre em 512 px.

![Pescador com câmera conhecida: efeito dos recortes e da família de projeção](images/camera-frames/fisher-known-perspective.webp)

O material cinza muda somente a visualização; a geometria é a mesma em todas as colunas. As colunas de recorte são transformadas de volta ao quadro comum para comparação visual. A tabela mede cada protocolo em suas coordenadas efetivas. [Controle paralelo do pescador](images/camera-frames/fisher-known-parallel.webp), [gato](images/camera-frames/cat-known-perspective.webp), [capivara](images/camera-frames/capy-known-perspective.webp), [baú](images/camera-frames/chest-known-perspective.webp).

## Aplicação diagnóstica nos desenhos originais

O protocolo foi aplicado aos mestres densos já existentes e às referências restauradas. O mestre é uma aproximação, **não uma verdade geométrica do desenho**. O objetivo deste ensaio é avaliar o limite de uma câmera comum, sem deformar ou repintar a superfície.

Erro médio de contorno nas quatro oblíquas:

| Caso | Câmeras anteriores por vista | Órbita perspectiva comum | Órbita paralela comum |
| --- | ---: | ---: | ---: |
| Pescador | 5,337 px | 7,585 px | 7,348 px |
| Gato | 4,809 px | 5,654 px | 6,347 px |
| Capivara | 5,331 px | 8,438 px | 10,098 px |
| Baú | 3,681 px | 6,183 px | 10,599 px |

O controle anterior utiliza câmeras ajustadas individualmente ao mestre, incluindo preparação prévia das oblíquas. É uma comparação de comportamento, sem o mesmo grau de reserva da órbita comum. A restauração atual é uma translação exata nos quatro casos; as unidades de contorno permanecem comparáveis, sujeitas à rasterização.

Nenhuma órbita comum superou esse controle no contorno reservado. A mediana de previsão dos pontos faciais ficou em 10,126/7,882/13,507 px para perspectiva e 9,815/6,485/14,843 px para paralela, em pescador/gato/capivara. O baú não recebe pontos faciais inventados.

![Pescador original: duas órbitas comuns ajustadas às cardinais](images/camera-frames/fisher-original.webp)

[Gato](images/camera-frames/cat-original.webp) · [Capivara](images/camera-frames/capy-original.webp) · [Baú](images/camera-frames/chest-original.webp).

**Decisão:** manter os campos de rastreabilidade da preparação; não adotar as novas câmeras ou aplicar correção geométrica a partir desses pontos. O controle conhecido mostrou que o algoritmo funciona em sua condição prevista. Os desenhos permanecem incompatíveis com a combinação atual de forma aproximada e câmera comum; este ensaio não separa causalmente os dois fatores.

## Reprodução, falhas e próximos testes

[Auditoria de coordenadas](../scripts/audit_sheet_coordinates.py), [calibração conhecida/original](../scripts/benchmark_shared_orbit.py), [publicação](../scripts/publish_camera_frames.py) e [fontes das imagens](images/camera-frames/sources.json). Relatórios curados em `docs/experimentos/sheet-coordinates*` e `shared-orbit*`, com data 12/12/2026, incluem hashes, parâmetros, amostras, cobertura e ausência de adoção.

A primeira auditoria de coordenadas encerrou com erro de serialização NumPy antes de concluir os casos. O código falho e seu registro foram preservados; a avaliação v2 converte as observações para listas e concluiu os quatro casos. O primeiro lançamento do benchmark também encontrou um nome de constante importado incorretamente, corrigido antes de iniciar qualquer ajuste. Nenhuma dessas falhas foi contabilizada como resultado favorável.

As próximas comparações devem explorar uma arquitetura geradora diferente e manter o protocolo de entrada/câmeras rastreável. Não há evidência para repetir mais deformações locais sobre os mesmos pontos inconsistentes. Qualquer nova cabeça ou mestre precisa melhorar os desenhos originais, preservar acessórios, passar por avaliação de pintura sobre geometria congelada e ser validado em uma entrada nova e no Godot antes de adoção. Animação continua posterior à qualidade estática.

Validação desta etapa: 337 testes Python aprovados. Os 32 testes JavaScript e a sintaxe da interface pertencem à rodada imediatamente anterior; a interface não foi modificada nesta etapa. A restauração e calibração foram executadas de fato, sem nova inferência neural.
