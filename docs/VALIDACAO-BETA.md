# Validação independente · conjunto v1

## Resultado final da primeira rodada

**0 de 100 aprovações completas.** A meta de 85 permanece pendente. Os 99 GLBs avaliados abriram no Godot e foram revisados em oito vistas cada. Uma interrupção na categoria de animais conta como falha técnica. O conjunto passa a ser controle de desenvolvimento. A confirmação dos ajustes exige uma nova amostra inédita e critérios fixados antes da execução.

| Categoria | Avaliados | Falhas de pintura | Perda de detalhes | Falhas de forma | Movimento reprovado entre os solicitados |
|---|---:|---:|---:|---:|---:|
| Humanos | 20 | 20 | 20 | 5 | 20 de 20 |
| Animais | 19 | 19 | 18 | 9 | — |
| Veículos | 20 | 20 | 20 | 9 | 6 de 8 |
| Objetos | 20 | 20 | 19 | 10 | — |
| Criaturas | 20 | 20 | 20 | 11 | — |
| Total | 99 | 99 | 97 | 44 | 26 de 28 |

Os motivos podem se sobrepor. Dois veículos também falharam no critério de orientação e escala. Dos 28 pedidos de movimento, 24 ficaram sem clipe e dois falharam na inspeção do movimento. As últimas revisões cobrem [tanque](experimentos/beta-98-98.json), [escudo](experimentos/beta-99-99.json) e [robô](experimentos/beta-100-100.json). O comando `python scripts/beta_breakdown.py --verify-local` confere assinaturas de entrada, pedidos, modelos, cópias enviadas ao Godot, existência dos comparativos e correspondência das decisões locais com as publicadas. A [contagem por critério](experimentos/review-counts.json) pode ser recalculada sem os arquivos privados omitindo a opção.

## Protocolo

O [manifesto](beta-v1.json) fixa os arquivos de origem, as assinaturas das pranchas, a versão do código Python de geração e as opções por caso. O registro inicial antecede a primeira inferência e está no commit `10f965b`. A meta é aprovar pelo menos 85 casos no conjunto completo de 100. A coleção abaixo apresenta as **entradas** em vista oblíqua.

![Referências agrupadas em duas linhas por categoria](images/amostra-beta.png)

| Linhas | Categoria | Casos | Movimento solicitado |
|---|---|---:|---:|
| 1–2 | Humanos | 20 | 20 |
| 3–4 | Animais | 20 | 0 |
| 5–6 | Veículos | 20 | 8 |
| 7–8 | Objetos | 20 | 0 |
| 9–10 | Criaturas | 20 | 0 |

## Origem e alcance

