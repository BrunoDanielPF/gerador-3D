# Ciclos de refinamento por partes

## Objetivo e resultado esperado

Problema: a câmera era ajustada à silhueta do conjunto e cada texel recebia a
imagem mais frontal à sua normal. Isso combinava focinhos em posições diferentes
na mesma cabeça. Rodas eram reduzidas junto com a carroceria e perdiam regularidade.

O ciclo do rosto deveria reduzir a duplicação sem modificar a geometria nem a
aparência frontal. O ciclo das rodas deveria preservar círculos, dois eixos e
contato com o chão dentro do mesmo orçamento de triângulos.

## Alterações implementadas

- Detecção local de cabeça e rodas com Grounding DINO Tiny, revisão
  `a2bb814dd30d776dcf7e30523b00659f4f141c71`. Pesos adicionais: cerca de 689 MB.
- Rejeição de caixas muito grandes, pouco confiáveis ou implausíveis. Caixas
  aninhadas ajudam a excluir o animal inteiro rotulado incorretamente como cabeça.
- Interseção das caixas da cabeça em pelo menos duas vistas, incluindo a frente,
  para propor uma região 3D. Trata-se de uma hipótese por caixas, não segmentação exata.
- Alinhamento local da cabeça usando as imagens em 3/4. Elas continuam fora do
  condicionamento da forma, mas passam a ser entradas da textura quando o refinamento está ligado.
- Detecção do focinho no recorte da cabeça. A projeção frontal define a região
  visível permitida do focinho; projeções laterais conflitantes fora dela são
  rejeitadas e podem receber uma cor local estimada da pelagem.
- Preservação da projeção frontal nas superfícies fortemente voltadas para a frente.
- Mapas GLB de conflitos fotométricos, fontes usadas no rosto e projeções rejeitadas.
- Ajuste das rodas pelas duas referências laterais, com raios iguais, dois eixos
  simétricos, largura fixa, limite pela carroceria e contato com o plano do chão.
- Remoção dos volumes antigos das rodas por operação booleana. Cada LOD reconstrói
  as rodas regulares e simplifica apenas o orçamento restante da carroceria.
- Colisão calculada pela malha final quando há substituição estrutural.
- Relatório e diagnósticos incluídos no pacote exportado.

Fonte do detector: https://huggingface.co/IDEA-Research/grounding-dino-tiny.

## Comparações e decisões

| Ciclo | Alteração | Resultado observado | Decisão |
|---|---|---|---|
| Base `16b7f0b0-1c1a-4808-b4c7-64553761988d` | Projeção global por normal | Focinho duplicado em 3/4 | Referência de comparação preservada |
| V1 `ce397417-80c4-4f09-8f53-91b2b776b76f` | Cabeça delimitada por caixas estreitas e câmera local | Parte do focinho ficou fora da correção; transições aumentaram | Rejeitada |
| V2 `1f7da301-a8ea-422f-842f-5806d782529f` | Ampliação da região para incluir mandíbula/focinho | Menos duplicação em 3/4; regressão na frente | Não promovida |
| V3 `dc779cb7-6ee8-4f94-a32a-3346fed9f59b` | Ajuste de câmera a um ponto 3D estimado do focinho | Ponto passava na métrica, mas imagem ficou deslocada/esticada | Rejeitada; ponto estimado removido do caminho final |
| V4 `4385f8c4-4cd3-43d3-aed6-a419626815b6` | Âncora frontal do focinho e rejeição de projeções incompatíveis | Redução visível da segunda mancha de focinho, geometria idêntica; olhos e bordas ainda desalinhados | Mantida como refinamento parcial e opcional |
| Rodas `68f5b7ef-0c8e-41e5-87b6-5a6c063fc3a4` | Ajuste mecânico e rodas reconstruídas nos LODs | Rodas circulares e no chão; RMS de projeção 1,26 px nas laterais | Mantida como opção para veículos detectados |
| Fluxo completo `97336af1-9755-4598-8680-4e93b1bea33f` | Nova inferência, detecção, cabeça e rodas, via API | Duas etapas aplicadas, GLBs/ZIP verificados | Integração funcional validada |

