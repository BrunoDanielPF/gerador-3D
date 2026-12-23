# Histórico técnico até a revisão a688320

Registro de estudos anteriores. A configuração vigente está no [README](README.md).


Protótipo de reconstrução de imagens em modelos 3D com animação opcional de peças rígidas, com inspeção no navegador e exportação GLB para Godot 4. O processamento utiliza a GPU NVIDIA local, com inferência sem chave de API.

**Estado: pesquisa aplicada e protótipo experimental.** O estudo avalia fidelidade de forma, profundidade, componentes e pintura. Os modelos exportados exigem revisão para uso em jogos.

O [plano de pesquisa](docs/PLANO-EVOLUCAO-RECONSTRUCAO.md) organiza hipóteses, experimentos, controles e critérios de adoção. Resultados locais, variantes recusadas e estratégias pendentes são registrados separadamente; ganhos de projeção não equivalem a ganhos de geometria ou textura.

## Qualidade da pintura e movimento

A opção experimental **Projeção facial única** reduziu a duplicação de olhos e focinhos nas duas diagonais dos veículos com personagens. A geometria permaneceu idêntica. As referências do pescador e do baú foram preservadas. A opção **Manter resolução da textura nos níveis leves** reduziu o erro de bordas em 43,7% no LOD 1 e 68,3% no LOD 2 na comparação com os mestres. O custo médio do GLB no LOD 2 passou de 223 para 884 KB.

![Antes e depois nos dois lados e na vista frontal](docs/images/paint-detail/faces.jpg)

O [estudo de pintura e colisão](docs/PINTURA-E-COLISAO.md) reúne os recortes de nitidez, as capturas do Godot, as medições no Android emulado e as limitações. O pacote animado inclui cenas opcionais com colisores por componente, ferragens no baú e articulações de membros em personagens compatíveis.

## Peças animadas no navegador e no Godot

O modo multivista para jogos inclui a opção **Preparar peças animadas**. O gerador registra observações nas oito vistas, calcula cortes no mestre e compartilha os pivôs entre três níveis de detalhe. O navegador reproduz o clipe e permite pausá-lo e baixar cada GLB animado. O modelo estático permanece disponível.

O [estudo de articulação](docs/ARTICULACAO.md) avaliou quatro modelos em três níveis, uma geração completa do baú e três controles adicionais. O Godot 4.7.1 importou e reproduziu os 15 clipes verificados. A comparação utiliza capturas do visualizador em Android 15 emulado. O nível mais leve reduziu o tempo de abertura, com perda visível de detalhes nos rostos.

![Visualizador no Android emulado com modelos estáticos e animados](docs/images/articulation/android.jpg)

## Estudo anterior de peças móveis

A [reconstrução por partes](docs/PECAS-RIGIDAS.md) separou oito rodas, a tampa do baú e a cabeça do pescador em quatro GLBs. O Godot verificou dez pivôs em 200 poses. Lanterna e chaleira ficaram para revisão. A ferramenta experimental de linha de comando preserva o original e acrescenta entre 2,1% e 19,4% de triângulos nas quatro amostras aceitas.

![Peças móveis isoladas e poses de teste](docs/images/rigid-parts/comparison.jpg)

## Resultados da validação multivista

A preservação de topologia reduziu o erro médio de profundidade em **44,59%** e o de contorno em **55,28%** frente à redução anterior. Ambos diminuíram em cada uma das 120 comparações com o mestre denso (cinco modelos, três níveis e oito vistas). Os 30 GLBs passaram na importação estrutural no Godot. A opção está disponível na exportação de jogos. O modo fiel mantém a densidade original.

![Comparação de detalhes nos níveis de jogo](docs/images/paired-levels/details.png)

A [chaleira reservada](docs/CHALEIRA.md) expôs quatro faces colapsadas em uma de três gerações. A recusa original e o ensaio posterior em cópia estão registrados separadamente. A transferência de pintura reduziu o erro RGB nas diagonais da chaleira entre 34,66% e 41,28%. Nos quatro controles, o ganho de 0,7% a 1,1% ficou abaixo do critério de adoção. A [revisão facial](docs/OITO-REFERENCIAS.md) encontrou apenas uma projeção compatível em vinte possibilidades. Pintura transferida e deformação facial permanecem experimentais.

[Protocolo e decisões](docs/META-CONTROLES-COERENTES.md) · [Métricas por modelo](docs/DETALHES-LOD.md)

## Reconstrução densa por padrão

A geração preserva a malha densa reconstruída. **Otimizar para jogos** é uma escolha explícita de exportação; somente esse modo aplica orçamento de triângulos, LODs e faces marcadas opcionais. O orçamento não condiciona a inferência neural. A interface e a API utilizam a resolução de reconstrução 256 por padrão.

