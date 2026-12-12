# Controles coerentes, aparência no mestre e entrega Godot

Rodada executada em 11–12/12/2026. O estudo reconstrói referências produzidas por malhas conhecidas, compara dois enquadramentos de entrada, testa uma aparência única no mestre e verifica os artefatos no Godot. Foram executadas dez inferências novas, oito nos controles conhecidos e duas em um robô procedural reservado. Nenhuma variante de geração ou pintura foi promovida ao padrão. Uma correção de apresentação das cores por vértice foi integrada ao pacote Godot.

## Referências com origem 3D conhecida

As malhas texturizadas LOD 0 existentes de pescador, gato, capivara e baú foram normalizadas uniformemente e renderizadas em oito posições. O alvo, distância, FOV de 40° e elevação de 8° são compartilhados por todas as câmeras. Suas matrizes são registradas e não são recalibradas pelas oblíquas.

![Pescador: oito referências renderizadas da mesma malha](images/coherent-study/fisher-reference-sheet.webp)

Essas malhas incluem os defeitos dos resultados anteriores. Elas funcionam como alvos conhecidos de reconstrução inversa; não substituem os desenhos originais como objetivo final de fidelidade. A consistência é geométrica: 60 pares de projeções de vértices por controle apresentam desvio epipolar próximo da precisão numérica. São pontos conhecidos do espaço, sem alegação de detectar semanticamente olhos ou nariz ou de confirmar sua visibilidade.

Hunyuan3D-2mv Turbo recebeu somente as quatro vistas cardinais, com seed 12345, oito passos e extração 256. As saídas mantêm sua superfície nativa, sem redução de polígonos ou limpeza de fragmentos. O motor recebe imagens e identificadores de vista, não as matrizes calibradas completas; referências coerentes não tornam essa inferência um solucionador geométrico calibrado.

## Recorte independente versus canvas preservado

A variante nativa utiliza o pré-processamento existente, que recorta e recentraliza cada entrada. A alternativa mantém cada canvas calibrado intacto. Elas diferem também na ocupação do objeto nos pixels recebidos pelo condicionador; o resultado não isola exclusivamente a calibração das câmeras.

O enquadramento de avaliação utiliza uma única transformação de similaridade por malha, ajustada pelas quatro silhuetas cardinais. A origem conhecida fornece escala e centro, tornando a avaliação otimista em relação a uma entrada sem essas informações. As oblíquas não ajustam essa transformação.

A avaliação inicial também escolhia entre quatro rotações discretas por silhueta. No baú, essa heurística escolheu 180° na variante nativa, trocando frente e traseira. A falha foi identificada visualmente e preservada nos registros. Uma auditoria secundária fixa yaw zero em todos os cinco objetos, reutilizando as transformações cardinais correspondentes e as mesmas malhas, sem novas inferências. Trata-se de correção do protocolo de avaliação, não de uma melhora do gerador. A orientação canônica é uma suposição explícita sobre as coordenadas da saída; não constitui confirmação semântica universal.

Erro médio de contorno nas quatro oblíquas, com orientação canônica fixa:

| Controle | Recorte nativo | Canvas preservado | Decisão local |
| --- | ---: | ---: | --- |
| Pescador | 2,332 px | 2,255 px | Ganho insuficiente e regressão por vista |
| Gato | 2,436 px | 2,561 px | Sem ganho |
| Capivara | 2,122 px | 3,002 px | Sem ganho |
| Baú | 4,614 px | 2,345 px | Passou no critério numérico local |
| Robô reservado | 4,837 px | 4,927 px | Sem ganho |

O ganho do baú não sustenta uma mudança geral nem um perfil universal para objetos rígidos: o robô também é rígido e não confirmou essa vantagem. O critério piloto por caso exige pelo menos 5% e 0,2 px de ganho, sem regressões reservadas além dos limites. Isso é distinto da aprovação global do plano, que exige transferência entre classes e revisão de identidade.

![Pescador: origem colorida, geometria conhecida e duas reconstruções](images/coherent-study/fisher-canonical.webp)

