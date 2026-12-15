# Progressão do gerador

O processo deste projeto compara versões reais, preserva os resultados anteriores e separa aparência de geometria. Melhorias não são aprovadas apenas por uma imagem renderizada na vista usada pela projeção.

## Aparência nativa e controle de UV — 15/12/2026

Seis execuções nativas concluíram: três pilotos do pescador e três classes adicionais sob o perfil-base congelado. Oito ajustes equivalentes de câmera não aprovaram substituição dos controles. Forma, aparência combinada e topologia foram medidas separadamente; plano indevido no gato, perda de volume do baú e detalhes insuficientes permanecem. Os campos intermediários e saídas brutas foram preservados, sem orçamento de faces.

O replay de pintura sobre 272.652 triângulos idênticos reduziu o erro campo→UV em 64,7% com Xatlas contra Box UV no pescador. Trata-se de perda de representação no piloto, não de melhoria sobre o projetor padrão, que já utiliza Xatlas. Boca/barba insuficientes já aparecem no campo 3D. Nenhuma variante promovida. 340 testes Python passaram. [Protocolos, dez imagens reais, métricas e investigação seguinte](FORMA-APARENCIA-NATIVA-E-UV.md).

## TripoSG e comparação equivalente — publicação de 15/12/2026

Nova arquitetura executada na GPU local de 6 GB com offload: quatro saídas fechadas, sem redução de faces, em cerca de dois minutos cada. Os quatro casos perderam no critério de contorno com câmeras anteriores. Oito ajustes de câmera sob protocolo comum também não aprovaram substituição; o ganho oblíquo do baú veio acompanhado de regressões nas cardinais. A falha de precisão inicial foi registrada e recuperada sem repetir a difusão do piloto; o benchmark final utilizou configuração uniforme nos quatro objetos. [Resultados, custos, recortes e recusas](TRIPOSG-E-CALIBRACAO-EQUIVALENTE.md).

## Rodada de 12/12/2026: enquadramento e reconstrução facial

Atualização de recortes/câmeras: as 32 vistas legadas foram restauradas e reproduzidas com RGBA idêntico. Novos uploads registram a transformação de pixels explicitamente. A calibração em malhas conhecidas atingiu 0,64–1,72 px de erro reservado de posição após restauração; o mesmo modelo de órbita não superou as câmeras anteriores nos desenhos originais. Não houve promoção de câmeras ou alteração de forma/pintura. 337 testes Python aprovados. [Método e comparações](RECORTES-E-CALIBRACAO-COMPARTILHADA.md).

Transformação afim comum das vistas: dois de quatro controles coerentes passaram no critério local; nenhum dos quatro desenhos originais passou. Posições de superfície melhoraram na média dos quatro alvos conhecidos, sem autorização de adoção. Hipótese paralela reduziu conflitos laterais, mas deixou erro nas oblíquas e permanece sem calibração.

Cabeças geradas da frente ampliada recuperaram relevo facial em alguns casos, porém perderam fidelidade nas outras vistas. Foram executadas seis inferências locais e corrigida uma avaliação com yaw incorreto, sem descartar o registro anterior. Aparência aprendida consultada na mesma superfície mostrou maior continuidade visual em regiões do pescador, mas erro RGB reservado maior que a projeção cardinal. Uma orientação de faces invertida foi corrigida no experimento da capivara; buracos e forma continuam pendentes.

Nove ajustes posteriores separaram posicionamento e forma usando os mesmos caches: o gato TripoSR melhorou 17,6% no critério local de posicionamento, mas permaneceu inferior ao controle reajustado. Nenhum perfil substituiu o padrão. A próxima investigação confere a preparação dos recortes, calibração de câmeras e viabilidade de outro motor. 333 testes Python e 32 JavaScript aprovados. [Comparações reais, limites e resultados](ENQUADRAMENTO-E-CABECAS-FRONTAIS.md).

