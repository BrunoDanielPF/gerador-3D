# Identidade das peças, LODs e estratégia para chegar às animações

## Resultado desta rodada — 9 de dezembro de 2026

O contorno externo claro não resolve a identidade de cada superfície nem sua
profundidade. No gato, o detector atribuía a classe de cabeça ao desenho do
rosto do carro e, em algumas vistas, ao conjunto inteiro. Uma máscara SAM com
pontuação alta sobre essa caixa continua descrevendo a peça errada.

A geração original do gato permanece congelada em
`70563453-41f7-4c18-99b0-1822614d8890`. A partir desta rodada, o gato passa a
ser caso de desenvolvimento/regressão. Um terceiro desenho ainda não usado
será necessário para outra avaliação independente.

## O que foi implementado na geração

A validação de LOD fechado, antes restrita ao protótipo de estepe, foi
extraída para `app/solid_lod.py` e aplicada ao corpo do refinamento das quatro
rodas. A aparência e o volume neural foram mantidos para isolar a mudança.

Apenas checar os índices dos triângulos não basta: o núcleo sólido pode
preservar leques topológicos distintos com coordenadas coincidentes. O
primeiro ensaio reduziu as arestas não manifold de 7/8 para 1/1 nos LODs
menores, mas não foi aprovado. O segundo passou a detectar esse contato e
recusou a exportação: diminuir o orçamento em pequenas etapas não o resolveu.

A variante final separa somente os vértices coincidentes desses contatos,
para dentro segundo a normal de cada leque, limitando o deslocamento a
0,000005 da maior dimensão. Não preenche buracos reais. No gato, os máximos
medidos foram 0,00000580 m e 0,00000645 m nos dois LODs menores. Essa correção
numérica não representa uma recuperação de profundidade da imagem.

Novo modelo: `4e44ab67-485c-4df5-9a19-32aae584ccd0`.

| Verificação após exportar textura e GLB | Antes | Depois |
| --- | ---: | ---: |
| Arestas não manifold — LOD principal | 0 | 0 |
| Arestas não manifold — LOD intermediário | 7 | 0 |
| Arestas não manifold — LOD menor | 8 | 0 |
| Triângulos | 8.000 / 4.000 / 2.000 | 8.000 / 3.990 / 1.986 |

Todos os três GLBs ficaram fechados e com orientação consistente na
verificação por coordenadas exatas, além da colisão importável no Godot
4.7.1. O primeiro comando Godot sem `--path` abortou; repetido com o projeto
mínimo existente em `data/godot-validation`, os quatro arquivos passaram.
A validação estrutural não é aprovação visual nem prova de ausência de
interseções entre peças.

## O que foi testado, mas ainda não altera a pintura de produção

`app/character_selection.py` usa um contrato explícito: um personagem compacto
acima de um veículo. Filtra caixas incompatíveis com a proporção e posição
relativas à silhueta, prefere hipóteses compactas contidas e só aceita uma
cabeça de pontuação baixa com apoio de tamanho em pelo menos três outras
vistas com detecções fortes. Não é um classificador geral de animais/objetos.

No gato, selecionou cinco vistas frontais/laterais e recusou as três
traseiras sem candidato adequado. Nas cinco vistas selecionadas, SAM passou
pelos critérios de máscara e a inspeção visual confirmou que o carro deixou
de ser selecionado como cabeça. Algumas máscaras ainda incluem a fruta; não
confundir passar nos critérios com segmentação semântica perfeita. Na
capivara, houve sete seleções/máscaras aceitas; a traseira direta foi recusada.

A opção `head_selections` em `segment_head_regions` permite avaliar essas
hipóteses sem modificar o comportamento padrão. Os marcos de nariz/olhos
calculados nas caixas antigas NÃO foram reaproveitados. Ainda precisamos
redetectá-los nas caixas novas e validar identidade e visibilidade dos olhos
para cada espécie; o contrato antigo de dois olhos de frente e um em cada
3/4 é inadequado para alguns desenhos do gato.

Artefatos reais:

- `data/experiments/semantic-structure-v3/head-selection-comparison.jpg`:
  caixas atuais em vermelho e experimentais em verde.