A auditoria preservou os 224.166/490.578/497.708/373.196 triângulos dos mestres de pescador/gato/capivara/baú, sem deslocamento de vértices. O pescador também foi exportado com UV de 1.024 px, mantendo todos os triângulos. [Auditoria, limites e comportamento dos modos](docs/MALHA-DENSA-E-PERFIS.md).

## Comparação de motores e profundidade

O estudo E01 comparou TripoSR e Hunyuan mini com a mesma imagem frontal, sem redução da malha, nos quatro controles. O mini aproximou melhor o contorno médio das vistas reservadas, mas piorou a frente em todos os casos; nenhuma substituição foi aprovada.

Em E02, um campo de profundidade preservou a projeção frontal e reduziu o erro médio reservado do gato em 16,8%. Regressões por ângulo impediram sua adoção. O ganho é geométrico localizado e não comprova recuperação de detalhes ou correção da pintura.

![Comparação real do gato: referência, controle e profundidade em duas intensidades](docs/images/single-view-study/cat-depth.webp)

[Protocolo e resultados da comparação de motores](docs/MOTORES-E-PROFUNDIDADE.md).

## Profundidade por faixas: ganho local e limite de transferência

O refinamento por três faixas suaves utiliza as vistas cardinais e reserva as quatro oblíquas. A seleção conservadora reduz automaticamente a intensidade quando a geometria ou alguma vista de treinamento regride. Nos controles TripoSR de imagem única, gato e capivara passaram nos critérios de contorno com ganhos de 6,0% e 8,6%, também repetidos sob perturbação das máscaras.

**Nos mestres multivista atuais, o ganho foi inferior a 1% ou inexistente.** Nenhuma variante foi aplicada à geração padrão. O ensaio não resolve os detalhes faciais ou a pintura; delimita onde uma deformação ampla de profundidade ajuda e onde ela se torna insuficiente.

![Pescador: referência, mestre atual e variante de profundidade não promovida](docs/images/depth-bands/fisher-dense.webp)

[Protocolo, comparações dos quatro objetos e teste de sensibilidade](docs/PROFUNDIDADE-POR-FAIXAS.md). O diagnóstico regional subsequente está documentado abaixo.

## Forma regional e consistência das correspondências

Seis deformações regionais de cabeça foram testadas, preservando a frente e o exterior. Nenhuma passou nos critérios de pontos, contorno local e integridade. A auditoria epipolar identificou conflitos nos quatro pares laterais anotados do gato e nos quatro da capivara, mesmo com margem de ±2 px, sob as câmeras atuais. Esse diagnóstico independe da malha e da pintura, mas depende das câmeras e das identidades assistidas; não determina sozinho qual delas está incorreta.

![Pescador: referência, mestre denso, LOD 0 cinza e o mesmo LOD com pintura](docs/images/regional-rays/fisher-stages.webp)

[Comparações dos quatro controles, testes regionais e auditoria de correspondências](docs/DIAGNOSTICO-REGIONAL-E-CONSISTENCIA.md). A geração padrão permanece preservada. A próxima investigação precisa resolver a consistência dos pares antes de voltar a utilizá-los como alvos de forma. 319 testes Python e 32 JavaScript aprovados nesta rodada.

## Controles coerentes e entrega Godot

A rodada de 11–12/12/2026 executou dez inferências sobre vistas renderizadas de malhas conhecidas, incluindo um robô procedural novo com protocolo congelado. O enquadramento com canvas preservado melhorou o baú no critério local, mas não apresentou ganho consistente nas outras classes. A pintura única no mestre reduziu o erro RGB em apenas 0,7%–1,1%; nenhuma dessas variantes substituiu o padrão.

![Pescador: origem colorida, geometria conhecida e duas reconstruções com orientação fixa](docs/images/coherent-study/fisher-canonical.webp)

**Correção aplicada às novas exportações:** o pacote Godot inclui `model.tscn` e o script que ativa as cores por vértice nas superfícies correspondentes. O GLB original permanece intacto. A conferência final passou em 49/49 arquivos no Godot 4.7.1; um teste separado extraiu o ZIP real e carregou sua cena com as cores ativadas.

[Protocolos, comparações dos quatro controles, robô reservado e limites](docs/CONTROLES-COERENTES-E-ATLAS.md). [Meta e pendências](docs/META-CONTROLES-COERENTES.md). A fidelidade de forma/pintura ainda não atingiu o objetivo de adoção. 323 testes Python e 32 JavaScript aprovados.