| Ciclo | Resultado | Limitação principal |
|---|---|---|
| TripoSR + cores nos vértices | Pipeline local e importação Godot funcionais | Perda forte de detalhes e volume aproximado |
| Textura UV + projeção visível | Recuperação de rosto, estampas, faróis e vidros | A forma 3D continuou praticamente igual |
| Hunyuan Turbo sem textura, 3k e 8k | Melhor definição de algumas formas, dentro da VRAM disponível | Mais tempo; irregularidades e ambiguidade das costas |
| Hunyuan + UV inicial | Rosto/volume melhores, cor pior na frente do carro | Regressão registrada, sem substituir a versão estável |
| Visibilidade por LOD + projeção mais forte | Erro de cor menor na vista de referência, com a nova geometria | Defeitos nas bordas e partes ocultas continuam |
| Rodas regulares + auditoria 360° | Circularidade e simetria explícitas em um experimento marcado manualmente | Encaixes e profundidade ainda são hipóteses |
| Pintura multivista local | Costas/lado oposto mais coerentes com influência moderada | Influência maior duplica elementos frontais na traseira; variantes reprovadas |

Versão TripoSR refinada: `56524f8c-81d3-4299-9ee8-6de78ce143c5`.

Experimento Hunyuan refinado: `f2fbb2f8-4681-4dac-8100-2c27ef680178`.

Relatórios detalhados: `REFINAMENTO-3D.md` e `EXPERIMENTOS-GEOMETRIA.md`. Os PNGs/JSONs de comparação e as gerações ficam em `data/`, localmente.

Próximos alvos: melhorar rodas e para-choque sem deformar a silhueta, conferir vistas laterais/traseiras com referências reais, comparar variantes de geometria com mais passos de inferência, e separar peças antes de rig/animação. O modo experimental ainda não substitui automaticamente o padrão TripoSR.

Detalhes dos experimentos estruturais e da nova prancha multivista em `ESTRUTURA-E-MULTIVISTA.md`.

Refinamento automático por partes implementado e testado: detecção local, proteção
do focinho frontal, rejeição de projeções conflitantes, mapas de diagnóstico e
rodas regulares opcionais. A melhora do rosto é parcial; olhos e costuras ainda
exigem trabalho. Ciclos mantidos/rejeitados e verificações em `CICLOS-REFINAMENTO-PARTES.md`.
# Ciclo de nitidez, profundidade e processo visível

Comparação controlada entre textura de 1.024/2.048 px e malha de 8.000/16.000
triângulos: ganho modesto nas bordas e nos relevos, sem corrigir as deformações
principais. A mistura conservadora de cores teve alcance visual quase
imperceptível e não foi ativada no fluxo normal.

Implementado acompanhamento real no modo prancha, com recortes, contornos,
paleta, malha inicial, profundidade relativa e etapas de exportação. Fluxo completo
validado no navegador e no Godot; 23 testes automatizados passaram.

Ver [evidências e próximos ciclos](NITIDEZ-PROFUNDIDADE-E-PROCESSO.md).


## Máscaras previstas e proteção dos olhos

Testadas segmentação por regiões, recalibração local, recorte da pintura e
proteção por características. Recalibração e recortes rígidos regrediram. A
proteção conservadora exige visibilidade frontal e lateral simultânea; preservou
olhos de perfil, mas o ganho é pequeno e ainda há duplicações. Opção experimental
desativada por padrão, sem alteração da geometria. Ver
[comparações e decisões](REFINAMENTO-REGIONAL-DO-ROSTO.md).

## Âncoras na superfície e profundidade local

Implementado diagnóstico de correspondências com câmeras fixas e pontos
restritos a triângulos visíveis. Testadas deformação por controles (reprovada
por inversão de faces) e deformação suave de profundidade (ganho de 16% no erro
médio, pequena perda de silhueta, defeitos visuais ainda presentes). A deformação
não foi ativada automaticamente. O loading mostra traços versus superfície.
Ver [medições e decisões](ANCORAS-E-PROFUNDIDADE.md).

## Terceira vista e regressão de pintura na roda

Refinada a extração dos traços e incorporada validação por vista omitida.
Os dois olhos são acompanhados em três imagens; desacordos que não apareciam
no ajuste de duas vistas agora são registrados. A deformação anterior mantém
ganho parcial na avaliação mais rigorosa, mas continua sem aprovação automática.
Geometria e textura da geração integrada ficaram idênticas ao controle.

