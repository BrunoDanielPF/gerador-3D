# Próxima etapa: pintura por elemento

## Pedido e caso de regressão

Após o refinamento das posições e detalhes, focar nas cores e no encaixe da
pintura em cada elemento. O usuário identificou pinturas da carroceria na roda
da parte traseira. A revisão também deve cobrir as rodas traseiras de rodagem.

Foi preservada a geração `079afa48-dfc5-494c-9306-45d262f4edee` como referência
do defeito. Os recortes mostram a traseira e as duas vistas traseiras em 3/4,
com imagem de entrada, modelo pintado e modelo sem textura:

`data/experiments/paint-regression-rear-wheel/rear-wheel-three-angles.png`.

No 3/4, faixas da carroceria/vidro aparecem junto à lateral do estepe e marcas
de roda também se estendem para regiões vizinhas. A forma neural ainda possui
imperfeições, por isso a revisão deve distinguir erro da superfície de erro de
transferência da pintura. A vista traseira isolada disfarça parte do problema.

O arquivo `regression.json` guarda câmeras, região e critérios. As câmeras dos
recortes em 3/4 são ajustes de diagnóstico anteriores, não câmeras reais medidas.
Os recortes servem para inspeção comparável, sem contagem automática de defeitos.

Nenhuma cor ou textura foi corrigida neste ciclo.

## Estratégia planejada, ainda não implementada

1. Preservar a identidade das peças na geometria: carroceria, pneu, aro,
   estepe, vidros, personagem e acessórios. Os limites de posição e volume
   precisam estar razoavelmente definidos antes de pintar.
2. Levar essa identidade aos LODs e aos texels do atlas. O gerador de rodas
   possui peças conhecidas durante a construção; essa informação deve continuar
   disponível depois da concatenação das malhas.
3. Delimitar as regiões correspondentes nas imagens e recusar uma amostra
   incompatível: uma superfície de pneu não pode receber pixels da carroceria
   apenas porque aquela câmera enxerga a região.
4. Tratar pneus, aros e estepe separadamente. A pata desenhada no aro/estepe é
   intencional e precisa ser preservada; não é um defeito a ser apagado.
5. Resolver áreas sem referência com uma regra explícita por material/região,
   sem espalhar desenhos de outra peça para preencher os espaços.
6. Conferir cores e costuras depois de acertar a origem de cada amostra.
   Comparar também sem iluminação para separar erro de albedo de iluminação
   e exposição do visualizador.

A visibilidade atual ajuda a evitar superfícies ocultas, mas não identifica
qual peça está sendo amostrada. Comparar apenas RGB ou aumentar o atlas também
não resolve mistura entre elementos que compartilham a mesma paleta.

## Critérios de aceitação para a etapa de pintura

- Sem pixels de carroceria/vidro transferidos para pneus, aros ou estepe.
- Sem anéis de roda projetados na carroceria vizinha.
- Estampas intencionais preservadas e alinhadas às peças.
- Traseira e ambos os lados em 3/4 conferidos em câmeras fixas, além da frente.
- Resultado consistente nos três LODs e importável no Godot.
- Mostrar regiões aceitas/rejeitadas no diagnóstico sem apresentá-las como
  prova automática de fidelidade visual.

Essa separação de peças poderá ajudar a etapa futura de animação, mas não
inclui pivôs, rig ou movimento agora.

## Implementação experimental posterior

A passagem de IDs pelo UV e a filtragem de fontes por roda foram
implementadas em modo experimental. O estepe v4 mostrou limpeza visível na
lateral, mas ainda usa cor estimada e a junção geométrica não foi aprovada.
Veja [pintura por identidade](PINTURA-POR-IDENTIDADE.md) para os resultados,
limites e critérios restantes. Esta primeira versão filtra fontes para a
roda; ainda não protege a carroceria da projeção inversa de desenhos da roda.
