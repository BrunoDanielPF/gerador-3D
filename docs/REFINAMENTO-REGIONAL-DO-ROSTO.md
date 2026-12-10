# Refinamento regional do rosto

## Objetivo e resultado

Reduzir detalhes transferidos entre cabeça e acessórios e controlar olhos
duplicados, mantendo a geometria, as câmeras globais e o orçamento de textura.
Este ciclo não modifica profundidade, topologia nem prepara animações.

Foram testadas máscaras locais previstas por SAM, guiadas por caixas e pontos.
O modelo `facebook/sam-vit-base` está fixado na revisão
`70c1a07f894ebb5b307fd9eaaee97b9dfc16068f`; os pesos safetensors têm
374.979.480 bytes. A inferência é local. A API utilizada segue a
[documentação SAM do Transformers](https://huggingface.co/docs/transformers/model_doc/sam).

As caixas de cabeça e acessórios são hipóteses do Grounding DINO Tiny já usado
no projeto. A consulta de acessórios cobre orelhas, lenço e fruta laranja;
essa consulta específica é uma limitação de generalização deste experimento.
Não é um reconhecedor universal de acessórios.

## Tentativas e decisões

| Experimento | Mudança | Observado | Decisão |
| --- | --- | --- | --- |
| `region-masks` | Cabeça guiada por caixa e pontos geométricos | Contorno mais preciso, mas incluiu fruta e algumas áreas do corpo apesar de pontuação alta | Pontuação insuficiente como aprovação |
| `region-masks-v2/v3` | Acessórios detectados usados como pontos negativos | Algumas máscaras continuaram cobrindo pontos que deveriam excluir | Acrescentar verificação explícita dos pontos |
| `region-masks-v4` | Rejeitar candidatos que não respeitam os pontos | Separação melhor de fruta/lenço; rejeição da vista traseira 3/4 direita contaminada pelo corpo | Manter regra de rejeição |
| `region-masks-v5` | Preencher furos interiores respeitando o alfa original | Marcas escuras dos olhos/boca deixaram de ser tratadas como transparência | Manter com teste de regressão |
| `segmented-head-v1/v2` | Interseção das máscaras para delimitar a cabeça em 3D e recalibrar a câmera local | Duplicou o rosto e piorou a escala da projeção | Reprovado |
| `segmented-head-v3` | Manter câmera e recortar rigidamente a pintura pela máscara | Expôs projeções globais inadequadas nas transições | Reprovado |
| `segmented-head-v4` | Usar máscaras somente para localizar olhos fechados e proteger a projeção frontal | Reduziu algumas duplicações, mas apagou olhos legítimos de perfil | Reprovado |
| `segmented-head-v5` | Rejeitar olhos conflitantes somente onde frente e vista local observam a superfície | Preservou os olhos laterais; alteração pequena, duplicações ainda visíveis em 3/4 | Experimental, desativado por padrão |

Os experimentos anteriores foram preservados em `data/experiments/`.
Uma máscara com pontuação alta não comprova identidade semântica correta.

## Comparação final em cache

Fonte neural: `6c156441-4d0f-49a0-a95b-41b39c97060a`, mesma prancha revisada
de oito posições. Controle: `4f168fbf-251e-4182-9581-82f16eef4d4c`.
Variante conservadora: `3dc00f2c-3b43-4dfd-a464-35670ec007f6`.

Ambos têm 8.000 triângulos e textura de 2.048 px. Distância máxima entre
vértices: zero. Mesmas câmeras globais e locais; as silhuetas permanecem iguais.
A cabeça frontal, laterais e vistas em 3/4 foram inspecionadas em câmeras fixas.
A máscara não é usada para recalibrar a câmera nem para recortar toda a textura.

Na variante final, a rejeição dos olhos atingiu aproximadamente 0,067% das
amostras da cabeça no LOD principal. Isso mede alcance do ajuste, não taxa de
erros corrigidos. O ganho visual é limitado e não elimina os olhos duplicados.
As deformações da fruta, orelhas, lenço e superfície continuam.

Evidências: `data/experiments/segmented-head-v5/head-comparison.png`,
`oblique-comparison.png`, respectivos JSONs e os GLBs identificados acima.
Os tempos das variantes são reexportação em cache e não geração neural completa.

## Funcionamento da opção experimental

`Reduzir olhos duplicados · experimental` requer refinamento do rosto no modo
prancha e começa desativado. Exige máscaras aceitas da frente, duas laterais
e duas vistas frontais em 3/4. A máscara localiza candidatos a olhos fechados
como marcas escuras com limites de posição, tamanho e proporção, descartando
a região interna do focinho detectado. Só ativa o ajuste com dois candidatos
frontais e um em cada vista frontal em 3/4.

É uma heurística para este estilo, não um classificador semântico de olhos.
Personagens com olhos abertos, padrões escuros, faces múltiplas ou máscaras
ambíguas devem manter a projeção anterior. Não ampliar o escopo com base no
sucesso desta única capivara.

A projeção frontal define uma região permitida para cada marca. Uma marca
local conflitante só é rejeitada se a superfície também estiver visível na
frente. A proteção de visibilidade preserva olhos de perfil. O mapa
`eye-rejections` registra as áreas rejeitadas; vermelho não prova um defeito.

O loading mostra `Regiões do rosto` quando o arquivo real fica pronto. O ZIP
inclui máscaras, hipóteses, revisões e diagnósticos. Falhas de dependência,
pesos ou confiança mantêm o método de projeção anterior.

## Validação integrada

Geração completa pela API: `079afa48-dfc5-494c-9306-45d262f4edee`, disponível em
`http://127.0.0.1:8766/?model=079afa48-dfc5-494c-9306-45d262f4edee`.
Pipeline de 164,7 s com pico CUDA de 2.514 MiB; segmentação de 4,42 s após
carregamento. O tempo é desta execução com cache local e não demonstra ganho
de velocidade em relação aos ciclos anteriores.

As matrizes de vértices e faces da reconstrução neural são exatamente iguais
às do controle `6c156441-4d0f-49a0-a95b-41b39c97060a`. A opção foi aplicada
e rejeitou aproximadamente 0,069% das amostras da cabeça no LOD principal.
Isso continua sendo alcance do ajuste, não medição de qualidade.

Validados: navegador durante a geração e após concluir, dependência entre as
opções de refinamento, prévia de regiões no histórico e mapa 3D dos olhos.
Não foram observados erros de console nesse percurso. Os GLBs de 8.000,
4.000 e 2.000 triângulos e a colisão de 124 triângulos foram importados no Godot.
ZIP íntegro, prévias acessíveis e diagnósticos incluídos no pacote.

27 testes automatizados passaram. Os novos testes cobrem máscaras vazias,
baixa confiança, vazamento, pontos negativos, preservação do alfa, furos de
marcas faciais, candidatos a olhos e a regressão que apagava olhos laterais.
Evidência integrada em `data/experiments/segmented-head-integration/result.json`.

## Próximo gargalo confirmado

O alinhamento de silhueta não determina onde os traços devem ficar na
superfície. Uma política mais agressiva de rejeição apaga detalhes corretos.
O próximo teste deve estabelecer correspondências de características entre
vistas e âncoras na superfície, medir os resíduos de reprojeção e somente
então deformar regiões pequenas com regularização. Isso deve ser validado
com a malha sem textura e vistas em 3/4 antes de substituir o gerador atual.

Não foi adicionada animação nem feita correção de profundidade neste ciclo.