O estepe foi registrado em três ângulos para a etapa posterior de cores,
com atenção à pintura atravessando limites entre carroceria e roda. Ver
[análise das posições](ANALISE-EM-TRES-VISTAS.md) e
[plano de pintura por elemento](PINTURA-POR-ELEMENTO.md).

## Calibração cruzada: olhos, narinas e contornos

Adicionados quatro traços com três observações cada. O ajuste conjunto e
limitado do enquadramento reduziu os erros reservados para verificação em
15% (narinas) e 8% (olhos), mas atingiu os limites de escala e manteve erros
acima da tolerância. Candidato preservado para inspeção, sem mudar o modelo.
44 testes passaram, incluindo proteção contra bloqueio de arquivo do loading
interromper a segmentação. Ver [método e resultados](CALIBRACAO-CRUZADA.md).

## Ângulos e estepe estrutural

A calibração angular melhorou contornos, mas piorou olhos na validação
cruzada e foi recusada. O estepe circular passou pela verificação dos
limites em terceira vista (5,16 px / 2,33 px nas duas direções), porém a
junção com a carroceria segue irregular. Duas variantes sem pintura foram
preservadas como protótipos, comparáveis no navegador. Modelo final e textura
ficaram iguais ao controle. Após as alterações da interface, passaram 58
testes Python e 13 JavaScript. Ver [ângulos e estepe](ANGULOS-E-ESTEPE.md).

## Estepe: junção suave, partes e LODs fechados

A variante estrutural v4 preserva carroceria, pneu e disco como nós separados
e passou no fechamento dos três LODs (7.988 / 3.992 / 1.990 triângulos),
inclusive depois de exportar e importar no Godot. Um apoio retangular foi
descartado por piorar a aparência; a variante suave ainda exige acabamento
e não substitui o resultado pintado. 61 testes Python e 13 JavaScript
passaram. Prints reais para celular e detalhes em [ângulos e estepe](ANGULOS-E-ESTEPE.md).

## Teste independente com o gato

Nova reconstrução em 158 segundos, com o mesmo código e parâmetros. A cauda
foi reconstruída e as rodas passaram no ajuste, mas o detector confundiu
personagem e carro; o refinamento do rosto foi recusado. Emendas da pintura
reapareceram junto à cauda, e os dois LODs menores têm ligações não manifold.
Nenhuma correção específica de estepe foi aplicada. Prints reais e protocolo
congelado em [teste de generalização](TESTE-GENERALIZACAO-GATO.md).

## Identidade de peças e fechamento dos LODs

O teste com gato mostrou que um rosto pintado no carro confundia a seleção
da cabeça. Um seletor experimental por proporção/posição e apoio de outras
vistas recuperou cinco vistas da cabeça; as traseiras ausentes foram recusadas.
Algumas máscaras ainda incluem a fruta, portanto a nova seleção não foi
promovida à pintura. A validação de LODs foi generalizada às rodas de rodagem:
no gato, as arestas não manifold caíram de 7/8 para 0/0 nos níveis menores.
As três malhas finais estão fechadas e importaram no Godot. 64 testes Python
e 13 JavaScript passaram. A nitidez da pintura ainda não melhorou; detalhes,
ensaios recusados e próximos critérios em [identidade e LODs](IDENTIDADE-PECAS-E-LODS.md).

## Pintura limitada por identidade de roda

IDs das peças chegam ao atlas UV e podem limitar a origem da pintura a
máscaras da mesma roda. Gato e capivara passaram por ensaios em cache, com
os três LODs fechados e importação Godot válida. A mudança nas rodas de
rodagem foi discreta; no protótipo de estepe v4, a lateral deixou de receber
faixas da carroceria e a pata foi preservada. Partes sem fonte usam cor
estimada, não detalhes recuperados. O protótipo pintado pode ser comparado
no navegador, sem substituir o principal. 67 testes Python e 14 JavaScript
passaram. Ver [pintura por identidade](PINTURA-POR-IDENTIDADE.md).

## Teste independente com o pescador