O ciclo V4 foi comparado com câmeras fixas e o mesmo LOD de 8.000 triângulos.
Desvio máximo dos vértices: zero. Assim a comparação isola a mudança de aparência.
As imagens de referência usadas para corrigir a textura não são validação
independente da aparência. Os resultados não devem ser apresentados como precisão 3D.

Arquivos de comparação em `data/experiments/coherent-head`: `comparison-v4.png`,
`comparison-v4-full.png`, `audit-v4.png`, `parts.png`, `nose-detection.png` e
`audit-wheels.png`. Os candidatos rejeitados foram preservados.

Foi encontrado um erro no comparador inicial: alternar renderizadores com dois
contextos OpenGL ativos podia mostrar a textura do último contexto nos dois
painéis. O comparador foi corrigido para renderização sequencial, e o renderizador
agora ativa explicitamente seu próprio contexto. Um teste de regressão com cubos
vermelho e azul verifica a independência dos contextos. As comparações V2/V3/V4
usadas na decisão foram geradas com o comparador corrigido.

## Diagnóstico automático: alcance e limites

O mapa vermelho mostra divergência RGB entre projeções visíveis. Iluminação,
estilização e erros de alinhamento podem gerar essa divergência; ela não prova
duplicação anatômica.

Também foi testado um crítico local que conta caixas de focinho nas renderizações.
Ele sinalizou duas regiões no rosto duplicado, mas também confundiu orelha,
bagagem e cabeça inteira com focinho. O teste está em
`data/experiments/coherent-head/critic`. Esse crítico foi rejeitado como mecanismo
de aprovação automática; não foi integrado como juiz da geração.

A correção do rosto ainda pode produzir olhos duplicados/deslocados, diferenças
de cor, costuras na mandíbula e artefatos na fruta/orelhas. Não há correção da
geometria da cabeça, rig ou animação. Só uma cabeça principal é considerada.
Quando os filtros não passam, a projeção original é mantida e o motivo é registrado.

A correção das rodas é uma hipótese de veículo com quatro rodas de rodagem,
simétricas e do mesmo raio; não altera o estepe. O erro 2D baixo não comprova
profundidade 3D correta. A operação pode deixar marcas nos para-lamas. As rodas
continuam consolidadas na malha estática, sem pivôs animáveis separados.

## Integração e verificações

O fluxo completo levou 180,7 s de pipeline nesta máquina, com pico CUDA de
2.514 MiB. A importação Godot foi validada para 8.000 / 4.000 / 2.000 triângulos
e colisão convexa de até 128 triângulos. O ZIP inclui referências e diagnósticos.

Uma verificação encontrou 7,4 mm de protrusão além da colisão antiga, que ainda
era baseada na forma neural original. O exportador foi corrigido para usar a malha
final; o artefato de integração recebeu a colisão recalculada. Desvio máximo de
enclausuramento após a correção: negativo, aproximadamente -9 micrômetros.

20 testes automatizados passaram. Cobrem rejeição de detecções, proteção do
focinho frontal, supressão de projeção lateral conflitante, ajuste mecânico,
orçamento dos LODs, independência dos contextos OpenGL e colisão da malha final,
além das verificações anteriores. Incluem invariância de escala e adaptação das
rodas ao orçamento mobile. Sintaxe JS e dependências também foram verificadas.

Um bloqueio de arquivo serializa os workers de reconstrução entre sessões locais,
evitando duas inferências simultâneas por servidores diferentes.

Para preservar a aba de apresentação, a sessão anterior continua na porta 8765.
A versão atualizada foi validada na porta 8766: prancha completa, seleção da
lateral, câmera da referência, mapa de conflitos, retorno ao modelo e rotação.
Não foram encontrados erros de console nesse percurso. O modelo completo está em
`http://127.0.0.1:8766/?model=97336af1-9755-4598-8680-4e93b1bea33f`.
Os arquivos do projeto e
`iniciar.ps1` já contêm a implementação nova para o próximo início normal.

## Próximo gargalo

Os olhos e as bordas da cabeça precisam de máscaras semânticas mais precisas e
correspondências por característica. O detector genérico não é confiável para
aprovar automaticamente esses detalhes. Essa etapa deve ser comparada com os
mesmos vértices e câmeras antes de alterar a geometria ou aumentar o orçamento.