- `data/experiments/semantic-structure-v2/{cat,capy}/region-masks.png`:
  máscaras do experimento, incluindo recusas.
- `data/experiments/semantic-structure-v3/model-current-mobile.jpg`:
  render dos GLBs reais frente/traseira; a pintura ainda apresenta emendas.
- `data/experiments/semantic-structure-v3/result.json`: auditoria dos GLBs.
- v1 e v2 preservam os ensaios intermediários, inclusive a exportação recusada.

## Próxima sequência de implementação

1. **Identidade e marcos por peça.** Redetectar rosto/olhos nas novas caixas,
   excluir fruta/cachecol com máscaras próprias, registrar hipóteses e
   recusas. Exibir sobreposição no processo de análise. Só promover a nova
   seleção à projeção após conferir as máscaras e os marcos no gato e na
   capivara. Onde não houver candidato, não inventar um marco.
2. **Posição e profundidade com câmeras compartilhadas.** Ajustar centros,
   limites e volumes simples por peça mantendo o mesmo sistema de câmera do
   objeto. Usar vistas cardinais para ajuste e vistas 3/4 reservadas para
   verificação. Rejeitar ganho de contorno que piore os marcos reservados.
   Não reaplicar automaticamente o ajuste angular já recusado nem deformar o
   objeto inteiro para corrigir apenas uma cabeça.
3. **Pintura condicionada à peça.** Preservar IDs de carroceria, pneu, aro,
   vidro, personagem e acessórios ao concatenar, simplificar e criar UVs.
   Cada texel recebe seu ID de triângulo; amostras de imagem só são aceitas
   quando a máscara de origem tem a mesma identidade. Visibilidade sozinha
   não basta. Começar pelas rodas conhecidas e estepe de partes separadas,
   depois estender à cauda do gato. Preservar as patas desenhadas nos aros.
4. **Costuras e nitidez.** Com as origens corretas, equalizar exposição/cor
   apenas dentro de cada peça, escolher uma fonte coerente para detalhes,
   dilatar bordas do atlas sem atravessar ilhas e conferir mipmaps. Tratar
   regiões sem observação com regra explícita de material, sem copiar o
   desenho de outra superfície. Não usar preenchimento por cor para alegar
   recuperação de uma textura que a referência não mostra.
5. **Aceitação e preparação posterior para animação.** Conferir frente,
   traseira, laterais e ambos os 3/4, com pintura e com material neutro, nos
   três LODs. Repetir em terceiro desenho sem ajustes. Antes de animar, exigir
   rodas e personagem identificáveis como partes, pintura sem vazamento
   visível entre elas, posições estáveis e exportação Godot válida. Pivôs,
   rig e movimentos seguem fora desta rodada.

O próximo ganho visual esperado é remover projeções de carroceria/vidro de
pneus e cauda, e reduzir detalhes duplicados por seleção incorreta. A rodada
atual resolveu uma falha estrutural e melhorou a seleção experimental;
não demonstrou ganho de nitidez do modelo final.

## Pesquisa paralela

Reconstrução com segmentação e entendimento de instâncias é uma direção
relevante, exemplificada pelo projeto oficial
[SAM 3D Objects](https://github.com/facebookresearch/sam-3d-objects).
Isso permanece alternativa de pesquisa: não foi instalado, medido na RTX
3050 de 6 GB ou aprovado em licenciamento/integração. Trocar o modelo base
antes de corrigir a passagem de identidade das peças não substitui esses
ensaios controlados.

## Verificações

64 testes Python, 13 testes JavaScript e checagem de sintaxe do frontend
passaram. Inclui teste que reproduz dois sólidos fechados tocando na mesma
aresta, além de rejeição de buraco real. A execução em cache reutiliza o volume
neural para comparar refinamentos; não é uma nova reconstrução independente.

A regressão completa da capivara também passou: geração em cache
`cd65b99a-3949-4f12-8ac7-bb7a068971be`, LODs de 7.996 / 3.998 / 1.988
triângulos, fechados, orientados e sem arestas não manifold após exportar.
Os três níveis e a colisão importaram no Godot. Auditoria em
`data/experiments/semantic-structure-v3/capy-regression/topology.json`.