Geração nova em 152,3 s, código e preset congelados. Corpo e pernas ficaram
reconhecíveis, mas a preparação apagou trechos da vara, a pintura do rosto
invadiu o chapéu e apareceram 2/5 arestas não manifold nos dois LODs maiores.
Rodas foram recusadas e a proteção de olhos fechados não foi aplicada; o
alinhamento local da cabeça ainda foi aplicado ao humano, indicando falha
de aplicabilidade. Os GLBs importam no Godot, mas o resultado não foi
aprovado para animação. Prints reais e próximos critérios em
[teste do pescador](TESTE-GENERALIZACAO-PESCADOR.md).

## Pescador: vara preservada e LODs validados

A preparação passou a recuperar acessórios alongados em fundo claro uniforme,
recusando a faixa de sombras no chão. Ensaios com regiões pretas, lacunas
preenchidas e sombras dos veículos foram descartados. A nova reconstrução
preservou melhor a vara; a recusa do alinhamento de olhos fechados no humano
reduziu a marca de rosto no chapéu. A validação de fechamento agora cobre o
redutor genérico: todos os três LODs refinados passaram, contra 2/5 arestas
não manifold nos níveis maiores do controle. Capivara manteve seu refinamento
válido em regressão em cache. 72 testes Python e 14 JavaScript passaram.
Veja [comparações, limites e próximos critérios](EVOLUCAO-PESCADOR.md).

## Chapéu: máscara, identidade e limites da pintura

Foi implementada uma análise experimental de chapéu/rosto em quatro vistas,
com identidade levada ao UV. Variantes que incluíam o rosto ou alteravam a
testa foram recusadas. A variante conservadora preservou a região frontal
e os texels fora do chapéu estimado, mas o ganho visual foi quase imperceptível:
a máscara da peça inteira não resolve o desalinhamento da faixa azul dentro
dela. O candidato permanece separado do fluxo normal. Gato e capivara sem
chapéu foram recusados; os três LODs permaneceram fechados e importaram no
Godot. 79 testes Python e 15 JavaScript passaram. Ver
[comparações e critérios](PINTURA-DO-CHAPEU.md).

## Comparação externa: qualidade densa antes do orçamento low-poly

A captura do Meshy mostrou um perfil de Alto Detalhe com 2,29 milhões de
faces. Nosso gato tem 490.578 triângulos antes da redução e aproximadamente
8 mil depois. A comparação interna isolada mostrou perdas na simplificação
e também limitações já presentes no volume inicial. O fluxo atual ainda
não transfere relevo high-to-low por normal map. A prioridade passa a ser
validar a forma detalhada, comparar perfis/modelo base e só então derivar
LODs preservando detalhes. Os ensaios de faixa não passaram nos critérios e
foram mantidos como recusados. Ver [evidências e plano revisado](COMPARACAO-MESHY-E-GEOMETRIA.md).

## Extração densa e perfil Standard

O Turbo 384 produziu 1,10 milhão de faces, mas quase não mudou a forma em
relação ao Turbo 256. O perfil Standard com outros pesos e 30 passos trouxe
melhora visível de bigodes, patas e sino lateral no gato, ainda com falhas
na cauda/traseira e alterações de proporção. Permanece experimental e não
substitui o padrão. O comparador permite inspecionar o volume original e
as próximas gerações mostram o avanço real da extração volumétrica. 89
testes Python e 16 JavaScript passaram; abertura do volume denso verificada
no navegador. Ver [ensaios, limites e comparação](EXTRACAO-DENSA.md).

## Publicação dos fontes e controle do pescador

Fontes enviados para `BrunoDanielPF/gerador-3D`, com README, exclusões de
dados locais e avisos de terceiros. A validação de um clone encontrou e
corrigiu a dependência das câmeras auxiliares de um checkout opcional;
depois passaram 90 testes Python e 16 JavaScript. Ver [publicação](PUBLICACAO-GITHUB.md).

O pescador foi gerado em Turbo 384 e Standard 384 com os mesmos recortes.
O Standard trouxe definição em alguns detalhes, mas não melhorou o encaixe
dos contornos nas câmeras fixas. Ficou experimental; o padrão permanece
Turbo. As medições, ressalvas e próximos controles estão em
[perfis de geometria do pescador](PERFIS-GEOMETRIA-PESCADOR.md).

## Preservação de relevo e controle da capivara

