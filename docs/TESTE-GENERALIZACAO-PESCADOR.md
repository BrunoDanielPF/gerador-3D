# Teste independente: pescador humano com vara

## Protocolo

Nova imagem enviada pelo usuário, de 1280 × 853 pixels. O código de
`app/*.py` e `scripts/*.py`, a imagem e os parâmetros foram registrados por
SHA-256 antes da geração; ao final, os hashes permaneceram iguais e não houve
mudança inesperada de parâmetros. Os scripts desta auditoria ficam em
`data/experiments/generalization-fisher-v1`, fora do conjunto congelado.
Nenhum ajuste específico ao pescador foi aplicado.

Geração nova no fluxo normal da API, sem reutilizar volume do gato ou da
capivara: `51cb8f87-31cc-4fc8-8b59-4301d137d102`. Mesmo preset do teste
independente original do gato: Hunyuan3D-2mv Turbo, seed 12345, oito passos,
resolução 256, 8.000 triângulos e textura 2048. Os refinamentos opcionais de
cabeça/olhos/rodas foram mantidos para testar também se recusariam um caso
fora de sua finalidade. A pintura experimental das rodas e o seletor de
personagem sobre veículo não foram pedidos.

Tempo: **152,3 segundos**. Pico CUDA: **2514 MiB**. Fonte neural após limpeza:
**231.722 triângulos**. O nome e o arquivo de entrada mudaram em relação ao
preset anterior. Esse teste é independente da calibração feita nos veículos;
um único exemplo não comprova generalização ampla nem ausência de viés.

## Forma e aparência observadas

O resultado é reconhecível como o pescador: corpo, pernas separadas, botas,
colete, cinto e bolsa foram reconstruídos. A vara também apareceu em 3D,
embora irregular. Nas laterais e vistas 3/4, a pintura do rosto invade o
chapéu; faixa do chapéu e bordas apresentam emendas e as mãos/acessórios
continuam aproximados. Não aprovar para animação com base apenas na vista
frontal, que disfarça vários desses problemas.

Os renders usam o GLB exportado, com textura e material neutro, nas oito
vistas. As quatro vistas cardinais condicionaram a forma e a pintura; as
outras quatro foram reservadas para inspeção. As câmeras de inspeção 3/4
foram ajustadas somente pela silhueta, sem alterar o modelo nem os metadados
das câmeras de produção. Elas não são câmeras reais medidas. IoU/erro RGB
são diagnósticos 2D, não porcentagens de fidelidade 3D, e podem esconder
falhas em objetos finos.

## Falha anterior à reconstrução: preparação da vara

A preparação do fundo apagou trechos da vara nas entradas frontal e lateral
direita. Na frontal, a remoção de fundo já fragmentou a vara. O filtro de
componentes eliminou depois um trecho de **223 pixels** porque a área mínima
era **229,12 pixels**, além de componentes menores; descartou 269 pixels
acima do limiar alfa no total. Na lateral direita, nenhum componente acima
do limiar foi descartado pelo filtro: a perda já ocorre na máscara de fundo
ou no seu limiar de alfa. Não atribuir as duas falhas somente ao mesmo filtro.

A vara reconstruída apesar dessas perdas mostra que outras vistas fornecem
alguma informação, mas não prova continuidade ou espessura corretas. A
normalização independente de cada vista também precisa ser revista quando
uma delas perde o topo de um acessório e muda sua extensão visível.

Imagens antes/depois e componentes em:
`data/experiments/generalization-fisher-v1/preprocessing-mobile.jpg` e
`preprocessing-analysis.json`.

## Aplicabilidade dos refinamentos

- Rodas: recusadas por não haver duas rodas confiáveis em cada lateral.
  Nenhuma geometria de veículo ou estepe foi inserida no humano.
- Proteção de olhos fechados: recusada; o contrato específico não passou.
- Alinhamento local da cabeça: **aplicado**, pois seus critérios geométricos
  passaram. Portanto, a recusa do protetor de olhos NÃO impede a aplicação
  do alinhamento de focinho/cabeça. O teste evidencia que falta uma regra
  explícita de aplicabilidade por tipo de personagem. A invasão de pintura
  no chapéu é observada; não isolamos quantitativamente a contribuição
  desse alinhamento versus a projeção global nesta rodada.

## Topologia e Godot

| Arquivo | Triângulos | Arestas não manifold | Fechado por posições exatas |
| --- | ---: | ---: | --- |
| Principal | 8.000 | 2 | Não |
| LOD 1 | 4.000 | 5 | Não |
| LOD 2 | 2.000 | 0 | Sim |

Não foram encontradas arestas de borda; as falhas são junções não manifold,
não uma contagem de buracos visuais. Os três GLBs e a colisão importaram no
Godot 4.7.1. Importar na engine não equivale a passar na topologia ou na
qualidade visual. A validação de fechamento aplicada ao construtor de rodas
não cobre a redução genérica usada neste humano: precisamos generalizá-la.
Os controles anteriores não foram substituídos nem corrigidos neste teste.

## Entrega e próxima sequência

- Comparação para celular: `data/experiments/generalization-fisher-v1/comparison-mobile.jpg`.
  À esquerda está a referência PREPARADA, já com a perda da vara; o usuário
  deve conferir também o recorte original na comparação de preparação.
- Todas as oito vistas com fonte, pintura e forma:
  `data/experiments/generalization-fisher-v1/eight-view-comparison.jpg`.
- Protocolo, hashes, metadados, câmeras de inspeção e auditoria:
  `protocol.json`, `result.json`, `inspection-cameras.json` na mesma pasta.

Próximas melhorias a comparar CONTRA este controle congelado:

1. Preservar acessórios finos na segmentação, conferindo continuidade,
   comprimento e consistência entre vistas; não simplesmente manter todo
   ruído de fundo. Reexaminar a normalização quando o acessório é perdido.
2. Generalizar a validação de LOD para qualquer tipo de objeto, mantendo
   os limites de deslocamento e sem fechar buracos por suposição.
3. Aplicar refinamentos por tipo de ativo e delimitar cabeça, chapéu,
   barba, roupa e acessórios antes de transferir pintura. Medir separadamente
   o efeito da projeção global e dos recortes locais.
4. Só então refinar mãos, dedos e conexão com a vara. Conferir material
   neutro para distinguir deformação de superfície de erro de pintura.

Resultado global: **ainda não aceito para animação**. Esta execução fica
como teste independente preservado. Se o pescador passar a orientar ajustes,
os ensaios posteriores serão de desenvolvimento/regressão; será necessária
outra imagem não usada para uma futura avaliação independente.
