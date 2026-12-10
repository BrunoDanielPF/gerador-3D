# Relevo nos LODs e proteção de pintura

Implementação e ensaios em 9 de dezembro de 2026. Opções experimentais,
desativadas por padrão e disponíveis no modo prancha multivista.

## Preservar relevo

O exportador transfere normais do volume detalhado para cada LOD, com UVs
e tangentes explícitas no GLB. O mapa é incorporado no material e também
salvo como `model-normal.png`, com variantes para os outros níveis. O ZIP
inclui esses mapas. Isso preserva a resposta da superfície à luz; não
recupera uma silhueta, uma peça ausente ou a geometria verdadeira da foto.

O processo usa raios limitados a 2% da maior dimensão do mestre, com
verificação de distância e orientação. Sem correspondência válida, usa
normal neutra. Peças de rodas substituídas geometricamente são excluídas:
o mestre neural não é uma referência fiel para essas novas rodas.

A base tangente segue as UVs efetivamente exportadas em glTF, incluindo a
inversão de V. Tangentes são exportadas como `TANGENT`, não como atributo
customizado. Elas também são rotacionadas ao converter para Godot.
Cantoneiras têm vértices separados para evitar depender da geração de
tangentes implícita da engine; isso aumenta a quantidade de vértices.

Referência do formato: [especificação glTF](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html).
O intersector de raios é [embreex](https://pypi.org/project/embreex/), versão
fixada nas dependências. A inferência e os raios continuam locais.

### Casos reais tratados

- UVs sem área em faces pequenas: novos pequenos recortes em áreas
  comprovadamente livres do atlas, sem mover vértices da geometria.
- Normais suaves incompatíveis com o plano tangente de uma face estreita:
  uso da normal geométrica somente nessas faces, com contagem no relatório.
- O carregador trimesh com `force='mesh'` descartava normais autoradas no
  comparador. O diagnóstico passou a preservar as normais da cena GLB.
- A cópia do controle sem mapa também preserva essas normais. Um teste
  confere que controle e candidato mantêm posições e normais iguais.

As primeiras exportações recusadas foram preservadas localmente:
`0f2a0661-aa89-4af8-bd16-1a7d4d1f789b` e
`34b96288-37fd-45be-984c-44c745c5b599`. A primeira comparação que descartava
normais não serve como avaliação do mapa; a comparação corrigida fica em
`data/experiments/normal-transfer-v3/fisher/correct-normals`.

### Resultados verificados

| Caso | Triângulos nos três LODs | Cobertura de raios no principal |
| --- | --- | ---: |
| Pescador | 7.972 / 3.986 / 1.998 | 99,77% dos texels elegíveis |
| Capivara | 7.996 / 3.998 / 1.988 | 87,61% dos texels elegíveis |

Essas porcentagens medem correspondência de raios, não fidelidade à imagem.
Os dois casos reutilizaram seus volumes Turbo 256 anteriores; não são
novas gerações Standard. Os seis LODs importaram no Godot 4.7.1 com mapa de
normais ativo e tangentes. As colisões separadas também importaram.

No pescador de 1.998 triângulos, a diferença média RGB de uma renderização
sem pintura, contra o mestre, caiu de 0,04731 para 0,00945 com o mapa. São
uma câmera e uma iluminação fixas, avaliando preservação do mestre, não
qualidade contra a referência. A máscara da silhueta do LOD permaneceu
exatamente igual com e sem mapa. Rosto e bolsos recuperaram definição;
a vara ainda mostra a perda geométrica da redução.

Medições: [relatório de relevo](experimentos/preservacao-relevo-2026-12-09.json).

## Pintura das rodas

A opção “Proteger pintura das rodas” exige correção das rodas e limita
as fontes por instância. Pneus e cubos agora possuem filtros de origem
separados dentro da máscara de cada roda: regiões radiais estimadas de
pneu e cubo. Isso impede que o cubo receba pixels do pneu e vice-versa,
mesmo quando a projeção cai dentro da mesma máscara de roda.

A divisão radial é uma aproximação por elipse, não uma nova segmentação
semântica perfeita. O teste unitário verifica rejeição cruzada e preservação
das cores do corpo no sampler. A capivara foi exportada e revista no
navegador com a proteção ativa. Apenas cerca de 20,39% dos texels das rodas
receberam observação aceita no principal; os demais usam cores medidas
estimadas. O menor vazamento tem esse custo de cobertura. O estepe não é
coberto por essa opção, e a pintura completa ainda precisa de refinamento.

## Interface e validação

O comparador oferece “Sem mapa de relevo · controle”, com a mesma geometria
e pintura, mudando somente o mapa. As opções dependem das capacidades
anunciadas pelo servidor; uma versão antiga não as habilita silenciosamente.
Faces marcadas são incompatíveis com a transferência de relevo atual;
as combinações são verificadas na interface e na API.

Passaram 104 testes Python e 18 JavaScript, `pip check`, verificações de
sintaxe e a importação dos dois modelos completos no Godot. O `pytest.ini`
também limita a coleta a `tests/`, evitando coletar clones locais em `data/`.

Ainda não foram medidos FPS, memória e qualidade em celulares físicos.
Texturas e mais vértices aumentam o custo mesmo sem aumentar triângulos.

## Próximas pendências

Corrigir proporções, peças fundidas e contornos que já estão incorretos no
mestre; proteger a pintura do estepe e demais acessórios; avaliar mistura
e continuidade de fontes. Separação, pivôs, rig e animação continuam
posteriores à qualidade estática. Os mapas de normais não encerram essas
pendências.