Transferência de normais implementada nos três LODs, com UVs/tangentes
explícitas e mapas incorporados no GLB. Pescador e capivara passaram na
importação Godot. O comparador possui um controle sem mapa com posições e
normais iguais. Pintura por roda ganhou filtros separados de pneu/cubo.
104 testes Python e 18 JavaScript passaram. [Resultados e limitações](PRESERVACAO-RELEVO.md).

A capivara foi comparada nos três perfis, com câmeras fixas e recalibradas.
O Standard continua experimental; a medição não substitui a correção da
forma. [Ensaio da capivara](PERFIS-GEOMETRIA-CAPIVARA.md) e
[plano em execução](PLANO-IMPLEMENTACAO.md).

## Baú independente e preservação de peças finas

O primeiro baú foi gerado antes dos ajustes específicos, com protocolo e 49
artefatos congelados. Virou caso registrado de regressão após essa avaliação;
não é mais um teste inédito. Cabeça e rodas não foram aplicadas ao objeto.
[Controle, medições e limitações](TESTE-GENERALIZACAO-BAU.md).

Novo redutor opcional preserva topologia/normais e prioriza regiões finas.
Na comparação com o mestre denso, a cobertura fina do pescador passou de
82,88% para 97,78%. A maior parte veio da troca do redutor; os pesos tiveram
ganho adicional no pescador, mas foram ligeiramente inferiores à variante
sem pesos no baú. Continua experimental e desativado por padrão.
[Comparação de três variantes](ACESSORIOS-FINOS.md).

Os três LODs do pescador e do baú importaram no Godot com mapas de normais.
A recentralização da prévia passou a considerar também a largura do painel,
corrigindo o corte de objetos largos. 108 testes Python e 20 JavaScript
passaram. Pintura oblíqua, correção estrutural de posições e estepe seguem
pendentes; a animação continua em uma fase posterior.

## Pintura com verificação de oclusão

Teste de duas camadas reproduziu tinta atravessando superfícies próximas.
Novo filtro opcional usa o primeiro encontro dos raios para recusar essas
projeções. Baú, pescador e capivara comparados com geometria/UVs/câmeras iguais;
efeito visual discreto e aumento de regiões com cor estimada, sem promoção ao
padrão. Baú completo validado no navegador e Godot; 115 testes Python e 22
JavaScript passaram. A hipótese de câmeras com bordas internas não apresentou
ganho consistente e ficou fora do fluxo normal.
[Evidências e próxima etapa](OCLUSAO-E-CALIBRACAO.md).

## Correspondências originais e preenchimento local de cor

Traços de aparência foram associados nas três referências traseiras de cada
caso, com correspondência recíproca, deduplicação e dois grupos de validação.
Os ajustes não passaram: pouca evidência no baú, regressão no pescador e ganho
insuficiente na capivara. Câmeras preservadas.

Pequenas lacunas de pintura podem agora receber estimativas locais opcionais,
sem mudar pixels observados ou regiões protegidas de rosto/rodas. Baú,
pescador e capivara foram comparados; o efeito é local e não resolve as grandes
emendas nem o estepe. O baú foi integrado nos três LODs e importado no Godot.
125 testes Python e 23 JavaScript passaram.
[Comparações e limites](CORRESPONDENCIAS-E-LACUNAS.md).


## Retomada e componentes — 10/12/2026

Mudanças recentes de escala, comparação e finalização preservadas. Identificação do estepe em três vistas e pintura parcial com proteção de incertezas; correspondências das botas verificadas em uma vista reservada. 146 testes Python e 25 JavaScript; três LODs fechados, atributos preservados e importação Godot validada. Candidato ainda não aprovado visualmente. Próxima prioridade: confirmação independente da carroceria e correção das emendas grandes, antes de animações. [Evidências e limites](COMPONENTES-E-ESTEPE.md).

### Carroceria e histórico restaurado

Contornos, volume cinza e diagnósticos recuperados no histórico, distinguindo reutilização de execução. Três ensaios de separação de painéis: máscaras identificadas, mas pintura v3 recusada por regressão nos desenhos do para-choque; controle visual preservado. Gato, pescador e baú recusaram aplicação indevida. 149 testes Python e 26 JavaScript. Próxima hipótese: alinhamento próprio da carroceria e proteção das estampas. [Evidências](CARROCERIA-E-PIPELINE.md).

