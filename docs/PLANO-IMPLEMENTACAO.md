# Plano de implementação: qualidade antes da animação

Atualização de direção em 11/12/2026: o [plano de evolução da reconstrução e da pintura](PLANO-EVOLUCAO-RECONSTRUCAO.md) passa a orientar os próximos experimentos de arquitetura e suas métricas. Este documento conserva o histórico das implementações e ensaios anteriores.

Iniciado em 9 de dezembro de 2026. Registrar cada etapa concluída com testes,
comparação de resultados, commit e push. Nenhuma opção experimental deve
substituir silenciosamente o controle.

| Etapa | Implementação / verificação | Critério |
| --- | --- | --- |
| 1. Validar a capivara | Turbo 256/384 e Standard 384, imagens preservadas, mesma semente, análise das quatro silhuetas | Registrar ganhos e regressões; não usar número de faces como nota de qualidade |
| 2. Medir posições | Comparar câmeras fixas e recalibradas, preservando a geometria | Distinguir enquadramento de deformação; não deslocar peças apenas para melhorar um ângulo |
| 3. Preservar relevo | Transferir normais do mestre para UVs dos LODs, com correspondência limitada e neutro onde não houver suporte | Testes de direção, orientação UV e rejeição de superfícies distantes; material e tangentes válidos no Godot |
| 4. Pintura por peça | Tornar a proteção das rodas acessível e verificar combinações de parâmetros | Pintura da carroceria não pode ser projetada nas rodas; preservar o corpo e explicitar áreas estimadas |
| 5. Integrar e revisar | Opções explícitas na interface, progresso real, comparação antes/depois e exportação GLB | Testes completos e imagens reais; mudança de padrão só com evidência |
| 6. Animação | Separação, pivôs e rig depois de validar geometria/material | Não confundir rotação da câmera com animação de rodas ou personagem; essa fase depende das anteriores |

O plano inclui pesquisa com resultado incerto: testes podem rejeitar um
perfil, sem significar que a fidelidade foi resolvida. Animação continua
posterior à qualidade estática, conforme a ordem definida no projeto.

## Registro de execução

- Etapa 1 concluída: capivara comparada em Turbo 256/384 e Standard 384.
  [Resultados](PERFIS-GEOMETRIA-CAPIVARA.md). Standard permanece experimental.
- Etapa 2: comparação de câmeras fixas e recalibradas implementada e
  executada na capivara. Correção estrutural de posições ainda pendente;
  o diagnóstico não altera a geometria ou as câmeras de produção.
- Etapa 3 implementada: mapas de normais, raios limitados, UVs e tangentes
  verificadas, correção de UVs sem área e controles com normais preservadas.
  Pescador e capivara, seis LODs, importados no Godot com mapas ativos.
- Etapa 4 parcial: filtros separados de origem para pneu/cubo implementados
  e pintura por roda acessível na interface. O estepe e demais acessórios
  continuam pendentes; a cobertura observada das rodas ainda é baixa.
- Etapa 5 implementada para essas opções: validação de parâmetros/capacidade,
  controles no navegador e exportação. 104 testes Python e 18 JavaScript
  passaram. [Evidências e limites](PRESERVACAO-RELEVO.md).
- Etapa 6 não iniciada: separação para animação, pivôs e rig continuam
  posteriores à correção da forma e da pintura, conforme a ordem do projeto.

## Próximo ciclo

1. Combinar o diagnóstico de câmeras com traços locais para avaliar correções
   de posições, mantendo uma vista de verificação fora do ajuste.
2. Preservação de acessórios finos implementada como opção experimental e
   comparada com redutor anterior e variante sem pesos. Pescador melhorou;
   baú não favoreceu os pesos adicionais. Expandir a avaliação antes de
   promover um padrão. [Resultados](ACESSORIOS-FINOS.md).
3. Trabalhar o estepe como identidade própria de pintura, sem introduzir
   a junção geométrica irregular dos protótipos anteriores.
4. Medir custo e qualidade em dispositivos reais antes de escolher os
   padrões de textura/relevo para mobile e navegador.

Registro de 10/12: baú acrescentado como controle independente inicial,
seguido por regressão registrada; 49 artefatos originais preservados. O
diagnóstico de poses oblíquas não encontrou correção que passasse o critério
conservador. Não houve relabelagem automática nem alteração das câmeras de
produção. Prévia corrigida para recentralizar objetos largos. 108 testes
Python e 20 JavaScript passaram. [Auditoria do baú](TESTE-GENERALIZACAO-BAU.md).

Segundo ciclo de 10/12: hipótese de câmeras com bordas internas comparada em
baú e pescador, sem promoção por falta de ganho consistente. Proteção opcional
de pintura por primeiro encontro de raios implementada e testada em três
casos; corrige a aceitação de projeções ocultas próximas, mas aumenta áreas
com cor estimada. Baú integrado nos três LODs, com geometria/UVs iguais ao
controle e importação Godot válida. 115 testes Python e 22 JavaScript.
[Resultados e limites](OCLUSAO-E-CALIBRACAO.md).