As malhas de [Quaternius via CodePawl](https://huggingface.co/datasets/codepawl/quaternius-glb) e [Kay Lousberg](https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0/blob/main/addons/kaykit_character_pack_adventures/LICENSE.txt) têm indicação CC0. As fontes são fixadas por revisão e SHA-256. Os 100 arquivos e as 100 miniaturas normalizadas são distintos. A conferência local identificou 16 assinaturas de entradas anteriores e nenhuma coincidência exata. Há famílias com proporções e estilos semelhantes. A verificação não determina se algum exemplo integrou o treinamento dos modelos externos.

O Godot 4.7.1 produz oito vistas ortográficas por malha com elevação constante, luz relativa à câmera e material neutro para superfícies claras sem textura. Cada vista é centralizada e enquadrada de forma independente. O brilho é multiplicado por 0,85 antes da composição em fundo branco. A prancha de 2048 × 1216 px e o pedido de geração são os únicos arquivos de entrada entregues ao processo de reconstrução. A malha original fica separada. A amostra mede desempenho com vistas coerentes. Ilustrações com mudanças de pose, oclusões inconsistentes e estilos livres exigem validação própria.

## Protocolo

A execução alterna as cinco categorias. O motor Hunyuan3D-2mv Turbo recebe quatro vistas principais e o refinamento usa também as diagonais. O perfil de jogo solicita 12 mil triângulos no primeiro nível, três níveis com textura de 1024 px e escala de 2 m. A animação é exigida em humanos, automóveis, ônibus e ambulância. O perfil inclui opções experimentais de refinamento. As opções completas estão registradas por entrada.

O lote valida as assinaturas antes de iniciar, reserva uma pasta exclusiva por caso e ignora pastas já iniciadas. Uma interrupção deixa o caso pendente de auditoria. Falhas técnicas são mantidas no denominador. O processo para na primeira falha de infraestrutura para permitir diagnóstico. O arquivo `result.json` registra a etapa, o tempo e, quando disponíveis, o consumo de memória da GPU e a assinatura do GLB. O Godot verifica leitura, coordenadas UV e textura dos três níveis, além da presença de clipes quando exportados.

A comparação mostra o GLB principal sem luz adicional e a referência em cada ângulo, com enquadramento normalizado. Escala absoluta e movimento exigem inspeção adicional no Godot. Os [critérios visuais](PLANO-BETA.md#critérios-prévios-de-aceitação) são registrados como valores booleanos em `review.json`, por vista. Campo ausente, decisão incompleta ou assinatura divergente mantém o caso pendente. A ausência de uma animação exigida reprova o caso mesmo que o arquivo estático seja válido.

## Operação local

O diretório de trabalho é `data/experiments/beta-v1`. As pranchas originais ficam na máquina de validação. Para reproduzir as entradas a partir das malhas, executar `scripts/beta_sources.py` e chamar o Godot com um projeto vazio, o script `scripts/render_beta.gd` e o caminho absoluto do diretório de trabalho após `--`. A função `pack` de `scripts/beta_manifest.py` monta cada imagem em `sheets/<id>.png`. Diferenças de driver ou renderização podem alterar os pixels e impedir o uso do conjunto v1. O manifesto publicado permanece fixo.

Com os arquivos verificados e o ambiente Python do projeto ativo, os comandos abaixo processam até cinco casos ainda sem tentativa e consolidam as decisões disponíveis.

```powershell
python scripts/beta_run.py --limit 5
python scripts/beta_review.py
```

Para pausar entre gerações, criar o arquivo vazio `data/experiments/beta-v1/PAUSE`. Para retomar, retirar esse arquivo e executar o lote novamente. Os casos com pasta existente ficam preservados.

As comparações ficam em `jobs/<id>/comparison.png`. O resultado só confirma a meta após a conclusão dos 100 casos e a revisão visual. Ajustes baseados nessa amostra exigem um novo conjunto independente para confirmação.

## Primeira leitura do lote

As três primeiras exportações abriram no Godot 4.7.1 em três níveis. As três reprovaram no critério de pintura. A leitura parcial não estima a taxa de sucesso da coleção.

| Comparação das oito vistas | Tempo total | Constatação |
|---|---:|---|
| [Humano](images/beta-humano-01.png) | 227,8 s | Articulação rejeitada por falta de evidência. Faixas de cor nos ombros e pernas. |
| [Vaca](images/beta-vaca-01.png) | 210,6 s | Manchas marrons nas pernas e no ventre. Pintura do focinho deslocada. |
| [Carro](images/beta-carro-01.png) | 224,0 s | Quatro rodas com pivôs e repouso verificados em 33 poses por nível. Pintura incompleta no teto, faróis e pneus. |

[Reprodução do clipe exportado pelo carro em quatro ângulos](images/beta-carro.gif). O GIF usa 24 amostras do clipe principal renderizadas pelo Godot, com velocidade ajustada para inspeção.

## Preenchimento das regiões sem observação

O amostrador multivista inicia as regiões sem cor disponível com RGB (165, 107, 56) após conversão para 8 bits. O teste separado em `scripts/beta_paint_control.py` usa quatro controles anteriores. Em cada controle, oculta as faces de índice múltiplo de cinco e estima a cor a partir de faces próximas conectadas na superfície. A medida é o erro absoluto médio por canal de 0 a 255 somente onde a estimativa alcança a região ocultada. A última coluna mede o alcance nas lacunas reais, cuja cor correta não é conhecida.

| Controle | Cor fixa | Estimativa local | Pontos alcançados nas lacunas |
|---|---:|---:|---:|
| Pescador | 43,59 | 11,15 | 51.150 de 69.989 |
| Capivara | 52,42 | 21,82 | 29.031 de 116.128 |
| Gato | 65,84 | 25,42 | 37.247 de 124.023 |
| Baú | 22,89 | 6,41 | 58.736 de 201.073 |

Os pontos observados são preservados. A melhoria em faces ocultadas artificialmente ainda precisa ser confirmada em regiões extensas e transições entre materiais. O lote v1 conserva a geração original.

## Continuidade na superfície e conferência por ângulo

Os [cinco registros do piloto](experimentos/beta-piloto.json) incluem as avaliações originais das oito vistas. No objeto, surgiram lacunas no colchão e na cabeceira. Na criatura, surgiram manchas nas antenas e no corpo, além de marcas duplicadas na região dos olhos. As cinco primeiras tentativas reprovaram em pintura. As tentativas permanecem no denominador de 100.

O ensaio em `scripts/beta_paint_trial.py --pilot` compara cópias estáticas de quatro controles anteriores em três níveis de detalhe e dos cinco primeiros modelos do lote no nível principal. As revisões do piloto servem para diagnóstico após a geração. Qualquer versão modificada precisa de outro conjunto independente antes de confirmar generalização.

![Entrada, exportação original e proposta combinada](images/beta-superficie.png)

A terceira coluna mostra a proposta combinada antes do filtro de qualidade. O método propaga a cor entre faces conectadas, penaliza mudanças abruptas de direção e respeita identificadores de peças quando disponíveis. As oito vistas fornecem evidência adicional em regiões de cor estável após verificação de profundidade. A correção se restringe a lacunas identificadas pelo mapa de observação que ainda têm a cor padrão. O teste reabre cada GLB e compara vértices, faces, UVs e textura com os dados de exportação.

| Modelo | Erro de cor original | Proposta combinada | Escolha após conferir as oito vistas |
|---|---:|---:|---|
| Humano | 15,66 | 15,21 | Original |
| Vaca | 48,40 | 43,93 | Original |
| Carro | 28,85 | 28,19 | Original |
| Cama | 14,33 | 10,98 | Original |
| Criatura | 11,73 | 7,84 | Combinada |

A seleção exige redução média do erro absoluto de cor superior a 0,001 em escala de 0 a 255. O aumento máximo permitido por vista é 0,05 em cor, 0,006 na fração de bordas desalinhadas e 0,01 no desvio de contraste. Os dois últimos limites médios são 0,001 e 0,002. A cama melhorou a cor em todos os ângulos, mas a fração de bordas desalinhadas aumentou 0,1439 na diagonal frontal direita. O controle manteve o original.

Nos três níveis do gato e da capivara, a variante apoiada apenas nas regiões confirmadas pelas vistas foi selecionada. No pescador e no baú permaneceram os originais. Entre as 17 malhas, sete receberam uma alternativa e dez permaneceram iguais. O Godot abriu os 17 GLBs selecionados com textura e UVs. Os resultados estão em [medidas por nível, variante e ângulo](experimentos/surface-repair.json), na ordem frontal, frontal esquerda, esquerda, traseira esquerda, traseira, traseira direita, direita e frontal direita. Cada linha contém erro de cor, fração de bordas desalinhadas e razão de contraste. A validação destas cópias não altera as notas originais, os pacotes animados ou o gerador padrão.

## Segunda rodada de inspeção

Os [casos 6 a 10](experimentos/beta-06-10.json) abriram no Godot. As oito vistas do segundo humano, cavalo, sedã, estante e morcego mostraram cor de preenchimento em áreas visíveis. No humano e no sedã o clipe exigido também ficou ausente. O morcego apresentou marcas duplicadas junto aos olhos. As dez primeiras gerações do protocolo v1 reprovaram em pintura. A análise das cópias corrigidas permanece separada do resultado inicial.

## Limite da primeira versão

O [16º modelo](experimentos/beta-16.json) abriu no Godot, mas ficou sem o clipe solicitado e mostrou falhas na calça, no cabelo e na projeção dos braços. Com 16 reprovações, a pontuação máxima da versão congelada passou a 84/100, abaixo da meta de 85/100. A execução dos demais casos serve ao diagnóstico por categoria. A avaliação da próxima versão exigirá outras 100 referências inéditas. As variantes corrigidas e as revisões da primeira rodada permanecem separadas.

## Terceira rodada de inspeção

Os [casos 11 a 15](experimentos/beta-11-15.json) abriram no Godot. A maior dimensão ficou entre 1,9999 e 2,0009 metros. As 40 vistas apresentaram problemas de pintura. A camiseta recebeu trechos do braço, as patas da lhama perderam a cor, o SUV apresentou lanternas duplicadas e as antenas da abelha ficaram manchadas. O humano também ficou sem o movimento solicitado. Na cadeira, a lateral revelou uma segunda parede vertical diante do assento. A correção de textura isolada conserva essa geometria indevida.

## Inspeção do porco, esportivo e armário

Nos [casos 17 a 19](experimentos/beta-17-19.json), o Godot carregou as três malhas. A pintura falhou nos três casos. O porco apresentou faixas marrons no dorso e nas patas. No esportivo, o vidro avançou sobre o capô, as lanternas ficaram duplicadas e faltou a animação. No armário, as diagonais perderam as divisões das portas. Os 19 primeiros casos reprovaram. Os resultados de desenvolvimento a seguir mantêm os registros originais intactos.

## Correção experimental de volumes e projeção ortográfica

O ensaio usa cópias estáticas dos 18 primeiros modelos. A câmera ortográfica reproduz a elevação das referências renderizadas. Cada vértice candidato precisa cair no fundo de duas vistas opostas e de pelo menos uma diagonal. A busca avalia regiões conectadas maiores que 5% da área da superfície, estreitas em um eixo horizontal e junto a uma extremidade vertical. Quatro profundidades de corte competem pela sobreposição de silhuetas. A seleção exige volume fechado, preservação do número de corpos, ganho médio superior a três pontos percentuais e perda máxima de 0,2 ponto por vista com enquadramento ajustado.

Apenas a cadeira recebeu o corte nos três níveis de detalhe. Na avaliação interna, manter o enquadramento anterior à remoção reduziu a sobreposição em até 4,52 pontos em uma câmera. A divergência motivou uma segunda medição no Godot. O [relatório interno](experimentos/silhouette-v1.json) apresenta as médias de sobreposição, cobertura da referência e erro de cor, nessa ordem.

### Medição no Godot

O Godot renderizou os arquivos exportados com a câmera do conjunto de entrada e a mesma regra de normalização pelo tamanho da caixa de cada objeto. As imagens não recebem ajuste posterior de posição. A referência mantém sua iluminação de origem. Os dois GLBs em comparação usam textura sem iluminação adicional. A cor e os contornos são avaliados no interior comum às três imagens, com recuo de dois pixels. A silhueta é avaliada integralmente, incluindo os vazios.

| Indicador | Original | Experimento |
| --- | ---: | ---: |
| Sobreposição média da cadeira em oito vistas | 69,5% | 84,6% |
| Sobreposição da lateral esquerda da cadeira | 62,3% | 73,9% |
| Erro absoluto médio de cor em 144 vistas, escala de 0 a 255 | 31,71 | 23,74 |
| Fração média de bordas afastadas mais de três pixels | 57,4% | 42,1% |

A pintura escolhe amostras visíveis segundo a profundidade e a orientação da superfície. As áreas ocultas herdam a cor da amostra vizinha em 3D. Esse preenchimento pode cruzar limites de materiais. O erro de cor diminuiu nas 144 vistas. O desalinhamento de contornos piorou em 20 vistas e na média do humano de terno. A cadeira ainda tem uma faixa branca no lugar de uma abertura real. O morcego ganhou uma duplicação do olho na diagonal. Dar prioridade à vista frontal reduziu a duplicação, mas deixou um arco escuro. A média de erro de cor do morcego subiu de 10,30 para 10,54 nessa variante.

As variantes ficam fora da geração padrão e não substituem pacotes animados. Os dados de [projeção ortográfica](experimentos/godot-silhouette.json) e [prioridade frontal](experimentos/godot-priority.json) seguem a ordem das oito vistas da prancha. Cada par contém o original e o teste com sobreposição, erro de cor e fração de bordas desalinhadas. Esses números não representam aprovação visual.

### Reprodução local

Após gerar e inspecionar os 18 primeiros casos com o protocolo original, executar no ambiente do projeto.

```powershell
python scripts/beta_silhouette.py
python scripts/check_silhouette.py
python scripts/check_silhouette.py --priority
```

Os GLBs e as comparações ficam em `data/experiments/silhouette-v1/`. O ensaio reutiliza os GLBs já calculados após conferir os resumos dos arquivos. Para avaliar outra versão do algoritmo, reservar uma pasta de saída nova.

## Inspeção dos casos 20 a 22

O [cacto e a personagem de cabelo colorido](experimentos/beta-20-21.json) e o [pug](experimentos/beta-22.json) abriram no Godot. O cacto apresentou olhos e sobrancelhas duplicados. A personagem ficou sem movimento e com o braço projetado no tronco. No pug, a pintura do focinho se sobrepôs ao rosto. Todos apresentaram áreas visíveis com a cor de preenchimento. Os 22 primeiros casos da versão congelada reprovaram em pintura.

## Correspondências faciais e profundidade

O detector geral atribuiu aos olhos do morcego a classe de roda. Uma segunda consulta ao Grounding DINO, com vocabulário facial e recorte da cabeça quando disponível, localizou dois olhos e a boca. O ensaio verifica simetria, proporções e profundidade da superfície frontal. Cada diagonal precisa confirmar o olho mais próximo. A posição amostrada na referência pode mudar localmente antes da projeção da cor na malha.

O teste abrangeu dez casos de desenvolvimento. Houve correspondência nas duas diagonais do morcego, da abelha, do alienígena e do cacto. O processo se absteve nos dois humanos, na vaca, no porco, na viatura e na cadeira. A ausência de correspondência nos humanos ainda limita o uso com rostos pequenos. A verificação não demonstra reconhecimento geral de focinhos.

### Erro absoluto de cor nas regiões faciais

| Modelo | Regiões | Original | Projeção ortográfica | Correspondência e prioridade frontal |
| --- | ---: | ---: | ---: | ---: |
| Morcego | 9 | 20,58 | 14,17 | 16,27 |
| Abelha | 5 | 23,78 | 17,41 | 16,36 |
| Alienígena | 7 | 20,12 | 13,14 | 13,03 |
| Cacto | 8 | 23,26 | 9,63 | 10,13 |

Cada região compreende uma caixa expandida em torno do detalhe identificado em determinada vista. O cálculo usa a área interna comum aos arquivos renderizados. Não há anotação humana independente dos limites das caixas. O ensaio compara a cor e a fração de bordas a mais de três pixels da referência com as duas versões anteriores. A tolerância por região é 0,25 em cor e 0,006 em bordas, sem piora média. Nenhum dos quatro casos satisfez todos os limites. O [relatório por região](experimentos/face-match.json) apresenta os pares de cor e bordas na ordem das três colunas de resultados.

### Teste de geometria

No morcego, o centro de cada olho projetado desviou cerca de 41 pixels na horizontal em sentidos opostos nas diagonais de 512 pixels. O ajuste estima uma mudança comum de profundidade ao longo da direção frontal. Três intensidades de deformação preservam a ordenação dos pontos em cada raio. O teste rejeita inversões de faces, perda de volume fechado e queda de sobreposição de silhueta acima de 0,2 ponto percentual em qualquer vista. A melhora média precisa superar 0,5 ponto.

Apenas o morcego passou na seleção interna, com 65% do deslocamento estimado. Após o reenquadramento pelo Godot, a sobreposição média subiu de 85,98% para 88,64%. As laterais ganharam cerca de 7,15 pontos cada. A frente perdeu 0,95 ponto. A verificação final rejeitou o GLB experimental. A avaliação de cor nas nove regiões passou de 16,27 para 15,12 com a mudança de forma e a nova projeção. As comparações são estáticas e não alteram os clipes nem a geração padrão.

O [relatório de profundidade](experimentos/eye-depth.json) separa a intensidade escolhida internamente em `winner` da aprovação após exportação em `passed`. O valor zero de `winner` indica que a malha original foi mantida. As medições locais desse relatório comparam original, correspondência sem ajuste de profundidade e correspondência após o ajuste.

Para reproduzir o ensaio após a revisão inicial dos modelos, executar `python scripts/beta_faces.py` e depois `python scripts/beta_eye_depth.py`. As imagens de comparação ficam em `data/experiments/face-match/owner/` e `data/experiments/face-match/depth/`. As detecções são reutilizadas por identificador apenas para a amostra congelada. Uma amostra nova requer uma pasta de trabalho separada.

## Profundidade local com textura preservada

A câmera do ensaio usa o centro da caixa do objeto e a extensão da diagonal para enquadrar cada modelo. A alteração de profundidade muda ambos, mesmo que o deslocamento dos vértices siga a direção da câmera frontal. A seleção interna passou a simular esse efeito mantendo as referências fixas. A influência da deformação diminui conforme a distância projetada ao olho mais próximo. Os raios são expressos em frações do intervalo entre os olhos.

A [busca inicial](experimentos/local-eye-depth.json) cruzou quatro raios e quatro intensidades em cada um dos quatro personagens. Oito variantes do morcego e cinco do alienígena passaram pela seleção de silhueta. Nenhuma combinação da abelha ou do cacto passou. As 13 geometrias elegíveis foram exportadas de duas maneiras e medidas novamente após carregamento no Godot.

| Método | Morcego | Alienígena |
| --- | ---: | ---: |
| [Reprojetar após a deformação](experimentos/depth-retry.json) | 0 de 8 | 0 de 5 |
| [Preservar a pintura facial calculada antes da deformação](experimentos/depth-frozen.json) | 2 de 8 | 0 de 5 |

A segunda estratégia preserva a textura e as coordenadas UV da variante com correspondência e prioridade frontal. A seleção exige aprovação da silhueta, da cor e dos contornos nas oito câmeras e nas regiões faciais. Entre as variantes elegíveis, vence a de maior ganho médio de silhueta. As duas aprovações pertencem ao mesmo objeto de desenvolvimento e não contam como aprovações da amostra independente.

| Medida do morcego | Original | Raio 0,30 e intensidade 0,65 |
| --- | ---: | ---: |
| Sobreposição frontal | 93,533% | 93,534% |
| Sobreposição média | 85,98% | 86,87% |
| Erro de cor em nove regiões faciais | 20,58 | 14,51 |
| Bordas desalinhadas nas nove regiões | 67,7% | 46,8% |

O segundo olho na testa deixou de aparecer nas diagonais avaliadas. A projeção lateral do olho ainda parece rasa e há marcas próximas das asas. A verificação cobre o GLB estático principal. A geração padrão permanece inalterada.

Para reproduzir, executar `python scripts/beta_eye_depth.py --local`, `python scripts/beta_depth_retry.py` e `python scripts/beta_depth_retry.py --keep-uv` após o ensaio de correspondências. A comparação local fica em `data/experiments/face-match/retry-frozen/comparison.png`.

## Inspeção dos casos 23 a 25

O [táxi, a mesa e o caranguejo](experimentos/beta-23-25.json) abriram no Godot. O táxi apresenta transferência de cor entre vidros, carroceria e rodas. A mesa apresenta faixas marrons atravessando o tampo. O caranguejo apresenta duplicação dos olhos e das sobrancelhas. Nos primeiros 25 casos da versão congelada, cinco por categoria, todos reprovaram em pintura.

### Movimento do táxi

O ensaio de movimento compara o pacote original com uma cópia após o refinamento dos pneus e o preenchimento de pintura do estúdio privado. Os seis clipes foram verificados no Godot em 33 posições por nível e pacote. A rotação dos quatro ossos das rodas manteve os pivôs e retornou ao repouso. O GIF compara 24 instantes do nível principal. A conferência visual do movimento considerou as oito vistas.

No nível principal, a variação do raio de apoio dos pneus traseiros caiu de 9,70 para 7,31 mm à esquerda e de 9,52 para 7,47 mm à direita. Os pneus dianteiros permaneceram com 19,88 e 19,28 mm de variação. A proporção entre oscilação e raio ultrapassou o limite de 12% da correção. Ainda há pintura da carroceria nos pneus. O preenchimento permanece experimental. [Medidas por roda e nível](experimentos/taxi-motion.json).

O comando `python scripts/beta_wheel_review.py` prepara a cópia, verifica os pacotes e produz `data/experiments/taxi/audit/comparison.gif` e `poses.png`. As mídias permanecem locais.

## Inspeção dos casos 26 e 27

[Personagem e ovelha](experimentos/beta-26-27.json) mantiveram orientação, escala e silhueta nas oito vistas. Faixas marrons atravessam a roupa e a cabeça da personagem e o dorso e as pernas da ovelha. A personagem ficou sem o clipe solicitado. Com 27 reprovações em pintura, o máximo possível nesta rodada é 73 aprovações em 100. A coleta continua para medir a distribuição das falhas.

## Banda de rodagem e malha fixa

Ensaio em cópias dos pacotes já refinados. Quatro amostras laterais de borracha escura orientam um material compartilhado apenas pelas rodas. A máscara exclui o centro e protege a borda das estampas. A textura original continua na carroceria. O ensaio acrescenta uma segunda imagem ao arquivo e permanece fora da geração padrão.

| Modelo | Pontos da textura alterados no nível principal | Pixels com diferença acima de 10 no ciclo |
|---|---:|---:|
| Táxi | 8.869 | 36.937 |
| Gato | 7.900 | 26.693 |
| Capivara | 4.275 | 21.073 |
| Viatura | 8.617 | 15.097 |

No Godot, as 396 comparações de pose coincidiram nos três níveis de detalhe. No nível principal, 24 instantes × 8 câmeras × 4 veículos produziram 768 pares com transparência idêntica. A contagem de cor soma pixels com diferença superior a 10 em pelo menos um canal RGB de 8 bits, incluindo repetições entre quadros. Mede a extensão da alteração, sem atribuir uma nota de fidelidade.

Uma terceira renderização pinta as rodas móveis de azul. Nenhum pixel acima do limite de diferença ficou em regiões inalteradas por essa marcação. Ainda aparecem faixas marrons fixas atrás dos pneus e amarelo no contorno da roda dianteira do táxi. O ganho visual é limitado. A próxima avaliação deve incluir a geometria da carroceria abaixo dos eixos.

`python scripts/beta_tread.py` requer os pacotes locais dos testes de pneus e táxi. Produz `data/experiments/tread/rodas.gif` e `comparison.gif`. Os recortes fixos do GIF servem apenas à apresentação. As medições usam as imagens completas. [Dados por veículo e nível](experimentos/tread.json).

## Inspeção dos casos 28 a 30

Os [três modelos](experimentos/beta-28-30.json) apresentam áreas marrons. A luminária preservou a forma. Na ambulância, o capô aparece do lado oposto ao esperado e há faces pretas nas rodas em movimento. Os três clipes passaram pela verificação estrutural no Godot. A inspeção visual reprovou o movimento. A criatura apresenta duplicação parcial dos olhos em diagonais e perfis. As primeiras 30 avaliações, seis por categoria, reprovaram em pintura. A rodada permanece contabilizada com as saídas originais.

## Recuperação de cor pela superfície visível

A cor fixa RGB (165, 107, 56) representa lacunas no método original. A correção considera apenas os pontos com essa cor e diagnóstico explícito de falta de observação. O ensaio renderiza o endereço de textura visível em cada câmera ortográfica. Descarta amostras de alto contraste dentro do mesmo ponto de textura e seleciona uma vista com mais de 60% do apoio ponderado. A variante guiada propaga essas amostras pelas faces conectadas dentro de cada peça. A pintura observada permanece intacta.

Comparação dos dez primeiros casos, dois por categoria, no nível principal. As oitenta vistas renderizadas no Godot usam a mesma geometria em cada par. A transparência foi idêntica. Valores menores indicam menor diferença em relação à referência.

| Método | Erro médio RGB (0–255) | Contornos afastados mais de 3 px | Pontos ainda com cor de preenchimento |
|---|---:|---:|---:|
| Original | 31,23 | 58,43% | 1.697.434 |
| Preenchimento anterior | 27,88 | 58,25% | 2.945 |
| Somente amostras visíveis | 30,09 | 59,21% | 1.575.298 |
| Propagação guiada | 27,75 | 57,47% | 2.945 |

Na comparação com o preenchimento anterior, a propagação guiada reduziu o erro de cor em 42 vistas e aumentou em 38. Melhorou os contornos em 49 e piorou em 31. A viatura e a estante tiveram redução média nas duas medidas. No automóvel comum as duas pioraram. Nenhuma variante nova passou pelo seletor de qualidade da plataforma, que usa as câmeras de produção e também mede contraste. A geração padrão continua inalterada.

`python scripts/beta_visible.py` reproduz a comparação local em `data/experiments/visible/comparison.png`. [Medições no Godot por vista](experimentos/visible.json) na ordem erro de cor e fração de contornos desalinhados. A seleção automática registrada em `selected` usa as medições internas, separadas da comparação no Godot.

## Orientação da frente e da traseira

O estúdio privado testa a hipótese de rotação de 180° pela troca de vistas opostas no nível principal. O alerta requer ganho médio de sobreposição acima de 3 pontos percentuais, acima de 3,5 em cada perfil e acima de 1,5 em pelo menos três diagonais. As câmeras são ortográficas e assumem uma pequena elevação. O teste é indicativo e pode ser inconclusivo em objetos simétricos ou desenhos com mudança de pose. O campo `rotate` registra a condição adicional de perda inferior a 2,5 pontos em cada vista. O estúdio apenas exibe o aviso, mesmo quando essa condição é satisfeita.

A ambulância foi o único caso sinalizado entre os 29 primeiros. O experimento no Godot aplicou a mesma projeção ortográfica de pintura a duas cópias estáticas. A comparação usa as oito câmeras sem reajuste posterior.

| Ambulância | Sobreposição média | Erro médio RGB | Contornos desalinhados |
|---|---:|---:|---:|
| Original | 75,83% | 46,04 | 81,17% |
| Nova pintura | 75,83% | 31,46 | 71,50% |
| Rotação de 180° e nova pintura | 86,96% | 31,09 | 71,26% |

A rotação recuperou o sentido do capô nas laterais. A vista frontal perdeu 3,04 pontos de sobreposição em relação ao original. As rodas permanecem incompletas. A variante estática não valida o movimento. O comando `python scripts/beta_heading.py` produz a comparação em `data/experiments/heading/publictransport__Ambulance/comparison.png`. [Resultados por vista](experimentos/heading.json). Os trios do campo `godot` representam sobreposição, erro de cor e fração de contornos desalinhados, nas três versões da tabela.

## Inspeção dos casos 31 a 34

A [personagem de vestido e a zebra](experimentos/beta-31-34.json) preservaram orientação, escala e forma geral. A personagem apresenta manchas no cabelo e nos braços, duplicação parcial dos olhos e ausência do clipe solicitado. A zebra tem regiões marrons nas pernas e no dorso, com interrupção das listras. Na bicicleta, a cor de preenchimento cobre quase todo o quadro e as rodas. A planta perdeu as proporções do vaso e apresenta faixas marrons nas folhas. Os quatro casos reprovaram em pintura. As experiências abaixo usam cópias e preservam as avaliações originais.

## Orientação do mestre e eixos

A inversão de 180° foi testada no mestre da ambulância antes do ajuste regional, da pintura e do recorte das rodas. O ensaio reutiliza as oito imagens e as observações verificadas. A versão anterior de diagnóstico aplicava uma pintura ortográfica após a exportação. Esta comparação executa a pintura do gerador e produz os três níveis e seus clipes.

| Ambulância no Godot | Original | Mestre girado |
|---|---:|---:|
| Sobreposição média | 75,83% | 86,97% |
| Erro médio de cor | 45,94 | 47,54 |
| Contornos afastados mais de 3 px | 80,88% | 77,15% |
| Maior oscilação da roda no nível principal | 32,69 mm | 39,10 mm |

A [medição em oito vistas](experimentos/master-heading.json) usa a área comum entre referência e as duas versões para cor e bordas. As laterais recuperaram o sentido do capô. A frente perdeu cerca de três pontos de sobreposição e o erro de cor da traseira aumentou cerca de 51 unidades. A troca automática continua bloqueada.

### Ajuste dos centros das rodas

Nove cortes horizontais próximos ao piso procuram quatro regiões isoladas. A estimativa exige ao menos quatro cortes válidos, alinhamento entre rodas opostas e estabilidade das posições em profundidade. O raio é estimado pela largura da corda em cada altura. A seleção aceita somente candidatos com carroceria contínua e menor variação do raio de apoio em todas as rodas e níveis. A folga máxima em relação ao piso pode aumentar até 1 mm. O recorte da roda pode ultrapassar o raio de apoio estimado para separar a borracha do corpo.

| Maior oscilação entre 12 rodas medidas por veículo, em mm | Antes | Após ajuste |
|---|---:|---:|
| Ambulância com mestre girado | 39,10 | 16,94 |
| Táxi | 19,88 | 7,61 |

A viatura não forneceu cortes consistentes e o SUV ficou sem candidato elegível. Os dois pares exportados mantiveram os arquivos estáticos idênticos. O Godot conferiu 33 posições por clipe nos 12 clipes, incluindo os controles. Ainda aparecem áreas fixas atrás dos pneus e manchas na banda durante a rotação. O ensaio não comprova o contato físico dos colisores com o chão. [Medições por roda e nível](experimentos/axles.json).

## Cabelo e movimento da cabeça

O corte horizontal do pescoço da personagem de vestido atravessa duas regiões. O ensaio identifica a menor atrás da nuca e reúne a ponta do cabelo à cabeça quando a junção produz uma única peça com volume preservado. O giro usa o centro da seção do pescoço. Nos primeiros 31 modelos, seis atenderam ao detector simples de pescoço, um exigiu o novo recorte e 24 ficaram sem indicação de giro por este método.

O Godot verificou 33 poses em cada um dos três níveis. A sobreposição mínima em repouso foi de 99,993% nas oito vistas. A verificação de interseção nos ângulos de −8°, −4°, 4° e 8° não detectou contato volumétrico com o tronco. A pintura alternativa manteve as poses e a transparência nas 192 comparações de quadros do nível principal. Preencheu as 132.751 lacunas marcadas nesse nível, porém transferiu vermelho do vestido para o braço e preservou um olho duplicado. A pintura reprovou no controle automático. [Relatório do ensaio](experimentos/trailing.json).

### Reprodução dos testes de movimento

Os comandos dependem dos arquivos locais da rodada e das comparações originais no Godot. O teste de cabelo altera o método de corte apenas no processo isolado do ensaio. Os GIFs ficam em `data/experiments/trailing/celular.gif` e `data/experiments/axles/celular.gif`.

```powershell
python scripts/beta_master_heading.py
python scripts/check_master_heading.py
python scripts/beta_axles.py
python scripts/beta_trailing.py
python scripts/beta_motion_phone.py
```

## Inspeção dos casos 35 a 37

O [ciclope, a personagem de regata e o apatossauro](experimentos/beta-35-37.json) reprovaram em pintura. O olho central do ciclope ficou dividido. A personagem teve o braço projetado no perfil e ficou sem o clipe solicitado. O dinossauro apresentou marrom na parte inferior do pescoço, nas pernas e na cauda. As primeiras 37 saídas originais avaliadas não alcançaram aprovação visual.

## Pintura entre peças finas

A comparação usa dez casos já avaliados, dois por categoria, com oito câmeras no Godot. Cada versão mantém a transparência do original. As medidas usam o nível principal. A fração de cor divergente considera somente o interior comum às silhuetas onde a variação na referência é inferior a 35 por canal numa janela de 7 × 7 pixels. Conta diferenças acima de 55 em algum canal. Esse indicador também responde a sombras e desalinhamento geométrico.

| Estratégia | Erro médio RGB | Contornos desalinhados | Cor divergente em regiões uniformes |
|---|---:|---:|---:|
| Original | 39,00 | 51,97% | 17,66% |
| Preenchimento anterior | 34,62 | 49,08% | 12,21% |
| Correspondência de contornos | 34,29 | 48,35% | 11,74% |

A correspondência ajusta a posição dentro de faixas finas da silhueta e procura cores compatíveis em pelo menos duas vistas. Reduziu o erro de cor em 58 das 80 vistas e piorou em 22. Melhorou os contornos em 61 e piorou em 19. Nenhum dos dez casos passou nos critérios automáticos de promoção. O método continua restrito ao ensaio. [Dados por imagem](experimentos/material-strips.json).

### Separação do fundo na bicicleta

A comparação isolou duas causas. O primeiro preenchimento ignorava pontos que diferiam ligeiramente do marrom padrão. A projeção também usava branco entre os tubos como se fosse uma cor do objeto. A ampliação da máscara recuperou 85.336 pontos adicionais da superfície principal. A exclusão de 68.694 pixels de referência em seis vistas reduziu a transferência de branco. As máscaras das imagens de entrada permaneceram intactas.

| Bicicleta no Godot | Erro médio RGB | Contornos desalinhados |
|---|---:|---:|
| Preenchimento anterior | 42,89 | 27,19% |
| Máscara ampliada | 39,43 | 31,86% |
| Máscara ampliada e exclusão de fundo | 32,37 | 35,42% |

O ganho de cor veio acompanhado de piora dos contornos. As áreas brancas da zebra e da vaca também acionaram a hipótese de abertura, com efeito inferior a 0,001 no erro médio de cor de cada animal em relação à alternativa anterior. A quantidade de pontos recuperados nesses dois controles ficou abaixo do mínimo para disponibilizar a versão. Dados da [máscara](experimentos/palette.json) e da [exclusão de fundo](experimentos/openings.json). Cada par contém a alternativa anterior e o ensaio, na ordem erro de cor, fração de contornos desalinhados, contagem de cores divergentes e tamanho da região uniforme.

O estúdio oferece a versão de aberturas apenas para comparação explícita em projetos elegíveis. Na bicicleta, a avaliação interna do gerador, com câmeras diferentes das do Godot, mediu redução do erro de cor de 45,24 para 31,97 no nível principal, de 44,80 para 41,02 no intermediário e de 45,48 para 42,36 no menor. O [pacote](experimentos/openings-package.json) passou na leitura dos três níveis no Godot e na comparação dos GLBs com o ZIP. A pintura não passou na aprovação automática.

Para reproduzir com os modelos locais da rodada, executar `python scripts/beta_material_strips.py` e depois `python scripts/beta_palette.py`. As pranchas ficam em `data/experiments/material-strips/comparison.png` e `data/experiments/openings-v1/publictransport__Bicycle/comparison.png`.

## Revisão das referências 38 a 40

O [ônibus, o sofá e a criatura com chifres](experimentos/beta-38-40.json) apresentam áreas marrons ausentes nas entradas. O ônibus também perdeu as divisões das janelas e ficou sem o movimento solicitado. A vista rotulada como frontal mostra a lateral do ônibus. A avaliação de orientação considerou a correspondência com a imagem fornecida. Essa inconsistência limita o diagnóstico dos eixos. No sofá, os braços se fundem na frente. Na criatura, os chifres ficaram curtos.

A revisão interna acumula 40 reprovações em 40 saídas avaliadas, oito de cada categoria. Com 60 restantes, o lote original já não pode atingir 85 aprovações. As referências usadas para ajustar o método passam a ser controles de desenvolvimento. A confirmação do índice exige outro conjunto inédito.

## Marcas duplicadas nas têmporas

O ensaio comparou 12 casos do lote. Sete permitiram associar olhos na frente e nas duas diagonais. Nos cinco restantes, o método se absteve. A projeção frontal e o ajuste por profundidade aumentaram o erro médio de cor nos três humanos abaixo. A alternativa seletiva isolou marcas escuras na superfície 3D e usou cor da vizinhança somente quando encontrou uma marca extra de cada lado. Quatro casos com correspondência ficaram inalterados nessa alternativa.

| Referência | Erro de cor original → seletiva | Contornos desalinhados original → seletiva | Pixels alterados nas caixas dos olhos |
|---|---:|---:|---:|
| Vestido | 29,79 → 29,38 | 22,06% → 22,48% | 2 de 342 |
| Casual masculino | 37,44 → 36,76 | 17,11% → 17,84% | 15 de 389 |
| Terno | 26,65 → 26,34 | 14,45% → 14,63% | 9 de 400 |

A cor melhorou nos nove recortes. A máscara de silhueta permaneceu idêntica nas 168 comparações do Godot (sete casos, três variantes, oito câmeras). A verificação de RGB cobre as caixas completas dos olhos da referência projetadas sobre as imagens renderizadas. Ela inclui pele e não permite atribuir as diferenças especificamente às pupilas. A seleção exige zero alteração nessas caixas, nenhuma piora média e aumentos locais de até 0,25 no erro de cor e 0,006 na fração de contornos desalinhados. Nenhuma edição seletiva passou. O estúdio conserva o original.

O [relatório](experimentos/eye-patch.json) apresenta erro de cor e fração de contornos desalinhados na ordem original, frontal, ajuste 3D e seletiva. A [contagem por nível](experimentos/eye-lod.json) mede pixels RGB diferentes na textura inteira, incluindo as margens das ilhas. Os três níveis de cada personagem receberam propostas distintas. A consistência visual entre níveis ainda requer verificação.

Reprodução local com os arquivos congelados da rodada e Godot disponível pelo comando `python scripts/beta_eye_patch.py`. As comparações por câmera ficam em `data/experiments/eye-patch/`.

## Ruído e perda de contornos na pintura

O diagnóstico separa dois efeitos de uma mudança na textura. Uma borda falsa é um pixel de contorno no modelo a mais de três pixels de qualquer contorno da referência. Uma ausência é o caso inverso. A comparação considera somente o interior comum das silhuetas, com erosão de três pixels, em 80 vistas de dez modelos no Godot. O detector Canny usa limiares de 35 e 75. O erro de cor e o desalinhamento são médias por vista. As duas contagens são somas de pixels. A avaliação interna de exportação usa outras câmeras e outro detector e mantém os limites anteriores.

| Pintura | Erro de cor | Desalinhamento | Bordas falsas | Ausências |
|---|---:|---:|---:|---:|
| Original | 38,6848 | 53,30% | 120.886 | 86.856 |
| Preenchimento combinado | 34,4342 | 50,14% | 127.634 | 81.235 |
| Filtro na superfície | 34,4184 | 50,91% | 122.976 | 83.098 |
| Filtro com proteção em oito vistas | 34,4340 | 50,27% | 127.292 | 81.378 |

O filtro atua apenas nas regiões já preenchidas e restringe os vizinhos por peça identificada, distância, direção da superfície e cor. A variante protegida exige uniformidade em pelo menos duas projeções visíveis e veta qualquer observação visível com contraste ou transparência. Os dois filtros preservaram as silhuetas renderizadas. Em relação ao preenchimento, a variante protegida reduziu as bordas falsas em 342 pixels e aumentou as ausências em 143. Na cama ocorreram 138 ausências adicionais. No morcego houve redução de 75 bordas falsas e 21 ausências. Nenhum dos filtros passa a ser padrão.

O próximo teste deve distinguir uma marca original de uma borda espúria pela correspondência local entre câmeras antes de preencher a lacuna. A proteção posterior ao preenchimento já recebe detalhes perdidos.

Para reproduzir, executar `python scripts/beta_material_strips.py`, `python scripts/beta_edge_audit.py`, `python scripts/beta_surface_filter.py` e `python scripts/beta_surface_filter.py --protect`. Os dados do [controle](experimentos/edge-audit.json), do [filtro](experimentos/surface-filter.json) e da [proteção](experimentos/surface-protected.json) registram erro de cor, desalinhamento, total de pixels de contorno, falsas bordas e ausências, nessa ordem.

## Revisão das referências 41 e 42

O [clérigo e o parassaurolofo](experimentos/beta-41-42.json) apresentaram falhas de pintura nos oito ângulos. No clérigo, a haste e as mãos perderam definição e faltou a animação. No dinossauro, a falha atingiu a crista, o dorso, a cauda e os membros. A revisão interna acumula 42 reprovações e 58 referências pendentes.

## Orientação dos recortes de veículos

A interface compara a razão entre largura e altura da silhueta aproximada em cada vista principal quando a opção de atlas de rodas ou rodas regulares está ativa. O aviso exige duas duplas de vistas opostas com proporções semelhantes (diferença máxima de 25% em relação à menor). As razões da frente e traseira devem superar 1,25 e exceder a maior razão lateral em mais de 35%. O cálculo usa fundo claro e pode falhar com sombras intensas, desenhos claros ou outros enquadramentos. O aviso não escolhe o sentido da rotação.

O teste com `python scripts/beta_sheet_orientation.py` executa a função da interface no Node sobre os recortes do lote redimensionados pelo Pillow. Entre [nove veículos](experimentos/sheet-orientation.json), o aviso ocorreu apenas no ônibus com as laterais nas posições de frente e traseira. A razão na posição frontal foi 2,19 e na lateral esquerda foi 0,82. O ônibus escolar apresentou 0,64 e 2,01. A medição não cobre diferenças de interpolação do navegador.

## Estampas antes do preenchimento

O experimento projeta cinco pontos em cruz no plano tangente a cada lacuna. Duas câmeras precisam confirmar visibilidade, cor central e mudança de cor no mesmo sentido. A comparação encontrou 956 posições candidatas em sete dos dez modelos. A aplicação direta substitui somente essas posições após a difusão. A aplicação antecipada usa as cores confirmadas como pontos de partida para preencher as faces vizinhas.

| Método nas 80 vistas | Erro de cor | Desalinhamento | Bordas falsas | Ausências |
|---|---:|---:|---:|---:|
| Preenchimento combinado | 34,4342 | 50,14% | 127.634 | 81.235 |
| Aplicação direta | 34,4254 | 50,13% | 127.801 | 81.173 |
| Aplicação antecipada | 34,4164 | 50,13% | 127.869 | 81.164 |

A aplicação antecipada recuperou 71 pixels de contorno e adicionou 235 sem correspondência. Na zebra, 594 pontos receberam confirmação, mas a malha preenche parte do vão entre as pernas em uma diagonal. A próxima avaliação deve medir fundo ocupado pela malha e separar esse erro das falhas de material. As duas alternativas permanecem experimentais. Nenhuma passou no controle de exportação. O ensaio usa `python scripts/beta_patterns.py` após a preparação de `scripts/beta_material_strips.py`. Os [dados por vista](experimentos/patterns.json) seguem a mesma ordem da auditoria de contornos.

## Revisão das referências 43 e 44

O [ônibus escolar e o banco](experimentos/beta-43-44.json) tiveram falhas de pintura nas oito vistas. Faltaram divisões das janelas e movimento no veículo. Surgiram ligações entre os pés do banco. A revisão interna registra 44 reprovações em 44 saídas avaliadas.

## Ligações indevidas junto ao chão

O ensaio estático examinou as primeiras 44 referências nos três níveis de detalhe, totalizando 132 malhas. A detecção compara a área de 24 seções horizontais nos primeiros 12% da altura. Uma proposta exige aumento superior a quatro vezes, estabilidade em cinco seções, pelo menos três apoios separados, preservação de componentes e retenção de pelo menos 99% do volume. Esses critérios indicam uma possível base falsa. Um objeto com pés estreitos intencionais também pode satisfazê-los.

Somente o banco recebeu proposta, nos três níveis. O corte retirou uma ligação abaixo dos quatro pés e conservou 99,19% do volume principal. O arquivo de teste mantém a textura nas faces existentes e atribui às novas faces inferiores amostras próximas. A comparação no Godot normaliza a maior dimensão de cada arquivo. O corte reduz a altura física da malha e a validação não inclui colisão, animação, peças identificadas ou a aparência por baixo. A medição de cor considera a interseção das máscaras do par com a referência.

| Banco, média de oito vistas do nível principal | Sobreposição | Erro de cor | Contornos desalinhados | Excesso |
|---|---:|---:|---:|---:|
| Original | 84,71% | 38,14 | 74,47% | 3,81% |
| Corte | 91,00% | 35,75 | 64,56% | 3,28% |
| Preenchimento combinado sem corte | 84,71% | 31,23 | 74,34% | 3,81% |
| Corte e preenchimento combinado | 91,00% | 30,34 | 66,04% | 3,28% |

A última coluna mede a área projetada a mais de três pixels da silhueta de referência, dividida pela área original da referência. O corte com preenchimento melhorou sobreposição e cor nas 24 comparações. Nas duas laterais, o excesso aumentou cerca de 1,70 ponto percentual. No nível principal houve ainda piora de contornos em uma ou mais vistas. O critério de preservação por vista rejeitou a mudança em todos os níveis. A plataforma continua com a malha original.

Na zebra, as seções a 3%, 9%, 17% e 27% da altura já continham quatro contornos distintos. A coincidência de pernas na projeção oblíqua exige verificar câmera, distância e espessura dos membros antes de retirar material.

Reprodução local com `python scripts/beta_ground.py`. Os [dados por nível](experimentos/ground.json) registram os quatro cenários na ordem da tabela e as métricas na ordem das colunas. Um nível nulo indica ausência de proposta. O campo de seleção da pintura informa a escolha do avaliador interno para a malha original. Para isolar o efeito da geometria, os dois testes com pintura utilizam a mesma variante combinada. Os renders e os GLBs estáticos permanecem em `data/experiments/ground`.

## Revisão da referência 45

O [fantasma](experimentos/beta-45.json) apresenta uma cópia parcial dos olhos acima das sobrancelhas e áreas marrons nas laterais e na barra. A revisão interna chegou a nove referências por categoria, com 45 reprovações e 55 avaliações pendentes.

## Proporções e posição dos apoios

Entre as 44 primeiras malhas, oito apresentaram quatro contornos separados nas seções a 5%, 12%, 20% e 26% da altura. Sete também apresentaram quatro grupos conectados da base até pelo menos 18% da altura. O banco não satisfez essa segunda condição.

O ajuste global estima a largura e a profundidade a partir das razões entre largura e altura nas oito vistas. As câmeras de avaliação permanecem fixas. A estimativa assume projeção ortográfica com elevação de aproximadamente oito graus. A etapa local estima deslocamento e espessura dos quatro apoios a partir de faixas da silhueta em direções independentes. O deslocamento diminui até zerar a 26% da altura. A redução do passo limita mudanças de área e orientação dos triângulos. Essa verificação não exclui interseções entre superfícies.

As duas variantes de geometria foram avaliadas com a pintura antiga e com nova projeção das imagens. Uma terceira variante usa a nova projeção sobre a forma original. A cor vem da vista visível mais favorável e, onde falta observação, do ponto observado mais próximo em 3D. Esse preenchimento pode atravessar fronteiras entre peças. Os testes mantêm os mesmos triângulos e coordenadas de textura, com malhas estáticas no nível principal. A repetição da renderização dos 21 GLBs repintados produziu métricas idênticas no Godot.

| Modelo | Sobreposição original → ajuste local | Erro de cor original → ajuste local com nova pintura | Variantes repintadas que passaram no controle geométrico e de pintura |
|---|---:|---:|---|
| Lhama | 86,85% → 88,69% | 23,77 → 17,59 | Nenhuma |
| Porco | 80,63% → 93,10% | 34,23 → 29,56 | Global e local |
| Pug | 91,33% → 92,61% | 42,40 → 31,09 | Global |
| Mesa | 72,89% → 81,02% | 44,44 → 33,45 | Global e local |
| Ovelha | 77,69% → 84,81% | 40,62 → 34,27 | Nenhuma |
| Zebra | 78,17% → 80,99% | 75,54 → 48,70 | Local |
| Vaca | 80,81% → 91,64% | 52,54 → 29,30 | Global e local |

O controle exige melhora média de sobreposição e nenhuma regressão por vista em sobreposição, erro de cor, desalinhamento de contornos e excesso de silhueta. Por definição, a repintura isolada não pode passar no critério de ganho geométrico. Na zebra, ela já reduziu o erro de cor em 26,09 pontos. A contribuição adicional do ajuste local foi de 0,75 ponto. O erro nos 66.544 pixels de possível preenchimento marrom da zebra caiu de 77,83 para 40,76 na geometria original. A máscara aproximada inclui somente pixels opacos nas duas imagens, com diferença máxima de cinco por canal da cor padrão no original e superior a 32 em pelo menos um canal na referência.

O controle comparativo não garante aceitabilidade visual. Persistem descontinuidades de estampa, em especial nas pernas e no dorso da zebra. A mesa teve menos de 44% de cobertura direta. A validação dos níveis menores, da separação por material e das animações continua pendente antes de qualquer integração. Os originais do lote permanecem inalterados.

Reprodução com `python scripts/beta_support_fit.py` e `python scripts/beta_support_paint.py`. Os dados de [geometria](experimentos/support-fit.json) e [repintura](experimentos/support-paint.json) registram por vista o par original e candidato, na ordem sobreposição, erro de cor, desalinhamento e excesso. As comparações locais ficam em `data/experiments/support-fit/phone.png` e `data/experiments/support-paint/phone.png`.

## Revisão das referências 46 a 48

O [monge, o estegossauro e o trem](experimentos/beta-46-48.json) apresentaram manchas de cor nas extremidades. O monge ficou sem o clipe solicitado. As placas dorsais do estegossauro perderam separação. O trem perdeu as divisões dos painéis. A revisão inicial acumula 48 reprovações e 52 avaliações pendentes.

## Continuidade entre níveis e movimento após repintura

O ensaio de sete modelos estáticos reaproveita a variante do nível principal com melhor sobreposição média, priorizando as que passaram no controle por vista. A mesma transformação global é aplicada aos níveis menores. Os deslocamentos locais são interpolados sobre a malha original, com busca entre os 16 triângulos de centros mais próximos. Um limite de área e de orientação das faces reduz o deslocamento quando há risco de dobra. A textura é transferida pelo ponto de superfície mais próximo com penalidade por diferença de normal. A transferência preserva os triângulos e as coordenadas de textura de cada nível. A proximidade ainda pode misturar materiais em peças adjacentes.

| Modelo | Variante | Principal | Intermediário | Leve |
|---|---|---|---|---|
| Lhama | Local | Reprovada | Reprovada | Reprovada |
| Porco | Local | Passou | Passou | Passou |
| Pug | Global | Passou | Passou | Passou |
| Mesa | Local | Passou | Passou | Reprovada |
| Ovelha | Local | Reprovada | Reprovada | Reprovada |
| Zebra | Local | Passou | Passou | Passou |
| Vaca | Global | Passou | Passou | Passou |

Cada coluna compara a variante com o original do mesmo nível nas oito vistas do Godot. O controle exige ganho médio de sobreposição e nenhuma regressão em sobreposição, cor, contornos e excesso por ângulo. Os três níveis passaram em quatro dos sete modelos. A zebra leve exigiu redução do deslocamento local para 75%. Nas 14 transições medidas entre o nível principal e um dos níveis menores, 13 reduziram a diferença média de cor. A zebra intermediária passou de 2,04 para 2,38. A sobreposição entre principal e leve da zebra caiu cerca de 0,98 ponto percentual. Essas variações impedem afirmar continuidade perfeita durante a troca de nível.

O ensaio de movimento usa outros quatro modelos, com clipes existentes de rodas. Táxi, viatura, SUV e ambulância receberam uma nova textura sem alteração das posições dos vértices. Em 12 pares de clipes (três níveis por veículo), o Godot reproduziu as mesmas transformações de ossos em 33 amostras, incluindo retorno ao repouso. As silhuetas do nível principal permaneceram idênticas em 24 quadros de oito ângulos para cada veículo. O letreiro do táxi perdeu nitidez. A validação de movimento cobre a troca de pintura e não avalia deformação geométrica de modelos animados. As variantes continuam experimentais.

Os [dados de níveis](experimentos/support-lod.json) incluem comparações com a referência e com o nível principal. Os [registros de movimento](experimentos/motion-repaint.json) incluem cobertura direta da pintura e identificadores das capturas de poses verificadas. Reprodução local com `python scripts/beta_support_lod.py` após os ensaios de apoios e `python scripts/beta_motion_repaint.py` para os clipes. A imagem comparativa fica em `data/experiments/support-lod/phone.png` e os GIFs em `data/experiments/motion-repaint/<modelo>/comparison.gif`.

## Revisão das referências 49 e 50

O [vaso e o cogumelo](experimentos/beta-49-50.json) apresentam manchas marrons nas extremidades. O vaso tem uma superfície sobre a abertura e emendas verticais no corpo. As pintas do cogumelo se partem nas emendas e os olhos perdem definição. A revisão do lote original acumula 50 reprovações e 50 avaliações pendentes, com dez avaliações feitas por categoria.

## Proteção de traços em veículos animados

A projeção preserva traços de alto contraste detectados nos pontos observados da textura de entrada. O detector procura alternâncias claras e escuras em três escalas e mantém uma margem nas vizinhanças com traços repetidos. Os pontos sem observação que ainda apresentam a cor de preenchimento recebem a nova projeção. O método não reconhece letras nem reconstrói texto ausente.

A opção experimental do estúdio privado é desativada por padrão e exige animação de rodas aceita nos três níveis. O controle ortográfico exige melhora média de cor acima de um ponto e nenhuma perda de cor ou contornos nas oito vistas em cada nível. A avaliação padrão também é registrada. O táxi principal apresentou aumento médio de 3,07 no erro de cor pelas câmeras padrão e redução de 11,76 na avaliação ortográfica. O pacote permanece explicitamente experimental, independentemente do resultado dessas medições.

| Veículo | Original | Repintura completa | Só lacunas | Traços protegidos |
|---|---:|---:|---:|---:|
| Táxi | 43,19 | 32,81 | 42,54 | 36,19 |
| Viatura | 38,44 | 27,30 | 37,01 | 30,72 |
| SUV | 48,53 | 34,29 | 47,38 | 36,85 |
| Ambulância | 45,93 | 31,46 | 32,43 | 31,47 |

As células mostram o erro médio de cor no Godot em oito câmeras e três níveis por veículo. A repintura completa apresenta a menor média nos quatro casos. A versão protegida conserva a inscrição do táxi em todos os níveis. A diferença média por canal em relação ao letreiro legível do GLB original caiu de 75,04 para 0,51 no nível principal, de 74,53 para 0,28 no intermediário e de 76,59 para 0,12 no leve. Esse recorte fixo de 38 × 20 pixels na diagonal traseira direita mede preservação do original. A verificação visual ainda mostra fragmentos escuros acima do letreiro, fora do recorte.

Os quatro pacotes foram preparados em cópias dos projetos. Os seis GLBs de cada pacote coincidiram com os arquivos de exportação correspondentes. O Godot confirmou as mesmas 33 poses dos originais em cada um dos 12 clipes. A comparação animada do táxi usa 24 quadros, com silhuetas idênticas entre as repinturas nas oito vistas do nível principal.

Reprodução após a geração dos controles de movimento com `python scripts/beta_detail_guard.py`, `python scripts/beta_detail_package.py` e `python scripts/beta_detail_preview.py`. As [medições do Godot](experimentos/detail-guard.json) registram erro de cor e desalinhamento na ordem das colunas da tabela. O [recorte](experimentos/detail-label.json) segue a mesma ordem. Os [relatórios dos pacotes](experimentos/detail-packages.json) incluem as duas configurações de câmera. As imagens ficam em `data/experiments/detail-guard/sign.png` e `data/experiments/detail-guard/comparison.gif`.

## Revisão das referências 51 e 52

A [arqueira e o tiranossauro](experimentos/beta-51-52.json) apresentaram manchas marrons nos membros. O arco perdeu definição e o clipe solicitado ficou ausente. O dinossauro apresentou um pescoço alongado e perda dos dedos nas patas. O lote original acumula 52 reprovações e 48 avaliações pendentes.

## Revisão das referências 53 e 54

O [navio e a mochila](experimentos/beta-53-54.json) apresentaram falhas de pintura na popa e na base da bolsa. A mochila perdeu a continuidade entre o rolo e o corpo nas duas vistas laterais. O navio perdeu detalhes do convés. Os dois casos foram reprovados.

## Pintura de superfícies vistas de raspão

O controle utiliza a reprojeção por vizinho mais próximo nos oito personagens e animais e a versão com proteção de traços nos quatro veículos. As comparações abrangem o GLB principal e oito vistas no Godot por modelo. As silhuetas permaneceram idênticas às dos GLBs de controle. Os resultados são ensaios de desenvolvimento fora da pontuação do lote congelado.

A [seleção de amostras por direção da superfície](experimentos/hidden-color.json) preservou os pontos observados e mudou apenas o preenchimento das lacunas. O erro médio de cor aumentou em 0,170 na vaca e 0,131 na zebra. O [consenso local](experimentos/angular.json) também inclui observações oblíquas com variação forte de cor nas superfícies superiores. Exige ao menos 24 amostras próximas com cores semelhantes e acordo de 65%. O erro médio caiu em três modelos e aumentou em nove.

As medições dos veículos foram refeitas com a máscara de seleção alinhada à inversão vertical do atlas após preencher as margens. O ensaio inicial usava a máscara antes da inversão e foi descartado.

A [variante restrita](experimentos/stroke-vote.json) usa o consenso apenas na vizinhança de traços repetidos dos veículos e exclui lacunas e regiões protegidas. Valores negativos indicam redução do erro absoluto médio por canal em relação ao controle.

| Veículo | Consenso local | Restrito aos traços | Maior variação por vista na versão restrita |
|---|---:|---:|---:|
| Táxi | +0,367 | −0,008 | +0,011 |
| Viatura | +0,241 | +0,002 | +0,069 |
| SUV | +0,029 | −0,015 | 0 |
| Ambulância | +0,072 | 0 | 0 |

Na diagonal traseira direita do táxi, o recorte manual acima das letras mede a proporção de pixels com média RGB inferior a 90. O controle apresentou 41,7%, o consenso 14,7% e a versão restrita 41,7%. A diferença média nas letras em relação ao GLB original foi 0,51, 1,10 e 0,96, respectivamente. A leitura regional evita interpretar uma melhora global como correção do letreiro. A posição do recorte é específica do diagnóstico e fica fora do algoritmo. As variantes permanecem experimentais.

Após os controles de proteção de traços, executar `python scripts/beta_hidden_color.py` e `python scripts/beta_stroke_vote.py`. Os relatórios usam `original` para o controle de repintura e `anchored` para a variante. Cada vetor contém erro RGB, desalinhamento de contorno, total de pixels de borda, bordas excedentes e ausentes. Os vetores `roof` e `label` seguem a ordem GLB original, controle, consenso e versão restrita. A comparação para celular fica em `data/experiments/hidden-color/stroke/phone.png`.

## Revisão da referência 55

A [caveira](experimentos/beta-55.json) manteve a silhueta. As órbitas aparecem duplicadas nas laterais e diagonais frontais. A nuca apresenta uma faixa marrom. O lote congelado acumula 11 reprovações por categoria e 45 avaliações pendentes. Mesmo com aprovação de todos os casos restantes, o máximo possível é 45 de 100.

## Revisão das referências 56 a 58

O [personagem de capuz e o tricerátops](experimentos/beta-56-57.json) apresentaram manchas marrons nos membros. O personagem perdeu a continuidade nos braços e o clipe solicitado. O [bote](experimentos/beta-58.json) apresentou faixas duplicadas e perda das aberturas. O lote original acumula 58 reprovações e 42 casos pendentes.

## Cobertura das câmeras e duplicação das órbitas

Os [metadados dos primeiros 57 modelos](experimentos/camera-usage.json) registram quatro câmeras na pintura inicial. O ajuste específico de pintura diagonal foi aplicado no nível principal de três modelos. A projeção regional também consulta as diagonais. Os dois mecanismos são independentes.

O [ensaio de repintura](experimentos/camera-vote.json) manteve a mesma malha e o mesmo atlas UV do GLB principal em oito modelos. Cada variante preservou a silhueta nas oito câmeras do Godot. As colunas de quatro e oito vistas usam a mesma projeção pelo melhor ângulo visível. A votação escolhe uma das cores observadas segundo o acordo entre câmeras com profundidade compatível. O filtro questiona marcas escuras quando outra câmera bem posicionada observa uma superfície mais clara. Valores menores indicam menor erro médio absoluto de cor por canal.

| Modelo | GLB original | 4 vistas | 8 vistas | Votação | Filtro |
|---|---:|---:|---:|---:|---:|
| Caveira | 18,61 | 16,44 | 16,29 | 16,23 | 16,30 |
| Fantasma | 31,15 | 20,56 | 21,03 | 20,91 | 20,86 |
| Ciclope | 18,64 | 14,84 | 15,00 | 15,20 | 15,61 |
| Humano | 27,27 | 24,13 | 23,62 | 24,46 | 24,25 |
| Zebra | 75,63 | 51,37 | 49,87 | 52,76 | 53,10 |
| Táxi | 42,81 | 33,11 | 32,58 | 30,84 | 32,10 |
| Mochila | 17,31 | 14,92 | 14,54 | 14,44 | 14,31 |
| Navio | 53,61 | 33,91 | 32,79 | 30,81 | 31,72 |

A inclusão das diagonais reduziu o erro de cor em seis modelos e o desalinhamento dos contornos em quatro. A comparação com o GLB original inclui diferenças de projeção e preenchimento. Apenas a comparação entre as colunas de quatro e oito vistas isola o efeito do número de câmeras.

Na caveira, a malha cinza mostrou uma cavidade por lado. A textura acrescentou uma segunda marca na diagonal. A [medição das faixas escuras](experimentos/skull-band.json) usa as linhas 315 a 399 de cada vista de 768 px. Conta sequências de pelo menos 12 pixels com média RGB inferior a 55 e alfa superior a 180 após fechamento horizontal de sete pixels. A mediana frontal passou de quatro faixas no original para três com o filtro. A referência contém duas. Nas diagonais, faixas adjacentes foram contadas como uma, embora a duplicação ainda seja visível. O filtro também removeu partes da pintura legítima. As variantes seguem fora da plataforma.

Reprodução com `python scripts/beta_camera_vote.py` após a revisão dos controles. As medições regionais seguem a ordem referência, original, quatro vistas, oito vistas, votação e filtro. Os vetores globais registram erro RGB, desalinhamento, total de bordas, excedentes e ausentes. Comparações locais em `data/experiments/camera-vote/detail.png` e `data/experiments/camera-vote/all.png`.

## Revisão das referências 59 e 60

A [bússola e a criatura em forma de árvore](experimentos/beta-59-60.json) apresentaram lacunas de pintura. Na bússola, o anel e a base perderam cor, embora a agulha permaneça legível. A árvore apresentou manchas nos galhos e traços repetidos na boca. O lote congelado acumula 12 reprovações por categoria e 40 avaliações pendentes.

## Pintura limitada pelo relevo das órbitas

O ensaio procura duas marcas escuras simétricas na frente e mede a distância entre a superfície e a envoltória convexa da malha. A região conectada ao centro do rebaixo recebe a cor da órbita. Amostras vizinhas da superfície externa substituem traços escuros que ficaram fora dessa região. A intervenção exige suporte dos dois lados. A variante suave gradua a transição pela profundidade. O método foi desenvolvido a partir da caveira e permanece experimental.

Na [comparação de oito modelos](experimentos/recess.json), aplicar a delimitação rígida depois de repintar com oito vistas aumentou o erro de cor da caveira de 16,29 para 17,04. A seleção confundiu inicialmente os cascos da zebra com olhos. O limite vertical e a verificação do relevo passaram a excluir esse caso. Os ensaios de três níveis usam como base a textura original de cada arquivo.

| Nível da caveira | Erro RGB original | Limite rígido | Limite suave | Desalinhamento original → suave |
|---|---:|---:|---:|---:|
| Principal | 18,61 | 17,34 | 17,36 | 78,01% → 82,05% |
| Intermediário | 18,62 | 17,33 | 17,34 | 76,48% → 80,77% |
| Leve | 18,65 | 17,35 | 17,36 | 76,36% → 81,21% |

Os relatórios de [limite rígido](experimentos/recess-lod.json) e [limite suave](experimentos/recess-feather.json) cobrem os mesmos 59 modelos em três níveis. Cada variante modificou somente os três arquivos da caveira. Nos demais 174, as texturas permaneceram idênticas em memória. A comparação no Godot abrangeu os arquivos modificados, com oito vistas por nível e silhuetas idênticas às originais. A média de erro de cor diminuiu em 21 vistas e permaneceu igual nas três traseiras.

A mediana das faixas escuras na frente caiu de quatro para duas nos três níveis. Nas duas diagonais frontais, o limite suave reduziu a mediana de duas para uma. Os dois perfis mantiveram uma. A contagem coincide com a referência nas 15 leituras, mas a órbita ainda aparece estreita no perfil. Persistem emendas nas têmporas, lacunas na nuca e nos dentes e aumento do desalinhamento de contornos. Um único exemplo positivo não comprova generalização. A pintura padrão e os resultados do lote independente permanecem inalterados.

Após os testes de cobertura das câmeras, executar `python scripts/beta_recess.py`, `python scripts/beta_recess_lod.py` e `python scripts/beta_recess_lod.py --feather`. Os vetores de faixas seguem a ordem referência, original e correção nas vistas 0, 1, 2, 6 e 7. O comparativo para celular fica em `data/experiments/recess/feather/cutemonsters__Skull.png`.

## Revisão das referências 61 e 62

O [guerreiro e o velociraptor](experimentos/beta-61-62.json) apresentam pintura incompleta nos membros e na cabeça. O guerreiro também perdeu o clipe solicitado. O velociraptor apresenta alongamento das patas dianteiras e perda de definição nas garras.

## Alinhamento das órbitas por correspondências

O [ensaio de geometria](experimentos/orbit-fit.json) comparou um deslocamento vertical com uma segunda variante que também ajusta a altura da região. Os vetores registram sobreposição da silhueta, erro RGB e desalinhamento de contornos. A alteração foi aplicada em cópias estáticas com os mesmos índices, UVs e textura. O ensaio utilizou renders de referência para calcular o deslocamento e constitui um diagnóstico de desenvolvimento.

Na caveira com transição suave, o ajuste de altura e escala reduziu o erro RGB de 17,36 para 16,90 no nível principal, com queda da sobreposição da silhueta de 94,99% para 94,24%. No nível leve, as vistas não concordaram sobre o deslocamento. Na repintura do morcego, as duas marcas do olho se moveram juntas e o desalinhamento aumentou de 47,62% para 49,45%. O fantasma repintado passou de 21,03 para 20,65 de erro RGB com sobreposição de 91,53%. A variação de resultados entre níveis impede o uso automático desse ajuste.

## Seleção de uma referência por olho

A [comparação inicial](experimentos/eye-owner.json) localizou um par de regiões escuras na frente, conferiu as duas diagonais e estimou a profundidade pela posição horizontal. O método testa uma fonte frontal, uma diagonal por lado e uma diagonal com área ampliada. Os recortes diagonais melhoraram nas cinco criaturas com correspondências. O ensaio usa as mesmas vistas para pintar e medir. Os erros dos recortes superestimam a fidelidade em imagens de clientes. A avaliação da prancha recortada é independente desse ajuste de câmera.

### Validação a partir da prancha

O [ensaio com recortes da entrada](experimentos/eye-sheet.json) estima a câmera de cada vista usando as dimensões projetadas da malha e o retângulo ocupado pelo recorte. As texturas são calculadas a partir das vistas frontal e diagonais da prancha. Os renders de referência que originaram a prancha servem à avaliação. Os 62 modelos pertencem ao conjunto de desenvolvimento após a inspeção do lote congelado.

O detector encontrou pares de olhos com correspondência em cinco dos 62 modelos nos três níveis de detalhe. Nos outros 57 casos, não produziu propostas. Foram comparadas três alternativas. A primeira amplia a área de projeção da diagonal. A segunda combina cores da frente e da diagonal pela orientação da superfície. A terceira usa coordenadas da frente para reposicionar a amostragem da diagonal. Os 45 candidatos foram comparados com os controles nas oito câmeras do Godot com silhuetas idênticas.

Erro absoluto médio de cor nos [recortes faciais](experimentos/eye-checks.json) dos três níveis. Cada nível inclui os dois olhos na frente e um olho em cada diagonal frontal.

| Modelo | Original | Diagonal ampliada | Cores combinadas | Coordenadas ajustadas |
|---|---:|---:|---:|---:|
| Alienígena | 26,25 | 13,86 | 13,13 | 14,15 |
| Morcego | 23,95 | 16,37 | 15,23 | 16,47 |
| Fantasma | 48,56 | 30,76 | 29,76 | 32,58 |
| Cogumelo | 22,02 | 18,69 | 18,00 | 20,03 |
| Caveira | 22,57 | 17,19 | 16,38 | 17,78 |

A triagem experimental exige redução média de erro RGB e desalinhamento, tanto nos recortes quanto nas vistas completas. Cada vista aceita aumento máximo de 0,05 de erro RGB e 0,006 de desalinhamento. Nos recortes, os limites são 0,25 e 0,006. A mesma variante precisa passar nos três níveis. Somente o fantasma com cores combinadas passou na triagem. A revisão visual revelou uma emenda no olho do fantasma e reflexos repetidos no morcego. A variante de coordenadas ajustadas reduziu a duplicação visível na diagonal, mas manteve assimetrias e falhas de contorno. Nenhuma variante entrou no fluxo automático. A revisão deve incluir a continuidade dos reflexos e as transições entre a íris e a superfície vizinha.

Reprodução após os controles de repintura e relevo com `python scripts/beta_orbit_fit.py`, `python scripts/beta_eye_owner.py`, `python scripts/beta_eye_sheet.py` e `python scripts/beta_eye_checks.py`. Os recortes da diagonal com ajuste de coordenadas ficam em `data/experiments/recess/sheet/detail.png`, os de combinação de cores em `blend.png` e as vistas completas em `phone.png` na mesma pasta.

## Revisão das referências 63 e 64

O [veleiro e o galão](experimentos/beta-63-64.json) apresentaram lacunas nas velas, na alça e na tampa. O veleiro também perdeu bandeiras e trechos finos da estrutura. O lote original acumula 64 reprovações e 36 casos pendentes.

## Revisão das referências 65 e 66

O [dragão amarelo e o mago](experimentos/beta-65-66.json) apresentaram lacunas nas extremidades. No dragão, as manchas apareceram sob as asas e junto aos chifres. O mago ficou sem a animação solicitada.

O [levantamento das primeiras 68 avaliações](experimentos/review-counts.json) contabiliza cada critério uma vez por modelo, mesmo quando falha em várias vistas. Houve 68 reprovações de pintura, 67 de detalhes, 32 de forma e uma de orientação ou escala. Dos 22 modelos com movimento solicitado, 18 ficaram sem clipe e outros dois reprovaram na avaliação do movimento. A luminária foi o único caso com reprovação exclusiva de pintura. O comando `python scripts/beta_breakdown.py` verifica a correspondência dos identificadores, assinaturas e critérios nas revisões versionadas antes de totalizar os resultados.

## Reflexos e emendas internas nos olhos

A [verificação de continuidade](experimentos/eye-integrity.json) compara quatro recortes por nível, dois frontais e dois diagonais, em cinco modelos e três níveis de detalhe. A análise normaliza o tamanho dos olhos, conta brilhos principais cercados por uma região escura e identifica bordas contínuas no interior da íris sem correspondência na referência. Reflexos secundários pequenos ficam fora da contagem. Uma marca principal ausente, uma extra, uma borda suspeita com extensão de pelo menos 30 pixels no recorte normalizado ou uma região central sem cobertura impedem a seleção.

A versão que combina cores de duas vistas passou na triagem anterior do fantasma nos três níveis. A nova verificação bloqueou os três. A diagonal do morcego apresentou dois brilhos principais onde a referência contém um. Na mesma vista do fantasma, a linha interna chegou a 52 pixels. Os dois casos foram identificados e corrigidos no recorte do nível principal ao usar uma única fonte de cor com reposicionamento parcial pelas coordenadas frontais. A técnica ainda apresenta falhas em outras vistas.

| Alternativa | Recortes sem alerta entre 60 | Níveis aprovados após todas as verificações entre 15 |
|---|---:|---:|
| Original | 15 | Controle |
| Diagonal ampliada | 39 | 0 |
| Combinação de cores | 36 | 0 |
| Coordenadas ajustadas | 42 | 2 |
| Fonte única com ajuste parcial | 42 | 0 |
| Fonte única com proteção traseira | 14 | 0 |

A proteção traseira estima a visibilidade das amostras de superfície nas três câmeras posteriores. A restrição manteve parte da pintura defeituosa dentro dos olhos. Nenhuma variante passou nos três níveis do mesmo personagem. A verificação é experimental e pode confundir um deslocamento do olho com uma emenda. A identificação dos problemas conhecidos faz parte do desenvolvimento. Ainda falta validar essa detecção em outros personagens.

Reprodução após o ensaio de pranchas com `python scripts/beta_eye_single.py`, `python scripts/beta_eye_single.py --bounded` e `python scripts/beta_eye_integrity.py`. O comparativo do nível principal fica em `data/experiments/recess/sheet/single/phone.png`.

## Recuperação por paleta de um material

O [ensaio das primeiras 66 referências](experimentos/palette-line.json) usa as oito vistas para detectar uma família de tons neutros ou frios. O método verifica se a cor marrom de preenchimento está ausente na referência e considera somente pontos que se aproximam da mistura entre essa cor e a mediana do material. A máscara exige uma lacuna registrada e exclui pintura observada ou protegida. Dez modelos atenderam às condições. Os outros 56 ficaram fora da intervenção.

O erro RGB diminuiu nas 240 comparações com o GLB original, incluindo três níveis e oito vistas por modelo. Nenhum modelo passou nos limites de contorno e cor em todos os níveis. A versão com máscara protegida reproduziu as mesmas 30 texturas desse grupo. No teste adicional com o golfinho, a máscara evitou alterações em um ponto observado de cada nível menor.

A [comparação com a alternativa do estúdio](experimentos/palette-control.json) usa a variante ancorada selecionada pelo fluxo privado para as nove malhas. As médias cobrem 24 vistas por modelo. A comparação avalia os GLBs estáticos. A coluna de contornos mede a fração de desalinhamento.

| Modelo | RGB estúdio | RGB paleta | Contornos estúdio | Contornos paleta |
|---|---:|---:|---:|---:|
| Luminária | 37,71 | 37,37 | 28,00% | 31,42% |
| Mago | 29,30 | 29,40 | 40,64% | 41,13% |
| Golfinho | 26,05 | 26,06 | 61,08% | 61,70% |

O preenchimento ancorado preservou melhor os contornos nos três casos. A mediana uniforme reduz variações de tom que ajudam a distinguir as faces. A alternativa do estúdio permanece inalterada. Executar `python scripts/beta_palette_line.py` e `python scripts/beta_palette_control.py`. A comparação fica em `data/experiments/palette-line/controls/phone.png`.

## Revisão das referências 67 e 68

O [golfinho e o barco viking](experimentos/beta-67-68.json) apresentaram falhas nas nadadeiras e na vela, respectivamente. O barco também apresentou remos sobrepostos e perda de detalhes esculpidos. O lote original acumula 68 reprovações e 32 casos pendentes. Os resultados de repintura posteriores ficam fora dessa contagem.

## Giro gradual do pescoço

A regra original de reconhecimento de cabeça exige chapéu em três vistas e altura superior a 1,5 vez a maior dimensão horizontal. Os 14 humanos avaliados têm braços abertos e nenhum recebeu animação na rodada original. O detector privado de pose em T encontra sete deles. O [ensaio de giro contínuo](experimentos/soft-neck.json) encontrou mais três entre as primeiras 69 saídas. A seleção exige cabeça em seis vistas, braços aproximadamente nivelados, perfil de ombros e seção central compatível. A influência da cabeça cresce gradualmente acima dos ombros, sem corte na malha. O arquivo animado preserva o bloco binário original.

| Personagem | Giro para cada lado | Maior variação de comprimento de aresta nos extremos |
|---|---:|---:|
| Monge | 6° | 8,45% |
| Arqueira | 6° | 10,61% |
| Mago | 4° | 9,01% |

O limite experimental de 12% reduziu o giro do mago. O Godot verificou 33 poses em cada um dos nove clipes, incluindo o retorno ao repouso. No nível principal, a troca da textura original pela paleta experimental preservou o canal alfa em 576 comparações (3 personagens × 8 vistas × 24 instantes). Persistem transições visíveis no cabelo e no colar. A validação de movimento não mede fidelidade da pintura nem exclui colisões internas. O método permanece em ensaio local.

A reprodução usa os arquivos originais e as variantes de `scripts/beta_palette_line.py`. Executar `python scripts/beta_soft_neck.py` e `python scripts/beta_soft_preview.py` em sequência. O GIF fica em `data/experiments/soft-neck/phone.gif`.

## Revisão de 70 referências

A [frigideira e o Yeti](experimentos/beta-69-70.json) apresentam manchas marrons na base. Os olhos do Yeti perdem continuidade nos perfis. Das 70 saídas originais, 70 reprovaram em pintura, 69 em detalhes e 33 em forma. As falhas se sobrepõem. Cada categoria soma 14 avaliações. Restam 30 referências. O resultado máximo possível desta rodada é 30%, abaixo da meta de 85%. Uma nova medição independente exigirá referências inéditas após o refinamento.

## Resíduos de pintura nas regiões ocultas

O amostrador multivista atribui RGB (165, 107, 56) aos pontos sem observação. Na frigideira, a difusão com apoio das referências deixou 10.968 desses pontos na superfície do nível principal. A proposta local reduziu esse número para 5.241. A contagem exclui margens da textura e não representa área visível. No Yeti a difusão já havia eliminado o valor exato na superfície. Os olhos fragmentados e a emenda lateral continuam visíveis.

O ensaio usa os 12 vizinhos espaciais mais próximos da mesma peça identificada. Exige concordância de cor, proximidade e orientação compatível. Quando a malha não contém identificadores de peça, toda a superfície compartilha o mesmo grupo. O segundo filtro veta alterações se alguma das oito vistas contiver cor próxima da original ou da pintura do estúdio. A nova cor precisa aparecer em duas vistas. Esta confirmação de paleta não comprova correspondência espacial.

Variação média do erro absoluto de cor em relação ao preenchimento do estúdio, em unidades RGB de 0 a 255. Valores negativos indicam melhora. Cada modelo tem três níveis e oito vistas. A versão protegida do táxi manteve o arquivo de controle sem nova renderização.

| Modelo | Vizinhança local | Com proteção de paleta |
|---|---:|---:|
| Frigideira | +0,001507 | −0,000781 |
| Yeti | −0,000375 | −0,000375 |
| Monge | −0,250422 | −0,250422 |
| Golfinho | 0 | 0 |
| Táxi | −0,104273 | 0 |

No táxi o ganho médio ocultava piora de 0,12596 em uma vista, acima do limite de 0,05. A proteção vetou a troca nos três níveis. No monge o desalinhamento de contorno cresceu 0,006498 em uma vista, acima de 0,006. A proposta segue experimental. As imagens inferiores servem para inspecionar regiões ocultas, sem referência direta para aferir a fidelidade das cores. O maior ganho visual nas imagens vem do preenchimento anterior do estúdio.

Reprodução em sequência com `python scripts/beta_residual.py` e `python scripts/beta_residual_guard.py`. Os painéis locais ficam em `data/experiments/residual/poles/phone.png` e `data/experiments/residual/guard/phone.png`. [Medições locais](experimentos/residual.json) e [controle de paleta](experimentos/residual-guard.json).

O [cavaleiro](experimentos/beta-71-71.json) apresentou falhas na cabeça e nas pernas e não recebeu o clipe solicitado. A [arraia](experimentos/beta-72-72.json) apresentou manchas na cauda e na parte inferior. A rodada original acumula 72 reprovações em 72 avaliações, com 28 pendentes.

## Folga entre o chassi e o piso

O recorte cilíndrico das rodas deixou fragmentos na parte fixa, próximos ao solo. O ensaio estima a altura livre pelas duas laterais da referência e pelo trecho central da malha entre os eixos. A primeira variante corta a parte fixa abaixo de um plano limitado por essas medidas. O corte fecha a base com uma amostra escura do atlas e rejeita perda excessiva de volume, fragmentação ou presença de outras peças baixas fora das regiões das rodas. A segunda variante troca apenas a amostra de textura das faces inteiramente abaixo do limite nas regiões dos pneus. As duas usam como controle o pacote com banda de rodagem separada.

O Godot verificou as mesmas 33 poses por clipe em três níveis por veículo nas duas variantes. A avaliação visual considera o nível principal, 24 instantes e oito vistas. A imagem da referência é escalada e centralizada uma vez por câmera usando a silhueta do controle no primeiro quadro. O erro médio absoluto por canal RGB usa os pontos opacos comuns aos três modelos e à referência nos 20% inferiores da altura do controle. A comparação com uma referência estática não isola a rotação das estampas.

| Modelo | Erro anterior | Recorte | Pintura | Sobreposição anterior | Após recorte |
|---|---:|---:|---:|---:|---:|
| Táxi | 38,10 | 38,75 | 38,67 | 88,05% | 88,03% |
| Gato | 56,36 | 55,32 | 55,33 | 89,15% | 89,26% |
| Capivara | 40,67 | 39,34 | 39,46 | 88,60% | 88,76% |
| Viatura | 39,98 | 39,12 | 39,49 | 88,67% | 88,71% |

A pintura preservou o canal alfa nas 768 comparações. Na capivara reduziu o erro em 144 de 192 comparações, sem aumento nas demais. A melhora média do gato e da viatura inclui pequenas perdas pontuais. O táxi teve aumento médio de erro com as duas variantes e ainda apresenta amarelo na roda dianteira. O recorte alterou a silhueta e apresentou perdas pontuais nos quatro casos. Nenhuma variante é aplicada automaticamente.

Executar `python scripts/beta_clearance.py`, `python scripts/beta_clearance.py --paint` e `python scripts/beta_floor_compare.py` após o ensaio da banda de rodagem. O GIF local fica em `data/experiments/clearance/compare.gif`. Medições do [recorte](experimentos/clearance.json), da [pintura](experimentos/clearance-paint.json) e da [cor na base](experimentos/floor-compare.json).

A [nave e o botijão](experimentos/beta-73-74.json) apresentaram áreas marrons. A abertura frontal da nave ficou fechada e a alça do botijão perdeu definição. A rodada original acumula 74 avaliações, todas reprovadas em pintura.

## Proporções da carroceria com rodas articuladas

A análise das oito silhuetas apontou excesso de largura na frente e de altura nos perfis do táxi e da viatura. O ajuste estima a escala transversal e a altura da parte acima das rodas. A largura também afeta a espessura dos pneus. O círculo de rotação, a altura do eixo e a distância longitudinal entre os eixos permanecem intactos. As matrizes de repouso e os pivôs acompanham as novas posições. As texturas são as mesmas do controle com banda separada.

A [primeira aplicação](experimentos/chassis-fit.json) aumentou o erro médio global de cor do gato de 52,44 para 55,79 e da capivara de 48,56 para 52,08 apesar da melhora média das silhuetas. O filtro da etapa seguinte descartou ambos por piora da razão entre largura e altura em pelo menos uma vista. A [comparação dos três níveis](experimentos/chassis-levels.json) revelou perdas mesmo ao reduzir os dois ajustes pela metade.

A [busca de intensidades](experimentos/chassis-search.json) combinou 50%, 75% e 100% de cada ajuste. O nível principal em repouso definiu a seleção pela menor diferença global de cor entre as opções sem piora de silhueta, cor geral ou cor na base nas oito vistas. O táxi usou 100% da correção de largura e 75% da correção de altura. A viatura usou 100% e 50%. Em repouso a viatura passou nos dois níveis restantes. A base do táxi piorou de frente no nível mais leve.

### Comparação durante a rotação

O Godot conferiu 33 poses por nível, com as mesmas rotações e os pivôs transformados. O [teste de movimento](experimentos/chassis-motion.json) compara 24 instantes, oito vistas e três níveis por veículo. O enquadramento de cada modelo é normalizado em repouso pela maior dimensão da silhueta e mantido durante o ciclo. O erro absoluto RGB usa pixels opacos comuns à referência estática e às duas versões, inclusive no recorte dos 20% inferiores da referência. A sobreposição usa interseção sobre união. O novo enquadramento e a região de análise diferem do ensaio de folga do chassi.

| Modelo | Sobreposição | Erro global | Erro na base | Sem perda nas três medidas |
|---|---:|---:|---:|---:|
| Táxi | 87,88% → 91,36% | 31,28 → 28,10 | 37,79 → 30,72 | 559/576 |
| Viatura | 88,81% → 91,65% | 31,08 → 28,01 | 35,84 → 28,81 | 549/576 |

A silhueta e o erro global melhoraram em todas as comparações. A base apresentou perdas em 44 delas, com máximo de 1,56 ponto RGB. Persistem falhas de material nos pneus dianteiros e de legibilidade do letreiro. Os quatro controles já participaram de outros estudos. A seleção continua experimental e os resultados não substituem a avaliação independente.

A reprodução parte dos pacotes do ensaio de banda separada. Executar em sequência os scripts Python `scripts/beta_chassis_fit.py`, `scripts/beta_chassis_review.py`, `scripts/beta_chassis_levels.py`, `scripts/beta_chassis_search.py` e `scripts/beta_chassis_motion.py`. O GIF local fica em `data/experiments/chassis-fit/search/motion/phone.gif`.

Na rodada original, o [esqueleto e o personagem mecânico](experimentos/beta-75-76.json) apresentam falhas nos membros e manchas na cabeça. O personagem mecânico ficou sem o clipe solicitado. O [tubarão](experimentos/beta-77-77.json) perdeu altura e apresenta manchas nas nadadeiras. Foram avaliadas 77 saídas, todas reprovadas em pintura.

## Material independente nas faces dos pneus

A variante móvel separa os triângulos da banda externa e da face interna em uma segunda superfície por roda. A cor vem da amostragem dos pneus nas laterais opostas. Os triângulos que tocam o centro externo mantêm a textura. Nas rodas com poucos pontos centrais a seleção da parte interna é mais restrita. Uma segunda variante também trata triângulos fixos inteiramente dentro da região de uma roda, abaixo da soleira central. O método aumenta a quantidade de superfícies renderizadas. O custo em celular físico permanece sem medição.

Os controles são os clipes com proporções ajustadas do táxi e da viatura e os clipes com banda separada do gato e da capivara. Cada variante preservou o bloco binário original, as 33 poses por nível no Godot e a transparência em 2.304 comparações de imagem (quatro veículos, três níveis, oito câmeras e 24 instantes). O teste de cor usa a mesma região inferior e a mesma interseção de pixels do ensaio de proporções. O movimento dos pneus é comparado com referências estáticas.

| Veículo | Erro anterior na base | Só rodas | Rodas e base | Decisão experimental |
|---|---:|---:|---:|---|
| Táxi | 30,72 | 30,16 | 30,96 | Manter |
| Gato | 54,06 | 54,14 | 53,47 | Manter |
| Capivara | 38,97 | 38,85 | 37,87 | Manter |
| Viatura | 28,81 | 27,51 | 26,62 | Rodas e base |

A seleção rejeita qualquer aumento do erro global ou inferior em um quadro de qualquer nível em relação ao controle imediato. A viatura foi o único caso sem perda. Entre as duas variantes válidas, prevaleceu a de maior redução mínima no erro médio da base entre os níveis. No táxi a variante móvel recuperou duas comparações e perdeu oito. Na viatura a móvel recuperou dez e a combinada recuperou 17, ambas sem novas perdas. As 44 falhas originais em 1.152 comparações do táxi e da viatura caem para 27 com a escolha por veículo. Restam 17 no táxi e dez na viatura. A aprovação neste ensaio não representa aprovação visual do modelo integral nem distribuição do recurso no estúdio.

Reprodução após a comparação de proporções com `python scripts/beta_tire_surface.py` e `python scripts/beta_tire_audit.py`. Repetir ambos com `--fixed` e executar `python scripts/beta_tire_phone.py`. O GIF fica em `data/experiments/tire-surface/comparison.gif`. Medições da [banda móvel](experimentos/tire-surface.json), do [tratamento combinado](experimentos/tire-fixed.json) e da [decisão](experimentos/tire-decision.json).

Na rodada original, a [segunda nave e o rádio](experimentos/beta-78-79.json) apresentaram pintura marrom na fuselagem e na antena, respectivamente. A revisão soma 79 reprovações em pintura e 21 casos pendentes.

## Pintura seletiva por vista

O estúdio privado avalia uma alternativa quando o preenchimento por difusão com apoio das referências fica fora dos limites em algum nível. A análise identifica câmeras com aumento do erro de cor, piora de contornos superior a 0,001 ou piora da razão de nitidez superior a 0,002. As regiões visíveis nessas câmeras são projetadas nas coordenadas da textura. A proteção inclui os quatro pontos de interpolação e margens de 2, 6 ou 14 pixels. As áreas protegidas conservam a pintura original. A escolha usa os limites de qualidade já aplicados pelo estúdio e a comparação permanece opcional.

Entre nove controles, um já passou pelo preenchimento anterior e três alternativas seletivas passaram nos três níveis pelo avaliador interno. A inspeção da vaca mostrou manchas nas pernas com menos da metade das alterações preservadas. A entrega exige ao menos 50% dos pontos de textura modificados pelo preenchimento em cada nível. Esse limite foi escolhido após a inspeção e precisa de validação independente. Apenas o personagem de manga comprida e a estante receberam a opção. A criação de cópias temporárias confirmou que os seis GLBs dos pacotes seletivos eram idênticos aos renderizados e que os pacotes originais e preenchidos permaneceram intactos.

O Godot usa uma segunda medição de contornos nas imagens renderizadas, diferente da análise interna. As médias cobrem oito vistas e três níveis. Valores menores indicam menor erro.

| Modelo | Erro de cor original / preenchido / seletivo | Contornos desalinhados original / preenchido / seletivo |
|---|---|---|
| Manga comprida | 20,96 / 18,88 / 19,71 | 49,25% / 50,58% / 49,74% |
| Estante | 33,99 / 29,81 / 31,45 | 51,79% / 55,33% / 47,97% |
| Vaca | 52,30 / 48,87 / 52,28 | 65,57% / 63,18% / 65,48% |

Na estante a versão seletiva reduziu o erro de cor e o desalinhamento médios em relação à original. No personagem o desalinhamento médio ainda excede o original. A análise não certifica todos os ângulos. O estúdio conserva a abertura na pintura original e informa as vistas com proteção em pelo menos um nível.

Reprodução com os controles de `paint-packs` e os scripts `scripts/beta_paint_veto.py` e `scripts/beta_veto_packages.py`, nesta ordem. [Medições por nível](experimentos/paint-veto.json) e [disponibilidade dos pacotes](experimentos/veto-packages.json). Painel local em `data/experiments/paint-veto/phone.png`. O alienígena no painel repete o preenchimento já aprovado como controle.

Na rodada original, a [criatura verde e o bárbaro](experimentos/beta-80-81.json) apresentaram contornos oculares fragmentados e manchas na cabeça. O bárbaro ficou sem animação. Foram avaliadas 81 referências, com 81 reprovações em pintura.

A [baleia](experimentos/beta-82-82.json) preservou a cauda e a barbatana dorsal. Faixas marrons no dorso e nas nadadeiras e alterações de forma nas diagonais traseiras impediram a aprovação. Na geração original, 82 de 100 referências avaliadas, com 82 falhas de pintura, 80 de detalhes e 39 de forma. Os critérios podem falhar simultaneamente.

### Transporte de cor pela superfície

O ensaio compara o GLB principal original, a difusão com amostras confirmadas e o transporte sem média de cores. O transporte escolhe uma face observada pelo caminho mais curto na malha, com custo maior em dobras. Na face escolhida usa o ponto observado mais próximo. A busca respeita os identificadores de peça existentes e evita componentes desconectados. A ausência de identificadores ainda permite atravessar uma fronteira de material na mesma peça.

Médias das oito câmeras do Godot. Cada célula apresenta o erro absoluto RGB e o percentual de desacordo dos contornos. Valores menores indicam maior aproximação da referência.

| Modelo | Original | Difusão | Transporte |
|---|---|---|---|
| Baleia | 28,05 / 58,45% | 26,97 / 61,77% | 27,16 / 62,09% |
| Tubarão | 31,01 / 56,15% | 29,39 / 56,32% | 29,36 / 56,28% |
| Nave 2 | 42,83 / 42,42% | 37,85 / 41,08% | 36,83 / 41,83% |
| Rádio | 19,97 / 67,76% | 19,01 / 69,97% | 19,06 / 70,50% |
| Criatura verde | 36,86 / 78,20% | 35,64 / 79,05% | 35,77 / 79,91% |
| Bárbaro | 31,24 / 36,04% | 30,64 / 34,43% | 30,46 / 34,26% |

Os dois métodos preencheram todas as lacunas de marrom exato identificadas na superfície desses seis controles. Persistem falhas em contornos, rostos e áreas já projetadas. O transporte segue experimental, desligado no estúdio. A medição cobre apenas o nível principal. Reprodução com python scripts/beta_surface_owner.py e [medições por vista](experimentos/surface-owner.json). Painel local em data/experiments/surface-owner/phone.png.

Na rodada original, a [nave 3](experimentos/beta-83-83.json) apresentou orientação invertida e grandes áreas marrons. O extremo estreito da fuselagem ocupa 0,14 de largura próximo de −Z e aparece à direita no perfil esquerdo. A câmera frontal está em +Z. Até a avaliação 83, todos os modelos reprovaram em pintura, 81 em detalhes, 39 em forma e dois em orientação ou escala.

### Orientação do volume sem pintura

O estúdio conserva o aviso da malha final e acrescenta uma segunda leitura da prévia cinza para novas gerações com oito vistas. A prévia representa o volume anterior à pintura. A leitura ocorre depois da exportação e preserva o GLB original. Cada máscara é centralizada e redimensionada sem alterar sua proporção. A sobreposição compara a ordem da prancha com a hipótese de giro de 180° em torno da vertical.

A regra por pares requer melhora nos dois perfis e na soma de cada par de diagonais opostas. A regra complementar exige melhora de mais de 0,5 ponto em pelo menos seis vistas, ganho médio superior a três pontos e ganho médio superior a um ponto nos perfis, nas vistas principais e nas diagonais, calculado por grupo. Ambas vetam perdas de cinco pontos ou mais em qualquer vista.

Nos [83 volumes de desenvolvimento](experimentos/orientation-guard.json), a nova leitura sinalizou a ambulância e a nave 3. O aviso anterior da malha final identificava a ambulância e deixava passar a nave. No teste de [inversão simulada](experimentos/reverse-sensitivity.json), a troca das colunas de sobreposição dos 81 controles com orientação aprovada produziu 19 alertas por pares e 51 com as duas regras combinadas. Não ocorreram alertas novos nos 81 controles em sua ordem original. A simulação reutiliza as mesmas projeções. A geometria simétrica pode tornar a direção indistinguível. Os limites foram ajustados com o lote de desenvolvimento.

| Comparação no Godot | Original | Repintura | Giro e repintura |
|---|---|---|---|
| Nave 3 · sobreposição | 44,10% | 44,10% | 68,04% |
| Nave 3 · erro RGB | 69,62 | 38,87 | 37,81 |
| Ambulância · sobreposição | 75,83% | 75,83% | 86,96% |
| Ambulância · erro RGB | 46,04 | 31,46 | 31,09 |

O giro do GLB principal melhorou a silhueta em oito vistas da nave e sete da ambulância. A frente da ambulância perdeu 3,04 pontos. As áreas usadas na comparação de cor variam com a interseção das silhuetas. A maior parte do ganho de cor veio da repintura. O ensaio preserva os arquivos originais. Reprodução com os scripts beta_orientation_guard.py e beta_reverse_sensitivity.py.

A [barraca](experimentos/beta-84-84.json) perdeu parte da base e apresentou manchas nas cordas. O [robô](experimentos/beta-85-85.json) preservou a proporção geral e apresentou falhas nas antenas e nos pés. São 85 avaliações na rodada original, 17 por categoria. Os critérios registraram 85 falhas de pintura, 83 de detalhes, 40 de forma e duas de orientação ou escala.

### Reexportação da nave com o mestre girado

O teste com scripts/beta_paired_export.py gira uma cópia do mestre antes de reconstruir a pintura, os níveis de detalhe e a colisão. O Godot compara a referência com as duas exportações, usando a interseção comum das três silhuetas para medir cor e contornos. Essa área difere da utilizada na comparação anterior. [Resultados das 24 comparações](experimentos/paired-export.json).

| Triângulos | Sobreposição original e após giro | Erro RGB original e após giro | Desacordo de contornos original e após giro |
|---|---|---|---|
| 12.000 | 44,10% → 68,03% | 69,65 → 49,64 | 53,41% → 43,52% |
| 6.000 | 44,11% → 68,05% | 68,91 → 49,53 | 53,59% → 43,31% |
| 3.000 | 44,11% → 68,10% | 67,99 → 49,49 | 53,77% → 42,01% |

O giro melhorou a sobreposição e os contornos em todas as comparações. O erro RGB aumentou em uma delas, em 1,28. O teto e a traseira ainda apresentam manchas marrons. A intervenção permanece experimental.

O [cavaleiro](experimentos/beta-86-86.json) apresentou repetição dos olhos, manchas no elmo e ausência do clipe solicitado. Na rodada original há 86 reprovações de pintura, 84 de detalhes, 40 de forma e duas de orientação ou escala. As 86 configurações usam quatro vistas na projeção inicial da textura. As diagonais participam das verificações e dos ajustes regionais. A avaliação compara as oito câmeras.

### Quatro e oito câmeras de pintura

O ensaio mantém os vértices, índices, coordenadas UV e dimensões da textura de seis GLBs principais. A primeira comparação isola a projeção inicial com o amostrador da plataforma. As quatro câmeras em perspectiva são recuperadas dos parâmetros da geração e as diagonais são ajustadas na malha simplificada. A segunda comparação usa câmeras paralelas com elevação fixa e alinhamento pela silhueta. Esse ângulo é conhecido para as pranchas sintéticas e pode divergir em desenhos livres. O teste avalia texturas sobre malhas exportadas, sem repetir a reconstrução neural ou as etapas posteriores de refinamento facial.

| Estratégia | Erro RGB médio | Desacordo de contornos | Vistas com melhora de cor e de contornos, contadas separadamente |
|---|---|---|---|
| Perspectiva com 4 → 8 vistas | 31,90 → 30,64 | 56,81% → 55,78% | 31 e 32 de 48 |
| Paralela com 4 → 8 vistas | 26,88 → 25,53 | 50,02% → 49,28% | 36 e 30 de 48 |
| Exportação → preenchimento limitado às lacunas pelas diagonais | 31,66 → 30,55 | 56,50% → 56,32% | 45 e 21 de 48 |
| Exportação → paralela com 8 vistas e difusão | 31,66 → 25,32 | 56,50% → 49,29% | 47 e 35 de 48 |

As oito vistas em perspectiva reduziram as lacunas de 1.023.571 para 796.768 amostras de superfície. A troca de câmeras também fragmentou as guelras do tubarão. Na projeção paralela com difusão houve perda média de contornos na baleia e na criatura verde. A difusão estima cores dentro de faces conectadas com o mesmo identificador de peça, sem garantia de continuidade entre materiais. O método segue em teste.

Reprodução com python scripts/beta_eight_projection.py para [perspectiva e lacunas](experimentos/eight-projection.json) e com a opção --parallel para [projeção paralela e difusão](experimentos/parallel-projection.json). As contagens de lacunas correspondem à amostragem no GLB já exportado. As imagens de comparação permanecem locais.

### Validação nos níveis de jogo

A [comparação nos três níveis](experimentos/parallel-levels.json) usa as mesmas oito vistas de avaliação por nível. A aprovação numérica exige ausência de aumento em cor e contornos em cada vista e redução média de erro RGB superior a um ponto. O avaliador interno usa a projeção alinhada e o Godot renderiza os GLBs efetivos. O painel do sapo está em data/experiments/parallel-levels/frog.png.

| Modelo | Erro RGB do nível principal | Desacordo de contornos do nível principal | Níveis aprovados internamente | Níveis aprovados no Godot |
|---|---|---|---|---|
| Rádio | 19,97 → 11,34 | 67,76% → 46,84% | 3/3 | 3/3 |
| Tubarão | 31,01 → 26,96 | 56,15% → 43,06% | 3/3 | 3/3 |
| Sapo | 29,91 → 26,80 | 35,24% → 24,08% | 3/3 | 1/3 |

O sapo foi acrescentado após o primeiro ensaio com seis controles. O perfil direito apresentou aumentos de erro RGB de 0,00493 e 0,09016 nos níveis reduzidos. A inspeção visual revelou fragmentação dos olhos vermelhos e da barriga mesmo no nível principal. Uma avaliação global ainda pode aprovar uma textura com perdas locais. A nova pintura permanece fora do fluxo padrão. Reprodução com python scripts/beta_parallel_levels.py.

Na rodada original, o [sapo](experimentos/beta-87-87.json) apresenta manchas nas patas e pontos vermelhos nos ombros. A [nave 5](experimentos/beta-88-88.json) preserva a orientação e repete parte da cabine no nariz. São 88 avaliações, com 88 falhas de pintura, 86 de detalhes e 40 de forma. As propostas experimentais não substituem os resultados originais.

### Correspondência de marcas e faixa frontal

O detector experimental procura regiões compactas de contraste, compara cor, tamanho e posição na superfície visível e escolhe uma vista para cada detalhe confirmado. A alternativa por pares exige duas marcas compatíveis na mesma imagem e evidência adicional de pelo menos uma delas em outra câmera. A faixa frontal usa os pixels reais entre as duas marcas, inclusive os do nariz, com transição nas bordas. Esses sinais também aparecem em roupas e acessórios. A detecção não comprova a identidade semântica da região.

O ensaio com scripts/beta_mark_owner.py comparou oito malhas principais sobre a pintura paralela. A [fonte única](experimentos/mark-owner.json) reduziu a fragmentação dos olhos do sapo, com piora média de 0,26 ponto percentual nos contornos do modelo. A [variante por pares](experimentos/mark-pairs.json) com --paired recuperou o segundo olho do cavaleiro, conservou uma mancha central e piorou a pintura da criatura verde. A [faixa frontal](experimentos/mark-bridge.json) com --bridge removeu a mancha central do cavaleiro. Baleia, tubarão, rádio e nave permaneceram inalterados nas três alternativas. Os painéis locais ficam nas pastas mark-owner, mark-pairs e mark-bridge de data/experiments.

A comparação direta sobre as exportações originais dos 18 primeiros humanos usa scripts/beta_face_strip.py. O ensaio avalia os níveis menores somente quando o nível principal possui uma proposta.

| Condição | Personagens com proposta no principal | Resultado |
|---|---|---|
| [Faixa frontal](experimentos/face-strip.json) | 1/18 | Cavaleiro com proposta nos três níveis |
| [Marcas pequenas](experimentos/face-tiny.json) com --tiny | 4/18 | Três rostos com duplicação por deslocamento vertical entre a referência e a pintura existente |
| [Proteção do par existente](experimentos/face-guard.json) com --guard | 1/18 | Três intervenções indevidas bloqueadas e faixa do cavaleiro preservada |

A proteção renderiza a textura antes da proposta sobre olhos pequenos e verifica a presença de um par próximo com espaçamento semelhante. O cavaleiro apresentou redução média do erro RGB de 0,459, 0,421 e 0,422 nos três níveis. O pior aumento local do desacordo de contornos foi de 0,617 ponto percentual em uma câmera do primeiro nível reduzido. A cobertura limitada e as perdas pontuais impedem a ativação automática. O estudo não garante preservação de estampas ou de limites entre todos os materiais.

O [barril](experimentos/beta-89-89.json) preservou os dois aros e perdeu divisões da abertura superior. A [criatura mecânica](experimentos/beta-90-90.json) preservou o sensor frontal e apresentou junções indevidas nos pés. A série original chegou a 90 avaliações, 18 por categoria. Houve 90 reprovações em pintura, 88 em detalhes, 40 em forma e duas em orientação ou escala.

O [mago](experimentos/beta-91-91.json) apresentou perda de volume do livro, transferência de cores para a aba do chapéu e ausência de animação. A avaliação 91 eleva os totais para 91 falhas de pintura, 89 de detalhes e 41 de forma.

### Limites por profundidade e comparação com a prancha de entrada

O teste com scripts/beta_depth_edges.py localiza descontinuidades de profundidade no volume e procura transições de cor próximas no mesmo eixo. Compara a projeção paralela antes e depois do deslocamento local em seis GLBs principais e oito vistas por GLB. O [desacordo médio de contornos](experimentos/depth-edges.json) aumentou em todos os modelos. Apenas a nave reduziu o erro médio de cor em relação à projeção paralela. A variante permanece fora do estúdio.

Na diagonal traseira do mago, a projeção paralela já reduz a transferência da capa para o chapéu. O livro continua estreito e o cabo ainda tem cores incorretas. O sensor do robô e o olho do sapo apresentam fragmentação. O painel local está em data/experiments/depth-edges/phone.png.

A prancha sintética reduz o brilho para 85% e redimensiona cada vista antes da composição em branco. O controle auxiliar com scripts/beta_input_color.py verifica a igualdade da prancha com a entrada arquivada e recoloca cada recorte da entrada nas coordenadas da câmera do Godot. A medição restringe a comparação à interseção opaca das quatro imagens, com margem interna de quatro pixels. A diferença inclui brilho, reamostragem e composição. O controle não altera os critérios congelados da rodada original.

| Método | Erro RGB contra o atlas do Godot | Erro RGB contra a prancha entregue |
|---|---|---|
| Exportação original | 41,01 | 28,49 |
| Projeção paralela e difusão | 32,51 | 17,36 |
| Paralela com ajuste por profundidade | 32,56 | 17,45 |

As [48 medições](experimentos/input-color.json) indicam que parte do erro de cor decorre da preparação da entrada. No mago, o erro contra a prancha passa de 39,37 para 38,84 com a projeção paralela. O ganho médio dos seis modelos é maior que o ganho desse personagem.

### Interrupção na referência 92

A [primeira execução da cobra](experimentos/interrupted-snake.json) foi interrompida durante a preparação do primeiro nível. O arquivo final e o registro de conclusão estavam ausentes. A pasta parcial foi preservada localmente em data/experiments/interrupted-snake-92. As assinaturas do pedido e da prancha coincidem com as da repetição diagnóstica. A interrupção conta como falha técnica no denominador de 100. A repetição fica excluída da aprovação e das contagens visuais. Até aqui são 91 avaliações visuais e uma falha técnica.

### Pintura paralela no estúdio privado

A opção explícita de comparação está disponível para novas pranchas com perfil de jogos, sem ciclo facial ou mapas normais. O cálculo ocorre dentro da fila privada após a geração original. Cada nível exige cobertura conectada, queda média superior a um ponto de erro RGB e ausência de piora de cor e contornos nas oito projeções internas. Os recortes detectados exigem ausência de piora média em cor e gradientes. Quando o contraste permite estimar a forma da marca, exige-se sobreposição mínima de 65%. Esse valor foi escolhido no desenvolvimento após observar o sapo. Marcas não detectadas ou sem contraste suficiente ficam sem essa verificação de forma.

A [validação dos pacotes](experimentos/parallel-package.json) reproduzida com scripts/beta_parallel_packages.py utilizou cópias dos projetos de controle. O rádio e o tubarão receberam a alternativa e seus seis GLBs coincidiram byte a byte com os arquivos avaliados no Godot. O tubarão não teve marcas compactas detectadas. O sapo foi bloqueado pelo teste de forma das marcas nas diagonais e o mago pelas métricas globais. A proposta permanece experimental. Os testes da interface e da API verificam a seleção por projeto, o retorno ao original e o isolamento do pacote entre usuários.

O [tanque](experimentos/beta-93-93.json) manteve a orientação da prancha e apresentou falhas nas esteiras e na torre. A rodada soma 92 avaliações visuais, uma interrupção e sete casos pendentes.

### Pintura paralela em movimento

O ensaio [com quatro veículos](experimentos/parallel-motion.json) usa cópias dos pacotes originais em pastas temporárias. O comando `python scripts/beta_parallel_motion.py` compara a textura estática com a animada de cada nível e confere 33 poses por nível no Godot. Em cada veículo aceito, as 99 poses coincidiram e os 24 quadros em oito vistas mantiveram a máscara de transparência do original. O GIF local apresenta três ângulos, com o original à esquerda.

- O carro de polícia recuperou a faixa azul da sinalização e reduziu as manchas no teto e nos pneus. Persistem falhas nos faróis.
- A ambulância recuperou a cor da cabine e da traseira. As rodas ainda se sobrepõem a partes fixas.
- O táxi e o SUV falharam na verificação de marcas de contraste no primeiro nível. O estúdio conserva o original e informa o critério que interrompeu o processamento.

Esses testes medem a preservação da animação existente. A aprovação automática da variante para comparação não equivale à aprovação visual do veículo.

O [livro](experimentos/beta-94-94.json) e o [robô](experimentos/beta-95-95.json) preservaram a forma geral e perderam detalhes nas diagonais. As áreas marrons aparecem no miolo do livro e na cabeça e pernas do robô. Dos 95 casos contabilizados, 94 falharam na revisão visual e um sofreu interrupção. Cinco permanecem pendentes. A rodada original já não alcança o mínimo de 85 aprovações. Resultados das variantes de desenvolvimento ficam separados da contagem original.

### Cor de reserva e contornos

O comando `python scripts/beta_eight_projection.py --transfer` mede [dez controles de desenvolvimento](experimentos/parallel-transfer.json) no Godot. O ensaio usa o primeiro nível de detalhe sem luz adicional e inclui candidatos que o estúdio pode rejeitar. A máscara de transparência coincide nas quatro versões de cada vista. A cor de reserva RGB (165, 107, 56) apareceu em 1.779.429 amostras de superfície do original. Todas coincidiam com lacunas registradas. A máscara evita atribuir o problema a elementos realmente marrons. O livro tinha 177.184 amostras e o robô, 163.729. Ambas as alternativas de preenchimento eliminaram essa cor exata nos dez casos.

O relatório conserva as medidas contra a renderização inicial e acrescenta `input_brightness`, com o mesmo fator de brilho de 0,85 da montagem da prancha antes da composição em branco. O cálculo mantém a resolução e o alfa da renderização para isolar esse fator. A tabela apresenta médias das 80 vistas. Valores menores indicam maior proximidade com a referência.

| Pintura | Erro RGB inicial | Erro RGB com brilho da entrada | Divergência de contornos com brilho da entrada |
|---|---:|---:|---:|
| Original | 34,44 | 22,56 | 54,58% |
| Projeção paralela em oito vistas | 26,95 | 13,79 | 45,46% |
| Projeção paralela com difusão | 26,79 | 13,61 | 45,44% |
| Projeção paralela com vizinho na superfície | 26,79 | 13,62 | 45,41% |

As duas formas de preenchimento partem das mesmas observações e alcançam as mesmas lacunas. A maior redução de erro ocorre na reprojeção. O vizinho segue faces conectadas da mesma peça com penalização nas dobras e não apresentou vantagem consistente sobre a difusão. A opção do estúdio continua usando difusão.

Com brilho equivalente, a difusão reduziu o erro de cor em 80 vistas e a divergência de contornos em 63. Somente robô, tubarão e bárbaro melhoraram nos dois indicadores em todos os ângulos. Houve piora de contornos nas seguintes 17 vistas.

| Modelo | Vistas com perda |
|---|---|
| Livro | Duas diagonais frontais |
| Táxi | Traseira |
| SUV e nave | Frente e traseira de cada modelo |
| Baleia | Duas diagonais frontais, dois perfis, traseira e diagonal traseira direita |
| Rádio | Diagonal frontal esquerda |
| Criatura verde | Frente, diagonal traseira direita e diagonal frontal direita |

A revisão do [personagem com besta](experimentos/beta-96-96.json) registrou falhas nos olhos e ausência do movimento pedido. A [aranha](experimentos/beta-97-97.json) apresentou união de patas e áreas marrons. O lote original soma 96 revisões visuais reprovadas, uma interrupção e três pendências. Os ensaios de preenchimento não alteram as notas.

### Ajuste das proporções antes da pintura

O [registro local de bordas](experimentos/boundary-fit.json) busca correspondência entre as normais das silhuetas em uma faixa de 18 pixels. Nos dez modelos, recuperou cinco vistas e introduziu duas perdas de contorno em relação ao original. O [seletor com recortes da entrada](experimentos/boundary-choice.json) rejeitou os dez candidatos. Os recortes são centralizados e redimensionados separadamente. Na baleia a largura frontal renderizada excedia a da referência em 37% e o comprimento de perfil era 10% menor. Ajustar a pintura ao limite da malha não corrige essa diferença de proporções.

O teste seguinte estima as escalas relativas de largura e altura com a profundidade fixa, minimizando o erro logarítmico entre razões de largura e altura das oito vistas. O modelo mantém a maior dimensão e a altura da base. A primeira variante corrige as normais e mantém a textura byte a byte no nível dos pixels, índices e coordenadas UV. A segunda refaz a projeção nas novas proporções. O Godot renderiza as cópias estáticas com o mesmo enquadramento. A interseção sobre união mede a silhueta completa. Cor e contornos usam a região interior comum aos dois modelos e à referência com brilho da prancha, o que muda a área de medição em relação ao ensaio anterior.

| Método | Sobreposição | Erro RGB | Divergência de contornos |
|---|---:|---:|---:|
| Difusão nas proporções anteriores | 82,28% | 13,55 | 45,50% |
| [Escala com textura preservada](experimentos/aspect-fit.json) | 88,87% | 14,02 | 41,91% |
| [Escala seguida de repintura](experimentos/aspect-repaint.json) | 88,87% | 10,79 | 30,66% |

O último método melhorou a silhueta em 69 das 80 vistas, a cor em 68 e os contornos em 75. As médias dos três indicadores melhoraram nos dez modelos. A comparação visual seleciona para cada objeto o ângulo de menor sobreposição inicial. Ainda existem letras cortadas, deformações de olhos e pneus. A escala da largura atingiu o limite de busca na baleia e no tubarão. O ensaio se restringe ao nível principal estático. A integração exige avaliar as perdas por vista, preservar articulações e círculos das rodas e conferir os níveis reduzidos.

Reprodução com `python scripts/beta_eight_projection.py --transfer`, `python scripts/beta_boundary_fit.py`, `python scripts/beta_boundary_choice.py`, `python scripts/beta_aspect_fit.py` e `python scripts/beta_aspect_fit.py --repaint`. A comparação de bordas exige a mesma versão das renderizações de controle.

### Proporções nos três níveis e movimento das rodas

A [comparação em três níveis](experimentos/aspect-levels.json) usa o GLB inicial de cada nível como controle. A rodada inclui táxi, carro de polícia, SUV, ambulância, baleia, robô Mike, livro e bárbaro. O ajuste usa as proporções estimadas no primeiro nível para todos os níveis do mesmo modelo. Nos veículos, o ajuste de altura começa acima dos pneus e o ajuste de largura desloca os pivôs. O estudo anterior usava o modelo com difusão como controle e uma seleção diferente de dez casos. As médias entre os dois ensaios não são diretamente comparáveis.

| Nível | Sobreposição antes → depois | Erro RGB antes → depois | Divergência de contornos antes → depois |
|---|---:|---:|---:|
| Principal | 82,46% → 88,66% | 25,18 → 11,54 | 54,77% → 26,25% |
| Intermediário | 82,47% → 88,66% | 25,08 → 11,47 | 54,81% → 26,65% |
| Reduzido | 82,46% → 88,61% | 25,19 → 11,47 | 55,01% → 26,60% |

As 192 combinações de modelo, ângulo e nível melhoraram em cor e contornos nas regiões comuns às silhuetas. A sobreposição melhorou em 186. A vista frontal da ambulância perdeu até 3,27 pontos percentuais e a diagonal traseira esquerda do bárbaro perdeu até 0,25 ponto. O resultado permanece experimental.

Na [verificação das animações](experimentos/aspect-motion.json), o Godot reproduziu quatro veículos em três níveis e 33 poses por nível. As 396 comparações preservaram a rotação e confirmaram a posição transformada dos pivôs. O raio e a oscilação radial dos 48 pneus permaneceram iguais aos originais. Essa verificação não garante circularidade perfeita.

A [pintura isolada das rodas](experimentos/aspect-hubs.json) usa um segundo material, recupera os centros da textura anterior exceto em áreas próximas da cor de reserva e estima a cor da banda nas laterais. A ambulância não forneceu uma amostra confiável. No táxi, carro de polícia e SUV, as 99 poses de cada veículo coincidiram após a troca de material. A prova com rodas de cor sólida detectou 577.887 alterações acima de dez unidades em algum canal nos 24 quadros de oito vistas por veículo do nível principal. Nenhuma apareceu fora das regiões atingidas pela prova. Persistem partes fixas sob a carroceria, sobretudo no táxi. O teste de isolamento não mede fidelidade dos desenhos no centro das rodas.

Executar na ordem `python scripts/beta_aspect_levels.py`, `python scripts/beta_aspect_motion.py` e `python scripts/beta_aspect_hubs.py`. As comparações em GIF ficam em `data/experiments/aspect-levels/<modelo>/complete/comparison.gif` para os três veículos elegíveis. Os pacotes de teste e as imagens permanecem locais.

### Largura e pintura interna dos pneus

O teste parte das rodas com centro recuperado. A largura observada resulta da mediana das duas faixas de contato nos 5,5% inferiores da frente e da traseira. A maior das duas estimativas limita a extensão interna de cada roda. O procedimento mantém a metade externa dessa espessura sem deslocamento, conserva as coordenadas no plano de rotação e confere no Godot as 33 poses dos três níveis. O [teste geométrico](experimentos/wheel-width.json) separa essa redução da remoção de fragmentos fixos abaixo do chassi. O corte isolado piorou a sobreposição média do táxi e da viatura. O SUV e a ambulância foram excluídos desse corte por falha no fechamento ou na verificação de volume. A redução de largura isolada piorou a sobreposição média da ambulância.

Na textura do táxi, a amostra usada no fechamento das peças passou de RGB (36, 35, 36) para (173, 157, 59). A mesma coordenada é usada por 1.232 triângulos da carroceria e 314 da roda dianteira esquerda no nível principal. Essas superfícies internas apontam para um único pixel, portanto o preenchimento pelo interior de triângulos no atlas não as identifica. O ensaio separa as faces que usam a coordenada de fechamento original, exige vértices exclusivos e usa um material de borracha estimado nos dois perfis. A separação adiciona uma superfície por peça e ainda exige medição de desempenho em jogos.

A avaliação usa os 20% inferiores da altura da referência e inclui a região abaixo dela. O cálculo de erro RGB usa fundo branco na união das silhuetas. Cada veículo tem 24 quadros em oito ângulos no nível principal. A referência é estática e não acompanha o giro dos raios. Esses resultados não são comparáveis ao erro do modelo inteiro.

| Veículo | Controle | Só face interna | Só material dos cortes | Largura e ambos os materiais | Quadros × ângulos com piora na combinação |
|---|---:|---:|---:|---:|---:|
| Táxi | 58,92 | 59,96 | 63,19 | 53,48 | 113 de 192 |
| Viatura | 75,06 | 75,02 | 75,09 | 74,07 | 106 de 192 |
| SUV | 80,82 | 80,79 | 79,85 | 73,45 | 80 de 192 |

A [face interna](experimentos/wheel-inner.json), o [material dos cortes](experimentos/wheel-caps.json) e a [combinação](experimentos/wheel-combined.json) foram testados sem recortar o chassi. A ambulância ficou fora da repintura por falta de confirmação da paleta. A combinação reduziu a área amarela no táxi, porém restaram fragmentos fixos, perdas em ângulos específicos e risco de distorção na parte comprimida. Nenhuma dessas estratégias foi ativada no estúdio.

Executar após os testes de proporções e rodas, na ordem `python scripts/beta_wheel_width.py`, `python scripts/beta_aspect_hubs.py --inner`, `python scripts/beta_wheel_width.py --inner`, `python scripts/beta_wheel_caps.py` e `python scripts/beta_wheel_caps.py --combined`. O [controle de isolamento](experimentos/aspect-inner.json) compara os pixels alterados com uma cópia de rodas de cor sólida. Os GIFs ficam em `data/experiments/aspect-levels/<modelo>/combined/comparison.gif`.

### Cavidade para o giro

O [ensaio no Godot](experimentos/wheel-well.json) usa como controle a combinação de largura e pintura interna. O volume de corte circunscreve a rotação completa de cada roda com 1,5% de margem radial. A segunda proposta estende o corte até abaixo do piso. O teste recusa a divisão de componentes, a perda de mais de 3,5% do volume ou a remoção de qualquer peça individual maior que 0,001% do corpo. Fragmentos menores já desconectados podem desaparecer. O teste de interseção é feito antes da gravação em precisão simples.

| Erro RGB na faixa inferior | Controle | Corte radial | Abertura inferior |
|---|---:|---:|---:|
| Táxi | 53,48 | 53,57 | 54,38 |
| Viatura | 74,07 | 74,21 | 75,45 |

Os dois modelos conservaram as 33 poses em cada um dos três níveis para ambos os cortes. A avaliação visual mede o nível principal em 24 quadros e oito ângulos. A sobreposição média também caiu nos dois veículos. As propostas dividiram um componente do SUV no nível intermediário. A ambulância teve divisão de componente no corte radial e perda de parte significativa na abertura inferior. Os cortes continuam fora da plataforma. Reprodução com `python scripts/beta_wheel_well.py` após o ensaio combinado.

### Inspeção das superfícies internas

Em novas alternativas de pintura de modelos com rodas articuladas, o estúdio verifica se as faces internas da carroceria e das quatro rodas usam a coordenada de fechamento calculada no atlas original. Os vértices devem ser exclusivos dessas faces. Uma diferença superior a 50 unidades em qualquer canal RGB na amostra gera um aviso de mudança. O limite é um critério experimental para triagem. O aviso também identifica níveis sem confirmação da amostra. O relatório guarda a avaliação em `paint_variant.levels[].wheel_interior`. Um alerta impede a indicação de aprovação automática da alternativa. O acesso ao pacote e ao original é preservado.

O [controle de pacotes](experimentos/interior-audit.json) refaz as alternativas de pintura paralela da ambulância e da viatura e confere os resultados no relatório de qualidade e nos metadados com as texturas dos clipes. A ambulância gerou alerta nos três níveis. A viatura ficou abaixo do limite nos três. Esse teste de cor não mede colisões, iluminação, filtragem a distância ou qualidade geral da pintura. Reprodução com `python scripts/beta_interior_audit.py`.

### Comparação de proporções no estúdio

O [ensaio de integração](experimentos/studio-aspect.json) utiliza oito originais já conhecidos. A correção estima as proporções no nível principal e aplica a mesma transformação aos outros dois. Em veículos, preserva o círculo de giro, altera a largura e ajusta a parte acima das rodas. A colisão é recalculada. A visualização usa câmeras em perspectiva de longa distância. A medição usa projeção paralela de 512 pixels e compara a superfície com os recortes da entrada.

| Modelo | Sobreposição de silhueta | Erro RGB | Erro de contorno |
|---|---:|---:|---:|
| SUV | 89,2% → 93,2% | 38,12 → 12,48 | 8,79 → 4,27 |
| Baleia | 62,5% → 86,9% | 14,54 → 8,19 | 2,57 → 1,31 |
| Livro | 92,5% → 95,9% | 13,85 → 8,47 | 1,64 → 0,86 |
| Robô Mike | 72,0% → 77,8% | 25,49 → 11,11 | 5,39 → 3,47 |

Cada linha reúne 24 medições. Em cada nível, a sobreposição média precisa aumentar pelo menos 0,5 ponto percentual e o erro médio RGB deve cair pelo menos uma unidade. Nenhuma vista pode perder sobreposição ou aumentar os erros de cor e gradiente na região comum interna. O táxi ficou sem alternativa pela mudança na amostra interna das rodas. A ambulância, o bárbaro e a viatura ficaram abaixo do critério de silhueta no primeiro nível. Em todos os casos, o estúdio conserva o original.

Os 12 GLBs estáticos disponibilizados coincidiram byte a byte com os arquivos do ensaio de proporções. O Godot reproduziu 33 poses do SUV por nível. A inspeção encontrou marcas com sobreposição inferior a 65% nas quatro diagonais do SUV e nas vistas frontal e frontal esquerda do robô. O aviso é indicativo e depende da detecção das marcas. As médias não asseguram fidelidade de olhos, letras ou áreas ocultas. As alternativas permanecem experimentais e não alteram a avaliação independente da fase 2.

Reprodução com `python scripts/beta_studio_aspect.py` após o ensaio de proporções nos três níveis. A rotina reaproveita pacotes de comparação existentes em `data/experiments/studio-aspect-v2`. Para avaliar uma mudança do gerador, use um diretório de saída novo.

### Marcas pequenas e pintura frontal contínua

O comparador de proporções destaca a menor sobreposição mensurável por vista e por nível, abre o pior caso abaixo de 65% e mantém o ângulo ao trocar de malha. Esse percentual mede a interseção das máscaras de contraste dividida pela união. Uma marca ausente no detector não recebe nota.

O ensaio de pintura mantém a geometria e as coordenadas de textura de cada controle. As propostas usam somente a prancha recortada e os dados do próprio modelo. O Godot renderiza os GLBs sem iluminação adicional em oito ângulos. O relatório registra a variação do erro médio absoluto RGB e da divergência de contornos contra as renderizações de referência com o brilho da prancha. Valores negativos indicam melhora. A avaliação exige silhuetas idênticas e registra perdas por ângulo, mesmo quando a média melhora.

- [Correção inversa em oito modelos](experimentos/mark-residual.json). As marcas ocuparam 15 dos 24 níveis. A média ponderada aumentou o erro RGB em 0,357 nas 120 vistas. Exigir concordância de sinal entre observações relevantes por canal reduziu o aumento para 0,153. Surgiram listras nas janelas do SUV.
- [Controles adicionais](experimentos/mark-residual-faces.json). Sete dos 14 níveis apresentaram marcas. A média melhorou em 0,206 e o consenso em 0,244, mas 32 e 26 das 56 vistas perderam precisão de contorno, respectivamente. A projeção anterior do morcego encontrou superfícies desconectadas. Os cinco personagens adicionais usam os originais. Rádio, tubarão e sapo usam a projeção paralela nos três níveis.
- [Fonte frontal com margem de 24 pixels](experimentos/mark-residual-front.json) e [margem de 60 pixels](experimentos/mark-residual-wide.json). A detecção inclui regiões escuras em relação à luminosidade do objeto. A projeção frontal verifica profundidade e suaviza os 16 pixels externos da margem. Houve seleção em seis dos 17 níveis, incluindo o bárbaro com ajuste de proporções. A margem maior removeu a segunda boca frontal do ciclope e melhorou a média de divergência de contorno em 0,0242 nas 48 vistas. Ainda houve perda de contorno em 24 vistas. Os resultados seguem em avaliação.

A reprodução usa `python scripts/beta_mark_residual.py` após os ensaios de proporções e projeção paralela por nível. As execuções adicionais usam separadamente `--faces`, `--front`, `--wide` e `--combined`. A opção `--audit` reaproveita as renderizações. Os conjuntos se sobrepõem e servem ao desenvolvimento.

#### Preenchimento e projeção frontal

O [teste conjunto](experimentos/mark-residual-combined.json) recomeça nos quatro originais da primeira avaliação. Compara preenchimento de lacunas pela superfície e preenchimento seguido da projeção frontal de margem ampla. Os 36 arquivos geraram 288 vistas no Godot. Cada valor abaixo é a média das três malhas. A coluna geral inclui oito ângulos.

| Modelo | Erro RGB frontal original → conjunto | Erro RGB geral original → preenchimento → conjunto | Vistas sem perda em cor e contorno contra o original |
|---|---:|---:|---:|
| Morcego | 9,70 → 3,90 | 12,57 → 6,93 → 6,33 | 22/24 |
| Caveira | 9,99 → 4,67 | 7,89 → 7,59 → 6,56 | 16/24 |
| Ciclope | 18,88 → 3,08 | 9,51 → 7,96 → 4,45 | 15/24 |
| Bárbaro | 19,91 → 14,87 | 22,01 → 21,22 → 21,54 | 11/24 |
| Média ou total | 14,62 → 6,63 | 13,00 → 10,92 → 9,72 | 64/96 |

A divergência média de contorno passou de 0,5958 para 0,5449. Houve aumento dessa divergência em 30 vistas e do erro RGB em 15. Somente a malha intermediária do morcego manteve ambas as medidas nas oito vistas sem piora. A região dos olhos da caveira mantém uma duplicação oblíqua. O bárbaro ganhou definição facial, mas o preenchimento isolado preservou melhor a cor geral. A combinação segue fora da geração padrão. Os painéis locais ficam em `data/experiments/residual-combined/comparison-0.png` e `comparison-1.png`. O recorte para exibição ajusta cada imagem à célula, sem interferir nas medições.

### Limite geométrico da pintura facial

O ensaio mede a expansão da silhueta na linha dos ombros, estima a altura do pescoço em 3D com a profundidade frontal e reduz o peso da pintura perto da fronteira. A hipótese depende de uma cabeça central acima de ombros ou braços bem visíveis. A região pode incluir chapéus. O método não reconhece peças de roupa ou armas individualmente.

A [detecção independente](experimentos/bounded-face.json) produziu 11 ajustes em 33 malhas de 11 controles. A detecção falhou no nível intermediário do cavaleiro. A [transferência a partir do nível principal](experimentos/shared-face.json) ajustou as 12 malhas de quatro personagens. A transferência exige mudança de escala de até 10%, sobreposição de silhueta de pelo menos 97% e nova verificação de profundidade. Três personagens sem marcas suficientes e quatro criaturas sem ombros reconhecíveis ficaram sem ajuste.

Os 96 pares no Godot comparam projeção ampla e limitada contra a mesma pintura com lacunas preenchidas. Na faixa inferior de 40% de cada renderização, 274.228 pixels variaram mais de três unidades em algum canal com projeção ampla e 28 com o limite. A contagem cobre vistas repetidas e inclui a filtragem da textura. O erro RGB geral passou de 25,91 para 26,04. Uma região menor também conserva falhas do preenchimento anterior. A proporção de pixels alterados mede alcance, sem indicar se cada mudança era desejável.

Reprodução com `python scripts/beta_bounded_face.py` e depois `python scripts/beta_bounded_face.py --shared`. A rotina usa as referências e malhas locais da avaliação inicial e reaproveita texturas do teste conjunto quando disponíveis. Os casos com e sem ajuste constam nos relatórios.

### Projeção do corpo e recuperação do rosto

Os 12 GLBs com correção facial limitada servem de controle para duas alternativas com a mesma geometria. A primeira projeta as oito vistas e preenche lacunas pela superfície. A segunda acrescenta a correção frontal limitada pela altura do pescoço. O [ensaio direto](experimentos/body-face.json) completou o bárbaro e o mago. O cavaleiro e a arqueira tinham 16.526 amostras de superfície sem conexão com regiões observadas. O [ensaio com preservação](experimentos/body-retained.json) conserva a pintura do controle de preenchimento nesses pontos e na margem da textura associada. O total com margem é de 94.503 pixels. A preservação não garante que a cor anterior esteja correta.

| Erro médio RGB no Godot | Rosto sobre preenchimento | Oito vistas | Corpo e rosto |
|---|---:|---:|---:|
| Bárbaro | 21,79 | 17,70 | 18,19 |
| Mago | 39,61 | 38,77 | 38,56 |
| Cavaleiro | 22,61 | 17,63 | 17,95 |
| Arqueira | 20,13 | 13,16 | 13,93 |
| Média das 96 vistas | 26,04 | 21,82 | 22,16 |

Com o enquadramento original, a divergência média de contornos foi de 0,4140, 0,3531 e 0,3563 na ordem da tabela. A pintura conjunta teve perda em cor ou contorno em 27 das 96 comparações com o primeiro controle e em 72 com o segundo. A inspeção frontal e oblíqua ainda mostra traços duplicados na projeção de oito vistas. A intervenção facial recupera os olhos em alguns ângulos e conserva falhas nas têmporas e nos acessórios.

Uma segunda medida alinha o centro e a maior dimensão da silhueta da referência antes de comparar as cores. A transformação é idêntica para as três texturas e atua somente durante a avaliação. O erro médio RGB alinhado foi de 22,26, 12,84 e 13,70. Na faixa inferior de 40%, as médias foram 24,39, 14,19 e 14,19. A diferença entre as medidas indica sensibilidade ao enquadramento. A análise alinhada é complementar e não substitui a pontuação original.

Reprodução após o ensaio compartilhado com `python scripts/beta_body_face.py` seguido de `python scripts/beta_body_face.py --retain`. Os painéis em `data/experiments/body-face` e `data/experiments/body-retained` mostram as malhas principais nas vistas frontal, oblíquas, lateral e traseira. A apresentação recorta cada modelo para leitura. As medidas utilizam os arquivos de renderização. As alternativas permanecem fora da geração padrão e não alteram o resultado independente da fase 2.

### Faixa ocular e profundidade dos perfis

A [triagem de 100 modelos de desenvolvimento](experimentos/profile-coverage.json) encontrou 89 sem a região de cabeça exigida pelo método, sete sem um par frontal compatível e quatro com confirmação nas diagonais e nos dois perfis. O conjunto inclui o modelo recuperado após a interrupção da primeira rodada. A triagem mede aplicabilidade do detector e não altera as aprovações da fase 2. Os quatro candidatos pertencem à mesma família de personagens. A generalização para outros estilos permanece aberta.

O controle usa a pintura das oito vistas. A [correção localizada](experimentos/eye-band.json) interpola essa textura com a versão frontal limitada, apenas em duas elipses ou em uma faixa contínua entre os olhos. A seleção prefere o par inferior confirmado para evitar confusão com marcas de acessórios. As malhas, coordenadas de textura e regiões idênticas entre as duas entradas são preservadas.

A [avaliação por ângulo](experimentos/eye-angles.json) usa caixas anotadas nas renderizações de referência de 768 pixels. Essas anotações entram apenas na avaliação. Após alinhar o centro e a maior dimensão das silhuetas com escala uniforme, a métrica calcula a interseção dividida pela união das marcas escuras no recorte. As imagens podem conter sobrancelha, cabelo ou capacete. A medida não distingue semanticamente esses componentes e não equivale à taxa de aprovação. As médias reúnem quatro personagens, três níveis de detalhe e cinco ângulos, totalizando 60 observações por variante.

| Pintura | Frente | Diagonais dianteiras | Perfis |
|---|---:|---:|---:|
| Oito vistas | 38,9% | 44,4% | 11,5% |
| Rosto inteiro | 65,2% | 26,4% | 9,3% |
| Elipses | 65,0% | 30,9% | 9,8% |
| Faixa ocular | 65,2% | 30,7% | 9,8% |

A faixa ocular reduz a duplicação frontal no bárbaro e no cavaleiro, mas alguns olhos ficam comprimidos de perfil. O [ensaio geométrico](experimentos/profile-eyes.json) mantém essa pintura e move os vértices ao longo do raio frontal. O deslocamento usa a posição das marcas nos dois perfis. A curvatura fixa acrescenta inclinação lateral. A variante adaptativa considera a largura já projetada por olho e reduz o deslocamento quando a diagonal discorda. Os três níveis recebem os parâmetros do principal. A exportação verifica posição dos vértices, índices, orientação das faces, UVs e textura após reabrir os GLBs. A validação abrange modelos estáticos.

| Geometria com a mesma faixa ocular | Frente | Diagonais dianteiras | Perfis | Cinco ângulos |
|---|---:|---:|---:|---:|
| Original | 65,2% | 30,7% | 9,8% | 29,3% |
| Deslocamento | 65,2% | 25,8% | 23,2% | 32,6% |
| Curvatura fixa | 65,1% | 28,5% | 31,8% | 37,2% |
| Curvatura adaptativa | 65,2% | 34,1% | 19,0% | 34,3% |

A curvatura fixa perdeu sobreposição de marcas em 10 das 60 observações e reduziu a sobreposição da silhueta em 35 das 96 vistas completas. A adaptativa perdeu sobreposição de marcas em 20 observações e de silhueta em 41 vistas. Mesmo com ganho médio, as variantes ficam fora da geração padrão. Os perfis ainda exibem assimetria e interferência da aba do chapéu do mago.

Após os testes do corpo e da cabeça, executar com Python, em ordem, `scripts/beta_profile_coverage.py`, `scripts/beta_eye_band.py`, `scripts/beta_eye_angles.py` e `scripts/beta_profile_eyes.py`. Os painéis locais ficam em `data/experiments/eye-band/eyes-*.png` e `data/experiments/eye-depth/comparison-*.png`. As vistas 0, 1, 7, 2 e 6 correspondem à frente, diagonais esquerda e direita e perfis esquerdo e direito.

## Inspeção de olhos desenhados

O detector busca dois arcos ou pontos verticais com sobrancelhas na frente e exige marcas compatíveis em quatro outras vistas. O painel do modelo original foi obtido para a capivara, o gato e o pescador. O método se absteve no baú e nas 100 pranchas do conjunto v1. Esse resultado limita a cobertura. A ausência do painel não indica ausência de erros.

O [ensaio de pintura](experimentos/drawn-eyes.json) compara três texturas na mesma geometria. A última variante preenche os traços detectados nos perfis e nas diagonais com as cores vizinhas antes da projeção das oito vistas. A frente permanece intacta nas referências. Cada GLB alternativo é reaberto para conferir a textura e a preservação dos dados originais da malha.

| Modelo | Original | Oito vistas paralelas | Olhos apenas da frente |
|---|---:|---:|---:|
| Capivara | 0,0000 | 0,3991 | 0,0000 |
| Gato | 0,0587 | 0,3676 | 0,2296 |
| Pescador | 0,0851 | 0,3578 | 0,3191 |

Os números representam a média da interseção sobre união dos pixels escuros nos recortes de cinco vistas, sem iluminação, em câmeras aproximadas. A medida inclui marcas vizinhas e depende do alinhamento. A projeção paralela melhora a média nos três controles, mas mantém cópias nas diagonais. A variante frontal melhora o recorte de frente do gato e do pescador e apaga olhos de perfil. Nenhuma variante foi promovida a padrão. A avaliação visual da fase 2 permanece inalterada.

Com os pacotes locais dos quatro controles e as referências v1, executar `python scripts/beta_drawn_eyes.py`. O painel `data/experiments/drawn-eyes/comparison.png` apresenta frente, diagonal esquerda e perfil esquerdo. Os painéis individuais incluem também o lado direito.

## Posição tridimensional dos olhos

O [ensaio com câmeras fixas](experimentos/eye-rays.json) usa a ordem frontal para associar as marcas nas diagonais e o lado visível no perfil. Cada centro tem uma tolerância por eixo de meia dimensão do traço mais um pixel. O primeiro ajuste minimiza o maior desvio normalizado em espaço livre. O segundo procura um ponto da superfície visível na vizinhança frontal e verifica a profundidade nas demais vistas. Até 1, o ponto cabe nas tolerâncias. A busca na malha é amostral e o enquadramento é aproximado.

| Modelo principal | Erros na superfície original | Erros com faixa contínua | Silhueta média original | Silhueta média com faixa |
|---|---:|---:|---:|---:|
| Capivara | 1,53 / 1,20 | 0,69 / 0,67 | 0,8819 | 0,8831 |
| Gato | 1,92 / 2,23 | 0,96 / 0,44 | 0,8893 | 0,8867 |
| Pescador | 2,12 / 2,32 | Sem ajuste | 0,7462 | Sem ajuste |

A ordem dos erros corresponde à esquerda e à direita na imagem frontal. A silhueta mede a interseção sobre união das máscaras nas oito vistas. No pescador, os desvios mínimos em espaço livre foram 2,06 e 2,19. Mesmo sem a restrição da malha, a posição única ficou fora da tolerância. O baú não acionou a análise.

O ajuste amplo reduziu a silhueta média da capivara para 0,8732 e a do gato para 0,8739. O ajuste local criou depressões e foi rejeitado por inversão de face no nível intermediário do gato. A faixa contínua preservou a orientação nos três níveis, mas reduziu a sobreposição do perfil direito do gato em 2,31 pontos percentuais no principal. Um olho ainda excedeu a tolerância no nível mais reduzido do gato (1,07). Na capivara, a média subiu, mas a diagonal traseira esquerda perdeu 0,74 ponto no principal.

O estúdio exibe somente o diagnóstico. Os ajustes são experimentais e mantêm a textura de origem. A convergência dos centros não demonstra a eliminação de cópias na pintura. A avaliação da fase 2 permanece inalterada.

Com os quatro controles locais, executar `python scripts/beta_eye_rays.py`. A pasta `data/experiments/eye-rays` contém os GLBs de teste, a comparação de volumes `clay.png` e os diagramas sobre as referências. Os círculos verdes mostram a estimativa livre e os azuis mostram a projeção da superfície. As linhas seguem a ordem original, ajuste amplo, ajuste local e faixa contínua.

## Calibração pela silhueta

O [ensaio de câmeras](experimentos/alpha-pose.json) preserva a malha e as imagens de referência. Para cada vista, a busca compara a elevação inicial com variações de −8°, −4° e +4° e testa deslocamentos de até 12 pixels por eixo em 512 × 512. A função de ajuste usa apenas a máscara. A nova câmera precisa melhorar a interseção sobre união em mais de 0,0005 após nova renderização.

Nas 100 pranchas de controle v1, 721 das 800 vistas melhoraram e 79 mantiveram o enquadramento. A sobreposição média passou de 80,45% para 84,74%. A medição usa as mesmas máscaras da seleção. Esse resultado mede o enquadramento e não aumenta a contagem de aprovação visual da fase 2.

A [comparação de texturas](experimentos/pose-paint.json) mantém a geometria, os índices e as coordenadas UV do modelo principal. As duas projeções paralelas usam as mesmas oito imagens. A medição apresenta as duas pinturas nas câmeras iniciais, nas recalibradas e na posição intermediária entre elas. As diferenças abaixo correspondem à pintura recalibrada menos a pintura paralela anterior na câmera intermediária. Erros menores de cor e gradiente são melhores. Para os olhos, a sobreposição maior é melhor.

| Controle | Silhueta inicial | Silhueta ajustada | Δ erro RGB | Δ erro de gradiente | Δ sobreposição dos olhos |
|---|---:|---:|---:|---:|---:|
| Capivara | 88,19% | 88,87% | +1,031 | +0,332 | −0,062 |
| Gato | 88,93% | 89,71% | −0,321 | −0,221 | −0,019 |
| Pescador | 74,62% | 81,91% | −2,174 | −0,498 | −0,026 |
| Baú | 87,43% | 90,62% | −0,112 | −0,082 | Sem par detectado |

Cada textura apresenta menor erro médio de cor quando avaliada com as câmeras que a produziram. A câmera intermediária revela perda de correspondência dos olhos nos três personagens. Persistem marcas duplicadas nas diagonais. O estúdio incorpora somente a comparação de silhuetas no modelo original. O reenquadramento não modifica o GLB, os níveis reduzidos ou a animação.

Com os controles locais v1 e os quatro pacotes de ilustrações, executar em ordem os scripts Python `scripts/beta_drawn_eyes.py`, `scripts/beta_alpha_pose.py`, `scripts/beta_pose_paint.py` e `scripts/beta_pose_compare.py`. O painel `data/experiments/alpha-pose/comparison.png` mostra frente e diagonal esquerda na câmera intermediária.

## Aplicação única dos olhos

A [comparação de posicionamento](experimentos/eye-placement.json) parte da projeção paralela. O ensaio remove os traços detectados nas vistas de origem por preenchimento local e projeta cada traço frontal em uma região visível da malha. A máscara é extraída do componente escuro original. As alternativas usam o menor desvio máximo nas câmeras originais, o mesmo ajuste nas recalibradas ou um ajuste com peso duplo na frente e influência reduzida dos desvios extremos. O último usa projeção frontal para os pontos verticais e diagonal para os arcos.

A [comparação com profundidade](experimentos/eye-combined.json) aplica o deslocamento contínuo da região ocular antes de posicionar os traços. As câmeras de medição permanecem fixas após a reabertura dos GLBs. A tabela mostra a sobreposição média de pixels escuros em cinco recortes do modelo principal. Valores maiores indicam coincidência de mais pixels e podem incluir marcas próximas.

| Controle | Oito vistas | Aplicação única com peso frontal | Aplicação única com profundidade |
|---|---:|---:|---:|
| Capivara | 0,3991 | 0,2017 | 0,1490 |
| Gato | 0,3676 | 0,1727 | 0,1098 |
| Pescador | 0,3578 | 0,3104 | Vistas incompatíveis |

A aplicação única elimina cópias visíveis na diagonal esquerda da capivara e no perfil esquerdo do gato, mas desloca os olhos. A profundidade melhora a leitura frontal da capivara e deforma a região ao redor do focinho. O pescador perde o olho de perfil. O baú fica fora da intervenção. As variantes permanecem restritas ao ensaio.

A [verificação de traços](experimentos/eye-matches.json) mede separadamente as marcas reconhecíveis. Cada recorte busca o traço da referência em três larguras e compara os candidatos por sobreposição normalizada. O pareamento usa uma atribuição única por marca. A própria referência precisa passar na contagem antes de habilitar a verificação. As 22 marcas das 15 vistas passaram nesse controle interno. A comparação direta entre os GLBs original e paralelo sinalizou perda de correspondências na frente e nas duas diagonais do gato. Marcas deformadas podem deixar de ser reconhecidas mesmo quando ainda estão visíveis. A regra bloqueia apenas aumentos detectados de ausências ou excessos, em conjunto com os demais critérios do estúdio. A primeira rodada v1 permanece inalterada.

Após os ensaios de olhos desenhados e posição tridimensional, executar em ordem os scripts Python `scripts/beta_eye_clean.py`, `scripts/beta_eye_placement.py`, `scripts/beta_eye_combined.py` e `scripts/beta_eye_matches.py`. Os painéis locais ficam em `data/experiments/eye-placement/comparison.png` e `data/experiments/eye-placement/combined.png`.

## Controle de profundidade do focinho

O [ensaio geométrico](experimentos/cheek.json) compara a faixa contínua, a redução abaixo dos olhos, a proteção do centro e uma faixa limitada às órbitas. A projeção frontal permanece fixa. A distância entre os olhos define as regiões aproximadas do focinho e das bochechas. A medida de profundidade usa a escala de pixels de uma câmera de 512 × 512. A depressão local corresponde à distância para dentro em relação ao segmento entre dois pontos vizinhos, nas direções horizontal e vertical.

O controle exige melhora dos dois erros de posição, perda máxima de 0,2 ponto percentual de sobreposição por vista, média de silhueta preservada, deslocamento máximo de um pixel equivalente no centro inferior e aumento de depressão de até um pixel no percentil 95. Esse recorte representa parte do focinho e não delimita a anatomia completa.

A faixa limitada passou nos três níveis da capivara. No gato, inverteu faces nos dois primeiros níveis. O [ajuste adaptativo](experimentos/cheek-adaptive.json) calcula um limite por nível e aplica o menor aos três. O cálculo preserva pelo menos 10% da área projetada de cada face no plano original e reduz o deslocamento se houver risco no centro ou nas bochechas. Após a exportação, a leitura dos arquivos confere orientação das faces, índices, coordenadas UV e textura. As câmeras de avaliação permanecem fixas.

| Modelo principal | Deslocamento central máximo com faixa contínua | Com limite adaptativo | Erros dos olhos antes | Erros dos olhos depois |
|---|---:|---:|---:|---:|
| Capivara | 24,99 | 0,03 | 1,53 / 1,20 | 1,22 / 0,98 |
| Gato | 28,59 | 0,01 | 1,92 / 2,23 | 1,88 / 2,10 |

O gato admitiu 26,17% do deslocamento proposto para a faixa limitada. Os seis níveis das duas ilustrações passaram nos controles geométricos. A comparação de marcas perdeu sobreposição em pelo menos uma vista do gato no modelo principal e no nível intermediário. O pescador ficou fora do ajuste por divergência das vistas e o baú por ausência de par ocular.

A [conferência no Godot](experimentos/cheek-godot.json) renderizou 12 GLBs estáticos sem iluminação em oito vistas cada. Cada par usa a referência alinhada ao original e a mesma área interna para cor e gradiente. A média de sobreposição de silhueta subiu 0,017 ponto percentual na capivara e 0,010 no gato. O erro de gradiente aumentou em 14 das 24 comparações da capivara e em 9 das 24 do gato. Os olhos duplicados permanecem visíveis. O ajuste segue experimental, sem alteração da geração padrão ou da contagem de aprovações.

Executar em ordem os scripts Python `scripts/beta_cheek.py`, `scripts/beta_cheek_adaptive.py` e `scripts/beta_cheek_godot.py` com os quatro controles locais e o ambiente de avaliação Godot. Os painéis de volume e pintura ficam em `data/experiments/cheek/adaptive.png` e `data/experiments/cheek/godot.png`.

## Remoção de arcos duplicados na textura original

O [ensaio de limpeza](experimentos/arc-cleanup.json) agrupa amostras escuras por proximidade na superfície 3D, inclusive em ilhas distintas da textura. O detector mede a curvatura vertical de cada traço no seu eixo horizontal principal. A intervenção exige dois pares de arcos com dimensões, posições e profundidades compatíveis. A região apagada recebe a mediana das cores claras próximas na superfície. A identificação da malha principal orienta os níveis menores e requer confirmação dos traços em cada textura.

A capivara e o gato apresentaram dois pares nos três níveis. O pescador tem olhos verticais e o baú ficou sem par reconhecido. O ensaio compara a preservação do par central ou lateral, uma posição intermediária e uma posição calculada pelas referências. Os 30 GLBs estáticos incluem seis originais e 24 variantes. O Godot renderizou 240 vistas sem iluminação e confirmou a mesma silhueta por par de imagens.

| Modelo e par mantido | Vistas sem aumento de erro RGB | Vistas sem aumento de erro de gradiente |
|---|---:|---:|
| Capivara, central | 19 de 24 | 24 de 24 |
| Capivara, lateral | 18 de 24 | 24 de 24 |
| Gato, central | 18 de 24 | 24 de 24 |
| Gato, lateral | 24 de 24 | 24 de 24 |

A avaliação considera a área interna comum à referência e ao modelo. A preservação do par lateral do gato melhora as médias, mas deixa os olhos quase invisíveis de frente. O par central permanece próximo ao nariz no perfil. Na capivara, os arcos centrais ficam sobre o focinho. A remoção de um par elimina as cópias visíveis sem corrigir automaticamente a posição do outro. O painel privado permite inspecionar as duas remoções na malha principal, sem substituir o pacote.

O campo `cleared` conta pixels opacos cuja intensidade passou de menos de 74 para mais de 110 após a remoção. No gato principal, retirar o par central clareia 246 pixels na frente e 37 no perfil esquerdo. Retirar o par lateral clareia 73 e 108, respectivamente. Essa diferença estima a exposição de cada par, sem identificar a posição correta. Nas duas diagonais traseiras dos seis modelos de origem só a remoção do par lateral clareou pixels. A traseira direta permaneceu idêntica.

Com os quatro controles locais e o ambiente de avaliação do Godot, executar em ordem `python scripts/beta_arc_cleanup.py` e `python scripts/beta_arc_compare.py`. O painel local `data/experiments/arc-cleanup/comparison.png` apresenta frente, diagonal e perfil esquerdos do modelo principal. Esses controles de desenvolvimento não alteram a contagem de aprovações da fase 2.

## Visibilidade dos olhos reposicionados

Os controles são capivara, gato, pescador e baú. Somente os dois primeiros apresentaram dois pares de arcos elegíveis. A busca compara posições na superfície oblíqua com a profundidade das oito câmeras. Cada lado recebe um traço extraído da referência frontal. A posição comum do modelo principal é reaplicada aos dois níveis reduzidos. Uma cópia sem os arcos serve de controle para isolar a tinta de cada versão no Godot.

| Estratégia | Capivara, contagem compatível em 15 | Gato, contagem compatível em 15 |
|---|---:|---:|
| Original | 0 | 0 |
| Alinhamento global | 15 | 13 |
| Alinhamento pelo focinho | 15 | 15 |
| Focinho com peso frontal maior e penalidade traseira | 15 | 15 |

Cada coluna reúne cinco direções por nível, com frente, diagonais frontais e perfis. Cada marca deve escurecer mais de 45 níveis em relação ao controle, ter intensidade inferior a 125, opacidade acima de 180, seis pixels ou mais e dimensões mínimas de 3 × 2. A contagem mede traços isolados. Ela não comprova posição, expressão ou aceitação visual. Nas 18 imagens traseiras da última estratégia não houve traços acima do limiar. Nessas vistas o campo `expected` igual a zero indica ausência de anotação. Há um pequeno traço na referência oblíqua traseira da capivara que merece revisão.

| Média em oito vistas e três níveis | Cor original → proposta | Bordas originais → proposta | Vistas com aumento do erro de cor | Vistas com aumento do erro de borda |
|---|---:|---:|---:|---:|
| Capivara | 53,206 → 53,194 | 12,465 → 12,443 | 5/24 | 0/24 |
| Gato | 54,642 → 54,549 | 14,108 → 14,069 | 6/24 | 1/24 |

As medidas cobrem a região interna comum. A silhueta permaneceu idêntica em todas as comparações. As mudanças médias são pequenas. No perfil do gato o olho ainda fica próximo ao nariz. Na capivara há uma emenda na testa e o focinho permanece alongado. O estúdio mantém o pacote original e oferece a última estratégia em um arquivo separado apenas quando confirma a duplicação frontal e a nova contagem nas cinco vistas. Os pixels das texturas principais exportadas pelo painel coincidiram com os das propostas avaliadas. O pescador e o baú ficaram sem proposta.

Para reproduzir com os controles locais, executar `scripts/beta_arc_cleanup.py`, `scripts/beta_exposure.py` e `scripts/beta_exposure_review.py` nessa ordem com o Python do projeto e o Godot de avaliação. [Dados por ângulo](experimentos/eye-exposure.json). Os painéis locais ficam em `data/experiments/eye-exposure/comparison.png` e `mobile.png`. As 30 medições são observações repetidas de dois modelos de desenvolvimento e não alteram a fase 2.

## Posição dos olhos e volume facial

O painel privado mede a distância euclidiana entre o centro de cada traço da coluna Reposicionado e o centro do traço correspondente na referência alinhada. Os pares seguem a ordem horizontal. A média por direção utiliza o quadro completo de 512 × 512 pixels antes de ampliar os recortes. No modelo principal da capivara, o desvio varia de 24,6 px de frente a 53,0 px no perfil direito. No gato varia de 12,3 px de frente a 37,7 px no perfil esquerdo. A câmera aproximada e as diferenças entre ilustrações também contribuem para o erro.

### Ensaio de geometria

O ensaio usa as mesmas texturas e coordenadas UV da coluna Reposicionado. A partir dos dois pontos de superfície, o ajuste por mínimos quadrados estima deslocamentos comuns em altura e profundidade e deslocamentos simétricos em largura. A influência diminui em direção ao pescoço e à nuca. Os três níveis de cada modelo usam a mesma fração da correção estimada, limitada pela variação de área e orientação dos triângulos. A capivara admite 30% e o gato 40% na grade avaliada. As normais e tangentes acompanham a deformação. O teste de pintura no Godot desativa a iluminação e não avalia o acabamento sob luz dinâmica.

| Modelo e variante | Desvio médio em px ↓ | Sobreposição de silhueta ↑ | Erro de cor ↓ | Vistas com piora de cor |
|---|---:|---:|---:|---:|
| Capivara, pintura | 48,46 | 0,87751 | 53,263 | — |
| Capivara, profundidade | 38,49 | 0,88213 | 53,154 | 3/24 |
| Capivara, conjunto | 34,56 | 0,88394 | 53,296 | 14/24 |
| Gato, pintura | 32,06 | 0,88724 | 54,556 | — |
| Gato, profundidade | 20,85 | 0,88840 | 54,542 | 15/24 |
| Gato, conjunto | 19,54 | 0,88866 | 54,450 | 12/24 |

O Godot usa quadros de 768 × 768 e enquadramento próprio. A referência fica fixa pelo alinhamento da variante de pintura. O desvio compara cinco vistas em três níveis por personagem. Os dois ajustes reduziram a distância em todas as 30 medições. A silhueta usa a interseção dividida pela união das máscaras. A cor considera somente a área interna comum às três variantes e à referência. Essas duas métricas incluem as oito vistas. A mudança de máscara comum impede comparar diretamente os erros de cor com o ensaio anterior.

O ajuste conjunto expôs um traço na diagonal traseira direita da capivara principal, sem anotação para confirmar a posição. A emenda na testa e a distância entre olho e focinho ainda requerem revisão. As regressões por vista impedem promover a deformação a padrão. O pescador e o baú não apresentaram pares de arcos elegíveis. Esta comparação não gera aprovações na fase 2.

Após o ensaio de visibilidade, executar `python scripts/beta_eye_volume.py` e `python scripts/beta_eye_volume_review.py`. [Medições e limites por nível](experimentos/eye-volume.json). A comparação visual fica em `data/experiments/eye-volume/comparison.png`.

## Continuidade da pintura na testa

### Repintura depois do ajuste de volume

A comparação no Godot abrange 36 arquivos estáticos, com oito direções, três níveis e três versões para cada um dos quatro controles. A capivara e o gato utilizam o ajuste conjunto de volume e a máscara de proteção dos olhos. O pescador e o baú utilizam a geometria original e a textura inteira como controles. A versão de tons aproxima as cores de superfícies lisas quando uma amostra tem apoio de pelo menos duas outras câmeras visíveis. A versão de remoção também substitui marcas escuras sem evidência próxima nas projeções. A tabela apresenta diferenças médias em relação à pintura anterior de cada malha. Valores negativos indicam menor erro.

| Controle | Tons, cor | Tons, bordas | Com remoção, cor | Com remoção, bordas |
|---|---:|---:|---:|---:|
| Capivara | −0,01933 | −0,00035 | −0,02048 | ≈ 0 |
| Gato | −0,01052 | −0,00115 | −0,02769 | −0,00716 |
| Pescador | −0,16858 | +0,01910 | −0,18994 | +0,03609 |
| Baú | −0,88141 | −0,02358 | −0,88141 | −0,02358 |

A remoção danificou a boca do gato mesmo com erro médio menor. O pescador perdeu precisão de borda em 15 de 24 vistas. As duas estratégias permanecem restritas ao estudo. A alternativa localizada usa a distância entre os olhos para alinhar a faixa superior à referência frontal. Restringe a transferência à superfície visível, preserva os pixels protegidos e reduz o peso nas bordas. A variação de cor na referência central bloqueou a intervenção nas listras do gato nos três níveis. Na capivara com volume ajustado, o erro médio de borda diminuiu 0,01413 e o de cor diminuiu 0,00314. Houve aumento de erro de cor em 9 das 24 vistas.

### Arquivos do estúdio privado

O painel gera a opção Testa ajustada sobre a malha principal sem a deformação experimental. A opção exige o reconhecimento prévio dos olhos, faixa central uniforme e pelo menos quatro pixels frontais que passam de intensidade abaixo de 85 para acima de 135 na prévia. A capivara recebeu a alternativa. O gato manteve somente a opção de olhos. Pescador e baú permaneceram sem as duas propostas.

Na reimportação dos arquivos do painel no Godot, o risco escuro central desapareceu nas três direções frontais da capivara. O erro de borda caiu 0,03478 de frente, 0,00108 na diagonal esquerda e 0,01592 na direita. O erro de cor aumentou respectivamente 0,07651, 0,00827 e 0,04068. Permanecem pequenas manchas acima do focinho e uma descontinuidade junto à fruta. A correção fica separada do pacote principal. A amostra confirma o comportamento do painel nesses controles e não conta para as aprovações da fase 2.

Após o ensaio de volume facial, executar com o Python do projeto, em ordem, `scripts/beta_surface_consensus.py`, `scripts/beta_forehead.py`, `scripts/beta_surface_review.py` e `scripts/beta_forehead_panel.py`. [Resultados dos quatro controles](experimentos/surface-consensus.json) e [arquivos do painel](experimentos/forehead-panel.json). A comparação dos downloads fica em `data/experiments/surface-consensus/panel/capy.png`.

## Proteção do focinho e das bochechas

A avaliação de pintura paralela protege os traços antes de calcular as diferenças nas oito vistas. A referência frontal deve apresentar olhos em arco e uma boca central ou narinas pareadas compatíveis com a pintura original. Se o contraste da versão reduzida for insuficiente, três limiares de luminância devem localizar a mesma marca em uma faixa de 6% da distância entre os olhos. A profundidade no centro da marca delimita a região a preservar. A confirmação de dois traços horizontais em cada perfil ativa a proteção adicional da tinta escura nas bochechas. A área protegida se estende às margens das ilhas de textura.

### Reprodução da perda de tinta

O teste usa a remoção experimental que fragmentou a boca do gato no estudo de continuidade. Os GLBs foram reimportados no Godot. A janela frontal de medição tem largura de 60% e altura de 38% da distância entre olhos. Seu centro é medido na imagem de controle do modelo principal e transferido aos níveis reduzidos. Cada número de pixels compara com a imagem renderizada antes da remoção, no mesmo nível.

| Gato | Pixels alterados na janela sem proteção | Com proteção | Amostras da textura recuperadas no focinho | Nas bochechas |
|---|---:|---:|---:|---:|
| Principal | 468 | 0 | 2.020 | 185 |
| LOD 1 | 529 | 0 | 497 | 51 |
| LOD 2 | 637 | 0 | 117 | 11 |

Na capivara, a janela já permanecia idêntica nos três níveis. O pescador e o baú não acionaram o detector. A restauração mantém eventuais problemas do original, inclusive bigodes fragmentados. O número de amostras recuperadas nas bochechas não comprova a fidelidade do desenho. A rotina de remoção continua fora da geração automática.

Na avaliação independente da pintura paralela original dos quatro controles, as 12 propostas foram bloqueadas. Três falharam em cobertura, cinco nos olhos, uma nas marcas pequenas e três na avaliação das vistas. A conferência das 100 pranchas v1 não encontrou correspondências do detector de olhos desenhados. O resultado tem alcance restrito aos controles ilustrados e não acrescenta aprovações à fase 2.

Após o estudo de continuidade, executar `python scripts/beta_facial_ink.py`. [Medições por nível e direção](experimentos/facial-ink.json). A imagem local fica em `data/experiments/facial-ink/comparison.png`.

## Registro local entre projeção e referência

### Protocolo de desenvolvimento

O ensaio usa as malhas principais disponíveis localmente para os 100 identificadores do conjunto v1. A presença atual de um arquivo não altera a falha técnica registrada na rodada congelada. Cada modelo já foi reconstruído com oito vistas. Somente a etapa adicional de transferência usa quatro imagens, frente, traseira e os dois perfis. As diagonais servem de controle para essa etapa. A amostra já orientou o desenvolvimento e não comprova generalização em novas ilustrações.

O registro calcula o fluxo óptico de Farnebäck da pintura renderizada até a referência e na direção inversa. A filtragem rejeita deslocamentos de 24 pixels ou mais, erro de retorno de pelo menos 1,5 pixel, regiões transparentes, bordas externas e mudanças de área local fora do intervalo de 0,55 a 1,70. A resolução de cálculo é de 512 × 512 por vista. Os resíduos de cor chegam à textura pelas coordenadas UV visíveis. A geometria permanece fixa.

- **Direta** usa a mesma posição na referência e a mesma máscara de confiança do fluxo. Isola o efeito de deslocar a amostra.
- **Alinhada** usa a posição correspondente calculada pelo fluxo.
- **Tons** suaviza o campo de correção alinhado na textura antes da aplicação.

A métrica de cor é a diferença absoluta média dos canais RGB na região opaca comum. A de borda é a diferença absoluta média da intensidade do gradiente. Ambas favorecem erros menores. A seleção experimental rejeita qualquer aumento de uma das medidas nas quatro vistas de origem e ordena o restante pela variação relativa média. As diagonais podem vetar essa escolha. Não há segunda tentativa após o veto. Esses critérios não medem por si só preservação de expressão, peças ou estampas.

### Resultado nas 100 malhas de controle

Foram avaliadas 400 diagonais de controle. A projeção direta apresentou a maior queda de erro médio, com piora em pelo menos uma das duas medidas em 145 diagonais. O fluxo reduziu menos o erro médio e teve piora em 150 diagonais. As variações abaixo comparam cada método ao original antes de qualquer veto.

| Método | Variação média RGB | Variação média de borda | Modelos com ambas as médias melhores | Sem piora em nenhuma diagonal e com ganho nas duas médias |
|---|---:|---:|---:|---:|
| Direta | −1,35185 | −0,09197 | 68 | 42 |
| Alinhada | −0,85717 | −0,03668 | 60 | 35 |
| Tons | −0,83832 | −0,03203 | 66 | 38 |

A escolha experimental pelas quatro vistas principais propôs 86 mudanças e preservou 14 originais. Antes da verificação, houve piora de cor ou borda em 102 diagonais. A verificação vetou 46 mudanças. Entre as 40 restantes, 39 eram diretas e uma de tons. A seleção não recupera todos os casos favoráveis da projeção direta porque a escolha ocorre antes da consulta às diagonais. A ausência de piora após o veto decorre da própria regra. A avaliação é exploratória e não substitui revisão visual ou validação em outro conjunto.

| Categoria | Propostas | Mantidas após as diagonais | Originais preservados |
|---|---:|---:|---:|
| Humanos | 20 | 10 | 10 |
| Animais | 15 | 3 | 17 |
| Veículos | 16 | 9 | 11 |
| Objetos | 15 | 3 | 17 |
| Criaturas | 20 | 15 | 5 |

[Resultados por modelo e vista](experimentos/flow.json) e [agregação por categoria e comparação no Godot](experimentos/flow-summary.json).

### Verificação no Godot

O ensaio de reimportação usa o primeiro identificador de cada categoria na ordem do manifesto, com câmera ortográfica e material sem iluminação. As cinco malhas foram reabertas a 768 × 768 por vista, em quatro versões no [teste de registro](experimentos/flow-godot.json) e cinco no [teste de preenchimento](experimentos/flow-gaps.json). A conferência verifica silhueta idêntica em cada comparação e preservação dos dados de geometria nos GLBs derivados.

O preenchimento existente com propagação pela superfície e apoio das referências reduziu o erro de cor nas 40 vistas contra o original, com queda média de 4,2952. O erro de borda diminuiu em 28. A correção adicional ficou restrita a lacunas preenchidas, com verificação de que a textura observada e as regiões protegidas ficaram intactas. A tabela compara cada ajuste extra com a versão já preenchida.

| Ajuste após preencher | Variação de cor | Variação de borda | Vistas com ganho de cor | Vistas com ganho de borda |
|---|---:|---:|---:|---:|
| Direta | −0,0990 | +0,0104 | 32/40 | 14/40 |
| Alinhada | −0,0643 | +0,0115 | 31/40 | 15/40 |
| Tons | −0,0588 | +0,0086 | 31/40 | 16/40 |

Nenhum ajuste adicional preservou simultaneamente as duas medidas nas oito vistas de um mesmo modelo preenchido. A comparação visual mostra a recuperação das pernas da vaca e das superfícies da cama pelo preenchimento. A viatura mantém falhas na dianteira e a criatura ainda apresenta marcas no rosto. Os ajustes por fluxo permanecem em avaliação, sem alteração da pintura padrão.

Para reproduzir a partir das pastas locais v1, executar com o Python do projeto, em ordem, `scripts/beta_flow.py`, `scripts/beta_flow_godot.py`, `scripts/beta_flow_godot.py --gaps` e `scripts/beta_flow_report.py`. Os painéis `comparison.png` e `mobile.png` ficam em `data/experiments/flow/godot` e `data/experiments/flow/gaps`.

## Origem da cor de reserva

O preenchimento identificava lacunas pela cor exata RGB (165, 107, 56). A correção regional pode deslocar cada canal em até 18 unidades. A área continua sem observação direta, mas deixa de corresponder à cor inicial.

### Diagnóstico em modelos anteriores

O estudo compara três texturas na mesma geometria no Godot, sem iluminação, em oito vistas de oito controles das cinco categorias. A primeira usa o preenchimento habitual. A segunda amplia a busca até 18 unidades nos pontos sem cobertura e sem proteção. A terceira também preserva pontos cujo vizinho observado mais próximo na textura está a até 36 unidades da cor de reserva. Essa proximidade não garante que ambos pertençam à mesma peça.

Variações médias da terceira versão em relação à primeira. Valores negativos indicam menor erro. A última coluna conta vistas com aumento em pelo menos um erro, inclusive variações pequenas.

| Modelo | Candidatos na superfície | Margem externa | Δ erro RGB | Δ erro de gradiente | Vistas com perda |
|---|---:|---:|---:|---:|---:|
| Viatura | 21.528 | 3.706 | −1,1026 | −0,5683 | 0 |
| SUV | 17.467 | 7.899 | −0,2595 | −0,0988 | 1 |
| Ambulância | 3.552 | 1.908 | −0,0060 | −0,0041 | 1 |
| Monge | 14.580 | 4 | −0,4669 | −0,0802 | 0 |
| Abelha | 15.149 | 4 | −1,7187 | −0,3414 | 0 |
| Vaca | 34 | 32 | −0,0003 | −0,0001 | 2 |
| Cama | 2 | 2 | ≈0 | −0,0002 | 0 |
| Mago | 42.877 | 58 | −1,2972 | −0,1153 | 0 |

Os candidatos e as margens são pontos da textura antes da proteção local. Todos os candidatos de superfície eram alcançáveis pelo preenchimento. A desconexão de peças não explicou esses resíduos. No mago, outros 7.781 pontos já observados tinham cor próxima e foram mantidos fora da busca. A comparação registra 60 de 64 vistas sem aumento dos dois erros, incluindo empates. A heurística de proximidade permanece restrita ao estudo. Os arquivos antigos não registram a origem dessas cores.

[Dados por vista](experimentos/reserve.json) · [Procedimento no Godot](../scripts/beta_reserve.py)

### Reexportação com rastreamento

O mapa por nível registra apenas áreas sem observação, sem proteção e de peso zero que conservam a cor de reserva até a projeção. O código 255 indica cor intacta, 128 indica deslocamento de até 18 por canal e 0 exclui o ponto. Alterações posteriores também excluem o ponto. A variante adicional exige melhora média de cor sobre o original e o preenchimento habitual, sem piora de cor ou distância de contornos em nenhuma vista. Permanecem os limites de contraste do seletor.

Duas malhas existentes receberam novas texturas de 512 × 512 com câmeras alinhadas, sem repetir a inferência. Na viatura, 369 dos 44.458 pontos rastreados mudaram na projeção. A recuperação alterou os 369, mas aumentou o erro de contorno nas quatro diagonais e foi rejeitada. O seletor manteve o preenchimento ancorado. No monge, todos os 6.796 pontos ficaram intactos e o seletor escolheu a votação entre vistas. A escala e o enquadramento diferem do estudo anterior. As contagens não são diretamente comparáveis.

[Resultados da reexportação](experimentos/origin-replay.json) · [Procedimento](../scripts/beta_origin_replay.py)

Esses controles avaliam a pintura em geometria fixa. Não representam novas aprovações da fase 2 nem medem a qualidade das animações.

## Concordância entre câmeras

O estúdio privado confere a recuperação da cor de reserva em perspectiva e em projeção ortográfica. Se a primeira recuperação rastreada falhar em perspectiva, o filtro mede a contribuição de cada ponto alterado nos quatro vizinhos da interpolação da textura. A projeção do erro de cor na direção da correção determina a intensidade entre zero e um. Vistas em desacordo e regiões com forte contraste podem vetar a mudança. Uma segunda tentativa local restringe os ajustes às câmeras com perda e bloqueia pontos compartilhados com as demais. A comparação final inclui o original e o preenchimento ancorado. A recuperação permanece opcional.

### Controle histórico no Godot

Oito malhas anteriores, oito ângulos por malha, sem iluminação. As versões experimentais partem do mesmo preenchimento ancorado e da faixa ampliada de cor. As médias de erro representam diferenças em relação ao preenchimento ancorado. Valores negativos indicam redução. A contagem de perdas considera qualquer aumento em cor ou gradiente, mesmo pequeno. Empates são vistas com os dois valores iguais.

| Intervenção | Δ RGB | Δ gradiente | Vistas com perda | Empates |
|---|---:|---:|---:|---:|
| Superfície | −0,61376 | −0,15090 | 4 | 9 |
| Superfície e margens | −0,61459 | −0,15127 | 4 | 9 |
| Votação em áreas uniformes | −0,66053 | −0,14767 | 4 | 9 |
| Filtro por câmera | −0,48421 | −0,08221 | 8 | 14 |
| Filtro com 25% da intensidade | −0,14045 | −0,03328 | 2 | 14 |

A versão a 25% perdeu em duas vistas da ambulância. O ganho médio foi menor que o da votação. Os casos históricos não têm mapa de origem e permanecem restritos à comparação. Os dois casos adicionais identificados por `replay__` foram medidos separadamente.

### Reexportação com origem conhecida

Oito malhas de desenvolvimento foram repintadas em resolução 512 × 512. Na viatura, o primeiro filtro manteve 88 de 369 pontos alterados. A revisão localizada na frente esquerda passou em perspectiva. Na projeção ortográfica, o erro de cor aumentou em até 0,00232 em relação ao preenchimento ancorado. A renderização independente no Godot confirmou perdas em três vistas, com aumento máximo de 0,00258 em cor e 0,00303 em gradiente. A plataforma manteve o preenchimento anterior. Nas outras sete malhas, a projeção preservou a cor de reserva. Aplicar o filtro ao preenchimento inteiro também não superou simultaneamente os controles em nenhum dos oito modelos.

O teste indica que a aprovação por uma única família de câmeras pode ocultar regressões. Nenhuma dessas variantes gerou nova aprovação da fase 2. As próximas medições devem separar erros de material já observados de lacunas de cobertura.

[Comparação no Godot](experimentos/footprint.json) · [Seleção com duas projeções](experimentos/filtered.json) · [Filtro sobre todo o preenchimento](experimentos/full-footprint.json)

Os procedimentos locais usam `scripts/beta_origin_replay.py` para as duas malhas iniciais, `scripts/beta_footprint.py` para os controles históricos, `scripts/beta_filtered.py` para as oito reexportações e `scripts/beta_full_footprint.py` para o controle de preenchimento integral. Requerem os modelos originais do estudo.

## Cores por região e origem da pintura

### Cobertura das cores nas 100 malhas de controle

A primeira medição usa as diferenças entre canais RGB encontradas em pixels opacos das oito referências. A projeção transfere valores entre pares de canais preservando a soma RGB. Esse procedimento não garante luminância perceptual constante. O teste contabiliza pontos na textura, incluindo margens, antes do preenchimento alternativo.

| Categoria | Pontos observados alterados | Pontos em lacunas alterados |
|---|---:|---:|
| Humanos | 323 | 2.670.402 |
| Animais | 196 | 3.855.915 |
| Veículos | 375 | 3.754.702 |
| Objetos | 20 | 5.245.060 |
| Criaturas | 293 | 2.698.219 |
| Total | 1.207 | 18.224.298 |

O limite global quase não identifica cores observadas em posições incorretas. A variação média do erro RGB das áreas observadas foi −0,000013 na avaliação das 800 vistas. A alteração das lacunas reduziu o erro RGB médio em 0,466, com pelo menos uma perda de cor ou gradiente em 79 modelos. A amostra contém malhas de desenvolvimento, incluindo a recuperação posterior da geração interrompida na primeira rodada. A taxa de aprovação da fase 2 permanece inalterada.

### Localização e continuidade na superfície

O segundo controle usa as oito malhas do estudo de origem da cor de reserva. Cada ponto da textura requer projeção em pelo menos duas câmeras distintas para fornecer uma correção. Uma janela de 17 × 17 pixels por vista delimita a faixa de cor local. A máscara protege traços de alto contraste. A propagação na superfície usa triângulos adjacentes com cor e orientação próximas, separados por identificador de peça quando disponível. Os triângulos sem duas observações podem receber correções dos vizinhos. As regiões protegidas conservam a textura anterior.

O Godot renderizou seis versões, incluindo o preenchimento ancorado usado como controle, sem iluminação e com geometria fixa. A tabela apresenta diferenças médias em 64 vistas. Valores negativos indicam menor erro. Uma perda corresponde a aumento em qualquer uma das duas medidas.

| Correção | Δ RGB | Δ gradiente | Vistas com perda |
|---|---:|---:|---:|
| Limites globais em lacunas | −0,04084 | +0,00091 | 31 |
| Local em pontos observados | −0,98601 | +0,05451 | 36 |
| Local em lacunas | −0,22828 | −0,02065 | 24 |
| Local nas duas regiões | −1,21490 | +0,03175 | 30 |
| Propagação pela superfície | −1,10940 | +0,00511 | 23 |

A propagação reduziu o erro médio de cor nos oito modelos. Monge e mago preservaram as duas medidas nos oito ângulos. O SUV apresentou perdas nos oito ângulos, com aumento médio de 0,11155 no erro de gradiente. As mudanças de cor permanecem experimentais.

### Decisão no estúdio privado

A auditoria local encontrou pontos com a cor de reserva marcados simultaneamente como lacunas e como parte da cabeça nos 44 mapas de cabeça disponíveis. A sobreposição somou 1.828.977 pontos de textura. Nenhum dos cinco mapas de rodas apresentou a mesma sobreposição. Os mapas podem pertencer a versões de uma mesma ilustração e as contagens incluem margens.

Na preparação da alternativa de pintura, a plataforma verifica por nível os pontos efetivamente modificados pelo preenchimento ancorado dentro dessas máscaras. A restauração só pode substituir esse preenchimento se passar pelos controles de cor, contornos e contraste nas oito vistas em perspectiva e ortográficas. O campo `source_guard` do relatório registra a sobreposição e a elegibilidade.

Na exportação histórica avaliada, 45.219 dos 720.741 pontos modificados coincidiam com a proteção. A restauração reduziu o desvio médio de contornos de 0,20853 para 0,20840, mas elevou o erro RGB de 46,89010 para 46,91305. A etapa em perspectiva rejeitou a alteração antes da avaliação ortográfica.

[Limites globais](experimentos/chroma.json) · [Renderizações medidas no Godot](experimentos/material.json) · [Inventário de máscaras](experimentos/source-masks.json) · [Decisão de restauração](experimentos/guard.json)

Os procedimentos locais correspondentes são `scripts/beta_chroma.py`, `scripts/beta_material.py`, `scripts/beta_source_masks.py` e `scripts/beta_guard.py <pasta-da-exportação>`. As referências e exportações permanecem locais.