### Janela, lanternas e marcas protegidas

A vista reservada direita da capivara melhorou de 13,31 para 4,29 px de erro médio; a esquerda foi recusada por um erro máximo de 14,10 px. Ensaio separado aplica somente a correção validada na direita e preserva marcas/contornos selecionados nos três LODs. Gato, pescador e baú se abstiveram, sem mudar os controles. 153 testes Python e 27 JavaScript. As emendas amplas permanecem: próxima hipótese inclui referências laterais e contornos próprios da junção. [Comparações](ALINHAMENTO-CARROCERIA.md).

### Cabeça: avaliação e tentativas limitadas

Implementado ciclo experimental com avaliações separadas de forma e pintura, cinco variantes locais e proteção contra regressões em outras vistas. Capivara: cinco tentativas recusadas. Gato/pescador: abstenção por evidência ou aparência fora do contrato. A duplicação permanece pendente; nenhuma correção foi promovida. README documentado com oito imagens reais recortadas. 159 testes Python e 29 JavaScript. [Relatório](CICLO-AVALIACAO-CABECA.md).

### Proporções: ganho local, sem promoção global

Inferências pareadas com escala comum das referências: erro da cabeça da capivara caiu 10,9%, mas a silhueta do conjunto perdeu até 0,93 ponto percentual. Candidata cinza disponível em comparação isolada; pintura e LODs atuais preservados. Gato e pescador recusados. Pintura neural: importação disponível, renderizador nativo ausente; nenhuma inferência de textura executada. 169 testes Python e 30 JavaScript. [Método, eficiência e limites](ESCALA-E-PINTURA-NEURAL.md).

### Pintura neural executada, sem promoção

Adaptador experimental de rasterização, pesos oficiais compatíveis e offload por componente permitiram gerar e aplicar texturas na RTX 3050 de 6 GB. Ensaios com uma e quatro referências concluídos, mas recusados por regressão facial e perda de detalhes. Controles preservados e diagnósticos navegáveis. Próxima hipótese: síntese apenas em regiões incertas, preservando observações e estampas. 172 testes Python e 30 JavaScript. [Relatório e imagens](PINTURA-NEURAL.md).

### Bake 2K, proteção e controle com pescador

Dois rebakes com imagens congeladas, quatro composições com proteção de pixels observados e uma nova geração neural do pescador foram avaliados. A resolução não resolveu as marcas faciais; a composição neural não superou significativamente a mediana local. Pescador: ganho em uma vista traseira e regressão nas demais. Todos separados e recusados. Avaliação ampliada para oito vistas, diagnóstico 3D de regiões protegidas e 188 testes Python/30 JavaScript. Próxima prioridade: observações conflitantes e seleção da fonte por componente. [Resultados](BAKE-2K-E-COMPOSICAO.md).


### Fontes por componente e referências laterais — 11/12/2026

Seleção experimental de fonte coerente por região, identificação com suporte independente e diagnósticos de abstenção implementados. Contornos protegidos podem contribuir para reconhecer a peça sem serem copiados como pintura. Quatro rodadas: só uma variante alterou 63 texels, sem ganho no recorte reservado; nenhuma promovida. Laterais da capivara aceitas, gato/pescador/baú se abstiveram. 207 testes Python e 30 JavaScript. Próxima prioridade: medir e ajustar contornos de carroceria/estepe por componente, distinguindo registro de erro de forma. [Comparações e limites](FONTES-POR-COMPONENTE.md).


### Contornos entre modelos — 11/12/2026

Registro limitado de translação/escala 3D implementado com validação local reservada e oito novos testes. Ajuste conjunto do baú reduziu erros de contorno em 30,9%/24,7%; capivara e pescador recusados por ganho insuficiente à esquerda, gato por identidade ambígua. Hipótese circular do estepe passa em um sentido e piora no inverso. Nenhum GLB/textura principal alterado; olho duplicado permanece pendente. 215 testes Python. Próximos passos: correspondências internas e identidade de cabeça/peças, além da revisão do alinhamento do baú antes de integrar uma prévia 3D. [Comparações e limites](CONTORNOS-ENTRE-MODELOS.md).


