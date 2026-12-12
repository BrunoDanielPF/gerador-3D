# Enquadramento conjunto, câmeras e cabeças frontais

Estudo de 12/12/2026. Foram executadas **18 inferências de geometria novas**: quatro nos controles coerentes, oito nas referências originais e seis nos recortes frontais de cabeça. Quatro controles nativos foram reutilizados por hash. Três codificações adicionais consultaram apenas a aparência aprendida, sem extrair geometria. Nenhum candidato substituiu a geração padrão.

## Normalização comum das vistas

Uma única transformação afim recorta, completa e redimensiona as quatro vistas cardinais. Ela preserva posições relativas que seriam alteradas pelo reenquadramento independente. Não recupera escala ou deslocamento já perdidos na preparação anterior dos PNGs.

Quatro cardinais condicionam o Hunyuan MV Turbo e ajustam um enquadramento 3D comum. Quatro oblíquas ficam fora desse ajuste. Resolução 256, oito passos, seed 12345 e yaw canônico zero. O limite dimensional do alvo fornece escala/centro iniciais: uma condição otimista explicitamente conhecida, sem comprovar uma calibração automática para usuários.

Erro médio de contorno nas oblíquas; menor é melhor:

| Caso | Controle 3D conhecido: nativo → conjunto | Critério local | Desenho original: nativo → conjunto | Critério local |
| --- | ---: | --- | ---: | --- |
| Pescador | 2,332 → 1,745 px | Passou | 5,303 → 5,319 px | Recusado |
| Gato | 2,436 → 2,406 px | Recusado | 4,793 → 4,935 px | Recusado |
| Capivara | 2,122 → 2,188 px | Recusado | 5,243 → 5,263 px | Recusado |
| Baú | 4,614 → 2,533 px | Passou | 3,972 → 4,133 px | Recusado |

O critério exige ganho de pelo menos 5% e 0,2 px, estabilidade das oito vistas e da janela da cabeça quando disponível. A aprovação numérica geral exigiria três casos com ganho de pelo menos 10%; não foi atingida. Há uma semente por configuração e os quatro objetos são conhecidos do desenvolvimento.

![Pescador, referências coerentes e duas reconstruções](images/joint-head-study/fisher-coherent.webp)

![O mesmo experimento nas imagens originais do pescador](images/joint-head-study/fisher-original.webp)

[Gato: controle](images/joint-head-study/cat-coherent.webp) / [original](images/joint-head-study/cat-original.webp) · [Capivara: controle](images/joint-head-study/capy-coherent.webp) / [original](images/joint-head-study/capy-original.webp) · [Baú: controle](images/joint-head-study/chest-coherent.webp) / [original](images/joint-head-study/chest-original.webp).

### Posições de superfície no alvo conhecido

A auditoria secundária mede distância 3D nos pixels simultaneamente visíveis do alvo e das duas reconstruções, com interior erodido em dois pixels. A média reservada, relativa à maior extensão do alvo, mudou:

| Caso | Nativo → conjunto |
| --- | ---: |
| Pescador | 0,01544 → 0,01348 |
| Gato | 0,01691 → 0,01423 |
| Capivara | 0,01324 → 0,01254 |
| Baú | 0,05509 → 0,01438 |

As quatro médias melhoraram, mas medem somente a interseção visível. Não anulam regressões de contorno, não certificam anatomia e não podem ser calculadas como verdade geométrica nos desenhos originais. Os relatórios incluem cobertura por vista.

## Hipótese de projeção paralela

A auditoria compara as câmeras perspectiva existentes com câmeras paralelas canônicas, sem calibrar estas últimas. Usa as mesmas observações assistidas e a mesma incerteza de ±2 px.

| Caso | Pares laterais conflitantes: perspectiva → paralela | Erro mediano dos pontos nas oblíquas: perspectiva → paralela |
| --- | ---: | ---: |
| Pescador | 0 → 0 | 7,215 → 6,363 px |
| Gato | 4 → 0 | 9,409 → 8,702 px |
| Capivara | 4 → 0 | 17,670 → 9,678 px |

