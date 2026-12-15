# Forma e aparência nativas: isolamento das perdas

Estudo E01/E03 publicado em **15/12/2026**. O experimento avalia geração conjunta de geometria e aparência 3D, separando a informação produzida pelo modelo da perda introduzida pelo bake UV. Não constitui integração de outro gerador na interface nem aprovação de um candidato.

## Protocolo e rastreabilidade

Implementação comunitária [trellis.cpp](https://github.com/pwilkin/trellis.cpp), tag `v0.8.1`, código `c0bed38c1578f7e36e3e50c8ff1e38fa0d47583f`. Runtime portátil CUDA 12 verificado por SHA-256; nenhum instalador de sistema executado. Pesos [ilintar/trellis2-gguf](https://huggingface.co/ilintar/trellis2-gguf), revisão `b351a711f70feb136c98297c501a69b28586e594`. Pesos e executáveis permanecem fora do repositório do projeto; licenças e termos dos modelos de origem devem ser consultados nas fontes. A implementação e os checkpoints são externos, não modelos treinados por este projeto.

Configuração congelada: frente RGBA única, seed 12345, 12 passos, forma e textura 512, atlas 1024, Box UV, sem WebP, oito threads e atenção convencional. `--decim 0` desativa o orçamento de faces; `TRELLIS_RETOPO_KEEP_COMPONENTS=1` preserva componentes. O pós-processamento nativo ainda executa weld, preenchimento e remesh: os dados anteriores ao pós-processamento, a malha decodificada e os arquivos finais foram preservados separadamente. Correção do registro inicial — o parâmetro --dump-slat só grava latentes na cascata de alta resolução desta versão. As execuções 512 não produziram esse arquivo. Mais triângulos não demonstram recuperação de detalhes.

O primeiro piloto Q8 utilizou FlashAttention e apresentou um aviso sobre acumulação FP16 nesse hardware. O segundo desativou esse caminho; o terceiro usou os tensores-base, mantendo as demais opções. O perfil-base GGUF contém tipos mistos e não equivale à declaração de que todo tensor é FP16. O tamanho dos pesos no disco também não corresponde ao pico de VRAM.

Os quatro controles são casos de desenvolvimento. A geração vê somente a frente; o controle anterior utilizou quatro vistas, portanto a comparação entre motores não tem condicionamento equivalente. Quatro cardinais ajustam uma similaridade comum de translação/escala; as quatro oblíquas permanecem reservadas à avaliação. As câmeras existentes foram preparadas contra mestres anteriores e podem favorecê-los. Nenhuma dessas medidas é uma verdade anatômica independente.

## Campo 3D versus bake sobre superfície congelada

O campo esparso nativo foi lido com verificação das dimensões, índices e tamanho binário. A consulta utiliza interpolação trilinear com renormalização dos vizinhos existentes. Amostras desconhecidas não recebem pintura inventada: o fallback visual é limitado a 3,5 voxels e excluído das métricas de interpolação. A conversão de eixos possui teste de ida e volta.

Na saída Q8 com atenção convencional, a diferença RGB média entre campo 3D e UV nativo foi **0,00996** nas oito vistas. Essa medida compara representações da mesma geração, e não a fidelidade à imagem de entrada. A ausência de detalhes da boca/barba já é visível no campo anterior ao bake. O UV não explica sozinho a perda semântica.

![Pescador: campo bruto, campo na superfície final e UV nativo](images/native-appearance/field-versus-native-uv.webp)

Um segundo ensaio congelou a superfície final de **272.652 triângulos** e executou dois rebakes com o mesmo campo, sampler de replay e atlas 1024. Weld, preenchimento, remesh, redução e remoção de componentes foram desativados. A assinatura canônica dos triângulos coincidiu exatamente nas duas saídas, independentemente das duplicações de vértices exigidas pelo UV. Normais e serialização de materiais não são certificadas como idênticas; a avaliação utiliza cor sem iluminação.

| Método | Erro RGB médio contra o campo 3D | Tempo do rebake | Superfície |
| --- | ---: | ---: | --- |
| Box UV | 0,009987 | 6,55 s | Idêntica |
| Xatlas | 0,003524 | 51,02 s | Idêntica |

**Redução de 64,7% do erro de representação neste caso.** O ganho valida a hipótese de que o layout do UV contribui para perdas de transferência. Não recupera informação ausente no campo, não prova correção do rosto e ainda não foi validado nas outras classes ou na transferência aos LODs. O bake UV original usava outro guia BVH; somente Box e Xatlas do replay compartilham o mesmo sampler e permitem isolar o layout.

Esse resultado se refere ao Box UV do piloto comunitário. **O projetor existente do projeto já utiliza Xatlas**; portanto a ablação não demonstra um ganho novo sobre a pintura padrão nem deve ser apresentada como correção dela.

![Mesmo campo e triângulos: Box UV versus Xatlas](images/native-appearance/frozen-uv.webp)

## Quatro classes: custo e fidelidade

| Caso | Triângulos finais | Tempo nativo | Pico observado no dispositivo | Contorno oblíquo: controle → candidato |
| --- | ---: | ---: | ---: | ---: |
| Pescador | 272.276 | 86,70 s | 3.700 MiB | 5,287 → 6,918 px |
| Gato | 1.536.828 | 110,41 s | 3.699 MiB | 4,792 → 45,732 px |
| Capivara | 5.581.996 | 224,28 s | 3.965 MiB | 5,250 → 10,702 px |
| Baú | 1.626.320 | 113,34 s | 3.699 MiB | 3,739 → 15,722 px |

Memória amostrada por `nvidia-smi`: utilização de todo o dispositivo, não alocação exclusiva do processo; pode incluir outras aplicações e não captura necessariamente picos entre amostras. O custo do primeiro piloto Q8 incluiu compilação inicial de kernels e não serve como comparação direta de velocidade com execuções posteriores.

Nenhum dos quatro passou no critério geométrico. O gato inclui um plano de chão não solicitado, que também contamina o enquadramento. O baú perde volume e apresenta painéis abertos/achatados. Pescador e capivara preservam elementos frontais, mas perdem correspondência em profundidade, aparência lateral e traseira. A execução do perfil-base não demonstrou que remover Q8 resolve essas falhas. O número de faces cresceu sem ganho de fidelidade.

![Pescador: referência, mestre, candidato cinza e duas aparências](images/native-appearance/fisher-geometry-color.webp)
![Gato: plano indevido e perda de proporções no candidato](images/native-appearance/cat-geometry-color.webp)
![Capivara: detalhes frontais sem recuperação suficiente das laterais](images/native-appearance/capy-geometry-color.webp)
![Baú: perda de volume mesmo com malha densa](images/native-appearance/chest-geometry-color.webp)

As médias RGB nas quatro oblíquas, usando o mesmo interior de interseção para as duas aparências, foram:

| Caso | LOD atual | Candidato | Fração média da referência incluída |
| --- | ---: | ---: | ---: |
| Pescador | 0,1059 | 0,1504 | 79,2% |
| Gato | 0,2214 | 0,4122 | 39,4% |
| Capivara | 0,1935 | 0,2284 | 84,8% |
| Baú | 0,0853 | 0,0947 | 61,9% |

Esses erros combinam forma, registro e aparência, pois comparam superfícies diferentes. A cobertura é especialmente baixa no gato: não se deve interpretar a exclusão do restante da referência como pintura correta. O ensaio UV anterior é o controle que efetivamente isola a representação sobre a mesma superfície.

A inspeção por união de posições exatamente iguais encontrou zero bordas abertas, porém **1.506/384/13.128/11 arestas não manifold**, respectivamente. Não houve reparo. Fechamento no sentido de cada aresta possuir exatamente duas incidências não foi alcançado; ausência de bordas abertas não implica topologia válida. A indexação do UV duplica vértices e, isoladamente, não é um critério de fechamento.

## Câmeras com orçamento equivalente

O protocolo secundário foi registrado antes de observar as pontuações primárias. Uma revisão anterior à execução substituiu a condição de fechamento por índices UV por uma inspeção de posições exatas; a versão inicial não executada e seu código foram arquivados. A versão 2 separa o critério de contorno da aprovação final, que continua negativa. Os dois registros são publicados.

Oito ajustes novos concluíram: duas famílias de câmera por objeto, quatro cardinais para treinamento e o mesmo orçamento de duas partidas de até 900 avaliações. A família é escolhida somente pela perda cardinal, independentemente para controle e candidato. Os ajustes antigos foram reutilizados após verificar os hashes de entradas e algoritmos. Nenhuma vista oblíqua escolhe a câmera.

| Caso | Contorno reservado do controle | Candidato com câmera ajustada | Critério de forma |
| --- | ---: | ---: | --- |
| Pescador | 7,585 px | 8,985 px | Recusado |
| Gato | 5,654 px | 35,668 px | Recusado |
| Capivara | 8,438 px | 16,780 px | Recusado |
| Baú | 10,599 px | 21,645 px | Recusado |

![Pescador: orçamento equivalente de calibração](images/native-appearance/fisher-shared-cameras.webp)
![Gato: calibração não remove o plano indevido](images/native-appearance/cat-shared-cameras.webp)
![Capivara: perspectiva e paralela com treinamento cardinal](images/native-appearance/capy-shared-cameras.webp)
![Baú: erro de volume persistente após calibração](images/native-appearance/chest-shared-cameras.webp)

## Decisão e continuidade

**Nenhum candidato adotado; controles e geração padrão preservados.** O ensaio confirmou execução local de geração conjunta de forma/cor, implementou leitura e medição do campo nativo e isolou uma perda de bake. Não demonstrou ganho sobre os modelos existentes. Os resultados não permitem atribuir as falhas apenas à arquitetura, à referência frontal ou ao port C++; essas hipóteses precisam ser separadas antes de outra troca de motor.

Próximos ensaios:

1. Validar a implementação contra uma referência oficial equivalente, começando pelo pré-processamento, eixos, decodificação e campos intermediários salvos. Investigar clipping nos limites do volume e o plano indevido, preservando os dados brutos. Não remover componentes somente para melhorar uma pontuação.
2. Avaliar condicionamento multivista real, usando as quatro cardinais da prancha e reservando as oblíquas. O CLI testado recebe uma imagem; enviar a prancha inteira não equivale a implementar esse suporte. Começar em geometria/câmeras conhecidas antes de transferir aos desenhos.
3. Caso haja campo com forma e detalhes aprovados, repetir bake Xatlas sobre geometria congelada entre classes, avaliar regiões faciais/estampas e transferir a mesma aparência aos LODs.
4. Congelar o candidato, selecionar outra entrada reservada e validar topologia/material no Godot. Essa etapa permanece pendente, assim como a qualidade necessária para iniciar animações.

**Validação:** 340 testes Python passaram, incluindo interpolação, conversão de eixos, ausência de amostras e rejeição de payload truncado. Um aviso de depreciação do Starlette/AnyIO permaneceu. Compilação sintática dos scripts e execuções reais de inferência, replay, renders e calibração concluídas. Nenhuma validação nova de Godot ou navegador foi executada para estes candidatos recusados.

Evidências: [pilotos](experimentos/native-appearance-pilots-2026-12-15.json), [inferências das quatro classes](experimentos/trellis-native-cases-v1-2026-12-15.json), [forma e cor](experimentos/trellis-native-evaluated-v1-2026-12-15.json), [câmeras equivalentes](experimentos/trellis-native-shared-cameras-v2-2026-12-15.json), [UV congelado](experimentos/trellis-uv-measured-v1-2026-12-15.json), [registro substituído antes da execução](experimentos/trellis-native-camera-registration-v1-superseded.json).

## Reprodução

Scripts de preparação: `prefetch_trellis_cpp.py` e `prefetch_trellis_cpp_f16.py`. Inferência: `smoke_trellis_cpp.py --attention plain`; ensaio congelado entre classes: `run_trellis_native_cases.py`. Diagnósticos: `audit_native_appearance.py`, `experiment_frozen_native_uv.py`, `evaluate_frozen_native_uv.py` e `evaluate_trellis_native_cases.py`.

Os comandos exigem diretórios de saída novos e verificam hashes antes de reutilizar evidências. O replay local requer a compilação do código fixado com o alvo `post-replay`; neste ensaio foi usado MSVC/CMake, backend CPU, sem alterar o runtime de inferência. Os manifestos publicados incluem argumentos, fontes, versões e hashes, mas não redistribuem binários ou checkpoints. Imagens são renders reais, com origem registrada em [sources.json](images/native-appearance/sources.json).

## Comparação direta do decodificador com o GLB

O [ensaio reproduzível](../scripts/audit_decoder_surface.py) confere os hashes das duas malhas e projeta ambas nas mesmas oito câmeras por objeto, sem ajuste individual. A menor interseção sobre união (IoU) das silhuetas foi 0,9077 no pescador, 0,9623 no gato, 0,9801 na capivara e 0,9739 no baú. A medida indica concordância entre etapas. Não mede proximidade com o desenho nem detecta diferenças internas de profundidade.

O plano sob o gato e a tampa achatada do baú já aparecem na malha decodificada. A investigação desses dois defeitos deve alcançar a entrada, a amostragem e o próprio decodificador. O pós-processamento também altera bordas, com maior diferença relativa no pescador.

![Cinza claro indica sobreposição, laranja indica apenas a malha bruta e azul indica apenas o GLB](images/native-appearance/decoder.png)

[Medidas das 32 comparações e hashes das malhas](images/native-appearance/decoder.json)

## Regeneração com duas sementes

Quatro novas inferências no motor experimental mantiveram pesos, recortes, resolução e câmeras de avaliação. Os hashes dos recortes antes e depois do preparo nativo coincidiram em cada par. A escolha entre 12345 e 42 usou a maior IoU média das quatro silhuetas cardinais. As diagonais ficaram reservadas para medir o erro médio de contorno em pixels. Valores menores indicam melhor encaixe.

| Objeto | Mestre atual | 12345 | 42 | Semente escolhida |
| --- | ---: | ---: | ---: | ---: |
| Pescador | 5,29 | 6,92 | 46,97 | 12345 |
| Gato | 4,79 | 45,73 | 29,12 | 42 |
| Capivara | 5,25 | 10,70 | 10,74 | 42 |
| Baú | 3,74 | 15,72 | 29,00 | 12345 |

A escolha reduziu o erro do gato em 36,3% em relação à primeira tentativa experimental e piorou ligeiramente a capivara. Nenhuma escolha superou o mestre atual, que recebeu quatro imagens enquanto o motor experimental recebeu só a frente. As câmeras existentes podem favorecer o mestre. Duas sementes não permitem estimar a taxa de sucesso em novas entradas. A seleção automática permanece fora da produção.

![Referências e duas gerações por objeto](images/native-appearance/seeds.jpg)

[Resultados por ângulo e topologia](images/native-appearance/seeds.json). O ensaio utiliza scripts/benchmark_native_seed.py, scripts/evaluate_trellis_native_cases.py e scripts/compare_native_seeds.py.