### Correspondências faciais e galeria do pescador — 11/12/2026

Associação em superfície com validação reservada e limpeza por cores observadas implementadas. Na capivara, pontos livres podem encaixar em 3–4 px, mas a superfície visível exige erros de 9–36 px nas associações investigadas. Nenhuma passou; ensaio independente com 1.092 texels suspeitos alterou zero. Gato/pescador/baú impediram pintura indevida. Duas consultas neurais em recortes detectaram regiões, mas confundiram olhos e sobrancelhas, sem promoção. README substituído por oito etapas reais do pescador e mapas da mesma superfície; abstenção facial identificada como controle mantido. Próximo passo: identidade semântica/pontos anatômicos antes de ajustar forma/câmera. [Evidências](CORRESPONDENCIAS-FACIAIS.md).


### Planejamento de arquitetura e medição — 11/12/2026

Criado o [plano de evolução da reconstrução e da pintura](PLANO-EVOLUCAO-RECONSTRUCAO.md), com diagnóstico por etapa, motores intercambiáveis, ajuste conjunto de forma/câmeras, aparência no mestre, revisão assistida e avaliação reservada. Métricas, controles, critérios propostos e registro de decisões definidos. Documento vinculado no README; nenhuma nova implementação ou melhora visual atribuída a esta atividade de planejamento.


### E00: medição entre mestre, LOD e pintura — 11/12/2026

Concluída auditoria reproduzível de pescador/gato/capivara/baú: mestre, três LODs e dois controles sem reconstrução das rodas, oito vistas, câmeras fixas e reenquadramento compartilhado. Diferença de contorno mestre→LOD 0 é pequena; o desacordo já existe no mestre. Normais recuperam parte da aparência do relevo, enquanto cor tem erro maior em oblíquas e piora média nos LODs menores. 16 imagens e JSON/CSV publicados; controles preservados por hash. 246 testes Python e 30 JavaScript. Próximos passos E01/E02/E04/E03 orientados pelos dados; nenhuma correção facial promovida. [Relatório](AUDITORIA-MESTRE-LOD-PINTURA.md).


### Pilotos após E00: forma e fontes oblíquas — 11/12/2026

Quatro modelos testados em deformação do mestre e pintura oblíqua; duas novas inferências regionais e quatro transferências de forma. Nenhuma variante promovida. Controle regional corrigido para remover viés de cortes por máscara. Ganho de transferência do pescador abaixo de 1%; máscara favorável da capivara omite componentes e não representa aprovação visual. 258 testes Python. Próxima prioridade: identidade/completude regional, correspondências confirmadas e benchmark de outro motor. [Relatório](MESTRE-E-OBLIQUAS.md).


## Comparação controlada de motores e profundidade — 11/12/2026

E01: oito inferências nativas, TripoSR/mini × pescador/gato/capivara/baú, mesma frente, resolução 256 e malha sem redução. Avaliação v3 corrige orientação das faces e fixa profundidade do centro; reutiliza as oito inferências originais por hash. Mini reduz a média reservada nos quatro casos, mas piora a frente e não passa nos critérios. Limpeza isolada sem ganho suficiente. Nenhum motor promovido.

E02: oito transferências de profundidade ao longo dos raios, em duas intensidades. Frente idêntica ao controle, topologia/base preservadas. Gato melhora 16,8% na média reservada, com regressão por vista; pescador/capivara têm ganho insuficiente, baú também regride por vista. Nenhuma variante promovida. Próxima hipótese: três faixas suaves de altura ajustadas por frente/laterais/traseira, preservando as quatro oblíquas para avaliação. E03 e E05 permanecem pendentes. 309 testes Python, 32 JavaScript e sintaxe aprovados. [Resultados, imagens e limites](MOTORES-E-PROFUNDIDADE.md).


## E02: faixas de profundidade, sensibilidade e mestres atuais — 11/12/2026

Executados quatro ajustes iniciais, oito reajustes com máscaras contraídas/expandidas em dois pixels, seleção conservadora das doze configurações e quatro ajustes nos mestres multivista atuais. Frente preservada por deslocamento nos raios; seleção utiliza somente geometria e três vistas cardinais, com avaliação nas quatro oblíquas. O proxy de 8.000 faces é exclusivo do cálculo; saídas permanecem densas.