## Enquadramento conjunto e reconstrução facial ampliada

A rodada seguinte executou 18 inferências geométricas e três consultas de aparência. A normalização comum das quatro vistas melhorou contorno e posições de superfície em parte dos controles 3D conhecidos, mas não transferiu o ganho às quatro imagens originais. A hipótese de câmera paralela reduziu incompatibilidades entre pares anotados, sem validar as câmeras ou resolver as oblíquas.

Recortes frontais ampliados, com TripoSR e Hunyuan Mini, recuperaram relevo facial reconhecível em alguns casos, mas perderam fidelidade nas laterais. Uma avaliação de aparência na mesma malha comparou projeção cardinal, campo de cor aprendido e combinação com pixels frontais. A combinação melhorou a frente do pescador, utilizada na pintura, mas não a média das vistas reservadas. Nenhum candidato foi promovido.

![Pescador: referência e três estratégias de pintura sobre a mesma cabeça experimental](docs/images/joint-head-study/fisher-appearance.webp)

[Protocolo, comparações dos quatro modelos, falhas de avaliação corrigidas e próximos experimentos](docs/ENQUADRAMENTO-E-CABECAS-FRONTAIS.md). Nove ajustes adicionais separaram posicionamento e forma: o TripoSR do gato melhorou 17,6% contra seu próprio encaixe frontal, mas continuou pior que o controle reajustado. Nenhuma cabeça aprovada. 333 testes Python e 32 JavaScript passaram. A meta continua ativa; seguem a conferência dos recortes/câmeras e a investigação de outro motor antes da montagem no corpo.

## Rastreabilidade dos recortes e calibração de câmeras

As 32 vistas dos quatro controles foram restauradas ao canvas comum e reproduzidas de volta com RGBA idêntico. Novos uploads registram explicitamente a transformação entre célula da prancha e referência preparada, sem modificar seus pixels.

Em 32 ajustes sobre malhas e câmeras conhecidas, a restauração reduziu o erro reservado de posição para 0,64–1,72 px quando a família de projeção era correta. Esse é um ganho de calibração no controle conhecido. **Nos desenhos originais, as órbitas comuns continuaram piores em contorno que as câmeras anteriores por vista; nenhuma foi adotada.** Os pontos faciais também não ficaram suficientemente consistentes para autorizar deformações.

![Controle do pescador com câmera conhecida: recortes independentes e coordenadas restauradas](docs/images/camera-frames/fisher-known-perspective.webp)

[Método, tabelas, limites e comparações dos quatro objetos](docs/RECORTES-E-CALIBRACAO-COMPARTILHADA.md). 337 testes Python passaram. O próximo eixo de qualidade é comparar outra arquitetura, mantendo os controles e a preparação rastreável.

## TripoSG: nova arquitetura executada localmente

O ensaio congelado gerou pescador, gato, capivara e baú com TripoSG, 50 passos e extração densa 256. As quatro saídas foram fechadas, com 219–488 mil triângulos e cerca de dois minutos por objeto. Offload e precisão controlada permitiram executar na GPU local de 6 GB, sem alterar as dependências principais ou aplicar redução de faces.

![Pescador: referência, dois enquadramentos do mestre atual e TripoSG](docs/images/triposg-study/fisher-geometry.webp)

**Nenhuma variante foi promovida.** O contorno piorou com as câmeras anteriores; uma segunda comparação, com orçamento equivalente de calibração, também recusou os quatro casos. O baú melhorou a média oblíqua nesse segundo protocolo, mas regrediu em outras vistas. Executabilidade não foi confundida com qualidade.

[Configuração, custos, falha de precisão recuperada, recortes faciais e comparações dos quatro objetos](docs/TRIPOSG-E-CALIBRACAO-EQUIVALENTE.md). A próxima hipótese compara geração conjunta de forma e aparência em 3D, mantendo a avaliação da pintura separada da forma. A meta permanece ativa.

## Forma e aparência conjuntas: perdas isoladas

O ensaio com trellis.cpp/TRELLIS.2 gerou os quatro controles na GPU de 6 GB, preservando saídas densas de 272 mil a 5,58 milhões de triângulos. **Nenhum candidato superou os controles**, tanto com câmeras fixas quanto com orçamento equivalente de calibração. Plano indevido no gato, achatamento do baú e perda de detalhes entre vistas impediram a adoção; aumentar o número de faces não resolveu a fidelidade.

Sobre a mesma superfície do pescador, um controle de bake reduziu em **64,7%** o erro RGB entre campo 3D e UV ao substituir Box UV por Xatlas, mantendo exatamente os triângulos e o tamanho do atlas. Esse ganho é restrito ao piloto comunitário: o projetor padrão já utiliza Xatlas. Detalhes ausentes no campo não são recuperados pela troca de UV.