A compatibilidade de um par é uma condição necessária, insuficiente para garantir que várias vistas representem o mesmo ponto 3D. Persistem conflitos oblíquos na capivara e erros de previsão nos três personagens. As identidades foram anotadas por inspeção assistida e ainda não constituem verdade anatômica. **Nenhuma câmera foi substituída.** O baú permanece como controle sem pontos faciais.

## Reconstrução da cabeça a partir da frente ampliada

O recorte frontal inclui cabeça e acessórios aceitos pelas máscaras existentes. TripoSR e Hunyuan Mini recebem a mesma imagem RGBA preparada. O corpo permanece intacto; não houve montagem da nova cabeça, pintura do corpo, redução de triângulos ou exportação de um personagem substituto.

O controle regional inclui componentes superiores inteiros com suporte frontal e lateral, preservando acessórios separados e excluindo componentes sem esse suporte. O corte do pescoço do controle é aberto; não é uma cabeça substituta pronta para jogo.

Uma primeira avaliação incorretamente assumiu que normalizar o eixo vertical também alinhava a frente do TripoSR. A auditoria seguinte reutilizou exatamente as mesmas inferências e aplicou yaw fixo de 270° ao TripoSR e 0° ao Mini nos três personagens. A escolha é comum por motor, apoiada no protocolo anterior dos quatro objetos, sem seleção de yaw nas oblíquas. A primeira avaliação foi preservada e não deve fundamentar conclusões sobre qualidade do TripoSR.

Erro de contorno nas vistas de cabeça disponíveis, excluindo a frente usada no encaixe:

| Caso | Controle frontalmente alinhado | TripoSR, eixo corrigido | Hunyuan Mini |
| --- | ---: | ---: | ---: |
| Pescador, 7 vistas | 4,460 px | 7,317 px | 5,033 px |
| Gato, 4 vistas | 8,575 px | 15,665 px | 16,262 px |
| Capivara, 6 vistas | 11,714 px | 16,040 px | 16,467 px |

O Mini apresentou relevo frontal reconhecível de olhos, nariz e boca, sobretudo nos animais. No gato, o IoU frontal passou de 0,885 para 0,950. Contudo, a forma não acompanhou suficientemente as outras vistas e nenhum candidato passou nos critérios. Essa comparação combina mudança de motor, recorte e resolução efetiva do rosto; não isola apenas a arquitetura. Não há detector de identidade facial validado.

![Pescador: referência, cabeça atual e dois modelos locais](images/joint-head-study/fisher-shape.webp)

[Comparação do gato](images/joint-head-study/cat-shape.webp) · [Comparação da capivara](images/joint-head-study/capy-shape.webp). As imagens TripoSR acima usam a orientação de faces conferida na etapa seguinte; as silhuetas e as posições dos vértices são as mesmas da auditoria geométrica.

## Aparência contínua sobre superfície congelada

O TripoSR prevê um campo de cor 3D, que o adaptador geométrico anterior não consultava. O ensaio consulta esse campo nos vértices já extraídos. A correspondência entre a malha nativa e a alinhada é conferida por transformação e índices; não há nova extração, deslocamento ou remoção de triângulos.

Três variantes na mesma superfície:

1. Projeção das referências cardinais disponíveis, com primeiro raio e fallback constante.
2. Campo aprendido somente da frente, incluindo aparência inventada para regiões ocultas.
3. Campo aprendido com substituição pelos pixels frontais apenas nos vértices visíveis e suficientemente voltados à câmera.

A projeção recebe mais imagens que as outras duas variantes; o estudo compara estratégias de informação diferentes. Todas são renderizadas sem iluminação adicional. As oblíquas ficam fora da projeção e da orientação das faces. O controle é pintura por vértice, sem bake UV ou transferência aos LODs nesta rodada.

### Correção da avaliação de orientação