Outros controles: [gato](images/coherent-study/cat-canonical.webp), [capivara](images/coherent-study/capy-canonical.webp), [baú](images/coherent-study/chest-canonical.webp).

As posições 3D renderizadas também foram comparadas nos pixels de superfície compartilhados, com exclusão da borda. A distância média, normalizada pela maior extensão do alvo, foi de 1,546% → 1,295% no pescador, 1,700% → 1,513% no gato, 1,331% → 1,880% na capivara e 5,516% → 1,797% no baú. Cobertura e posições ausentes são registradas por vista; essa medida não substitui contorno, identidade ou revisão visual.

## Aparência única no mestre

Sobre os quatro controles originais, foi pintado um mestre denso em 1.024 px. Sua aparência foi transferida a cada um dos três LODs por interseções próximas da superfície, limitadas a 2% da extensão e cosseno de normais de pelo menos 0,8. Pontos sem correspondência aceita utilizam o mesmo projetor de referência como fallback. Distância e normal não garantem identidade entre peças próximas.

O controle pinta cada LOD separadamente com a mesma projeção básica de quatro vistas. Os tamanhos de textura são iguais entre as variantes em cada nível: 1.024, 512 e 256 px. A geometria de cada LOD é congelada, inclusive sua superfície após duplicação de vértices por UV. Esse controle básico não equivale a todos os refinamentos regionais da pintura de produção.

Erro RGB absoluto médio, em valores de 0–1, nos pixels compartilhados das quatro oblíquas do LOD 0:

| Caso | Projeção por LOD | Atlas do mestre | Redução | Pintar/gravar o mestre |
| --- | ---: | ---: | ---: | ---: |
| Pescador | 0,10247 | 0,10143 | 1,01% | 37,95 s |
| Gato | 0,21123 | 0,20888 | 1,12% | 150,23 s |
| Capivara | 0,18479 | 0,18304 | 0,94% | 180,92 s |
| Baú | 0,09477 | 0,09410 | 0,70% | 198,45 s |

Nenhum caso atingiu o ganho mínimo de 10%. Os três LODs permaneceram dentro do limite numérico de regressão reservado de 2%, mas isso não demonstra correção de olhos duplicados, estampas ou mistura entre carroceria e estepe. O custo adicional e o ganho pequeno impedem adotar essa configuração como padrão.

![Pescador: referências, projeção por LOD e transferência do atlas](images/coherent-study/fisher-paint.webp)

Comparações: [gato](images/coherent-study/cat-paint.webp), [capivara](images/coherent-study/capy-paint.webp), [baú](images/coherent-study/chest-paint.webp). Uma implementação com atlas de 1.024 px e duas etapas de amostragem não esgota a hipótese de aparência comum; densidade UV, filtragem e uma aparência contínua na superfície permanecem variáveis a investigar.

## Controle de pintura na própria superfície conhecida

Um controle adicional repinta a própria malha de origem usando suas referências e câmeras exatas. Os erros de reconstrução e de encaixe de câmeras são retirados desse ensaio. A aparência original fica nas imagens, enquanto uma cópia da mesma geometria recebe a nova textura.

| Caso | Visibilidade por raster | Visibilidade por primeiro raio |
| --- | ---: | ---: |
| Pescador | 0,01134 | 0,01137 |
| Gato | 0,01904 | 0,01919 |
| Capivara | 0,02199 | 0,02208 |
| Baú | 0,00536 | 0,00536 |

![Pescador: origem e repintura da mesma geometria com câmeras exatas](images/coherent-study/fisher-identity-paint.webp)

O projetor consegue aproximar a aparência conhecida nessas condições. Ainda há perdas de cobertura, filtragem e amostragem UV. A visibilidade por raios não reduziu a média neste controle; isso não prova que a oclusão seja irrelevante nas outras entradas. Os valores não devem ser subtraídos dos resultados anteriores para atribuir uma porcentagem causal à câmera: as referências e geometrias dos dois ensaios são diferentes.

## Objeto novo e Godot

