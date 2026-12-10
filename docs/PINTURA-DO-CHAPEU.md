# Chapéu: pintura por região e validação de limites

## Resultado desta rodada

Foi implementado um experimento de pintura condicionado à identidade estimada
do chapéu, separado do rosto e das outras superfícies. A forma, escala e
triângulos foram preservados; o ensaio reutiliza os GLBs do pescador
`6763ba43-250c-4761-9c2d-e7c7f66817d6`, sem nova inferência neural.

A versão conservadora é `1f38e1d9-340d-466f-a923-74be69ccff6b`.
**O ganho visual é quase imperceptível e não foi demonstrado um salto de
nitidez.** O resultado útil é a separação da região, a filtragem de fontes e a
preservação verificável das áreas fora dela. Não foi promovido à geração
normal nem acrescentado um controle público no formulário/API.

O pescador é caso de desenvolvimento/regressão desde o ciclo anterior;
nenhum destes ensaios constitui um teste independente de generalização.

## Máscaras: uma regressão detectada antes de pintar

Grounding DINO local identifica o chapéu e o rosto nas quatro vistas cardinais.
SAM local recebe um ponto positivo na copa e pontos negativos fora do chapéu
e no rosto quando há uma detecção facial confiável.

A primeira variante, embora com pontuação de máscara alta, incluía o rosto:
o ponto central da caixa do chapéu podia cair na testa e o preenchimento de
buracos, útil para marcas faciais e rodas, preenchia a abertura do chapéu.
Essa variante foi recusada. `accept_region_mask` passou a aceitar a opção
`fill_holes=False`; o comportamento padrão usado por cabeças e rodas foi
preservado. As máscaras v2 separam visualmente chapéu e rosto nas quatro
vistas. Pontuações do modelo continuam sendo estimativas, não prova semântica.

A mesma identificação final foi executada nas pranchas do gato e da capivara
sem chapéu: os critérios para obter quatro máscaras não passaram e o
experimento se absteve. Dois casos negativos não estabelecem uma taxa geral
de falsos positivos.

## Região no 3D e variantes comparadas

A identidade da peça é estimada projetando os pontos da superfície nas
máscaras de várias vistas. Essa interseção é uma hipótese de região 3D,
não recuperação perfeita de uma peça independente. Superfícies ocultas
podem se projetar sobre a silhueta do chapéu sem pertencer a ele.

| Variante | Geração | Resultado |
| --- | --- | --- |
| 3 de 4 votos, centro do triângulo | `6e0fb996-d7ee-4fb2-887e-9f2b4e49ccf7` | Recusada: alterou pixels próximos à testa e criou artefatos |
| 4 de 4 votos, centro | `4df9a740-6dc0-4fff-b5b3-60aa8f5cc8dc` | Mais restrita, mas ainda com problema nos limites e sem ganho claro |
| 3 votos com veto de vista visível | `40103c73-be63-44ca-b517-0a074185945a` | Recusada para promoção: melhorou a seleção, mas os limites dos triângulos ainda eram ambíguos |
| Veto visível + triângulo inteiro + preservação sem fonte | `1f38e1d9-340d-466f-a923-74be69ccff6b` | Candidato conservador: pintura frontal preservada nas vistas inspecionadas; efeito visual muito pequeno |

O veto usa profundidade renderizada: uma vista que observa uma superfície
fora da máscara pode recusar a identidade de chapéu. Uma vista que não observa
o ponto não tem esse poder. Ainda há tolerância de rasterização e diferenças
entre câmeras ajustadas e desenhos; não interpretar esse veto como um
classificador semântico infalível.

A versão final exige que centro e três cantos do triângulo passem pela região
estimada. Isso evita atribuir um triângulo inteiro ao chapéu quando ele cruza
o limite com rosto/cabelo. Os vértices só são duplicados onde é necessário
separar IDs, preservando suas posições. IDs chegam ao UV e ao atributo glTF
`_PART_ID`; isso ainda não cria nós móveis nem um rig para animação.

O sampler só aceita cores de pixels pertencentes à máscara do chapéu.
Quando não há fonte válida, o candidato conservador mantém a pintura
anterior. Não inventa cor lisa na testa, no cabelo ou em detalhes não observados.

## Medidas reais do candidato conservador

No LOD principal, 716 de 7.972 triângulos foram rotulados como região interna
confiável do chapéu. A região ocupou 216.807 texels amostrados; 87,51% tiveram
uma fonte aceita e 12,49% mantiveram a pintura anterior. Somente 123 texels
(aproximadamente 0,057% da região) mudaram em mais de 1/255 em algum canal.
Esses números descrevem amostras da textura; não são porcentagens de qualidade.

A alteração mínima confirma a limitação do ensaio: os defeitos restantes na
faixa azul e nas costuras também vêm de incompatibilidade entre projeções
DENTRO do próprio chapéu. Uma máscara da peça inteira não resolve sozinha
o posicionamento de estampas/material dentro dela. Forçar uma alteração
maior nas variantes anteriores piorou a região frontal.

Na comparação controlada, 2.186.446 texels ocupados fora da região estimada
do chapéu ficaram idênticos entre o baseline e o candidato. As duas condições
usaram a mesma geometria rotulada e o mesmo layout UV. Posições dos triângulos
foram verificadas contra o modelo pai, e normais contra o baseline repintado.
Não afirmamos identidade de normais entre uma nova geração de UV e o GLB
original anterior ao ensaio.

Os três LODs permaneceram fechados, orientados, sem arestas de borda ou não
manifold: 7.972 / 3.986 / 1.998 triângulos. Principal, dois LODs e colisão
importaram no Godot 4.7.1. Nenhuma animação foi implementada.

## Revisão e reprodução

- Máscaras recusadas: `data/experiments/hat-paint-v1/fisher/hat-masks.png`.
- Máscaras corrigidas: `data/experiments/hat-paint-v2/fisher/hat-masks.png`.
- Comparação para celular: `data/experiments/hat-paint-v4/conservative/comparison-mobile.jpg`.
- Relatórios e validação: `result.json` e `validation.json` no mesmo diretório.
- Script: `scripts/experiment_hat_paint.py`.
- Comparador: `scripts/compare_hat_paint.py`.

O experimento requer quatro máscaras aceitas. O comando do candidato inclui
`--visible-veto --whole-triangles --preserve-unobserved`. O fluxo normal não
chama essa análise automaticamente. Na comparação do navegador, o candidato
é rotulado como experimento e pode ser alternado com sua projeção global
sobre a mesma geometria.

Passaram 79 testes Python, 15 JavaScript e a checagem de sintaxe frontend.
Os casos novos cobrem recusa de caixa de corpo/fruta, votos mínimos,
preservação geométrica e de normais na rotulagem, fronteiras de triângulos,
veto visível versus oclusão, exclusão de fontes erradas, preservação sem fonte
e tratamento de aberturas do chapéu sem preenchê-las como rosto.

## Próxima estratégia, sem promover o ensaio atual por padrão

Separar a faixa do chapéu da copa/aba e medir o desacordo entre essas regiões
nas diferentes vistas. Conferir se a pintura precisa de alinhamento local
limitado ou se a superfície/câmera já desloca o detalhe. Usar vistas reservadas
para validar qualquer ajuste, preservando rosto e silhueta. O problema deve
ser medido dentro da peça antes de aplicar a mesma ideia à barba, roupa e
outros acessórios. Não aumentar a resolução como substituto desse alinhamento.