Gato/capivara nos controles de imagem única passaram nos critérios locais após a proteção, com ganhos originais de 6,0%/8,6%, repetidos sob as duas perturbações. A proteção recusou uma inversão de triângulo na capivara expandida e reduziu a intensidade. Pescador/baú sem ganho suficiente. Nos mestres multivista atuais, melhora inferior a 1% ou inexistente: nenhuma variante promovida, nenhuma pintura alterada. Casos conhecidos e câmeras preparadas previamente limitam a generalização.

E02 permanece parcial. Próximo experimento: diagnóstico interno por componente e deformação regional em malhas densas; E03 deve isolar aparência da forma e E05 ainda exige caso novo. 314 testes Python, 32 JavaScript e sintaxe aprovados. [Protocolo, imagens reais e dados](PROFUNDIDADE-POR-FAIXAS.md).


## E02/E04: sondagens regionais e consistência epipolar — 11/12/2026

Executadas seis deformações regionais de cabeça nos mestres densos de pescador/gato/capivara; baú sem intervenção facial. Sondagens de superfície sob marcações frontais ajustam profundidade pelas laterais, sem utilizar pontos oblíquos na seleção. Exterior e projeção frontal preservados, mas nenhuma variante passou nos critérios de treinamento, sondagens reservadas e contorno local. Capivara em 50% apresentou um triângulo invertido e foi recusada. Não há detector validado do relevo anatômico.

Auditoria independente de malha/textura identificou conflito epipolar, com caixas de incerteza ±2 px, em 0/4 pares laterais do pescador, 4/4 do gato e 4/4 da capivara. Nas oblíquas, 3/6, 1/6 e 6/6. Conclusão condicional às câmeras e identidades assistidas: não distingue erro de câmera, anotação ou desenho. Nenhuma geometria/pintura promovida. Próxima investigação deve resolver consistência e visibilidade antes de utilizar essas correspondências como alvos; E03 mantém geometria congelada e E05 exige caso novo. Comparações densas/LOD cinza/mesmo LOD com pintura publicadas, com fontes por hash. 319 testes Python e 32 JavaScript aprovados. [Método e resultados](DIAGNOSTICO-REGIONAL-E-CONSISTENCIA.md).


## Controles 3D coerentes, E03 e Godot — 12/12/2026

Executadas dez inferências Hunyuan MV Turbo: quatro controles conhecidos e um robô procedural reservado, cada um com recorte nativo/canvas preservado. Câmeras exatas, quatro cardinais para geração/enquadramento e quatro oblíquas para avaliação. Uma falha de yaw no baú motivou auditoria secundária com orientação canônica fixa, preservando os resultados anteriores. Canvas preservado passou no critério local do baú, sem transferência consistente às outras classes ou ao robô. Nenhum perfil promovido.

E03: quatro mestres densos pintados em 1.024 px e transferência aos três LODs, comparada à projeção básica independente na mesma geometria. Ganho RGB de 0,7%–1,1%, insuficiente; custos de pintura/gravação do mestre de 37,95–198,45 s. No controle que repinta a própria superfície com câmeras exatas, erro RGB de 0,005–0,022; primeiro raio não reduziu a média. Não há correção facial ou de emendas validada.

Correção de entrega integrada: `model.tscn` e script local ativam cores por vértice no pacote Godot, sem reescrever GLBs. Duas tentativas anteriores falharam em 1/49 materiais e foram preservadas; a cena final passou em 49/49, sem erros registrados. O ZIP do exportador real também foi extraído e carregado com cor e geometria preservadas. A validação não aprova fidelidade, animação, desempenho ou os contatos não manifold conhecidos.

323 testes Python e 32 JavaScript aprovados. Meta de qualidade permanece ativa. Próximo piloto: normalização afim conjunta das vistas, seguida de avaliação nas imagens originais; aparência contínua no mestre permanece alternativa E03. [Relatório e imagens](CONTROLES-COERENTES-E-ATLAS.md) e [meta rastreável](META-CONTROLES-COERENTES.md).