![Mesmo campo e mesma geometria do pescador: comparação real de métodos UV](docs/images/native-appearance/frozen-uv.webp)

[Configuração, dez comparações reais, memória, topologia, recusas e próximas hipóteses](docs/FORMA-APARENCIA-NATIVA-E-UV.md). 340 testes Python passaram. Seguem pendentes a validação da implementação contra uma referência equivalente, o condicionamento multivista do novo motor e a qualidade necessária para congelar um candidato, transferir aparência aos LODs e validar outra entrada no Godot.

A seleção entre duas sementes pela silhueta cardinal reduziu o erro oblíquo do gato experimental de 45,73 para 29,12 px, mas o mestre atual atingiu 4,79 px. A capivara regrediu ligeiramente. Nenhuma substituição aprovada. [Comparação das quatro classes](docs/FORMA-APARENCIA-NATIVA-E-UV.md#regeneração-com-duas-sementes).

## Quatro ou oito referências

Em quatro controles 3D, a interpolação de posições para oito entradas piorou a precisão da superfície em todos os casos. O ajuste pelas oito silhuetas melhorou o contorno médio em três casos, com regressão de profundidade no baú. Nenhuma alteração no padrão. [Medições em 32 vistas reservadas](docs/OITO-REFERENCIAS.md).

![Comparação em ângulo reservado](docs/images/eight-input/comparison.jpg)

A correção local das bordas visíveis reduziu o erro de contorno e de posição da superfície nos 32 ângulos intermediários de malhas conhecidas. Nas pranchas originais o ganho foi pequeno e o baú regrediu. A variante segue experimental. [Comparações e limites](docs/OITO-REFERENCIAS.md#correção-local-pela-silhueta-visível).

![Ajuste local em malhas conhecidas](docs/images/eight-input/flow.jpg)

A compensação de escala e deslocamento antes da deformação piorou oito de oito médias nos controles conhecidos. A proteção experimental preservou a malha do baú ao detectar duas inversões persistentes. [Resultados por objeto](docs/OITO-REFERENCIAS.md#compensação-de-enquadramento-antes-da-deformação).

A concordância entre vistas na grade 3D preservou a orientação das faces nas oito tentativas das pranchas. Sete médias de contorno melhoraram, mas 11 de 32 vistas individuais pioraram. A variante permanece experimental. [Cobertura e comparações](docs/OITO-REFERENCIAS.md#concordância-entre-vistas).

A restrição por máscaras de cabeça reduziu o erro local em menos de 2%. As vistas reservadas contestaram de 13,9% a 34,6% dos vértices movidos. A variante foi recusada. [Avaliação de visibilidade e identidade](docs/OITO-REFERENCIAS.md#visibilidade-e-identidade-da-cabeça).

A reprojeção revelou conflitos fora da silhueta em 86,2% das contestações do gato e 80,6% das da capivara. No pescador predominam os conflitos internos. Restringir a seleção ao centro das máscaras eliminou também pontos apoiados. [Mapa de conflitos](docs/OITO-REFERENCIAS.md#conflitos-dentro-e-fora-do-objeto).

Ajustar a câmera pela parte inferior piorou o contorno da cabeça ou da tampa em 22 de 28 vistas. Em oito delas a melhora do objeto inteiro ocultou essa regressão. [Avaliação por região](docs/OITO-REFERENCIAS.md#transferência-do-ajuste-de-câmera-entre-regiões).

A proteção simultânea das regiões superior e inferior selecionou 12 de 28 ajustes de câmera. Na diagonal direita da capivara o erro do olho caiu de 28,35 para 23,36 px. O erro residual e a falta de ganho facial consistente impediram a adoção. [Comparações e pontos individuais](docs/OITO-REFERENCIAS.md#proteção-simultânea-de-duas-regiões).

A reprojeção frontal dos olhos reduziu o erro frontal nos três personagens, mas preservou a duplicação no gato e piorou quatro das seis diagonais. [Recortes e medições com a geometria fixa](docs/OITO-REFERENCIAS.md#projeção-frontal-dos-olhos).

A remoção das marcas laterais no GLB do gato eliminou o terceiro olho nas diagonais e apagou o olho nos perfis. Na malha atual, a melhor posição compartilhada entre frente e perfil ainda apresenta 16 a 19 px de erro no gato. [Comparação em cinco vistas e teste de visibilidade](docs/OITO-REFERENCIAS.md#visibilidade-compartilhada-dos-olhos).

A deformação local reduziu o erro dos três centros visíveis nas diagonais do gato de 19,46, 18,27 e 16,98 px para 9,09, 4,37 e 10,08 px. A [validação por raios](docs/OITO-REFERENCIAS.md#visibilidade-por-raios) recuperou uma medição omitida pelo teste por pixel. A regressão na capivara e a perda de silhueta impediram a adoção. [Comparativo das duas estratégias de deformação](docs/OITO-REFERENCIAS.md#deformação-facial-por-triangulação).

A leitura pelo centro do texel reduziu o erro de transferência da pintura do mestre em 96 de 96 comparações. A redução média no LOD0 variou de 22,50% a 41,03% conforme o modelo. A fidelidade ao desenho original ainda varia entre vistas. [Resultados por nível e imagens dos quatro modelos](docs/OITO-REFERENCIAS.md#transferência-pelo-centro-do-texel).

A seleção de cores por vizinhança UV reduziu as transições fortes entre vistas nos quatro mestres. Só 5 de 16 diagonais melhoraram em relação aos desenhos, resultado insuficiente para adoção. [Recortes ampliados e análise das emendas](docs/OITO-REFERENCIAS.md#emendas-no-mestre-por-vizinhança-uv).

O registro dos contornos antes da pintura reduziu o erro RGB em 13 das 16 diagonais reservadas. O baú apresentou a maior melhora no alinhamento das máscaras e uma regressão na pintura. [Comparação entre registro integral e preenchimento de lacunas](docs/OITO-REFERENCIAS.md#registro-da-referência-antes-da-pintura).

A propagação pela superfície preencheu 88.499 texels sem alterar as amostras observadas. O erro RGB médio caiu nos três personagens e subiu 0,90% no baú. [Comparação com validação local e sete vistas](docs/OITO-REFERENCIAS.md#continuidade-da-superfície-e-vistas-adicionais).

A amostragem pelo centro do pixel melhorou 32 de 32 diagonais em controles com câmeras conhecidas e 7 de 16 nas pranchas desenhadas. [Separação entre erro de leitura e preenchimento de lacunas](docs/OITO-REFERENCIAS.md#controle-de-pintura-com-câmeras-conhecidas).

## Redução opcional com preservação de topologia

No modo multivista, selecionar a exportação para jogos e marcar **Preservar topologia nos níveis de jogo**. O recurso exige PyMeshLab, uma malha fechada e orientada e não pode ser combinado com a substituição de rodas ou a proteção de acessórios finos. O modo fiel continua preservando a malha densa por padrão.

Na avaliação reservada da chaleira, o candidato reduziu os erros de profundidade em 48% a 61% e de contorno em 58% a 74% frente ao redutor anterior. A validação adicional usou os três GLBs extraídos do pacote do produto no Godot. A transferência de pintura permanece experimental. [Protocolo, imagens e limitações](docs/CHALEIRA.md).

![Níveis de jogo da chaleira extraídos do ZIP](docs/images/kettle/export.png)

## Preservação de detalhes nos níveis de jogo

A redução com preservação de topologia diminuiu o erro de profundidade em 44,59% e o de contorno em 55,28% em relação ao mestre. Os 30 GLBs passaram no Godot. A cor melhorou em 109 de 120 comparações com o mestre e em 28 de 60 diagonais das referências. [Recortes, métricas e limites da avaliação](docs/DETALHES-LOD.md).

## Validação em objeto inédito

A lanterna procedural foi reconstruída a partir de quatro vistas e avaliada nas quatro diagonais reservadas. O mestre preservou 328.828 triângulos. A transferência de pintura reduziu o erro nas 12 comparações, com ganho de 3,77% no LOD0, abaixo da meta de 10%. O Godot 4.7.1 importou e instanciou os sete GLBs. A variante permanece experimental. [Protocolo, medições e limitações](docs/LANTERNA.md).

![Lanterna de referência, projeção direta e transferência do mestre](docs/images/lantern/mobile.png)

## Como uma referência vira um modelo

A sequência utiliza o **pescador**, com oito vistas, como estudo principal. Os recortes documentam entradas, diagnósticos e renderizações reais, incluindo as limitações observadas no protótipo.

### 1. Separação e conferência das vistas

A prancha é dividida em oito imagens, com remoção de fundo e conferência da ordem. No fluxo atual, quatro vistas cardinais condicionam a geometria; as demais também ajudam nos diagnósticos e refinamentos.

![Oito vistas recortadas e preparadas](docs/images/pipeline/01-referencias.webp)

### 2. Análise de bordas e contornos

O limite do objeto e as bordas da imagem são destacados para inspeção. Esse mapa auxiliar não é um condicionamento neural extra nem uma garantia de reconstrução correta.

![Contornos e bordas observados nas referências](docs/images/pipeline/02-bordas.webp)

### 3. Caracterização das cores

A paleta mostra cores medidas dos pixels do objeto. A pintura posterior ainda precisa respeitar a identidade das peças e a visibilidade entre vistas.

![Paletas medidas e referências correspondentes](docs/images/pipeline/03-paleta.webp)

### 4. Reconstrução do volume sem pintura

A superfície estimada pode ser explorada em 3D antes da textura. Isso ajuda a distinguir defeitos de forma de problemas introduzidos na pintura.

![Volume real reconstruído, com material cinza](docs/images/pipeline/04-volume.webp)

### 5. Profundidade relativa da superfície

O mapa representa a profundidade da superfície reconstruída em relação à câmera. Não mede distâncias físicas reais a partir do desenho.

![Profundidade relativa calculada da malha](docs/images/pipeline/05-profundidade.webp)

### 6. Identificação de regiões e alinhamento

Modelos locais propõem partes e máscaras. As regiões destacadas são hipóteses; podem confundir acessórios, outras faces ou o próprio veículo e precisam passar por verificações.

![Hipóteses de regiões da cabeça nas referências](docs/images/pipeline/06-regioes.webp)

### 7. Projeção da pintura na superfície

As imagens são projetadas nas partes visíveis e exportadas como textura UV. O ensaio denso do pescador mantém 224.166 triângulos antes e depois da pintura. As emendas e os desalinhamentos visíveis continuam pendentes.

![Malha densa preservada antes e depois da pintura UV](docs/images/regional-profiles/fisher-dense-uv.webp)

### 8. Avaliação e comparação das variantes

O ciclo experimental separa mestre cinza, LOD cinza e pintura, com rejeição de regressões entre vistas. O contrato automatizado de olhos fechados não cobre olhos abertos e barba do pescador; a última coluna registra a manutenção do controle nesse ensaio.

![Pescador: referência, volumes cinza, pintura atual e controle mantido](docs/images/pipeline/08-avaliacao.webp)

O pacote disponibiliza malha principal, materiais e colisão para Godot, com LODs somente no modo de otimização. A exportação opcional de peças acrescenta arquivos com esqueleto e um clipe de demonstração. Os registros de referência/análise utilizam [um script reproduzível](scripts/build_readme_images.py) e [fontes rastreáveis](docs/images/pipeline/sources.json); a etapa UV densa utiliza [seu próprio ensaio reproduzível](scripts/smoke_dense_uv.py) e [fontes das novas imagens](docs/images/regional-profiles/sources.json).

## Auditoria de qualidade: mestre, LOD e pintura

A auditoria E00 compara mestre denso, três LODs e pintura em **pescador, gato, capivara e baú**, nas oito vistas, com preservação dos controles originais.

| Caso | Erro de contorno: mestre → LOD 0 | Erro RGB: LOD 0 → LOD 2 |
| --- | ---: | ---: |
| Pescador | 3,833 → 3,834 px | 0,06255 → 0,06511 |
| Gato | 4,028 → 4,028 px | 0,11543 → 0,12496 |
| Capivara | 4,399 → 4,214 px | 0,09888 → 0,10548 |
| Baú | 3,302 → 3,299 px | 0,05045 → 0,05152 |

O desacordo com a referência já aparece no mestre. O LOD 0 preserva quase todo o contorno global; há perda de relevo, cuja aparência os mapas de normais ajudam a recuperar. Gato e capivara também passam por reconstrução de rodas, separada nos controles adicionais. A pintura tem maior erro nas oblíquas e piora na média dos LODs menores. RGB não é uma nota de nitidez nem prova que um olho esteja correto; cobertura e limitações estão no relatório.

Referência → mestre cinza → LOD 0 cinza → LOD 0 com cor, sem luz adicional:

![Comparação real das etapas no pescador](docs/images/stage-quality/fisher-overview.webp)

[Relatório E00 e protocolo](docs/AUDITORIA-MESTRE-LOD-PINTURA.md) · [Comparação dos quatro modelos](docs/images/stage-quality/all-models.webp). A auditoria identificou contatos não manifold nos dois LODs menores do gato. A duplicação facial e a correção desses contatos permanecem pendentes.

## Estudo de componentes da cabeça

A distinção entre núcleo facial e cabeça com orelhas, chapéu e fruta recuperou componentes omitidos pela entrada regional anterior. O protocolo inclui quatro controles e três inferências locais. Na capivara, o suporte aos componentes passou de 2/13 para 13/13 observações nas oblíquas, sem comprovar fidelidade anatômica. O baú permaneceu sem hipótese facial aceita.

![Pescador: referência, mestre cinza, regional anterior e candidata recusada](docs/images/head-bundles/fisher-mobile.webp)

**Decisão:** nenhuma candidata regional aprovada para substituir o mestre. O focinho e a estabilidade entre vistas permaneceram insuficientes. [Método, comparações e limites](docs/REGIOES-E-COMPONENTES.md).

## Estudo de correspondências faciais e forma

O protocolo utiliza identidades explícitas de olhos, ponta do nariz e narinas, com 40 observações 2D assistidas por inspeção visual. Frente e laterais ajustam os pontos; as duas oblíquas avaliam as previsões. A análise distingue triangulação livre, encaixe na superfície e alteração da forma.

| Controle | Erro mediano da previsão reservada: projeção fixa → registrada | Resultado |
| --- | ---: | --- |
| Pescador | 7,215 → 4,904 px | Melhora de projeção; focinho sem validação |
| Gato | 9,409 → 8,194 px | Um olho validado; nariz com regressão |
| Capivara | 17,670 → 12,097 px | Redução da mediana; correspondências insuficientes |
| Baú | Não aplicável | Controle sem rosto preservado |

O registro limitado utiliza silhuetas, incluindo as oblíquas, sem ajustar seus pontos faciais. **A redução da mediana é um resultado diagnóstico de projeção, não uma melhoria comprovada da geometria.** As anotações têm incerteza declarada de ±2 px e não constituem verdade anatômica independente.

![Pescador: controle registrado e duas deformações de forma recusadas](docs/images/semantic-correspondences/fisher-shape-mobile.webp)

Duas deformações limitadas do pescador preservaram topologia e região externa, mas pioraram a mediana das âncoras reservadas de 5,883 para 5,966/6,081 px e falharam no contorno local e na visibilidade. Gato e capivara não forneceram controles compatíveis de olho e focinho. **Nenhuma deformação, câmera ou textura experimental foi incorporada ao gerador padrão.**

[Protocolo, critérios, comparações dos quatro controles e decisões técnicas](docs/CORRESPONDENCIAS-SEMANTICAS.md).

## Estudo de calibração conjunta de poses e pontos

O ajuste conjunto de ângulos laterais e pontos 3D foi avaliado com a câmera frontal fixa. Quatro variantes combinam órbita da cena ou da cabeça, com pontos ou pontos e contornos cardinais. As oblíquas recebem correções interpoladas; seus pontos e silhuetas não entram no novo ajuste.

| Controle | Erro mediano reservado: fixo → órbita da cabeça com contorno | Decisão |
| --- | ---: | --- |
| Pescador | 7,215 → 6,694 px | Ganho insuficiente; regressões de contorno |
| Gato | 9,409 → 11,724 px | Regressão |
| Capivara | 17,670 → 21,001 px | Regressão |
| Baú | Não aplicável | Sem ajuste facial |

![Pescador: mesma geometria com projeções de diagnóstico](docs/images/joint-pose-points/fisher-mobile.webp)

**Resultado:** doze variantes principais recusadas. A redução do erro de treinamento não se transferiu de forma consistente às vistas reservadas. Câmeras de produção, geometria e pintura permanecem preservadas. O protocolo difere do registro anterior, que utilizava silhuetas das oblíquas; os números não representam ganhos acumulados. [Método, testes de estresse e comparações dos quatro controles](docs/AJUSTE-CONJUNTO-POSES-PONTOS.md).

## Estudo de perfis regionais: Turbo e Standard

Três novas inferências Standard utilizaram os mesmos recortes, resolução, seed e câmeras do Turbo. As malhas regionais contêm de aproximadamente 417 mil a 558 mil triângulos, sem redução para jogos. O ensaio compara pesos e passos da mesma família; não representa outra arquitetura.

| Região | Erro médio reservado: Turbo → Standard | Decisão |
| --- | ---: | --- |
| Pescador | 6,145 → 6,094 px | Ganho insuficiente e regressões por vista |
| Gato | 6,917 → 6,868 px | Ganho insuficiente e suporte incompleto |
| Capivara | 10,989 → 10,106 px | Ganho médio de 8%; perda de suporte a componentes |

![Pescador: mestre e dois perfis regionais densos](docs/images/regional-profiles/fisher-mobile.webp)

**Nenhuma troca de perfil foi adotada.** O baú permanece controle sem rosto neste ensaio regional e foi validado na exportação densa. [Método, olhos/focinho, comparações e limites](docs/MALHA-DENSA-E-PERFIS.md).

## Estratégias avaliadas

| Linha de pesquisa | Resultado observado | Situação e evidência |
| --- | --- | --- |
| Extração densa e perfil Standard | Ganhos locais de relevo, com regressões de proporção/contorno | Experimental; [extração](docs/EXTRACAO-DENSA.md), [pescador](docs/PERFIS-GEOMETRIA-PESCADOR.md), [capivara](docs/PERFIS-GEOMETRIA-CAPIVARA.md) |
| Normais e acessórios finos nos LODs | Mapas importados no Godot; preservação da vara em teste local | Opções experimentais; [relevo](docs/PRESERVACAO-RELEVO.md), [acessórios](docs/ACESSORIOS-FINOS.md) |
| Separação de carroceria e estepe | Limpeza parcial; emendas amplas persistem | [Componentes](docs/COMPONENTES-E-ESTEPE.md), [pipeline](docs/CARROCERIA-E-PIPELINE.md), [painéis](docs/ALINHAMENTO-CARROCERIA.md) |
| Registro entre vistas | Ganho isolado de contorno no baú; regressões em outros controles | [Ensaio multiclasse](docs/CONTORNOS-ENTRE-MODELOS.md) |
| Avaliação facial e identidade | Separação entre falhas de forma, pintura e correspondência | [Ciclo de avaliação](docs/CICLO-AVALIACAO-CABECA.md), [marcas faciais](docs/CORRESPONDENCIAS-FACIAIS.md) |
| Escala compartilhada e pintura neural | Ganhos restritos de projeção; dois ensaios de pintura recusados | [Escala](docs/ESCALA-E-PINTURA-NEURAL.md), [pintura neural](docs/PINTURA-NEURAL.md) |
| Bake e fontes por componente | Preservação de observações sem ganho reservado suficiente | [Bake 2K](docs/BAKE-2K-E-COMPOSICAO.md), [fontes](docs/FONTES-POR-COMPONENTE.md) |
| Mestre regional e pintura oblíqua | Ajustes e transferências sem ganho estável para adoção | [Experimentos de forma e pintura](docs/MESTRE-E-OBLIQUAS.md) |
| Completude da cabeça | Recuperação visual de orelhas/fruta na regional; forma recusada | [Máscaras e componentes](docs/REGIOES-E-COMPONENTES.md) |
| Correspondências semânticas | Redução do erro mediano de previsão; deformações recusadas | [Estudo de olhos e focinho](docs/CORRESPONDENCIAS-SEMANTICAS.md) |
| Ajuste conjunto de poses e pontos | Doze variantes sem estabilidade entre personagens | [Órbitas, pontos e contornos](docs/AJUSTE-CONJUNTO-POSES-PONTOS.md) |
| Preservação densa e perfis regionais | Exportação densa adotada; Standard regional sem ganho estável | [Modos e comparação de perfis](docs/MALHA-DENSA-E-PERFIS.md) |

Os resultados são restritos aos controles e protocolos documentados. [Testes adicionais de pintura](docs/TESTE-CEGO-PINTURA.md), [baú](docs/TESTE-GENERALIZACAO-BAU.md) e [reconstrução lateral](docs/RECONSTRUCAO-LATERAL.md) complementam a avaliação. Pesos e artefatos completos em `data/` permanecem locais; imagens curadas, medições e hashes acompanham os relatórios.

## Prioridades de pesquisa

1. Comparação de perfis de reconstrução e motores sob o mesmo protocolo de forma e correspondências.
2. Avaliação de calibração e identidade com controles preservados; o ajuste angular conjunto permanece diagnóstico.
3. Aparência coerente no mestre, preservando identidade de peças, marcas e regiões oclusas.
4. Correção topológica dos LODs menores do gato e validação dos materiais na engine.
5. Validar articulações deformáveis, rastreamento bilateral e colisão por peça em aparelhos físicos.

O [plano de evolução](docs/PLANO-EVOLUCAO-RECONSTRUCAO.md) define hipóteses e critérios de adoção. O [plano de implementação](docs/PLANO-IMPLEMENTACAO.md) e a [progressão histórica](docs/PROGRESSAO.md) registram a execução. Variantes experimentais permanecem identificadas e separadas do fluxo padrão.

Em 32 projeções pareadas, o plano indevido do gato e o achatamento do baú já aparecem antes do remesh. A próxima investigação concentra-se nas etapas até a decodificação. [Sobreposição das silhuetas e medidas](docs/FORMA-APARENCIA-NATIVA-E-UV.md#comparação-direta-do-decodificador-com-o-glb).