O primeiro ensaio da capivara encontrou fração frontal pintável igual a zero. A inspeção por primeiro raio nas câmeras cardinais identificou orientação invertida em um componente aberto. A auditoria corrigiu o winding de 118.940 faces, preservando vértices e triângulos não orientados. Pescador e gato não sofreram inversão. A capivara **continuou aberta**: inverter faces não fecha buracos nem reconstrói volume.

Componentes com evidência insuficiente ou conflitante ficam inalterados. Essa regra é experimental e não foi integrada ao exportador. A primeira comparação de cores foi preservada como diagnóstico; a comparação abaixo usa a orientação conferida e somente cardinais para projeção.

Erro RGB médio nas oblíquas com máscara de cabeça disponível e superfície comum; menor é melhor:

| Caso | Projeção cardinal | Campo aprendido | Campo + frente observada |
| --- | ---: | ---: | ---: |
| Pescador | 0,14137 | 0,19430 | 0,19915 |
| Gato | 0,18530 | 0,24648 | 0,18568 |
| Capivara | 0,13050 | 0,19539 | 0,18478 |

No pescador, a variante híbrida reduziu o erro frontal de 0,10466 do campo para 0,01736. A comparação cardinal apresentou 0,03300 nessa mesma vista. Porém, a frente foi utilizada para pintar: esse ganho não é validação independente. A aparência aprendida parece mais contínua em regiões do rosto, mas perde cor/fidelidade em outros ângulos. RGB não mede diretamente duplicação de olhos ou relevo anatômico. Nenhuma pintura foi promovida.

![Pescador: projeção cardinal, aparência aprendida e combinação frontal na mesma malha](images/joint-head-study/fisher-appearance.webp)

[Gato](images/joint-head-study/cat-appearance.webp) · [Capivara](images/joint-head-study/capy-appearance.webp). Auditorias completas em oito vistas: [pescador](images/joint-head-study/fisher-all-views.webp), [gato](images/joint-head-study/cat-all-views.webp), [capivara](images/joint-head-study/capy-all-views.webp). A aparência traseira inferida não é observação da referência.

## Separação entre posicionamento e forma: teste executado

Nove ajustes adicionais reutilizaram as mesmas malhas: cabeça do mestre, TripoSR e Mini, nos três personagens. Cada superfície recebeu uma similaridade 3D comum, com XYZ livres até 25% da extensão e escala entre 0,6 e 1,4. Máscaras cardinais disponíveis ajustaram a transformação; oblíquas ficaram reservadas. Câmeras, yaw por motor e pintura permaneceram fixos. Nenhuma inferência nova ou deformação da superfície foi executada.

As médias abaixo incluem **somente as oblíquas com máscara disponível**, diferentemente da tabela anterior, que incluía todas as vistas exceto a frente. A comparação válida é entre as duas colunas de cada método:

| Caso | Controle: frontal → posição livre | TripoSR: frontal → posição livre | Mini: frontal → posição livre |
| --- | ---: | ---: | ---: |
| Pescador | 5,481 → 5,800 px | 8,346 → 8,396 px | 5,972 → 6,056 px |
| Gato | 7,396 → 7,277 px | 11,811 → 9,734 px | 12,129 → 13,976 px |
| Capivara | 12,892 → 11,956 px | 15,233 → 13,195 px | 15,027 → 15,027 px |

No gato TripoSR, o posicionamento reduziu a média em **17,6%**, com estabilidade por vista, passando no critério local contra seu próprio encaixe frontal. Ainda ficou pior que o controle também reajustado, 9,734 contra 7,277 px. Na capivara TripoSR, a média melhorou 13,4%, com regressões individuais. Nenhuma cabeça passou no critério final contra o controle reajustado. O Mini da capivara manteve a transformação inicial porque o otimizador não encontrou objetivo melhor.

![Gato: referência, controle reajustado e efeito do posicionamento na mesma cabeça TripoSR](images/joint-head-study/cat-placement-triposr.webp)