Prioridade seguinte: correspondências locais verificadas entre peças/vistas
para calibração conjunta; depois fontes de pintura válidas para as regiões
recusadas, incluindo identidade do estepe. Oclusão correta não substitui
alinhamento nem separação de peças.

Terceiro ciclo de 10/12: correspondências locais nas imagens originais
testadas com baú/pescador/capivara e calibração angular em dois grupos
independentes de traços. Nenhum ajuste promovido. Preenchimento de pequenas
lacunas implementado como opção explícita, com proteção de observações,
rosto e rodas. Três casos comparados e baú integrado/validado no Godot, com
geometria e UVs idênticas ao controle. 125 testes Python e 23 JavaScript.
[Evidências](CORRESPONDENCIAS-E-LACUNAS.md).

Próxima prioridade: correspondências orientadas por componentes identificáveis
para lidar com padrões repetidos e desenhos divergentes. Correção de posições,
emendas grandes e identidade de pintura do estepe continuam pendentes.


## Retomada e componentes — 10/12/2026

Mudanças recentes de escala, comparação e finalização preservadas. Identificação do estepe em três vistas e pintura parcial com proteção de incertezas; correspondências das botas verificadas em uma vista reservada. 146 testes Python e 25 JavaScript; três LODs fechados, atributos preservados e importação Godot validada. Candidato ainda não aprovado visualmente. Próxima prioridade: confirmação independente da carroceria e correção das emendas grandes, antes de animações. [Evidências e limites](COMPONENTES-E-ESTEPE.md).

### Carroceria e pipeline — rodada seguinte

Implementada identificação experimental de painéis com exclusões, duas fontes visíveis concordantes e proteção de peças; pintura recusada por regressão nas estampas. Corrigidos diário das revisões, nome da etapa de refinamento, etapa de texturas e acesso ao volume cinza. 149 testes Python e 26 JavaScript. Próxima prioridade: correspondências de janela/lanternas/painéis, validação em vista reservada e proteção dos desenhos; emendas grandes e animações permanecem pendentes. [Resultados](CARROCERIA-E-PIPELINE.md).

### Ajuste local e proteção de estampas

Implementadas correspondências de janela/lanternas, validação na vista oposta e proteção conservadora de marcas/contornos. Só a vista direita da capivara passou; o ensaio de pintura usa essa correção e uma fonte coerente por região. Modelo principal preservado e candidato separado no navegador. 153 testes Python e 27 JavaScript. Próximo passo: fontes laterais e rastreamento independente das bordas do pneu/carroceria; emendas amplas ainda não resolvidas. [Evidências e limites](ALINHAMENTO-CARROCERIA.md).

### Ciclo da cabeça

Concluída a infraestrutura de avaliação separada de forma/pintura, tentativas locais limitadas, recusa de regressões e integração opcional na interface/pipeline. Os ensaios não aprovaram correção da duplicação. Permanecem pendentes: melhores máscaras/identidade em cenas com veículo, correspondências faciais, crítico semântico geral e reconstrução neural quando a forma falhar. 159 testes Python e 29 JavaScript. [Resultados e limites](CICLO-AVALIACAO-CABECA.md).

### Escala das referências e pintura neural

Comparação pareada de escala original/comum em três personagens, com nova inferência e medidas separadas da pintura. Capivara: melhora parcial de 10,9% no erro da cabeça, disponibilizada como prévia cinza separada no navegador. Gato e pescador recusados; padrão preservado. Pré-teste da pintura neural encontrou `custom_rasterizer` ausente: qualidade e VRAM da pintura ainda não medidas. 169 testes Python e 30 JavaScript. Próximos passos: correspondências 3D em vistas reservadas e preparação do renderizador da pintura neural. [Resultados](ESCALA-E-PINTURA-NEURAL.md).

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


### E00: medição entre mestre, LOD e pintura — 11/12/2026

Concluída auditoria reproduzível de pescador/gato/capivara/baú: mestre, três LODs e dois controles sem reconstrução das rodas, oito vistas, câmeras fixas e reenquadramento compartilhado. Diferença de contorno mestre→LOD 0 é pequena; o desacordo já existe no mestre. Normais recuperam parte da aparência do relevo, enquanto cor tem erro maior em oblíquas e piora média nos LODs menores. 16 imagens e JSON/CSV publicados; controles preservados por hash. 246 testes Python e 30 JavaScript. Próximos passos E01/E02/E04/E03 orientados pelos dados; nenhuma correção facial promovida. [Relatório](AUDITORIA-MESTRE-LOD-PINTURA.md).


### Pilotos após E00: forma e fontes oblíquas — 11/12/2026

Quatro modelos testados em deformação do mestre e pintura oblíqua; duas novas inferências regionais e quatro transferências de forma. Nenhuma variante promovida. Controle regional corrigido para remover viés de cortes por máscara. Ganho de transferência do pescador abaixo de 1%; máscara favorável da capivara omite componentes e não representa aprovação visual. 258 testes Python. Próxima prioridade: identidade/completude regional, correspondências confirmadas e benchmark de outro motor. [Relatório](MESTRE-E-OBLIQUAS.md).
