# Pintura por identidade de roda — primeira implementação

## Mudança e resultado observável

A origem da pintura agora pode ser limitada pela identidade da roda, além da
visibilidade e do ângulo. O ensaio mais claro foi no estepe do protótipo v4:
a lateral deixava passar faixas da carroceria e do vidro; com a restrição, a
lateral ficou com cor coerente de pneu e a pata frontal foi preservada.
É uma inspeção qualitativa em câmeras fixas, não uma pontuação automática de
fidelidade. A geometria v4 permanece não aprovada por sua junção com o carro.

O experimento usa a MESMA geometria nos dois modos de pintura. Os arquivos
estão em `data/experiments/spare-paint-v1/baseline.glb` e `by-part.glb`.
Ambos têm 7.988 triângulos e importaram no Godot 4.7.1. O protótipo pintado não
substitui a malha principal. Não há animação ou pivô novo.

Comparação real para celular: `data/experiments/spare-paint-v1/progress-mobile.jpg`.
Inclui print do navegador e recortes dos renders nas mesmas câmeras.

## Caminho implementado

- `constrained_vehicle_lod` preserva IDs de corpo e dos oito subelementos das
  quatro rodas de rodagem: pneu e aro por posição. Os IDs são atribuídos
  depois da redução de cada LOD, preservando a mesma convenção nos três.
- A rasterização UV leva o ID da peça a cada texel ocupado. Um triângulo que
  cruza identidades é recusado. O baker entrega o ID ao sampler e exporta o
  atributo glTF `_PART_ID`. A biblioteca trimesh instalada ignora atributos
  personalizados ao REIMPORTAR triângulos; o teste inspeciona diretamente o
  accessor exportado em vez de supor suporte do loader. Ainda não é um rig
  nem nós separados no modelo principal.
- SAM delimita cada roda nas referências laterais a partir das caixas
  existentes. São hipóteses sujeitas aos critérios de confiança, área,
  contenção e prompts, não verdade semântica.
- O sampler exige o mesmo ID de roda e pixel dentro da máscara da fonte.
  Uma amostra de outra roda ou de uma vista sem máscara correspondente não é
  aceita apenas por ter maior peso de visibilidade.
- Áreas sem amostra válida usam mediana de cor da referência da própria roda:
  borda para pneu, região central para aro. Esses recortes radiais são
  aproximações; ainda não há máscaras independentes de pneu e aro.
- A pintura do corpo passa pelo sampler anterior. A filtragem é unidirecional:
  ainda não impede que desenhos de roda caiam em superfícies vizinhas do corpo.
- O diagnóstico 3D marca verde para amostras aceitas e laranja para cor estimada.
  Prévias de máscaras e origem entram no histórico de futuras execuções.

A extensão ao estepe usa a máscara da vista traseira e IDs 9/10 sobre as
peças separadas do protótipo existente. Não identifica um estepe em qualquer
malha neural e não aplica essa alteração a objetos sem estepe, como o gato.

## Ensaios controlados

Os volumes neurais e parâmetros anteriores foram reaproveitados. O gato já
é caso de desenvolvimento; estes ensaios não são novos testes independentes.

| Caso | Novo job | Máscaras das rodas aceitas | Texels de rodas com fonte aceita / cor estimada (LOD principal) |
| --- | --- | --- | --- |
| Gato | `abcd15f4-87b8-4d09-b2b8-1437ec6cb0b6` | 4/4 | 33,52% / 66,48% |
| Capivara | `ef2528d0-6d0c-413f-badf-a473fbee9704` | 4/4 | 33,19% / 66,81% |
| Estepe v4, ensaio separado | arquivos baseline/by-part | 1 máscara traseira | 31,17% / 68,83% |

As porcentagens são da superfície amostrada do atlas, incluindo partes
internas e ocultas; não são porcentagens de qualidade ou de pixels visíveis
na tela. A mudança nas rodas de rodagem foi discreta na revisão visual.
A limpeza do vazamento na lateral do estepe foi mais evidente, mas a cor
lisa substitui regiões não observadas; não recupera desenho oculto.

Nos dois jobs completos, os três GLBs permaneceram fechados na conferência
por posições exatas e os IDs foram encontrados nos accessors exportados.
Principal, dois LODs e colisão importaram no Godot em ambos. Relatórios e
comparações em `data/experiments/wheel-paint-v1/{cat,capy}` e `result.json`.

## Como revisar no navegador

No job da capivara `ef2528d0-6d0c-413f-badf-a473fbee9704`, abrir
**Comparar referência e 3D** e alternar entre **Estepe · projeção livre** e
**Estepe · pintura por peça**. Ambos usam a mesma geometria v4. Os avisos
informam que é um protótipo com cor estimada nas laterais. A troca e o
carregamento 3D foram verificados no navegador local.

A pintura por peça permanece opt-in de experimento pelo parâmetro interno
`wheel_paint`, acionado com `--wheel-paint` em
`scripts/refine_turnaround_cached.py`. Não foi adicionada uma opção pública
à requisição da API ou ao formulário de geração. O comportamento padrão não
substitui detalhes por cores estimadas sem esse pedido de experimento.

O lock de GPU também foi corrigido: scripts de análise sem o argumento
`--job` agora conseguem esperar outra geração, em vez de falhar ao tentar
publicar progresso num diretório de worker inexistente.

## Próximos critérios para promover

1. Delimitar pneu e aro separadamente e medir cobertura visível por peça nas
   vistas de inspeção. Não promover somente porque as máscaras passaram.
2. Completar as fontes das bandas dos pneus com outras vistas segmentadas,
   verificando correspondência entre eixos e lados para reduzir a cor lisa.
3. Refazer os limites do corpo na junção com o estepe e filtrar também o
   caminho inverso de pintura: roda não deve estampar o carro.
4. Para a cauda do gato, primeiro obter uma identidade/máscara de superfície
   consistente; não usar a regra de estepe por semelhança de posição.
5. Revisar costas da cabeça, cachecol e topo com material neutro e pintura.
   Só depois retomar preparação de partes para animação.

Validação desta rodada: 67 testes Python, 14 JavaScript, checagem de sintaxe
frontend e importações Godot descritas acima. Os testes novos cobrem troca
indevida entre rodas, recusa fora da máscara, preservação do corpo, passagem
de IDs pelo UV/GLB e espera de GPU em scripts sem `--job`.