Demais comparações: [pescador Mini](images/joint-head-study/fisher-placement-mini.webp), [pescador TripoSR](images/joint-head-study/fisher-placement-triposr.webp), [gato Mini](images/joint-head-study/cat-placement-mini.webp), [capivara Mini](images/joint-head-study/capy-placement-mini.webp), [capivara TripoSR](images/joint-head-study/capy-placement-triposr.webp). As vistas revelam que mover uma cabeça achatada não recupera seu volume perdido. A melhora de alinhamento não autoriza substituir o mestre.

## Decisão e próxima etapa

Há ganhos locais de contorno/profundidade em controles coerentes e melhor relevo frontal em alguns recortes. Não há ganho generalizável nas imagens originais, nem correção facial ou de pintura aprovada. O padrão permanece denso e preservado.

A liberdade de posicionamento explica parte da perda, mas não recuperou a forma. A próxima etapa prioritária é conferir a preparação dos recortes e calibrar a hipótese de câmera em um controle conhecido antes de repetir deformações nas imagens originais. A metadata dos recortes conserva caixa original e limites do primeiro plano; verificar a transformação inversa, escala e deslocamento comuns deve preceder o uso dos pontos anotados como alvos. Manter oblíquas reservadas e não tratar a malha mestre antiga como verdade geométrica dos desenhos.

Em paralelo, a hipótese paralela precisa de calibração compartilhada e conferência de identidade/visibilidade dos pontos antes de servir como alvo de deformação. Sem candidato estável, não há teste final de generalização: o robô anterior já integra o desenvolvimento e outra entrada deve ser congelada antes da seleção final. Fechamento topológico e nova conferência Godot permanecem necessários antes de entregar cabeças substitutas ou iniciar animação.

Uma arquitetura alternativa continua necessária como comparação independente das correções locais. A triagem do [TripoSG oficial](https://github.com/VAST-AI-Research/TripoSG) informa mínimo de 8 GB de VRAM, acima dos 6 GB locais. O [pipeline publicado](https://github.com/VAST-AI-Research/TripoSG/blob/main/triposg/pipelines/pipeline_triposg.py) separa codificação, transformer e decodificação; isso justifica investigar offload, sem afirmar compatibilidade em 6 GB. Não houve instalação, download de pesos ou inferência TripoSG nesta rodada, nem medição de sua qualidade. Falta de ensaio não prova que hardware explique as falhas atuais.

## Reprodução e rastreabilidade

Scripts: [enquadramento](../scripts/experiment_joint_canvas.py), [profundidade conhecida](../scripts/audit_joint_canvas_depth.py), [famílias de câmera](../scripts/audit_projection_families.py), [inferências regionais](../scripts/experiment_front_head_priors.py), [correção de eixo](../scripts/audit_head_prior_axes.py), [campo de cor](../scripts/experiment_head_color_field.py), [orientação e avaliação reservada](../scripts/audit_head_color_orientation.py), [publicação](../scripts/publish_joint_head_study.py). Os scripts de ensaio exigem diretórios de saída novos; os pesos são locais e as inferências usam a GPU local.

Nove relatórios em `docs/experimentos/*-2026-12-12.json` registram hashes, parâmetros, cobertura, recusas e fontes locais. [Teste de posicionamento](../scripts/experiment_head_placement.py). [Fontes das imagens](images/joint-head-study/sources.json). Os modelos completos, entradas de teste e pesos permanecem em `data/` e no cache local, sem inclusão no Git.

Validação: **333 testes Python e 32 JavaScript aprovados**, além da sintaxe JavaScript. Os ensaios GPU e a publicação das renderizações foram executados; o navegador não foi revalidado nesta rodada, pois não houve alteração da interface. O único aviso Python é de depreciação do `BlockingPortal` de uma dependência. A conferência Godot de 49 arquivos pertence à rodada anterior; as novas cabeças recusadas não foram anunciadas como exports aprovados.