O robô procedural, com 156 triângulos de origem, foi congelado com os parâmetros antes de executar suas duas inferências. Sua geometria simples pertence ao alvo conhecido; a saída neural não foi forçada a esse número de faces. Esse ensaio verifica uma entrada nova e outra classe de objeto, mas não é validação independente de uma prancha real enviada por terceiros. O canvas preservado não demonstrou ganho nesse objeto.

![Robô novo: origem conhecida e reconstruções com orientação fixa](images/coherent-study/reserved_robot-canonical.webp)

Foram importados 49 arquivos reais no Godot 4.7.1 e verificados cena, superfícies, triângulos e presença de materiais/texturas ou uso das cores por vértice. A primeira tentativa passou em 48/49: o robô tinha cores, mas elas não eram usadas como albedo. Explicitar apenas um material PBR também não resolveu o caso nesse ambiente. As duas tentativas foram preservadas como recusadas.

A entrega final inclui uma cena `model.tscn` e um script local que prepara o material das superfícies com cores por vértice. A opção `vertex_color_use_as_albedo` controla esse uso no material do Godot. [Documentação do material padrão](https://docs.godotengine.org/en/latest/tutorials/3d/standard_material_3d.html#vertex-color).

**Correção integrada às novas exportações:** o pacote Godot contém essa cena e o script. O GLB original não é reescrito. O script duplica apenas o recurso de malha/material que precisa do ajuste, preservando suas superfícies e os materiais UV existentes.

A conferência final passou em **49/49**, sem erros de execução registrados. Um ensaio separado chamou o exportador real, extraiu seu ZIP e carregou a cena fornecida no Godot: cores ativadas, 156 triângulos preservados e bytes do GLB idênticos no pacote. Essa validação é estrutural e de configuração de material; não certifica fidelidade visual, desempenho mobile/web, animação ou fechamento topológico. Os contatos não manifold dos LODs antigos do gato continuam pendentes.

## Estado da meta e próximo experimento

A rodada concluiu os controles de reconstrução inversa, a ablação de enquadramento, o piloto de aparência no mestre e a validação técnica de entrega. **O objetivo de qualidade permanece aberto.** Não houve correção validada de cabeça/focinho nem uniformização suficiente da pintura nos casos atuais. A identidade e a visibilidade das correspondências originais também continuam sem confirmação independente.

A próxima hipótese de enquadramento deve preservar uma única transformação afim para todas as vistas e normalizar conjuntamente a ocupação do objeto no canvas. Isso permite testar conjuntamente coerência relativa e ocupação em pixels, sem atribuir antecipadamente a regressão do canvas preservado a uma causa; sua eficácia ainda não foi testada. A aparência contínua no mestre é outra hipótese para evitar a dupla amostragem do atlas. Cada candidata precisa voltar aos casos originais e ao teste reservado antes de promoção.

## Reprodução e evidências

- [Controle de reconstrução](../scripts/benchmark_coherent_controls.py), [caso reservado](../scripts/benchmark_reserved_robot.py), [auditoria canônica](../scripts/audit_canonical_controls.py), [atlas do mestre](../scripts/experiment_master_atlas.py) e [pintura da superfície exata](../scripts/audit_known_surface_paint.py).
- [Validação Godot](../scripts/verify_study_godot.py), [pacote real](../scripts/smoke_godot_package.py) e [publicação das imagens](../scripts/publish_coherent_study.py).
- Medidas: [geometria original](experimentos/coherent-study-geometry-2026-12-11.json), [orientação fixa](experimentos/coherent-study-canonical-2026-12-11.json), [atlas](experimentos/coherent-study-paint-2026-12-11.json), [superfície exata](experimentos/coherent-study-identity-paint-2026-12-11.json), [robô](experimentos/coherent-study-reserved-2026-12-11.json), [Godot](experimentos/coherent-study-godot-2026-12-11.json) e [pacote exportado](experimentos/coherent-study-package-2026-12-11.json).
- [Fontes e hashes das imagens reais](images/coherent-study/sources.json). Pesos e malhas completas permanecem fora do Git; entradas originais preservadas por hash.
- 323 testes Python e 32 JavaScript aprovados, além de verificação sintática JavaScript. As verificações automáticas não aprovam semanticamente as variantes recusadas.
